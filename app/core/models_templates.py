"""
Template models for account charter system
"""

from datetime import date, datetime
from decimal import Decimal
from typing import List, Optional, Dict, Any
from enum import Enum

from pydantic import BaseModel, Field


class CountryCode(str, Enum):
    """Supported country codes."""
    SWEDEN = "SE"
    DENMARK = "DK"
    GERMANY = "DE"
    NETHERLANDS = "NL"
    FRANCE = "FR"
    UNITED_KINGDOM = "UK"


class BusinessType(str, Enum):
    """Supported business types."""
    FREELANCER = "freelancer"
    SMALL_BUSINESS = "small_business"
    MEDIUM_BUSINESS = "medium_business"
    E_COMMERCE = "e_commerce"
    SAAS = "saas"
    CONSULTING = "consulting"
    DIGITAL_AGENCY = "digital_agency"
    MANUFACTURING = "manufacturing"
    NON_PROFIT = "non_profit"


class AccountType(str, Enum):
    """Account types following standard accounting."""
    ASSET = "asset"
    LIABILITY = "liability"
    EQUITY = "equity"
    REVENUE = "revenue"
    EXPENSE = "expense"


class AccountSubtype(str, Enum):
    """Account subtypes for detailed classification."""
    # Asset subtypes
    CURRENT_ASSET = "current_asset"
    FIXED_ASSET = "fixed_asset"
    INVENTORY = "inventory"
    ACCOUNTS_RECEIVABLE = "accounts_receivable"
    CASH_BANK = "cash_bank"

    # Liability subtypes
    CURRENT_LIABILITY = "current_liability"
    LONG_TERM_LIABILITY = "long_term_liability"
    ACCOUNTS_PAYABLE = "accounts_payable"
    TAX_PAYABLE = "tax_payable"

    # Equity subtypes
    SHARE_CAPITAL = "share_capital"
    RETAINED_EARNINGS = "retained_earnings"
    OWNERS_DRAWINGS = "owners_drawings"

    # Revenue subtypes
    SALES_REVENUE = "sales_revenue"
    SERVICE_REVENUE = "service_revenue"
    OTHER_INCOME = "other_income"

    # Expense subtypes
    COST_OF_GOODS_SOLD = "cost_of_goods_sold"
    OPERATING_EXPENSE = "operating_expense"
    SALARIES_WAGES = "salaries_wages"
    RENT_UTILITIES = "rent_utilities"
    MARKETING = "marketing"
    PROFESSIONAL_SERVICES = "professional_services"


class TemplateAccount(BaseModel):
    """Individual account template."""
    account_id: str = Field(..., description="Unique account identifier")
    name: str = Field(..., description="Account name")
    account_type: AccountType = Field(..., description="Account type")
    account_subtype: AccountSubtype = Field(..., description="Account subtype")
    parent_account_id: Optional[str] = Field(None, description="Parent account ID if nested")
    opening_balance: Decimal = Field(0.0, description="Opening balance")
    currency: str = Field("USD", description="Account currency")
    tax_code: Optional[str] = Field(None, description="Tax code for compliance")
    description: Optional[str] = Field(None, description="Account description")
    is_active: bool = Field(True, description="Whether account is active")
    is_required: bool = Field(False, description="Whether account is required for compliance")
    local_name: Optional[str] = Field(None, description="Localized account name")
    tags: List[str] = Field(default_factory=list, description="Account tags for categorization")


class TaxConfiguration(BaseModel):
    """Tax configuration for template."""
    corporate_tax_rate: Decimal = Field(..., description="Corporate tax rate percentage")
    vat_rates: Dict[str, Decimal] = Field(..., description="VAT rates by category")
    tax_calendar: List[str] = Field(default_factory=list, description="Tax filing dates")
    registration_requirements: List[str] = Field(default_factory=list, description="Tax registration requirements")
    deductible_expenses: List[str] = Field(default_factory=list, description="Deductible expense categories")
    compliance_notes: List[str] = Field(default_factory=list, description="Compliance notes")


class WorkflowConfiguration(BaseModel):
    """Workflow automation configuration."""
    auto_reconciliation: bool = Field(True, description="Enable automatic reconciliation")
    tax_categorization: bool = Field(True, description="Enable automatic tax categorization")
    invoice_generation: bool = Field(True, description="Enable automated invoice generation")
    expense_tracking: bool = Field(True, description="Enable automated expense tracking")
    approval_workflows: List[Dict[str, Any]] = Field(default_factory=list, description="Approval workflows")
    automation_rules: List[Dict[str, Any]] = Field(default_factory=list, description="Automation rules")


class ComplianceConfiguration(BaseModel):
    """Compliance configuration."""
    annual_reporting: bool = Field(True, description="Annual reporting requirement")
    quarterly_vat: bool = Field(True, description="Quarterly VAT reporting")
    employee_reporting: bool = Field(True, description="Employee reporting requirement")
    audit_requirements: List[str] = Field(default_factory=list, description="Audit requirements")
    document_retention_years: int = Field(7, description="Document retention period")
    local_accounting_standards: str = Field(..., description="Local accounting standards")


class ReportingConfiguration(BaseModel):
    """Reporting configuration."""
    default_reports: List[str] = Field(default_factory=list, description="Default reports to generate")
    reporting_frequency: str = Field("monthly", description="Default reporting frequency")
    kpi_metrics: List[str] = Field(default_factory=list, description="Key performance indicators to track")
    benchmark_industry: Optional[str] = Field(None, description="Industry for benchmarking")
    custom_fields: List[Dict[str, Any]] = Field(default_factory=list, description="Custom reporting fields")


class AccountCharterTemplate(BaseModel):
    """Complete account charter template."""
    template_id: str = Field(..., description="Unique template identifier")
    name: str = Field(..., description="Template name")
    description: str = Field(..., description="Template description")
    country: CountryCode = Field(..., description="Country code")
    business_type: BusinessType = Field(..., description="Business type")
    revenue_range: Optional[str] = Field(None, description="Target revenue range")
    employee_count: Optional[str] = Field(None, description="Target employee count")
    created_date: datetime = Field(default_factory=datetime.now, description="Template creation date")
    version: str = Field("1.0", description="Template version")
    is_active: bool = Field(True, description="Whether template is active")

    # Account structure
    accounts: List[TemplateAccount] = Field(..., description="Chart of accounts")

    # Configuration sections
    tax_config: TaxConfiguration = Field(..., description="Tax configuration")
    compliance_config: ComplianceConfiguration = Field(..., description="Compliance configuration")
    workflow_config: WorkflowConfiguration = Field(..., description="Workflow configuration")
    reporting_config: ReportingConfiguration = Field(..., description="Reporting configuration")

    # Metadata
    tags: List[str] = Field(default_factory=list, description="Template tags")
    industry_focus: Optional[str] = Field(None, description="Industry specialization")
    complexity_level: str = Field("basic", description="Template complexity level")
    estimated_setup_time_minutes: int = Field(15, description="Estimated setup time in minutes")
    language: str = Field("en", description="Template language")
    author: str = Field("slow-ledg", description="Template author")

    class Config:
        use_enum_values = True


class TemplateFilter(BaseModel):
    """Template search and filter parameters."""
    country: Optional[CountryCode] = None
    business_type: Optional[BusinessType] = None
    revenue_range: Optional[str] = None
    employee_count: Optional[str] = None
    industry_focus: Optional[str] = None
    complexity_level: Optional[str] = None
    language: Optional[str] = None
    tags: List[str] = Field(default_factory=list)
    is_active: bool = Field(True, description="Filter active templates only")


class CreateBusinessFromTemplateRequest(BaseModel):
    """Request to create business from template."""
    template_id: str = Field(..., description="Template ID to use")
    business_name: str = Field(..., description="Business name")
    business_registration_number: Optional[str] = Field(None, description="Business registration number")
    tax_registration_number: Optional[str] = Field(None, description="Tax registration number")
    currency: Optional[str] = Field(None, description="Business currency (overrides template)")
    fiscal_year_end: Optional[str] = Field(None, description="Fiscal year end date (MM-DD)")
    custom_accounts: List[TemplateAccount] = Field(default_factory=list, description="Additional custom accounts")
    exclude_accounts: List[str] = Field(default_factory=list, description="Template account IDs to exclude")
    start_date: date = Field(default_factory=date.today, description="Business start date")


class CustomizationRequest(BaseModel):
    """Template customization request."""
    template_id: str = Field(..., description="Template to customize")
    name: Optional[str] = Field(None, description="Custom template name")
    description: Optional[str] = Field(None, description="Custom template description")
    add_accounts: List[TemplateAccount] = Field(default_factory=list, description="Accounts to add")
    modify_accounts: List[Dict[str, Any]] = Field(default_factory=list, description="Account modifications")
    remove_accounts: List[str] = Field(default_factory=list, description="Account IDs to remove")
    custom_tax_rates: Optional[Dict[str, Decimal]] = Field(None, description="Custom tax rates")
    custom_workflows: List[Dict[str, Any]] = Field(default_factory=list, description="Custom workflow rules")


# Template validation and response models
class TemplateValidationResult(BaseModel):
    """Template validation result."""
    is_valid: bool = Field(..., description="Whether template is valid")
    errors: List[str] = Field(default_factory=list, description="Validation errors")
    warnings: List[str] = Field(default_factory=list, description="Validation warnings")
    compliance_score: Decimal = Field(0.0, description="Compliance score (0-100)")
    completeness_score: Decimal = Field(0.0, description="Completeness score (0-100)")


class TemplateSummary(BaseModel):
    """Template summary for listing."""
    template_id: str
    name: str
    description: str
    country: CountryCode
    business_type: BusinessType
    complexity_level: str
    estimated_setup_time_minutes: int
    account_count: int
    is_active: bool
    created_date: datetime
    version: str
    tags: List[str]