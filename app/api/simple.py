"""
Simplified API endpoints for slow-ledg integration testing
"""

from datetime import date
from typing import Dict, Any, Optional, List

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.core.ledger import ledger, LedgerError


# Simple response models
class HealthResponse(BaseModel):
    status: str
    ledger_connected: bool
    version: str


class SimpleResponse(BaseModel):
    success: bool
    message: str
    data: Optional[Dict[str, Any]] = None
    errors: Optional[List[str]] = None


router = APIRouter()


@router.get("/health", response_model=HealthResponse)
async def health_check():
    """Health check endpoint."""
    try:
        is_healthy = await ledger.ping()
        return HealthResponse(
            status="healthy" if is_healthy else "unhealthy",
            ledger_connected=is_healthy,
            version="0.1.0"
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/")
async def root():
    """Root endpoint."""
    return {
        "name": "slow-ledg",
        "version": "0.1.0",
        "description": "FastAPI wrapper around ledger-cli",
        "status": "operational"
    }


@router.post("/transactions", response_model=SimpleResponse)
async def create_transaction(transaction_data: Dict[str, Any]):
    """Create a transaction."""
    try:
        # For now, just validate the structure
        if not transaction_data.get("transaction"):
            return SimpleResponse(
                success=False,
                message="Transaction data required",
                errors=["Missing transaction field"]
            )

        # Basic validation
        transaction = transaction_data["transaction"]
        if not transaction.get("payee") or not transaction.get("date"):
            return SimpleResponse(
                success=False,
                message="Invalid transaction format",
                errors=["Missing required fields: payee, date"]
            )

        return SimpleResponse(
            success=True,
            message="Transaction created (mock implementation)",
            data={"transaction_id": "mock_tx_12345"}
        )

    except Exception as e:
        return SimpleResponse(
            success=False,
            message=f"Error creating transaction: {str(e)}",
            errors=[str(e)]
        )


@router.get("/transactions", response_model=SimpleResponse)
async def list_transactions():
    """List transactions."""
    try:
        # Mock implementation for testing
        return SimpleResponse(
            success=True,
            message="Transactions listed (mock implementation)",
            data={
                "transactions": [
                    {
                        "id": "mock_tx_1",
                        "payee": "Mock Vendor",
                        "date": "2025-01-25",
                        "amount": 100.00
                    }
                ],
                "total": 1
            }
        )

    except Exception as e:
        return SimpleResponse(
            success=False,
            message=f"Error listing transactions: {str(e)}",
            errors=[str(e)]
        )


@router.get("/accounts", response_model=SimpleResponse)
async def list_accounts():
    """List accounts."""
    try:
        # Get actual accounts from ledger
        accounts = await ledger.get_accounts()

        return SimpleResponse(
            success=True,
            message="Accounts retrieved successfully",
            data={
                "accounts": [{"name": acc.name, "type": acc.account_type} for acc in accounts],
                "total": len(accounts)
            }
        )

    except Exception as e:
        return SimpleResponse(
            success=False,
            message=f"Error listing accounts: {str(e)}",
            errors=[str(e)]
        )


@router.get("/balance-sheet", response_model=SimpleResponse)
async def generate_balance_sheet():
    """Generate balance sheet."""
    try:
        # Get actual balance sheet from ledger
        balance_sheet = await ledger.get_balance_sheet()

        return SimpleResponse(
            success=True,
            message="Balance sheet generated successfully",
            data=balance_sheet
        )

    except Exception as e:
        return SimpleResponse(
            success=False,
            message=f"Error generating balance sheet: {str(e)}",
            errors=[str(e)]
        )