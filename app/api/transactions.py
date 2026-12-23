"""
Transaction API endpoints for slow-ledg
"""

from datetime import date, datetime
from typing import List, Optional

from fastapi import APIRouter, HTTPException, Query, Depends
from pydantic import ValidationError

from app.core.ledger import ledger, LedgerError
from app.core.models_simple import (
    Transaction, TransactionStatus, AccountingMethod,
    CreateTransactionRequest, CreateTransactionResponse, ListTransactionsResponse, ApiResponse,
    PaginatedResponse, TransactionPage
)

router = APIRouter()


@router.post("/", response_model=ApiResponse)
async def create_transaction(transaction: Transaction):
    """
    Create a new transaction.

    Args:
        transaction: Transaction data

    Returns:
        API response with transaction ID

    Raises:
        HTTPException: If transaction creation fails
    """
    try:
        # Validate double-entry accounting
        if not await ledger.validate_double_entry(transaction):
            raise HTTPException(
                status_code=400,
                detail="Transaction does not balance - debits must equal credits"
            )

        # Add transaction to ledger
        transaction_id = await ledger.add_transaction(transaction)

        return ApiResponse(
            success=True,
            message="Transaction created successfully",
            data={"transaction_id": transaction_id}
        )

    except LedgerError as e:
        raise HTTPException(status_code=500, detail=str(e))
    except ValidationError as e:
        raise HTTPException(status_code=422, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to create transaction: {str(e)}")


@router.get("/", response_model=TransactionPage)
@router.get("", response_model=TransactionPage)  # no-slash variant (contract path GET /api/v1/transactions)
async def list_transactions(
    account: Optional[str] = Query(None, description="Filter by account (case-insensitive substring on posting account names)"),
    payee: Optional[str] = Query(None, description="Filter by payee (case-insensitive substring)"),
    date_from: Optional[date] = Query(None, description="Filter from date (inclusive, ISO YYYY-MM-DD)"),
    date_to: Optional[date] = Query(None, description="Filter to date (inclusive, ISO YYYY-MM-DD)"),
    status: Optional[TransactionStatus] = Query(None, description="Filter by status"),
    method: Optional[AccountingMethod] = Query(None, description="Filter by accounting method"),
    limit: int = Query(100, ge=1, le=1000, description="Maximum number of transactions"),
    offset: int = Query(0, ge=0, description="Number of transactions to skip")
):
    """
    List journal transactions with optional filtering.

    Filters are applied over the FULL journal before pagination, so `total`
    is the size of the fully filtered set and `has_more` flips correctly at
    the last page.

    Args:
        account: Optional account filter
        payee: Optional payee filter
        date_from: Optional start date filter (inclusive)
        date_to: Optional end date filter (inclusive)
        status: Optional status filter
        method: Optional accounting method filter
        limit: Maximum number of results (1..1000)
        offset: Number of results to skip

    Returns:
        Paginated list of grouped transactions with postings[]
    """
    try:
        # Full filtered set first, then paginate (total must reflect the filter)
        all_transactions = await ledger.get_journal_transactions(
            account=account,
            payee=payee,
            date_from=date_from,
            date_to=date_to,
            status=status.value if status else None,
            method=method.value if method else None,
        )

        total_count = len(all_transactions)
        page = all_transactions[offset:offset + limit]
        has_more = offset + len(page) < total_count

        return TransactionPage(
            items=page,
            total=total_count,
            limit=limit,
            offset=offset,
            has_more=has_more
        )

    except LedgerError as e:
        raise HTTPException(status_code=500, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to list transactions: {str(e)}")


@router.get("/ping")
async def ping_transactions():
    """
    Test transaction service connectivity.

    Returns:
        Ping response
    """
    try:
        is_healthy = await ledger.ping()
        return {
            "status": "healthy" if is_healthy else "unhealthy",
            "service": "transactions",
            "ledger_connected": is_healthy
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Service unavailable: {str(e)}")


@router.get("/validate/{transaction_id}")
async def validate_transaction(transaction_id: str):
    """
    Validate a transaction's double-entry compliance.

    Args:
        transaction_id: Transaction ID to validate

    Returns:
        Validation result
    """
    try:
        # This would typically retrieve the transaction and validate it
        # For now, return a placeholder response
        return ApiResponse(
            success=True,
            message="Transaction validation not yet implemented",
            data={"transaction_id": transaction_id, "valid": True}
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Validation failed: {str(e)}")


@router.get("/stats")
async def get_transaction_stats():
    """
    Get transaction statistics.

    Returns:
        Transaction statistics
    """
    try:
        # This would typically calculate actual statistics
        # For now, return placeholder data
        return ApiResponse(
            success=True,
            message="Transaction statistics",
            data={
                "total_transactions": 0,
                "total_debits": "0.00",
                "total_credits": "0.00",
                "pending_transactions": 0,
                "cleared_transactions": 0
            }
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get stats: {str(e)}")