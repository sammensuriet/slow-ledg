"""
Account API endpoints for slow-ledg
"""

from typing import List, Optional

from fastapi import APIRouter, HTTPException, Query, Path
from pydantic import ValidationError

from app.core.ledger import ledger, LedgerError
from app.core.models_simple import (
    Account, AccountBalance, GetAccountBalanceRequest, GetAccountBalanceResponse, ListAccountsResponse, ApiResponse, PaginatedResponse
)

router = APIRouter()


@router.get("/", response_model=PaginatedResponse)
@router.get("", response_model=PaginatedResponse)  # no-slash variant (contract path GET /api/v1/accounts)
async def list_accounts(
    account_type: Optional[str] = Query(None, description="Filter by account type"),
    parent_account: Optional[str] = Query(None, description="Filter by parent account"),
    include_hidden: bool = Query(False, description="Include hidden accounts"),
    limit: int = Query(100, ge=1, le=1000, description="Maximum number of accounts"),
    offset: int = Query(0, ge=0, description="Number of accounts to skip")
):
    """
    List all accounts with optional filtering.

    Args:
        account_type: Optional account type filter
        parent_account: Optional parent account filter
        include_hidden: Whether to include hidden accounts
        limit: Maximum number of results
        offset: Number of results to skip

    Returns:
        Paginated list of accounts
    """
    try:
        # Get all accounts from ledger
        accounts = await ledger.get_accounts()

        # Apply filters
        filtered_accounts = []
        for account in accounts:
            # Filter by account type
            if account_type and account.account_type != account_type:
                continue

            # Filter by parent account
            if parent_account:
                if account.parent_account != parent_account:
                    # Check if account is a child of parent_account
                    if not account.name.startswith(parent_account + ":"):
                        continue

            # Filter hidden accounts
            if not include_hidden and account.hidden:
                continue

            filtered_accounts.append(account)

        # Apply pagination
        total_count = len(filtered_accounts)
        start_idx = offset
        end_idx = offset + limit
        paginated_accounts = filtered_accounts[start_idx:end_idx]

        has_more = end_idx < total_count

        return PaginatedResponse(
            items=[account.dict() for account in paginated_accounts],
            total=total_count,
            limit=limit,
            offset=offset,
            has_more=has_more
        )

    except LedgerError as e:
        raise HTTPException(status_code=500, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to list accounts: {str(e)}")


@router.get("/{account_name}", response_model=ApiResponse)
async def get_account(account_name: str = Path(..., description="Account name")):
    """
    Get account details.

    Args:
        account_name: Name of the account

    Returns:
        Account details
    """
    try:
        # Get all accounts and find the requested one
        accounts = await ledger.get_accounts()
        account = None

        for acc in accounts:
            if acc.name == account_name:
                account = acc
                break

        if not account:
            raise HTTPException(status_code=404, detail=f"Account '{account_name}' not found")

        return ApiResponse(
            success=True,
            message="Account found",
            data=account.dict()
        )

    except LedgerError as e:
        raise HTTPException(status_code=500, detail=str(e))
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get account: {str(e)}")


@router.get("/{account_name}/balance", response_model=ApiResponse)
async def get_account_balance(account_name: str = Path(..., description="Account name")):
    """
    Get account balance.

    Args:
        account_name: Name of the account

    Returns:
        Account balance
    """
    try:
        balance = await ledger.get_account_balance(account_name)

        if not balance:
            raise HTTPException(status_code=404, detail=f"Account '{account_name}' not found or has no balance")

        return ApiResponse(
            success=True,
            message="Account balance retrieved",
            data=balance.dict()
        )

    except LedgerError as e:
        raise HTTPException(status_code=500, detail=str(e))
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get account balance: {str(e)}")


@router.get("/types/list")
async def list_account_types():
    """
    List available account types.

    Returns:
        List of account types
    """
    account_types = [
        {"type": "assets", "description": "Asset accounts (cash, receivables, inventory, etc.)"},
        {"type": "liabilities", "description": "Liability accounts (payables, debts, etc.)"},
        {"type": "equity", "description": "Equity accounts (capital, retained earnings, etc.)"},
        {"type": "income", "description": "Income/revenue accounts"},
        {"type": "expenses", "description": "Expense accounts"}
    ]

    return {
        "success": True,
        "message": "Account types retrieved",
        "data": account_types
    }


@router.get("/{account_name}/transactions")
async def get_account_transactions(
    account_name: str = Path(..., description="Account name"),
    limit: int = Query(50, ge=1, le=1000, description="Maximum number of transactions"),
    offset: int = Query(0, ge=0, description="Number of transactions to skip")
):
    """
    Get transactions for a specific account.

    Args:
        account_name: Name of the account
        limit: Maximum number of results
        offset: Number of results to skip

    Returns:
        List of transactions for the account
    """
    try:
        # Full filtered set for this account, then paginate (correct total)
        all_transactions = await ledger.get_journal_transactions(
            account=account_name
        )

        total_count = len(all_transactions)
        page = all_transactions[offset:offset + limit]
        has_more = offset + len(page) < total_count

        return PaginatedResponse(
            items=page,
            total=total_count,
            limit=limit,
            offset=offset,
            has_more=has_more
        )

    except LedgerError as e:
        raise HTTPException(status_code=500, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get account transactions: {str(e)}")


@router.post("/", response_model=ApiResponse)
async def create_account(account: Account):
    """
    Create a new account.

    Args:
        account: Account data

    Returns:
        API response

    Raises:
        HTTPException: If account creation fails
    """
    try:
        # This would add the account to the ledger
        # For now, return a placeholder response
        return ApiResponse(
            success=True,
            message="Account creation not yet implemented",
            data={"account_name": account.name}
        )
    except ValidationError as e:
        raise HTTPException(status_code=422, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to create account: {str(e)}")


@router.get("/search/{query}")
async def search_accounts(
    query: str = Path(..., description="Search query"),
    limit: int = Query(20, ge=1, le=100, description="Maximum number of results")
):
    """
    Search accounts by name.

    Args:
        query: Search query
        limit: Maximum number of results

    Returns:
        List of matching accounts
    """
    try:
        accounts = await ledger.get_accounts()
        query_lower = query.lower()

        # Find accounts matching the query
        matching_accounts = []
        for account in accounts:
            if query_lower in account.name.lower():
                matching_accounts.append(account)
            elif account.description and query_lower in account.description.lower():
                matching_accounts.append(account)

        # Limit results
        matching_accounts = matching_accounts[:limit]

        return ApiResponse(
            success=True,
            message=f"Found {len(matching_accounts)} matching accounts",
            data=[account.dict() for account in matching_accounts]
        )

    except LedgerError as e:
        raise HTTPException(status_code=500, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to search accounts: {str(e)}")