# utils/validators.py
import re
from typing import Any, Dict

def validate_email(email: str) -> bool:
    pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    return bool(re.match(pattern, email))

def validate_currency(currency: str) -> bool:
    return currency.upper() in ['AED', 'USD', 'EUR', 'GBP', 'SAR']

def validate_financial_data(data: Dict[str, Any]) -> tuple[bool, str]:
    required_fields = ['amount', 'currency', 'transaction_date']
    for field in required_fields:
        if field not in data:
            return False, f"Missing required field: {field}"
    
    if data['amount'] <= 0:
        return False, "Amount must be positive"
    
    if not validate_currency(data['currency']):
        return False, "Invalid currency code"
    
    return True, "Valid"