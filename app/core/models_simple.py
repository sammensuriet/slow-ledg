"""
Simplified Pydantic models for slow-ledg API
"""

from datetime import date, datetime
from decimal import Decimal
from typing import List, Optional, Dict, Any
from enum import Enum

from pydantic import BaseModel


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


class BaseAccountingModel(BaseModel):
    """Base model for accounting objects."""
    model_config = {"from_attributes": True}


# Account models
class Account(BaseAccountingModel):
    """Account model."""
    name: str
    account_type: str
    parent_account: Optional[str] = None
    description: Optional[str] = None
    commodity: str = "USD"
    hidden: bool = False


class AccountBalance(BaseModel):
    """Account balance model."""
    account: str
    balance: Decimal
    commodity: str
    date: date


# Transaction models
class Posting(BaseModel):
    """Transaction posting model."""
    account: str
    amount: Optional[Decimal] = None
    commodity: Optional[str] = "USD"
    cost: Optional[Dict[str, Any]] = None
    price: Optional[Decimal] = None
    note: Optional[str] = None


class Transaction(BaseAccountingModel):
    """Transaction model."""
    date: date
    payee: str
    narration: Optional[str] = None
    postings: List[Posting]
    status: TransactionStatus = TransactionStatus.PENDING
    method: AccountingMethod = AccountingMethod.ACCRUAL
    metadata: Optional[Dict[str, Any]] = None


# Asset models
class Asset(BaseAccountingModel):
    """Asset model."""
    name: str
    asset_type: AssetType
    purchase_date: date
    purchase_cost: Decimal
    current_value: Optional[Decimal] = None
    depreciation_method: DepreciationMethod = DepreciationMethod.STRAIGHT_LINE
    useful_life_years: int
    salvage_value: Decimal = 0
    account: str
    description: Optional[str] = None


# Inventory models
class InventoryItem(BaseAccountingModel):
    """Inventory item model."""
    sku: str
    name: str
    description: Optional[str] = None
    category: str
    unit_cost: Decimal
    quantity_on_hand: Decimal = 0
    quantity_reserved: Decimal = 0
    reorder_point: Decimal = 0
    costing_method: InventoryCostingMethod = InventoryCostingMethod.FIFO
    account: str
    cogs_account: str
    commodity: str = "USD"


# API Request/Response models
class CreateTransactionRequest(BaseModel):
    """Request model for creating transactions."""
    transaction: Transaction


class CreateTransactionResponse(BaseModel):
    """Response model for creating transactions."""
    success: bool
    data: Optional[Dict[str, Any]] = None
    errors: Optional[List[str]] = None


class ListTransactionsRequest(BaseModel):
    """Request model for listing transactions."""
    account: Optional[str] = None
    limit: int = 100
    offset: int = 0


class ListTransactionsResponse(BaseModel):
    """Response model for listing transactions."""
    success: bool
    data: Optional[Dict[str, Any]] = None
    errors: Optional[List[str]] = None


class GetAccountBalanceRequest(BaseModel):
    """Request model for getting account balance."""
    account: str
    as_of_date: Optional[date] = None


class GetAccountBalanceResponse(BaseModel):
    """Response model for getting account balance."""
    success: bool
    data: Optional[AccountBalance] = None
    errors: Optional[List[str]] = None


class GenerateBalanceSheetRequest(BaseModel):
    """Request model for generating balance sheet."""
    as_of_date: Optional[date] = None
    currency: Optional[str] = "USD"


class GenerateBalanceSheetResponse(BaseModel):
    """Response model for balance sheet generation."""
    success: bool
    data: Optional[Dict[str, Any]] = None
    errors: Optional[List[str]] = None


# Health check model
class HealthCheck(BaseModel):
    """Health check response model."""
    status: str
    ledger_connected: bool
    version: str


# Common API response models
class ApiResponse(BaseModel):
    """Standard API response model."""
    success: bool
    message: str
    data: Optional[Dict[str, Any]] = None
    errors: Optional[List[str]] = None


class PaginatedResponse(BaseModel):
    """Paginated response model."""
    items: List[Any]
    total: int
    limit: int
    offset: int
    has_more: bool


# Journal feed models (transaction-feed integration contract, PRD Stage 1)
class JournalPosting(BaseModel):
    """One posting of a journal transaction."""
    account: str
    amount: float
    commodity: str


class JournalTransaction(BaseModel):
    """A grouped ledger journal transaction as served by GET /api/v1/transactions."""
    id: str
    date: str  # ISO YYYY-MM-DD
    payee: str
    narration: Optional[str] = None
    status: TransactionStatus = TransactionStatus.PENDING
    method: AccountingMethod = AccountingMethod.ACCRUAL
    postings: List[JournalPosting]


class TransactionPage(PaginatedResponse):
    """PaginatedResponse constrained to journal transactions (drives OpenAPI docs)."""
    items: List[JournalTransaction]


# Additional API response models
class ListAccountsResponse(BaseModel):
    """Response model for listing accounts."""
    success: bool
    data: Optional[Dict[str, Any]] = None
    errors: Optional[List[str]] = None


class TransactionQuery(BaseModel):
    """Query parameters for transactions."""
    account: Optional[str] = None
    limit: int = 100
    offset: int = 0
    date_from: Optional[str] = None
    date_to: Optional[str] = None
    status: Optional[TransactionStatus] = None


class TransactionResponse(BaseModel):
    """Transaction response model."""
    id: str
    transaction: Transaction
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None