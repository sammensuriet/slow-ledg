"""
GDPR compliance utilities for slow-ledg
"""

import hashlib
import logging
from datetime import datetime, date, timedelta
from typing import Optional, Dict, Any
from pathlib import Path

from app.core.config import settings

logger = logging.getLogger(__name__)


class GDPRCompliance:
    """
    GDPR compliance utilities for data protection and privacy.
    """

    @staticmethod
    def hash_personal_data(data: str) -> str:
        """
        Hash personal data for pseudonymization.

        Args:
            data: Personal data to hash

        Returns:
            Hashed representation
        """
        if not data:
            return ""

        # Use SHA-256 for hashing (salt would be better for production)
        return hashlib.sha256(data.encode()).hexdigest()

    @staticmethod
    def anonymize_transaction(transaction_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Anonymize transaction data for privacy.

        Args:
            transaction_data: Transaction data to anonymize

        Returns:
            Anonymized transaction data
        """
        anonymized = transaction_data.copy()

        # Anonymize payee information
        if 'payee' in anonymized:
            payee = anonymized['payee']
            anonymized['payee'] = f"Party-{GDPRCompliance.hash_personal_data(payee)[:8]}"

        # Anonymize notes and descriptions
        if 'narration' in anonymized:
            anonymized['narration'] = "[ANONYMIZED]"

        # Remove personal metadata
        if 'metadata' in anonymized:
            metadata = anonymized['metadata'].copy()
            keys_to_remove = ['user_id', 'email', 'name', 'phone', 'address']
            for key in keys_to_remove:
                metadata.pop(key, None)
            anonymized['metadata'] = metadata

        return anonymized

    @staticmethod
    def is_data_expired(creation_date: date) -> bool:
        """
        Check if data has exceeded retention period.

        Args:
            creation_date: Date when data was created

        Returns:
            True if data should be deleted, False otherwise
        """
        retention_days = timedelta(days=settings.data_retention_days)
        expiry_date = creation_date + retention_days
        return date.today() > expiry_date

    @staticmethod
    def create_audit_log(action: str, data_type: str, record_id: str,
                        user_id: Optional[str] = None, details: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        Create audit log entry for GDPR compliance.

        Args:
            action: Action performed (create, read, update, delete, export)
            data_type: Type of data (transaction, account, etc.)
            record_id: ID of the affected record
            user_id: ID of user performing action
            details: Additional details about the action

        Returns:
            Audit log entry
        """
        audit_entry = {
            "timestamp": datetime.utcnow().isoformat(),
            "action": action,
            "data_type": data_type,
            "record_id": record_id,
            "user_id": user_id or "anonymous",
            "ip_address": None,  # Would be populated from request
            "details": details or {}
        }

        logger.info(f"Audit log: {audit_entry}")
        return audit_entry

    @staticmethod
    def can_export_data(user_consent: bool, purpose: str = "portability") -> bool:
        """
        Check if data can be exported based on consent.

        Args:
            user_consent: Whether user has given consent
            purpose: Purpose of export (portability, backup, etc.)

        Returns:
            True if export is allowed, False otherwise
        """
        if not user_consent:
            return False

        allowed_purposes = ["portability", "backup", "analysis"]
        return purpose in allowed_purposes

    @staticmethod
    def redact_sensitive_fields(data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Redact sensitive fields from data.

        Args:
            data: Data containing potentially sensitive fields

        Returns:
            Data with sensitive fields redacted
        """
        redacted = data.copy()
        sensitive_fields = [
            'email', 'phone', 'address', 'ssn', 'credit_card',
            'bank_account', 'personal_id', 'passport_number'
        ]

        def redact_recursive(obj):
            if isinstance(obj, dict):
                for key, value in obj.items():
                    if isinstance(key, str) and any(field in key.lower() for field in sensitive_fields):
                        obj[key] = "[REDACTED]"
                    elif isinstance(value, (dict, list)):
                        redact_recursive(value)
            elif isinstance(obj, list):
                for item in obj:
                    redact_recursive(item)

        redact_recursive(redacted)
        return redacted

    @staticmethod
    def log_data_access(operation: str, data_id: str, user_id: Optional[str] = None,
                       purpose: str = "business", legal_basis: str = "legitimate_interest"):
        """
        Log data access for GDPR compliance.

        Args:
            operation: Type of operation (read, write, delete)
            data_id: ID of data being accessed
            user_id: ID of user accessing data
            purpose: Purpose of access
            legal_basis: Legal basis for processing
        """
        access_log = {
            "timestamp": datetime.utcnow().isoformat(),
            "operation": operation,
            "data_id": data_id,
            "user_id": user_id or "system",
            "purpose": purpose,
            "legal_basis": legal_basis
        }

        logger.info(f"Data access log: {access_log}")

    @staticmethod
    def cleanup_old_data(data_directory: Path) -> int:
        """
        Clean up data older than retention period.

        Args:
            data_directory: Directory containing data files

        Returns:
            Number of files cleaned up
        """
        cleaned_count = 0

        if not data_directory.exists():
            return 0

        try:
            for file_path in data_directory.glob("*.dat"):
                if file_path.is_file():
                    # Check file modification time
                    mod_time = datetime.fromtimestamp(file_path.stat().st_mtime).date()
                    if GDPRCompliance.is_data_expired(mod_time):
                        file_path.unlink()
                        cleaned_count += 1
                        logger.info(f"Deleted expired data file: {file_path}")

        except Exception as e:
            logger.error(f"Error cleaning up old data: {str(e)}")

        return cleaned_count

    @staticmethod
    def generate_data_subject_rights_report(user_id: str) -> Dict[str, Any]:
        """
        Generate report for data subject rights requests.

        Args:
            user_id: ID of the data subject

        Returns:
            Report containing all personal data for the user
        """
        # This would typically query the database for all user data
        # For now, return a placeholder
        report = {
            "user_id": user_id,
            "report_generated": datetime.utcnow().isoformat(),
            "data_categories": [
                "transactions",
                "account_preferences",
                "audit_logs"
            ],
            "data_records": [],  # Would contain actual data
            "retention_schedule": {
                "transactions": f"{settings.data_retention_days} days",
                "account_preferences": "until account deletion",
                "audit_logs": f"{settings.data_retention_days} days"
            }
        }

        return report