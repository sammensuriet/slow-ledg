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
    CreateTransactionRequest, CreateTransactionResponse, ListTransactionsResponse, ApiResponse, PaginatedResponse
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


@router.get("/", response_model=PaginatedResponse)
async def list_transactions(
    account: Optional[str] = Query(None, description="Filter by account"),
    payee: Optional[str] = Query(None, description="Filter by payee"),
    date_from: Optional[date] = Query(None, description="Filter from date"),
    date_to: Optional[date] = Query(None, description="Filter to date"),
    status: Optional[TransactionStatus] = Query(None, description="Filter by status"),
    method: Optional[AccountingMethod] = Query(None, description="Filter by accounting method"),
    limit: int = Query(100, ge=1, le=1000, description="Maximum number of transactions"),
    offset: int = Query(0, ge=0, description="Number of transactions to skip")
):
    """
    List transactions with optional filtering.

    Args:
        account: Optional account filter
        payee: Optional payee filter
        date_from: Optional start date filter
        date_to: Optional end date filter
        status: Optional status filter
        method: Optional accounting method filter
        limit: Maximum number of results
        offset: Number of results to skip

    Returns:
        Paginated list of transactions
    """
    try:
        # Get transactions from ledger
        transactions = await ledger.get_transactions(
            account=account,
            limit=limit,
            offset=offset
        )

        # Apply additional filters (ledger doesn't support all filters natively)
        filtered_transactions = []
        for tx in transactions:
            # Filter by payee
            if payee and payee.lower() not in tx.get('payee', '').lower():
                continue

            # Filter by date range
            tx_date = datetime.strptime(tx.get('date', ''), '%Y/%m/%d').date()
            if date_from and tx_date < date_from:
                continue
            if date_to and tx_date > date_to:
                continue

            filtered_transactions.append(tx)

        # Convert to response format
        total_count = len(filtered_transactions)
        has_more = (offset + limit) < total_count

        return PaginatedResponse(
            items=filtered_transactions,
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