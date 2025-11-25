"""
Reports API endpoints for slow-ledg
"""

from datetime import date, datetime
from typing import Optional

from fastapi import APIRouter, HTTPException, Query
from pydantic import ValidationError

from app.core.ledger import ledger, LedgerError
from app.core.models_simple import (
    GenerateBalanceSheetRequest, GenerateBalanceSheetResponse,
    GenerateIncomeStatementRequest, GenerateIncomeStatementResponse, ApiResponse
)

router = APIRouter()


@router.get("/balance-sheet", response_model=ApiResponse)
async def get_balance_sheet(
    as_of_date: Optional[date] = Query(None, description="Balance sheet date (default: today)")
):
    """
    Generate balance sheet report.

    Args:
        as_of_date: Optional date for balance sheet

    Returns:
        Balance sheet data
    """
    try:
        balance_sheet = await ledger.get_balance_sheet(as_of_date=as_of_date)

        return ApiResponse(
            success=True,
            message="Balance sheet generated successfully",
            data=balance_sheet.dict()
        )

    except LedgerError as e:
        raise HTTPException(status_code=500, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to generate balance sheet: {str(e)}")


@router.get("/income-statement", response_model=ApiResponse)
async def get_income_statement(
    period_start: Optional[date] = Query(None, description="Period start date"),
    period_end: Optional[date] = Query(None, description="Period end date")
):
    """
    Generate income statement report.

    Args:
        period_start: Period start date
        period_end: Period end date

    Returns:
        Income statement data
    """
    try:
        # This would typically generate an income statement using ledger
        # For now, return a placeholder response
        default_start = date(date.today().year, 1, 1)  # Start of current year
        default_end = date.today()

        income_statement = IncomeStatement(
            period_start=period_start or default_start,
            period_end=period_end or default_end,
            revenue={},
            expenses={},
            total_revenue={"USD": 0},
            total_expenses={"USD": 0},
            net_income={"USD": 0}
        )

        return ApiResponse(
            success=True,
            message="Income statement generated successfully",
            data=income_statement.dict()
        )

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to generate income statement: {str(e)}")


@router.get("/cash-flow", response_model=ApiResponse)
async def get_cash_flow_statement(
    period_start: Optional[date] = Query(None, description="Period start date"),
    period_end: Optional[date] = Query(None, description="Period end date")
):
    """
    Generate cash flow statement report.

    Args:
        period_start: Period start date
        period_end: Period end date

    Returns:
        Cash flow statement data
    """
    try:
        # This would typically generate a cash flow statement using ledger
        # For now, return a placeholder response
        default_start = date(date.today().year, 1, 1)  # Start of current year
        default_end = date.today()

        cash_flow_data = {
            "period_start": (period_start or default_start).isoformat(),
            "period_end": (period_end or default_end).isoformat(),
            "operating_activities": {"amount": 0, "description": "Net cash from operating activities"},
            "investing_activities": {"amount": 0, "description": "Net cash from investing activities"},
            "financing_activities": {"amount": 0, "description": "Net cash from financing activities"},
            "net_change": {"amount": 0, "description": "Net change in cash"},
            "beginning_balance": {"amount": 0, "description": "Beginning cash balance"},
            "ending_balance": {"amount": 0, "description": "Ending cash balance"}
        }

        return ApiResponse(
            success=True,
            message="Cash flow statement generated successfully",
            data=cash_flow_data
        )

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to generate cash flow statement: {str(e)}")


@router.get("/trial-balance", response_model=ApiResponse)
async def get_trial_balance(as_of_date: Optional[date] = Query(None, description="Trial balance date")):
    """
    Generate trial balance report.

    Args:
        as_of_date: Optional date for trial balance

    Returns:
        Trial balance data
    """
    try:
        # Get all accounts and their balances
        accounts = await ledger.get_accounts()
        trial_balance = []

        for account in accounts:
            balance = await ledger.get_account_balance(account.name)
            if balance and balance.balance != 0:
                trial_balance.append({
                    "account": account.name,
                    "account_type": account.account_type,
                    "debit_balance": abs(balance.balance) if balance.balance > 0 else 0,
                    "credit_balance": abs(balance.balance) if balance.balance < 0 else 0,
                    "commodity": balance.commodity
                })

        # Calculate totals
        total_debits = sum(item["debit_balance"] for item in trial_balance)
        total_credits = sum(item["credit_balance"] for item in trial_balance)

        data = {
            "as_of_date": (as_of_date or date.today()).isoformat(),
            "accounts": trial_balance,
            "total_debits": total_debits,
            "total_credits": total_credits,
            "balanced": abs(total_debits - total_credits) < 0.01
        }

        return ApiResponse(
            success=True,
            message="Trial balance generated successfully",
            data=data
        )

    except LedgerError as e:
        raise HTTPException(status_code=500, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to generate trial balance: {str(e)}")


@router.get("/account-activity")
async def get_account_activity(
    account_name: str = Query(..., description="Account name"),
    period_start: Optional[date] = Query(None, description="Period start date"),
    period_end: Optional[date] = Query(None, description="Period end date")
):
    """
    Generate account activity report.

    Args:
        account_name: Account name
        period_start: Period start date
        period_end: Period end date

    Returns:
        Account activity data
    """
    try:
        # Get transactions for the account
        transactions = await ledger.get_transactions(account=account_name, limit=1000)

        # Filter by date range if provided
        if period_start or period_end:
            filtered_transactions = []
            for tx in transactions:
                tx_date = datetime.strptime(tx.get('date', ''), '%Y/%m/%d').date()
                if period_start and tx_date < period_start:
                    continue
                if period_end and tx_date > period_end:
                    continue
                filtered_transactions.append(tx)
            transactions = filtered_transactions

        # Calculate summary statistics
        total_debits = sum(
            float(tx.get('amount', '0').replace(',', ''))
            for tx in transactions
            if tx.get('amount', '').startswith('-') == False
        )
        total_credits = sum(
            abs(float(tx.get('amount', '0').replace(',', '')))
            for tx in transactions
            if tx.get('amount', '').startswith('-')
        )

        data = {
            "account_name": account_name,
            "period_start": period_start.isoformat() if period_start else None,
            "period_end": period_end.isoformat() if period_end else None,
            "transaction_count": len(transactions),
            "total_debits": total_debits,
            "total_credits": total_credits,
            "transactions": transactions
        }

        return ApiResponse(
            success=True,
            message="Account activity report generated successfully",
            data=data
        )

    except LedgerError as e:
        raise HTTPException(status_code=500, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to generate account activity: {str(e)}")


@router.get("/available-reports")
async def list_available_reports():
    """
    List all available reports.

    Returns:
        List of available reports
    """
    reports = [
        {
            "id": "balance-sheet",
            "name": "Balance Sheet",
            "description": "Statement of assets, liabilities, and equity",
            "endpoint": "/reports/balance-sheet"
        },
        {
            "id": "income-statement",
            "name": "Income Statement",
            "description": "Statement of revenue and expenses",
            "endpoint": "/reports/income-statement"
        },
        {
            "id": "cash-flow",
            "name": "Cash Flow Statement",
            "description": "Statement of cash inflows and outflows",
            "endpoint": "/reports/cash-flow"
        },
        {
            "id": "trial-balance",
            "name": "Trial Balance",
            "description": "List of all account balances",
            "endpoint": "/reports/trial-balance"
        },
        {
            "id": "account-activity",
            "name": "Account Activity",
            "description": "Detailed activity for a specific account",
            "endpoint": "/reports/account-activity"
        }
    ]

    return ApiResponse(
        success=True,
        message="Available reports retrieved",
        data=reports
    )