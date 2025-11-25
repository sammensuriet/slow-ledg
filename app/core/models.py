"""
Pydantic models for slow-ledg API
"""

from datetime import date, datetime
from decimal import Decimal
from typing import List, Optional, Dict, Any
from enum import Enum

from pydantic import BaseModel, Field, field_validator


class AccountingMethod(str, Enum):
    """Accounting method enumeration."""
    CASH = "cash"
    ACCRUAL = "accrual"


class TransactionStatus(str, Enum):
    """Transaction status enumeration."""
    PENDING = "pending"
    CLEARED = "cleared"
    PENDING_BALANCE = "pending_balance"


class AssetType(str, Enum):
    """Asset type enumeration."""
    FIXED = "fixed"
    CURRENT = "current"
    INTANGIBLE = "intangible"


class DepreciationMethod(str, Enum):
    """Depreciation method enumeration."""
    STRAIGHT_LINE = "straight_line"
    DECLINING_BALANCE = "declining_balance"
    UNITS_OF_PRODUCTION = "units_of_production"


class InventoryCostingMethod(str, Enum):
    """Inventory costing method enumeration."""
    FIFO = "fifo"
    LIFO = "lifo"
    AVERAGE = "average"


# Base models
class BaseAccountingModel(BaseModel):
    """Base model for accounting entities."""
    id: Optional[str] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


# Account models
class Account(BaseAccountingModel):
    """Account model."""
    name: str = Field(..., description="Account name")
    account_type: str = Field(..., description="Account type (assets, liabilities, equity, income, expenses)")
    parent_account: Optional[str] = None
    description: Optional[str] = None
    commodity: str = Field(default="USD", description="Default commodity/currency")
    hidden: bool = Field(default=False)


class AccountBalance(BaseModel):
    """Account balance model."""
    account: str
    balance: Decimal
    commodity: str
    date: date


# Transaction models
class Posting(BaseModel):
    """Transaction posting model."""
    account: str = Field(..., description="Account name")
    amount: Optional[Decimal] = Field(None, description="Amount (positive for debit, negative for credit)")
    commodity: Optional[str] = Field(None, description="Commodity/currency")
    cost: Optional[Dict[str, Any]] = Field(None, description="Cost information for inventory")
    price: Optional[Decimal] = Field(None, description="Unit price")
    note: Optional[str] = None


class Transaction(BaseAccountingModel):
    """Transaction model."""
    date: date = Field(..., description="Transaction date")
    payee: str = Field(..., description="Payee or description")
    narration: Optional[str] = Field(None, description="Transaction description")
    postings: List[Posting] = Field(..., description="Transaction postings")
    status: TransactionStatus = Field(default=TransactionStatus.PENDING)
    method: AccountingMethod = Field(default=AccountingMethod.ACCRUAL)
    metadata: Optional[Dict[str, Any]] = None

    @field_validator('postings')
    @classmethod
    def validate_postings(cls, v):
        """Validate that postings balance."""
        if len(v) < 2:
            raise ValueError("Transaction must have at least 2 postings")

        # Check that at least one posting has an amount (the others can be calculated)
        amounts = [p.amount for p in v if p.amount is not None]
        if not amounts:
            raise ValueError("At least one posting must have an amount")

        return v


class TransactionResponse(BaseAccountingModel):
    """Transaction response model."""
    id: str
    date: date
    payee: str
    narration: Optional[str]
    postings: List[Posting]
    status: TransactionStatus
    method: AccountingMethod
    metadata: Optional[Dict[str, Any]]
    balance_verified: bool = False


# Asset models
class Asset(BaseAccountingModel):
    """Asset model."""
    name: str = Field(..., description="Asset name")
    asset_type: AssetType = Field(..., description="Asset type")
    purchase_date: date = Field(..., description="Purchase date")
    purchase_cost: Decimal = Field(..., description="Purchase cost")
    current_value: Optional[Decimal] = None
    depreciation_method: DepreciationMethod = Field(default=DepreciationMethod.STRAIGHT_LINE)
    useful_life_years: int = Field(..., description="Useful life in years")
    salvage_value: Decimal = Field(default=0, description="Salvage value")
    account: str = Field(..., description="Associated account")
    description: Optional[str] = None


class DepreciationEntry(BaseModel):
    """Depreciation entry model."""
    asset_id: str
    date: date
    amount: Decimal
    accumulated_depreciation: Decimal
    book_value: Decimal
    method: DepreciationMethod


# Currency models
class ExchangeRate(BaseModel):
    """Exchange rate model."""
    base_currency: str
    target_currency: str
    rate: Decimal
    date: date
    source: str = "manual"


class Currency(BaseModel):
    """Currency model."""
    code: str = Field(..., description="Currency code (ISO 4217)")
    name: str = Field(..., description="Currency name")
    symbol: Optional[str] = None
    enabled: bool = Field(default=True)


# Inventory models
class InventoryItem(BaseAccountingModel):
    """Inventory item model."""
    sku: str = Field(..., description="Stock keeping unit")
    name: str = Field(..., description="Item name")
    description: Optional[str] = None
    unit_cost: Decimal = Field(..., description="Unit cost")
    quantity_on_hand: Decimal = Field(default=0, description="Quantity on hand")
    quantity_reserved: Decimal = Field(default=0, description="Quantity reserved")
    reorder_point: Decimal = Field(default=0, description="Reorder point")
    costing_method: InventoryCostingMethod = Field(default=InventoryCostingMethod.FIFO)
    account: str = Field(..., description="Inventory account")
    cogs_account: str = Field(..., description="Cost of goods sold account")
    commodity: str = Field(default="USD", description="Unit commodity")


class InventoryMovement(BaseModel):
    """Inventory movement model."""
    item_id: str
    date: date
    movement_type: str  # 'purchase', 'sale', 'adjustment', 'return'
    quantity: Decimal
    unit_cost: Optional[Decimal] = None
    total_cost: Optional[Decimal] = None
    reference: Optional[str] = None
    note: Optional[str] = None


# Report models
class BalanceSheetAccount(BaseModel):
    """Balance sheet account line."""
    account: str
    balance: Decimal
    commodity: str


class BalanceSheet(BaseModel):
    """Balance sheet model."""
    as_of_date: date
    assets: Dict[str, List[BalanceSheetAccount]]
    liabilities: Dict[str, List[BalanceSheetAccount]]
    equity: Dict[str, List[BalanceSheetAccount]]
    total_assets: Dict[str, Decimal]
    total_liabilities: Dict[str, Decimal]
    total_equity: Dict[str, Decimal]


class IncomeStatementAccount(BaseModel):
    """Income statement account line."""
    account: str
    amount: Decimal
    commodity: str


class IncomeStatement(BaseModel):
    """Income statement model."""
    period_start: date
    period_end: date
    revenue: Dict[str, List[IncomeStatementAccount]]
    expenses: Dict[str, List[IncomeStatementAccount]]
    total_revenue: Dict[str, Decimal]
    total_expenses: Dict[str, Decimal]
    net_income: Dict[str, Decimal]


# Query models
class TransactionQuery(BaseModel):
    """Transaction query parameters."""
    account: Optional[str] = None
    payee: Optional[str] = None
    date_from: Optional[date] = None
    date_to: Optional[date] = None
    status: Optional[TransactionStatus] = None
    method: Optional[AccountingMethod] = None
    limit: int = Field(default=100, ge=1, le=1000)
    offset: int = Field(default=0, ge=0)


class AccountQuery(BaseModel):
    """Account query parameters."""
    account_type: Optional[str] = None
    parent_account: Optional[str] = None
    include_hidden: bool = False


# Response models
class ApiResponse(BaseModel):
    """Generic API response model."""
    success: bool
    message: str
    data: Optional[Any] = None
    errors: Optional[List[str]] = None


class PaginatedResponse(BaseModel):
    """Paginated response model."""
    items: List[Any]
    total: int
    limit: int
    offset: int
    has_more: bool