# services/communication_service.py
import os
import smtplib
import ssl
import logging
import traceback
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from sqlalchemy.orm import Session
from datetime import datetime, timedelta
from typing import List, Optional, Dict, Any

from ..models import CreditProfile, CommunicationLog
from core_data_transformation.models import AccountsReceivable, Customer, Invoice
from .. import prompts
from utils.watsonx import ai_service
from utils.config import settings

logger = logging.getLogger("credit_control.communication")
logger.setLevel(logging.INFO)
if not logger.handlers:
    handler = logging.StreamHandler()
    formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
    handler.setFormatter(formatter)
    logger.addHandler(handler)

class CommunicationService:
    def __init__(self, db: Session):
        self.db = db

    def generate_draft_email(self, profile_id: int, context: Optional[Dict[str, Any]] = None, instructions: str = None) -> str:
        """
        Generates a personalized credit control email using LLM based on real-time overdue data.
        """
        try:
            logger.info(f"Generating draft email for Profile ID: {profile_id}")
            profile = self.db.query(CreditProfile).filter(CreditProfile.id == profile_id).first()
            if not profile:
                logger.error(f"Credit Profile with ID {profile_id} not found")
                raise ValueError(f"Credit Profile with ID {profile_id} not found")

            # 1. Fetch Real Overdue Invoices
            overdue_invoices = self.db.query(Invoice).filter(
                Invoice.customer_id == profile.customer_id,
                Invoice.status == 'Open',
                Invoice.due_date < datetime.now().date()
            ).order_by(Invoice.due_date.asc()).limit(5).all()

            if not overdue_invoices:
                logger.info(f"No overdue invoices found for profile {profile_id}")
                return "Dear Customer,\n\nThank you for your business. Our records indicate your account is in good standing."

            # 2. Format Invoice List
            invoice_list_str = "\n".join([
                f"- Invoice #{getattr(inv, 'invoice_number', inv.id)}: {inv.currency} {inv.balance_due:,.2f} (Due: {inv.due_date})"
                for inv in overdue_invoices
            ])
            total_overdue = sum(inv.balance_due for inv in overdue_invoices)
            max_days_overdue = (datetime.now().date() - overdue_invoices[0].due_date).days if overdue_invoices else 0

            # 3. Determine Tone Strategy
            is_high_value = profile.risk_score > 80
            tone = "Polite"
            if max_days_overdue > 60 or "Tier 4" in str(profile.risk_tier):
                tone = "Urgent"
            elif max_days_overdue > 30 or "Tier 3" in str(profile.risk_tier):
                tone = "Firm"
            
            logger.info(f"Drafting with Tone: {tone} | Total Overdue: {total_overdue}")

            # 4. Generate Content
            prompt = prompts.EMAIL_GENERATION.format(
                customer_name=profile.customer.name,
                risk_tier=profile.risk_tier,
                relationship_value="High" if is_high_value else "Standard",
                tone=tone,
                overdue_amount=total_overdue,
                currency=getattr(overdue_invoices[0], 'currency', "USD") if overdue_invoices else "USD",
                days_overdue=max_days_overdue,
                overdue_count=len(overdue_invoices),
                invoice_list=invoice_list_str,
                tenure_months=profile.customer_tenure_months or 12,
                previous_comms="None",
                previous_promises="None",
                preserve_relationship="Yes",
                instructions=instructions or "None"  # INJECTED USER INSTRUCTIONS
            )
            
            email_body = ai_service.generate_response(prompt)
            logger.info(f"Draft Generated Successfully (Length: {len(email_body)})")
            return email_body.strip()

        except Exception as e:
            logger.error(f"Email generation failed for profile {profile_id}: {e}", exc_info=True)
            return (
                f"Dear {profile.customer.name if profile and profile.customer else 'Customer'},\n\n"
                "This is a reminder regarding your overdue payments. Please contact our finance department immediately.\n\n"
                "Sincerely,\nCredit Control Team"
            )

    def generate_negotiation_script(self, customer_name: str, risk_profile: CreditProfile) -> str:
        """
        Generates a script for a phone call to collect debt, handling objections.
        """
        # Calculate stats
        overdue_invoices = self.db.query(Invoice).filter(
            Invoice.customer_id == risk_profile.customer_id,
            Invoice.status == 'Open',
            Invoice.due_date < datetime.now().date()
        ).all()
        
        total_overdue = sum(i.balance_due for i in overdue_invoices)
        max_days = max([(datetime.now().date() - i.due_date).days for i in overdue_invoices], default=0)
        
        prompt = prompts.NEGOTIATION_SCRIPT_GENERATION.format(
            customer_name=customer_name,
            total_overdue=total_overdue,
            currency="USD",
            max_days_overdue=max_days,
            risk_level=risk_profile.risk_tier,
            last_interaction="Email sent 3 days ago (No Response)",
            target_date=(datetime.now() + timedelta(days=3)).strftime("%Y-%m-%d"),
            min_payment_percent=50,
            tone="Professional but Persistent"
        )
        return ai_service.generate_response(prompt)

    def log_communication(self, profile_id: int, channel: str, content: str) -> CommunicationLog:
        """
        Logs an outbound communication event to the database.
        """
        try:
            logger.info(f"Logging communication for Profile {profile_id} via {channel}")
            log = CommunicationLog(
                profile_id=profile_id,
                channel=channel,
                direction="outbound",
                subject="Payment Reminder",
                content=content,
                content_summary=content[:200] + "..." if len(content) > 200 else content,
                sentiment_score=0.5,
                timestamp=datetime.utcnow()
            )
            self.db.add(log)
            self.db.commit()
            self.db.refresh(log)
            return log
        except Exception as e:
            self.db.rollback()
            logger.error(f"Failed to log communication for profile {profile_id}: {e}")
            raise

    def process_customer_dunning(self, customer: Customer, overdue_items: List[AccountsReceivable], dry_run: bool = False, instructions: str = None):
        """
        Generates and sends an overdue reminder email for a specific customer based on AR data.
        """
        logger.info(f"--- Processing Dunning for Customer: {customer.name} (ID: {customer.id}) ---")
        
        if not customer.email:
            logger.warning(f"SKIP: No email address for customer {customer.name} (ID: {customer.id})")
            return

        # 1. Summarize Overdue Data
        total_overdue = sum(item.outstanding_amount for item in overdue_items)
        max_days_past_due = max((item.days_past_due for item in overdue_items), default=0)
        currency = getattr(overdue_items[0], 'currency', "USD") if overdue_items else "USD"
        
        logger.info(f"Stats: Total Overdue: {currency} {total_overdue} | Max Days: {max_days_past_due} | Items: {len(overdue_items)}")

        # 2. Construct Invoice List String for the Prompt
        sorted_items = sorted(overdue_items, key=lambda x: x.days_past_due, reverse=True)
        invoice_details = "\n".join([
            f"- Inv ID: {getattr(item, 'id_external', item.id)} | Due: {item.due_date} | Overdue: {item.days_past_due} days | Amt: {currency} {item.outstanding_amount:,.2f}"
            for item in sorted_items[:10]
        ])

        # 3. Determine Tone
        risk_category = getattr(customer, 'risk_category', "Medium")
        tone = "Professional"
        if max_days_past_due > 90 or risk_category == "High":
            tone = "Urgent/Legal Warning"
        elif max_days_past_due > 45:
            tone = "Firm"
        elif max_days_past_due > 10:
            tone = "Collaborative Reminder"
        
        logger.info(f"Selected Tone: {tone}")

        # 4. Generate Email Body via AI
        logger.info("Calling AI Service for email generation...")
        
        prompt = prompts.EMAIL_GENERATION.format(
            customer_name=customer.name,
            relationship_value=getattr(customer, 'customer_segment', "Standard"),
            risk_tier=risk_category,
            payment_pattern="Observed Late Payment",
            overdue_amount=total_overdue,
            currency=currency,
            days_overdue=max_days_past_due,
            overdue_count=len(overdue_items),
            invoice_list=invoice_details,
            tenure_months=12,
            previous_comms="None recently",
            previous_promises="None",
            tone=tone,
            preserve_relationship="Yes",
            instructions=instructions or "None" # PASS INSTRUCTIONS HERE
        )

        try:
            email_body = ai_service.generate_response(prompt)
            logger.info("---------------- AI GENERATED EMAIL START ----------------")
            logger.info(f"\n{email_body}\n")
            logger.info("---------------- AI GENERATED EMAIL END ----------------")
        except Exception as e:
            logger.error(f"AI generation failed for dunning email {customer.id}: {e}", exc_info=True)
            email_body = f"Dear {customer.name},\n\nYou have overdue invoices totaling {currency} {total_overdue:,.2f}. Please remit payment immediately."

        # 5. Send Email
        if dry_run:
            logger.info(f"[DRY RUN] Would send email to {customer.email}")
        else:
            logger.info(f"Attempting to send email to: {customer.email}")
            # Send via SMTP using configured settings
            success = self._send_email_via_smtp(
                to_email=customer.email,
                subject=f"Overdue Payment Reminder - {customer.name}",
                body=email_body
            )
            
            if success:
                # Log the action (if profile exists)
                profile = self.db.query(CreditProfile).filter(CreditProfile.customer_id == customer.id).first()
                if profile:
                    self.log_communication(
                        profile_id=profile.id,
                        channel="email",
                        content=email_body
                    )
                else:
                    logger.warning(f"No CreditProfile found for customer {customer.id}, comm log skipped.")
            else:
                logger.error(f"Failed to send email to {customer.email}")

    def _send_email_via_smtp(self, to_email: str, subject: str, body: str) -> bool:
        """
        Sends an email using configured SMTP settings.
        Configuration is pulled from utils.config.settings.
        """
        # 1. Check if Enabled
        if not settings.smtp_enabled:
            logger.warning(f"SMTP is disabled in settings. Mock sent to {to_email}")
            return False

        # 2. Fetch Credentials from Settings
        sender_email = settings.mail_username
        password = settings.mail_password
        
        # Fallback to os.getenv if settings are empty (redundancy)
        if not sender_email:
            sender_email = os.getenv("MAIL_USERNAME")
        if not password:
            password = os.getenv("MAIL_PASSWORD")
            
        if not sender_email or not password:
            logger.error("Cannot send email: MAIL_USERNAME or MAIL_PASSWORD not set in config or env.")
            return False

        # 3. Configure SMTP Settings
        smtp_server = settings.mail_server
        smtp_port = settings.mail_port

        # 4. Construct the Message
        message = MIMEMultipart()
        message["From"] = settings.mail_from or sender_email
        message["To"] = to_email
        message["Subject"] = subject
        message.attach(MIMEText(body, "plain"))

        try:
            logger.info(f"Connecting to SMTP server {smtp_server}:{smtp_port}...")
            # 5. Connect and Send
            context = ssl.create_default_context()
            with smtplib.SMTP(smtp_server, smtp_port) as server:
                server.ehlo()
                # Handle StartTLS
                if settings.mail_starttls and server.has_extn('STARTTLS'):
                    logger.info("STARTTLS extension found, upgrading connection...")
                    server.starttls(context=context)
                    server.ehlo()
                
                logger.info(f"Logging in as {sender_email}...")
                server.login(sender_email, password)
                logger.info("Sending message payload...")
                server.send_message(message)
                
            logger.info(f"SUCCESS: Email sent to {to_email}")
            return True
        except Exception as e:
            logger.error(f"General SMTP Failure for {to_email}: {e}")
            logger.error(traceback.format_exc())
            return False