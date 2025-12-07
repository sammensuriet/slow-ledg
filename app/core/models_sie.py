"""
SIE v5 file format models and export functionality
"""

from datetime import datetime, date
from decimal import Decimal
from enum import Enum
from typing import List, Optional, Dict, Any, Union
from pydantic import BaseModel, Field, validator
import xml.etree.ElementTree as ET
from xml.dom import minidom


class SIEFormatVersion(str, Enum):
    """SIE format versions."""
    SIE4 = "SIE4"
    SIE5 = "SIE5"


class SIEAccountType(str, Enum):
    """SIE account types following Swedish BAS standards."""
    ASSET = "T"  # Tillgångar (Assets)
    LIABILITY = "S"  # Skulder (Liabilities)
    EQUITY = "E"  # Eget kapital (Equity)
    REVENUE = "I"  # Intäkter (Income/Revenue)
    EXPENSE = "K"  # Kostnader (Expenses)


class SIETaxCode(str, Enum):
    """Swedish tax codes for SIE format."""
    STANDARD_VAT = "MVA"  # Standard VAT
    REDUCED_VAT = "RMVA"  # Reduced VAT
    ZERO_VAT = "NOLL"  # Zero VAT
    EU_VAT = "EUVAT"  # EU VAT
    OUTSIDE_EU = "EU"  # Outside EU


class SIEAccount(BaseModel):
    """SIE account representation."""
    account_number: str = Field(..., description="Account number (Swedish format)")
    account_name: str = Field(..., description="Account name")
    account_type: SIEAccountType = Field(..., description="SIE account type")
    tax_code: Optional[SIETaxCode] = Field(None, description="SIE tax code")
    description: Optional[str] = Field(None, description="Account description")
    is_contra: bool = Field(False, description="Contra account flag")
    sru_code: Optional[str] = Field(None, description="SRU classification code")

    @validator('account_number')
    def validate_account_number(cls, v):
        """Validate Swedish account number format."""
        if not v or len(v) != 4:
            raise ValueError('Account number must be 4 digits')
        if not v.isdigit():
            raise ValueError('Account number must be digits only')
        return v


class SIETransaction(BaseModel):
    """SIE transaction/verification."""
    verification_number: str = Field(..., description="Verification number")
    verification_date: date = Field(..., description="Verification date")
    verification_text: Optional[str] = Field(None, description="Verification description")
    transaction_date: Optional[date] = Field(None, description="Transaction date")
    registration_date: Optional[date] = Field(None, description="Registration date")
    journal: Optional[str] = Field(None, description="Journal identifier")
    series: Optional[str] = Field(None, description="Series identifier")

    # Transaction lines
    accounts: List[Dict[str, Any]] = Field(..., description="Transaction lines")

    @validator('accounts')
    def validate_transaction_balance(cls, v):
        """Validate that transaction balances to zero."""
        total = sum(
            Decimal(str(line.get('amount', '0')))
            for line in v
        )
        if abs(total) > Decimal('0.01'):
            raise ValueError(f'Transaction does not balance: {total}')
        return v


class SIEBalance(BaseModel):
    """SIE account balance."""
    account_number: str = Field(..., description="Account number")
    balance: Decimal = Field(..., description="Account balance")
    period: Optional[str] = Field(None, description="Period code")
    quantity: Optional[Decimal] = Field(None, description="Quantity if applicable")


class SIEBudget(BaseModel):
    """SIE budget data."""
    account_number: str = Field(..., description="Account number")
    budget_amount: Decimal = Field(..., description="Budget amount")
    period: str = Field(..., description="Period identifier")
    quantity: Optional[Decimal] = Field(None, description="Quantity budget")


class SIEFileInfo(BaseModel):
    """SIE file metadata."""
    program_name: str = Field("OKFIBI", description="Program name")
    program_version: str = Field("1.0", description="Program version")
    format_version: SIEFormatVersion = Field(SIEFormatVersion.SIE5, description="SIE format version")
    company_name: str = Field(..., description="Company name")
    org_number: Optional[str] = Field(None, description="Organization number")
    tax_registration: Optional[str] = Field(None, description="Tax registration number")
    financial_year_start: date = Field(..., description="Financial year start")
    financial_year_end: date = Field(..., description="Financial year end")
    currency: str = Field("SEK", description="Currency code")
    created_date: datetime = Field(default_factory=datetime.now, description="File creation date")
    generated_by: str = Field("OKFIBI slow-ledg", description="Generator identification")


class SIEDocument(BaseModel):
    """Complete SIE document."""
    file_info: SIEFileInfo = Field(..., description="File information")
    accounts: List[SIEAccount] = Field(..., description="Chart of accounts")
    opening_balances: Optional[List[SIEBalance]] = Field(None, description="Opening balances")
    transactions: Optional[List[SIETransaction]] = Field(None, description="Transactions")
    closing_balances: Optional[List[SIEBalance]] = Field(None, description="Closing balances")
    budgets: Optional[List[SIEBudget]] = Field(None, description="Budget data")
    dimensions: Optional[Dict[str, str]] = Field(None, description="Cost center/project dimensions")

    class Config:
        use_enum_values = True


class SIEExporter:
    """SIE v5 export functionality."""

    @staticmethod
    def export_to_sie5(document: SIEDocument) -> str:
        """
        Export document to SIE v5 XML format.

        Args:
            document: SIE document to export

        Returns:
            SIE v5 XML string
        """
        # Create root element
        root = ET.Element("SIE")
        root.set("FORMAT_VERSION", document.file_info.format_version.value)
        root.set("GENERATED", document.file_info.created_date.strftime("%Y%m%d%H%M%S"))
        root.set("PROGRAM", f"{document.file_info.program_name} {document.file_info.program_version}")
        root.set("BYGGPROGRAM", "OKFIBI")

        # Add file header
        header_elem = ET.SubElement(root, "FILEINFO")
        ET.SubElement(header_elem, "PROGRAM_NAME").text = document.file_info.program_name
        ET.SubElement(header_elem, "PROGRAM_VERSION").text = document.file_info.program_version
        ET.SubElement(header_elem, "FORMAT_VERSION").text = document.file_info.format_version.value
        ET.SubElement(header_elem, "GENERATED").text = document.file_info.created_date.strftime("%Y%m%d")
        ET.SubElement(header_elem, "FILE_COMMENT").text = f"Generated by {document.file_info.generated_by}"

        # Add company information
        company_elem = ET.SubElement(root, "COMPANYINFO")
        ET.SubElement(company_elem, "COMPANY_NAME").text = document.file_info.company_name
        if document.file_info.org_number:
            ET.SubElement(company_elem, "ORG_NUMBER").text = document.file_info.org_number
        if document.file_info.tax_registration:
            ET.SubElement(company_elem, "TAX_REGISTRATION").text = document.file_info.tax_registration
        ET.SubElement(company_elem, "FINANCIAL_YEAR_START").text = document.file_info.financial_year_start.strftime("%Y%m%d")
        ET.SubElement(company_elem, "FINANCIAL_YEAR_END").text = document.file_info.financial_year_end.strftime("%Y%m%d")
        ET.SubElement(company_elem, "CURRENCY").text = document.file_info.currency

        # Add dimensions if present
        if document.dimensions:
            dim_elem = ET.SubElement(root, "DIMENSIONS")
            for dim_id, dim_name in document.dimensions.items():
                dim = ET.SubElement(dim_elem, "DIMENSION")
                dim.set("ID", dim_id)
                dim.set("NAME", dim_name)

        # Add accounts (chart of accounts)
        if document.accounts:
            accounts_elem = ET.SubElement(root, "ACCOUNTS")
            for account in document.accounts:
                acc_elem = ET.SubElement(accounts_elem, "ACCOUNT")
                acc_elem.set("NUMBER", account.account_number)
                acc_elem.set("NAME", account.account_name)
                acc_elem.set("TYPE", account.account_type.value)
                if account.tax_code:
                    acc_elem.set("TAX_CODE", account.tax_code.value)
                if account.is_contra:
                    acc_elem.set("CONTRA", "TRUE")
                if account.sru_code:
                    acc_elem.set("SRU", account.sru_code)
                if account.description:
                    acc_elem.set("DESCRIPTION", account.description)

        # Add opening balances
        if document.opening_balances:
            balances_elem = ET.SubElement(root, "OPENING_BALANCES")
            for balance in document.opening_balances:
                bal_elem = ET.SubElement(balances_elem, "BALANCE")
                bal_elem.set("ACCOUNT", balance.account_number)
                bal_elem.set("AMOUNT", str(balance.balance))
                if balance.period:
                    bal_elem.set("PERIOD", balance.period)
                if balance.quantity:
                    bal_elem.set("QUANTITY", str(balance.quantity))

        # Add transactions
        if document.transactions:
            transactions_elem = ET.SubElement(root, "TRANSACTIONS")
            for transaction in document.transactions:
                trans_elem = ET.SubElement(transactions_elem, "VERIFICATION")
                trans_elem.set("NUMBER", transaction.verification_number)
                trans_elem.set("DATE", transaction.verification_date.strftime("%Y%m%d"))
                if transaction.verification_text:
                    trans_elem.set("TEXT", transaction.verification_text)
                if transaction.transaction_date:
                    trans_elem.set("TRANSACTION_DATE", transaction.transaction_date.strftime("%Y%m%d"))
                if transaction.registration_date:
                    trans_elem.set("REGISTRATION_DATE", transaction.registration_date.strftime("%Y%m%d"))
                if transaction.journal:
                    trans_elem.set("JOURNAL", transaction.journal)
                if transaction.series:
                    trans_elem.set("SERIES", transaction.series)

                # Add transaction lines
                for i, line in enumerate(transaction.accounts):
                    line_elem = ET.SubElement(trans_elem, "TRANSACTION_LINE")
                    line_elem.set("SEQUENCE", str(i + 1))
                    line_elem.set("ACCOUNT", line["account_number"])
                    line_elem.set("AMOUNT", str(line["amount"]))
                    if "quantity" in line:
                        line_elem.set("QUANTITY", str(line["quantity"]))
                    if "text" in line:
                        line_elem.set("TEXT", line["text"])
                    if "date" in line:
                        line_elem.set("DATE", line["date"].strftime("%Y%m%d"))

        # Add closing balances
        if document.closing_balances:
            balances_elem = ET.SubElement(root, "CLOSING_BALANCES")
            for balance in document.closing_balances:
                bal_elem = ET.SubElement(balances_elem, "BALANCE")
                bal_elem.set("ACCOUNT", balance.account_number)
                bal_elem.set("AMOUNT", str(balance.balance))
                if balance.period:
                    bal_elem.set("PERIOD", balance.period)
                if balance.quantity:
                    bal_elem.set("QUANTITY", str(balance.quantity))

        # Add budget data
        if document.budgets:
            budget_elem = ET.SubElement(root, "BUDGETS")
            for budget in document.budgets:
                bud_elem = ET.SubElement(budget_elem, "BUDGET")
                bud_elem.set("ACCOUNT", budget.account_number)
                bud_elem.set("AMOUNT", str(budget.budget_amount))
                bud_elem.set("PERIOD", budget.period)
                if budget.quantity:
                    bud_elem.set("QUANTITY", str(budget.quantity))

        # Pretty print XML
        rough_string = ET.tostring(root, encoding='unicode')
        reparsed = minidom.parseString(rough_string)
        return reparsed.toprettyxml(indent="  ", encoding=None)

    @staticmethod
    def export_to_sie4(document: SIEDocument) -> str:
        """
        Export document to SIE4 text format.

        Args:
            document: SIE document to export

        Returns:
            SIE4 text format string
        """
        lines = []

        # Header
        lines.append("#FLAGGA 1")
        lines.append("#FORMAT SIE4")
        lines.append(f"#GEN {document.file_info.created_date.strftime('%Y%m%d')} OKFIBI")
        lines.append(f'#SIETYP 4')
        lines.append(f"#PROGRAM {document.file_info.program_name} {document.file_info.program_version}")
        lines.append(f'#FNAMN "{document.file_info.company_name}"')

        if document.file_info.org_number:
            lines.append(f'#ORGNR "{document.file_info.org_number}"')
        if document.file_info.tax_registration:
            lines.append(f'#TAXNR "{document.file_info.tax_registration}"')

        lines.append(f"#FÅR {document.file_info.financial_year_start.strftime('%Y%m%d')}")
        lines.append(f"#FÖRFATT {document.file_info.financial_year_end.strftime('%Y%m%d')}")
        lines.append(f'#VALUTA "{document.file_info.currency}"')

        # Accounts
        if document.accounts:
            lines.append("#KONTO")
            for account in document.accounts:
                line = f'#{account.account_number} "{account.account_name}"'
                if account.account_type:
                    line += f' {account.account_type.value}'
                if account.tax_code:
                    line += f' {account.tax_code.value}'
                if account.sru_code:
                    line += f' SRU:{account.sru_code}'
                lines.append(line)

        # Opening balances
        if document.opening_balances:
            lines.append("#IB")
            for balance in document.opening_balances:
                if balance.period:
                    lines.append(f'#IB {balance.period} {balance.account_number} {{-{balance.balance}}}')
                else:
                    lines.append(f'#IB {balance.account_number} {{-{balance.balance}}}')

        # Transactions
        if document.transactions:
            for transaction in document.transactions:
                lines.append("#VER")
                lines.append(f'#{transaction.series or "A"} {transaction.verification_number} {transaction.verification_date.strftime("%Y%m%d")} "{transaction.verification_text or ""}"')
                if transaction.transaction_date:
                    lines.append(f'#TRANS_DATE {transaction.transaction_date.strftime("%Y%m%d")}')
                if transaction.registration_date:
                    lines.append(f'#REG_DATE {transaction.registration_date.strftime("%Y%m%d")}')

                for line in transaction.accounts:
                    amount_str = f"{line['amount']}" if Decimal(str(line['amount'])) >= 0 else f"{{{line['amount']}}}"
                    trans_line = f'{{#{line["account_number"]} {amount_str}}}'
                    if "text" in line:
                        trans_line += f' "{line["text"]}"'
                    lines.append(trans_line)

                lines.append("}}")

        # Closing balances
        if document.closing_balances:
            lines.append("#UB")
            for balance in document.closing_balances:
                if balance.period:
                    lines.append(f'#UB {balance.period} {balance.account_number} {{-{balance.balance}}}')
                else:
                    lines.append(f'#UB {balance.account_number} {{-{balance.balance}}}')

        return "\n".join(lines)

    @staticmethod
    def export_simplified_sie4(company_name: str, accounts: List[SIEAccount],
                              opening_balances: Optional[List[SIEBalance]] = None) -> str:
        """
        Export simplified SIE4 format for basic account charter export.

        Args:
            company_name: Company name
            accounts: List of accounts
            opening_balances: Optional opening balances

        Returns:
            Simplified SIE4 text format
        """
        today = date.today()

        lines = [
            "#FLAGGA 1",
            "#FORMAT SIE4",
            f"#GEN {today.strftime('%Y%m%d')} OKFIBI",
            "#SIETYP 4",
            f"#PROGRAM OKFIBI 1.0",
            f'#FNAMN "{company_name}"',
            f"#FÅR {today.replace(month=1, day=1).strftime('%Y%m%d')}",
            f"#FÖRFATT {today.replace(month=12, day=31).strftime('%Y%m%d')}",
            '#VALUTA "SEK"'
        ]

        # Accounts
        lines.append("#KONTO")
        for account in accounts:
            line = f'#{account.account_number} "{account.account_name}"'
            if account.account_type:
                line += f' {account.account_type.value}'
            lines.append(line)

        # Opening balances
        if opening_balances:
            lines.append("#IB")
            for balance in opening_balances:
                lines.append(f'#IB 0 {balance.account_number} {balance.balance}')

        return "\n".join(lines)


class SIEAccountMapper:
    """Mapper to convert between OKFIBI template accounts and SIE format."""

    @staticmethod
    def map_to_sie_account(template_account, account_number: str) -> SIEAccount:
        """
        Convert OKFIBI template account to SIE account.

        Args:
            template_account: Template account from OKFIBI
            account_number: Swedish account number

        Returns:
            SIE account
        """
        # Map OKFIBI account types to SIE types
        type_mapping = {
            "asset": SIEAccountType.ASSET,
            "liability": SIEAccountType.LIABILITY,
            "equity": SIEAccountType.EQUITY,
            "revenue": SIEAccountType.REVENUE,
            "expense": SIEAccountType.EXPENSE
        }

        sie_account_type = type_mapping.get(template_account.account_type.value, SIEAccountType.ASSET)

        return SIEAccount(
            account_number=account_number,
            account_name=template_account.name,
            account_type=sie_account_type,
            tax_code=SIETaxCode.STANDARD_VAT if template_account.account_type.value in ["revenue", "expense"] else None,
            description=template_account.description
        )

    @staticmethod
    def generate_swedish_account_numbers(accounts: List) -> Dict[str, str]:
        """
        Generate Swedish account numbers based on account types.

        Args:
            accounts: List of template accounts

        Returns:
            Mapping of account_id to Swedish account number
        """
        # Swedish BAS account number ranges
        number_ranges = {
            "asset": ("1000", "1999"),
            "liability": ("2000", "2999"),
            "equity": ("3000", "3999"),
            "revenue": ("4000", "5999"),
            "expense": ("6000", "8999")
        }

        current_numbers = {account_type: int(start) for account_type, (start, _) in number_ranges.items()}
        mapping = {}

        # Sort accounts by type and name
        sorted_accounts = sorted(accounts, key=lambda x: (x.account_type.value, x.name))

        for account in sorted_accounts:
            account_type = account.account_type.value
            account_number = str(current_numbers[account_type])
            mapping[account.account_id] = account_number
            current_numbers[account_type] += 1

        return mapping