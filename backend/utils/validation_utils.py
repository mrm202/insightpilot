# validation_utils.py
import re
import pandas as pd
from typing import Optional, Any, Dict, List, Union
from datetime import datetime
from utils.logger import logger

class ValidationUtils:
    """Enhanced utility class for comprehensive data validation"""
    
    # Common patterns for validation
    EMAIL_PATTERN = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    PHONE_CLEAN_PATTERN = r'[\s\-\(\)\+\.]'
    SUPPORTED_CURRENCIES = {'AED', 'USD', 'EUR', 'GBP', 'SAR', 'CAD', 'JPY', 'AUD'}
    
    @staticmethod
    def is_valid_email(email: str) -> bool:
        """Validate email format with enhanced checks"""
        if not email or not isinstance(email, str):
            return False
        
        email = email.strip()
        if not email or len(email) > 254:  # RFC 5321 limit
            return False
            
        return bool(re.match(ValidationUtils.EMAIL_PATTERN, email))
    
    @staticmethod
    def is_valid_phone(phone: str, country_code: Optional[str] = None) -> bool:
        """Validate phone number format with country-specific rules"""
        if not phone or not isinstance(phone, str):
            return False
            
        cleaned = re.sub(ValidationUtils.PHONE_CLEAN_PATTERN, '', phone.strip())
        
        if not cleaned.isdigit():
            return False
            
        # Country-specific validation
        if country_code:
            return ValidationUtils._validate_country_phone(cleaned, country_code)
        
        return 7 <= len(cleaned) <= 15
    
    @staticmethod
    def _validate_country_phone(phone: str, country_code: str) -> bool:
        """Validate phone number for specific country"""
        country_rules = {
            'US': lambda p: len(p) == 10 or (len(p) == 11 and p.startswith('1')),
            'AE': lambda p: len(p) == 9 and p.startswith('5'),
            'SA': lambda p: len(p) == 9 and p.startswith('5'),
        }
        
        validator = country_rules.get(country_code.upper())
        return validator(phone) if validator else 7 <= len(phone) <= 15
    
    @staticmethod
    def is_valid_date(date_str: Any, date_format: Optional[str] = None) -> bool:
        """Validate date string with optional format checking"""
        if not date_str:
            return False
            
        try:
            if date_format:
                datetime.strptime(str(date_str), date_format)
            else:
                pd.to_datetime(date_str)
            return True
        except (ValueError, TypeError, pd.errors.ParserError):
            return False
    
    @staticmethod
    def is_valid_currency(amount: Any) -> bool:
        """Validate currency amount with enhanced parsing"""
        if amount is None:
            return False
            
        try:
            # Handle various currency formats
            amount_str = str(amount).strip()
            cleaned = re.sub(r'[^\d.-]', '', amount_str)
            value = float(cleaned)
            return not (pd.isna(value) or value == float('inf'))
        except (ValueError, TypeError):
            return False
    
    @staticmethod
    def validate_currency_code(currency: str) -> bool:
        """Validate currency code"""
        return currency.upper() in ValidationUtils.SUPPORTED_CURRENCIES
    
    @staticmethod
    def validate_financial_data(data: Dict[str, Any]) -> tuple[bool, str]:
        """Validate financial data with comprehensive checks"""
        required_fields = ['amount', 'currency', 'transaction_date']
        
        # Check required fields
        for field in required_fields:
            if field not in data:
                return False, f"Missing required field: {field}"
        
        # Validate amount
        if not ValidationUtils.is_valid_currency(data['amount']):
            return False, "Invalid amount format"
        
        if float(str(data['amount']).replace(',', '').replace('$', '')) <= 0:
            return False, "Amount must be positive"
        
        # Validate currency
        if not ValidationUtils.validate_currency_code(data['currency']):
            return False, f"Invalid currency code. Supported: {ValidationUtils.SUPPORTED_CURRENCIES}"
        
        # Validate date
        if not ValidationUtils.is_valid_date(data['transaction_date']):
            return False, "Invalid transaction date"
        
        return True, "Valid"
    
    @staticmethod
    def validate_required_fields(data: dict, required_fields: List[str]) -> Dict[str, Any]:
        """Validate that required fields are present and not empty"""
        missing = []
        invalid = []
        
        for field in required_fields:
            if field not in data:
                missing.append(field)
            elif data[field] is None or (isinstance(data[field], str) and not data[field].strip()):
                invalid.append(field)
        
        return {
            "is_valid": len(missing) == 0 and len(invalid) == 0,
            "missing_fields": missing,
            "invalid_fields": invalid
        }
    
    @staticmethod
    def validate_numeric_range(value: Any, min_val: Optional[float] = None, 
                             max_val: Optional[float] = None) -> bool:
        """Validate numeric value is within specified range"""
        try:
            num = float(value)
            if min_val is not None and num < min_val:
                return False
            if max_val is not None and num > max_val:
                return False
            return True
        except (ValueError, TypeError):
            return False

# Singleton instance
validation_utils = ValidationUtils()