"""
Input validation utilities for slow-ledg
"""

import re
from decimal import Decimal, InvalidOperation
from typing import Any

from app.core.models import Account, Transaction


def validate_account_name(account_name: str) -> bool:
    """
    Validate account name format.

    Args:
        account_name: Account name to validate

    Returns:
        True if valid, False otherwise
    """
    if not account_name or not isinstance(account_name, str):
        return False

    # Account names can contain letters, numbers, spaces, and basic punctuation
    pattern = r'^[a-zA-Z0-9\s\-_:]+$'
    return bool(re.match(pattern, account_name))


def validate_decimal_amount(amount: Any) -> bool:
    """
    Validate decimal amount.

    Args:
        amount: Amount to validate

    Returns:
        True if valid decimal, False otherwise
    """
    try:
        if amount is None:
            return False
        Decimal(str(amount))
        return True
    except (InvalidOperation, ValueError):
        return False


def validate_currency_code(currency_code: str) -> bool:
    """
    Validate currency code format (3 letters).

    Args:
        currency_code: Currency code to validate

    Returns:
        True if valid, False otherwise
    """
    if not currency_code or not isinstance(currency_code, str):
        return False

    # ISO 4217 currency codes are 3 letters
    pattern = r'^[A-Z]{3}$'
    return bool(re.match(pattern, currency_code))


def validate_transaction_date(date_str: str) -> bool:
    """
    Validate transaction date format.

    Args:
        date_str: Date string to validate

    Returns:
        True if valid date format, False otherwise
    """
    if not date_str or not isinstance(date_str, str):
        return False

    # Accept YYYY-MM-DD, YYYY/MM/DD formats
    patterns = [
        r'^\d{4}-\d{2}-\d{2}$',
        r'^\d{4}/\d{2}/\d{2}$'
    ]

    return any(re.match(pattern, date_str) for pattern in patterns)


def sanitize_string(input_str: str, max_length: int = 255) -> str:
    """
    Sanitize string input.

    Args:
        input_str: String to sanitize
        max_length: Maximum allowed length

    Returns:
        Sanitized string
    """
    if not isinstance(input_str, str):
        return ""

    # Remove potentially dangerous characters
    dangerous_chars = ['<', '>', '"', "'", '&', ';', '`', '|']
    sanitized = input_str

    for char in dangerous_chars:
        sanitized = sanitized.replace(char, '')

    # Limit length
    sanitized = sanitized[:max_length]

    return sanitized.strip()


def validate_payee_name(payee: str) -> bool:
    """
    Validate payee name.

    Args:
        payee: Payee name to validate

    Returns:
        True if valid, False otherwise
    """
    if not payee or not isinstance(payee, str):
        return False

    # Payee names should be reasonable length and contain safe characters
    if len(payee.strip()) < 1 or len(payee) > 200:
        return False

    # Allow letters, numbers, spaces, and basic punctuation
    pattern = r'^[a-zA-Z0-9\s\-_.,&()]+$'
    return bool(re.match(pattern, payee))


def validate_commodity_symbol(symbol: str) -> bool:
    """
    Validate commodity symbol.

    Args:
        symbol: Commodity symbol to validate

    Returns:
        True if valid, False otherwise
    """
    if not symbol or not isinstance(symbol, str):
        return False

    # Common commodity symbols: currency codes, stock symbols, etc.
    patterns = [
        r'^[A-Z]{3}$',  # Currency codes
        r'^[A-Z]{1,5}$',  # Stock symbols
        r'^[A-Za-z]+$'   # General commodities
    ]

    return any(re.match(pattern, symbol) for pattern in patterns)