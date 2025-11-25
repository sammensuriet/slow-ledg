"""
Business Intelligence API endpoints for financial analytics
"""

import logging
from datetime import datetime, date, timedelta
from typing import List, Dict, Any, Optional
from fastapi import APIRouter, HTTPException, Query, Depends
from pydantic import BaseModel

from app.core.duckdb_manager import duckdb_manager
from app.core.etl_pipeline import etl_pipeline
from app.core.etl_pipeline_simple import simple_etl_pipeline
from app.core.models_simple import PaginatedResponse


class AnalyticsResponse(BaseModel):
    """Generic response model for analytics endpoints."""
    success: bool = True
    message: str
    data: Any
    timestamp: str = datetime.now().isoformat()

logger = logging.getLogger(__name__)


class FinancialKPIs(BaseModel):
    """Financial KPIs response model."""
    revenue: Dict[str, Any]
    expenses: Dict[str, Any]
    profit: Dict[str, Any]
    cash_flow: Dict[str, Any]
    period_start: str
    period_end: str
    generated_at: str


class TransactionAnalysis(BaseModel):
    """Transaction analysis response model."""
    total_transactions: int
    total_amount: float
    avg_transaction_amount: float
    transactions_by_type: Dict[str, Any]
    transactions_by_category: Dict[str, Any]
    transactions_by_month: List[Dict[str, Any]]


class BalanceSheetData(BaseModel):
    """Balance sheet data model."""
    assets: Dict[str, Any]
    liabilities: Dict[str, Any]
    equity: Dict[str, Any]
    total_assets: float
    total_liabilities: float
    total_equity: float
    as_of_date: str


class IncomeStatementData(BaseModel):
    """Income statement data model."""
    revenue: Dict[str, Any]
    expenses: Dict[str, Any]
    gross_profit: float
    operating_profit: float
    net_profit: float
    profit_margin: float
    period_start: str
    period_end: str


class CashFlowData(BaseModel):
    """Cash flow data model."""
    operating_cash_flow: float
    investing_cash_flow: float
    financing_cash_flow: float
    net_cash_flow: float
    beginning_cash: float
    ending_cash: float
    period_start: str
    period_end: str


router = APIRouter()


@router.get("/kpis", response_model=AnalyticsResponse)
async def get_financial_kpis(
    start_date: Optional[str] = Query(None, description="Start date (YYYY-MM-DD)"),
    end_date: Optional[str] = Query(None, description="End date (YYYY-MM-DD)")
):
    """Get financial KPIs for the specified period."""
    try:
        # Parse dates
        if start_date:
            parsed_start = datetime.strptime(start_date, "%Y-%m-%d").date()
        else:
            parsed_start = date.today().replace(day=1)  # First day of current month

        if end_date:
            parsed_end = datetime.strptime(end_date, "%Y-%m-%d").date()
        else:
            parsed_end = date.today()  # Today

        # Get KPIs from DuckDB
        kpis = duckdb_manager.get_financial_kpis(parsed_start, parsed_end)

        response_data = FinancialKPIs(
            revenue=kpis.get('revenue', {}),
            expenses=kpis.get('expenses', {}),
            profit=kpis.get('profit', {}),
            cash_flow=kpis.get('cash_flow', {}),
            period_start=parsed_start.isoformat(),
            period_end=parsed_end.isoformat(),
            generated_at=datetime.now().isoformat()
        )

        return AnalyticsResponse(
            success=True,
            message="Financial KPIs retrieved successfully",
            data=response_data
        )

    except Exception as e:
        logger.error(f"Failed to get financial KPIs: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to retrieve KPIs: {str(e)}")


@router.get("/transactions/analysis", response_model=AnalyticsResponse)
async def get_transaction_analysis(
    start_date: Optional[str] = Query(None, description="Start date (YYYY-MM-DD)"),
    end_date: Optional[str] = Query(None, description="End date (YYYY-MM-DD)"),
    limit: int = Query(1000, description="Maximum number of records to return")
):
    """Get detailed transaction analysis."""
    try:
        # Parse dates
        if start_date:
            parsed_start = datetime.strptime(start_date, "%Y-%m-%d").date()
        else:
            parsed_start = date.today() - timedelta(days=30)  # Last 30 days

        if end_date:
            parsed_end = datetime.strptime(end_date, "%Y-%m-%d").date()
        else:
            parsed_end = date.today()

        # Transaction summary query
        summary_query = """
            SELECT
                COUNT(*) as total_transactions,
                SUM(amount_base) as total_amount,
                AVG(amount_base) as avg_transaction_amount,
                COUNT(DISTINCT account_key) as unique_accounts,
                COUNT(DISTINCT counterparty_key) as unique_counterparties
            FROM fact_transactions ft
            JOIN dim_time dt ON ft.time_key = dt.time_key
            WHERE dt.time_key BETWEEN ? AND ?
        """

        summary_result = duckdb_manager.execute_analytical_query(summary_query, [parsed_start, parsed_end])

        # Transactions by type
        type_query = """
            SELECT
                ft.transaction_type,
                COUNT(*) as count,
                SUM(amount_base) as total_amount,
                AVG(amount_base) as avg_amount
            FROM fact_transactions ft
            JOIN dim_time dt ON ft.time_key = dt.time_key
            WHERE dt.time_key BETWEEN ? AND ?
            GROUP BY ft.transaction_type
        """

        type_result = duckdb_manager.execute_analytical_query(type_query, [parsed_start, parsed_end])

        # Transactions by category
        category_query = """
            SELECT
                dc.category_name,
                COUNT(*) as count,
                SUM(ft.amount_base) as total_amount
            FROM fact_transactions ft
            JOIN dim_time dt ON ft.time_key = dt.time_key
            LEFT JOIN dim_category dc ON ft.category_key = dc.category_key
            WHERE dt.time_key BETWEEN ? AND ?
            GROUP BY dc.category_name
            ORDER BY total_amount DESC
            LIMIT 10
        """

        category_result = duckdb_manager.execute_analytical_query(category_query, [parsed_start, parsed_end])

        # Monthly transaction trends
        monthly_query = """
            SELECT
                dt.year,
                dt.month,
                COUNT(*) as transaction_count,
                SUM(ft.amount_base) as total_amount,
                AVG(ft.amount_base) as avg_amount
            FROM fact_transactions ft
            JOIN dim_time dt ON ft.time_key = dt.time_key
            WHERE dt.time_key BETWEEN ? AND ?
            GROUP BY dt.year, dt.month
            ORDER BY dt.year, dt.month
        """

        monthly_result = duckdb_manager.execute_analytical_query(monthly_query, [parsed_start, parsed_end])

        # Build response
        summary_data = summary_result.iloc[0] if not summary_result.empty else {}

        response_data = TransactionAnalysis(
            total_transactions=int(summary_data.get('total_transactions', 0)),
            total_amount=float(summary_data.get('total_amount', 0)),
            avg_transaction_amount=float(summary_data.get('avg_transaction_amount', 0)),
            transactions_by_type=type_result.to_dict('records') if not type_result.empty else {},
            transactions_by_category=category_result.to_dict('records') if not category_result.empty else {},
            transactions_by_month=monthly_result.to_dict('records') if not monthly_result.empty else []
        )

        return AnalyticsResponse(
            success=True,
            message="Transaction analysis retrieved successfully",
            data=response_data
        )

    except Exception as e:
        logger.error(f"Failed to get transaction analysis: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to retrieve transaction analysis: {str(e)}")


@router.get("/balance-sheet", response_model=AnalyticsResponse)
async def get_balance_sheet(
    as_of_date: Optional[str] = Query(None, description="Balance sheet date (YYYY-MM-DD)")
):
    """Get balance sheet data as of specified date."""
    try:
        # Parse date
        if as_of_date:
            parsed_date = datetime.strptime(as_of_date, "%Y-%m-%d").date()
        else:
            parsed_date = date.today()

        # Get account balances
        balance_query = """
            SELECT
                da.account_type,
                da.account_category,
                da.account_name,
                fab.closing_balance
            FROM fact_account_balances fab
            JOIN dim_time dt ON fab.time_key = dt.time_key
            JOIN dim_account da ON fab.account_key = da.account_key
            WHERE dt.time_key = (
                SELECT MAX(time_key) FROM fact_account_balances
                WHERE time_key <= ?
            )
            AND da.is_active = TRUE
            ORDER BY da.account_type, da.account_name
        """

        balance_result = duckdb_manager.execute_analytical_query(balance_query, [parsed_date])

        # Calculate balance sheet components
        assets = 0.0
        liabilities = 0.0
        equity = 0.0

        asset_details = {}
        liability_details = {}
        equity_details = {}

        for _, row in balance_result.iterrows():
            account_type = row['account_type']
            account_category = row['account_category']
            balance = float(row['closing_balance'])

            if account_type == 'Asset':
                assets += balance
                if account_category not in asset_details:
                    asset_details[account_category] = {'amount': 0.0, 'accounts': []}
                asset_details[account_category]['amount'] += balance
                asset_details[account_category]['accounts'].append({
                    'name': row['account_name'],
                    'balance': balance
                })
            elif account_type == 'Liability':
                liabilities += balance
                if account_category not in liability_details:
                    liability_details[account_category] = {'amount': 0.0, 'accounts': []}
                liability_details[account_category]['amount'] += balance
                liability_details[account_category]['accounts'].append({
                    'name': row['account_name'],
                    'balance': balance
                })
            elif account_type == 'Equity':
                equity += balance
                if account_category not in equity_details:
                    equity_details[account_category] = {'amount': 0.0, 'accounts': []}
                equity_details[account_category]['amount'] += balance
                equity_details[account_category]['accounts'].append({
                    'name': row['account_name'],
                    'balance': balance
                })

        response_data = BalanceSheetData(
            assets=asset_details,
            liabilities=liability_details,
            equity=equity_details,
            total_assets=assets,
            total_liabilities=liabilities,
            total_equity=equity,
            as_of_date=parsed_date.isoformat()
        )

        return AnalyticsResponse(
            success=True,
            message="Balance sheet data retrieved successfully",
            data=response_data
        )

    except Exception as e:
        logger.error(f"Failed to get balance sheet: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to retrieve balance sheet: {str(e)}")


@router.get("/income-statement", response_model=AnalyticsResponse)
async def get_income_statement(
    start_date: Optional[str] = Query(None, description="Start date (YYYY-MM-DD)"),
    end_date: Optional[str] = Query(None, description="End date (YYYY-MM-DD)")
):
    """Get income statement for the specified period."""
    try:
        # Parse dates
        if start_date:
            parsed_start = datetime.strptime(start_date, "%Y-%m-%d").date()
        else:
            parsed_start = date.today().replace(day=1)  # First day of current month

        if end_date:
            parsed_end = datetime.strptime(end_date, "%Y-%m-%d").date()
        else:
            parsed_end = date.today()

        # Get revenue and expense data
        income_query = """
            SELECT
                da.account_category,
                SUM(CASE WHEN ft.transaction_type = 'Credit' THEN ft.amount_base ELSE 0 END) as credits,
                SUM(CASE WHEN ft.transaction_type = 'Debit' THEN ft.amount_base ELSE 0 END) as debits,
                COUNT(*) as transaction_count
            FROM fact_transactions ft
            JOIN dim_time dt ON ft.time_key = dt.time_key
            JOIN dim_account da ON ft.account_key = da.account_key
            WHERE dt.time_key BETWEEN ? AND ?
            AND da.account_type IN ('Revenue', 'Expense')
            GROUP BY da.account_type, da.account_category
            ORDER BY da.account_type, da.account_category
        """

        income_result = duckdb_manager.execute_analytical_query(income_query, [parsed_start, parsed_end])

        # Calculate totals
        total_revenue = 0.0
        total_expenses = 0.0
        revenue_details = {}
        expense_details = {}

        for _, row in income_result.iterrows():
            account_category = row['account_category']
            credits = float(row['credits'])
            debits = float(row['debits'])

            if 'Revenue' in str(row.get('account_type', '')) or credits > debits:
                total_revenue += credits - debits
                revenue_details[account_category] = {
                    'amount': credits - debits,
                    'credits': credits,
                    'debits': debits,
                    'transaction_count': int(row['transaction_count'])
                }
            else:
                total_expenses += debits - credits
                expense_details[account_category] = {
                    'amount': debits - credits,
                    'credits': credits,
                    'debits': debits,
                    'transaction_count': int(row['transaction_count'])
                }

        # Calculate profit metrics
        gross_profit = total_revenue  # Simplified - would need COGS calculation
        operating_profit = gross_profit - total_expenses
        net_profit = operating_profit
        profit_margin = (net_profit / total_revenue * 100) if total_revenue > 0 else 0

        response_data = IncomeStatementData(
            revenue={'total': total_revenue, 'by_category': revenue_details},
            expenses={'total': total_expenses, 'by_category': expense_details},
            gross_profit=gross_profit,
            operating_profit=operating_profit,
            net_profit=net_profit,
            profit_margin=profit_margin,
            period_start=parsed_start.isoformat(),
            period_end=parsed_end.isoformat()
        )

        return AnalyticsResponse(
            success=True,
            message="Income statement retrieved successfully",
            data=response_data
        )

    except Exception as e:
        logger.error(f"Failed to get income statement: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to retrieve income statement: {str(e)}")


@router.get("/cash-flow", response_model=AnalyticsResponse)
async def get_cash_flow_statement(
    start_date: Optional[str] = Query(None, description="Start date (YYYY-MM-DD)"),
    end_date: Optional[str] = Query(None, description="End date (YYYY-MM-DD)")
):
    """Get cash flow statement for the specified period."""
    try:
        # Parse dates
        if start_date:
            parsed_start = datetime.strptime(start_date, "%Y-%m-%d").date()
        else:
            parsed_start = date.today().replace(day=1)  # First day of current month

        if end_date:
            parsed_end = datetime.strptime(end_date, "%Y-%m-%d").date()
        else:
            parsed_end = date.today()

        # Get cash flow data (simplified - would need more sophisticated cash flow classification)
        cash_flow_query = """
            SELECT
                da.account_category,
                SUM(CASE
                    WHEN ft.transaction_type = 'Credit' AND da.account_type IN ('Asset', 'Revenue') THEN ft.amount_base
                    ELSE 0
                END) as cash_inflow,
                SUM(CASE
                    WHEN ft.transaction_type = 'Debit' AND da.account_type IN ('Asset', 'Expense') THEN ft.amount_base
                    ELSE 0
                END) as cash_outflow,
                COUNT(*) as transaction_count
            FROM fact_transactions ft
            JOIN dim_time dt ON ft.time_key = dt.time_key
            JOIN dim_account da ON ft.account_key = da.account_key
            WHERE dt.time_key BETWEEN ? AND ?
            AND da.account_type IN ('Asset', 'Liability', 'Equity', 'Revenue', 'Expense')
            GROUP BY da.account_category
            ORDER BY da.account_category
        """

        cash_flow_result = duckdb_manager.execute_analytical_query(cash_flow_query, [parsed_start, parsed_end])

        # Get beginning cash balance
        beginning_cash_query = """
            SELECT COALESCE(fab.closing_balance, 0) as balance
            FROM fact_account_balances fab
            JOIN dim_time dt ON fab.time_key = dt.time_key
            JOIN dim_account da ON fab.account_key = da.account_key
            WHERE dt.time_key = (
                SELECT MAX(time_key) FROM fact_account_balances
                WHERE time_key < ?
            )
            AND da.account_name LIKE '%Cash%' OR da.account_name LIKE '%Bank%'
            LIMIT 1
        """

        beginning_cash_result = duckdb_manager.execute_analytical_query(beginning_cash_query, [parsed_start])
        beginning_cash = float(beginning_cash_result.iloc[0]['balance']) if not beginning_cash_result.empty else 0.0

        # Calculate cash flows
        total_inflow = 0.0
        total_outflow = 0.0

        for _, row in cash_flow_result.iterrows():
            total_inflow += float(row['cash_inflow'])
            total_outflow += float(row['cash_outflow'])

        # Simplified cash flow classification
        operating_cash_flow = total_inflow - total_outflow  # Simplified
        investing_cash_flow = 0.0  # Would need specific classification
        financing_cash_flow = 0.0  # Would need specific classification
        net_cash_flow = operating_cash_flow + investing_cash_flow + financing_cash_flow
        ending_cash = beginning_cash + net_cash_flow

        response_data = CashFlowData(
            operating_cash_flow=operating_cash_flow,
            investing_cash_flow=investing_cash_flow,
            financing_cash_flow=financing_cash_flow,
            net_cash_flow=net_cash_flow,
            beginning_cash=beginning_cash,
            ending_cash=ending_cash,
            period_start=parsed_start.isoformat(),
            period_end=parsed_end.isoformat()
        )

        return AnalyticsResponse(
            success=True,
            message="Cash flow statement retrieved successfully",
            data=response_data
        )

    except Exception as e:
        logger.error(f"Failed to get cash flow statement: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to retrieve cash flow statement: {str(e)}")


@router.post("/sync", response_model=AnalyticsResponse)
async def trigger_data_sync(
    start_date: Optional[str] = Query(None, description="Start date for sync (YYYY-MM-DD)"),
    end_date: Optional[str] = Query(None, description="End date for sync (YYYY-MM-DD)")
):
    """Trigger ETL synchronization from ledger-cli to DuckDB."""
    try:
        logger.info("Triggering ETL synchronization")

        # Parse dates
        parsed_start = None
        parsed_end = None

        if start_date:
            parsed_start = datetime.strptime(start_date, "%Y-%m-%d").date()
        if end_date:
            parsed_end = datetime.strptime(end_date, "%Y-%m-%d").date()

        # Run ETL pipeline
        sync_result = await etl_pipeline.run_full_sync(parsed_start, parsed_end)

        return AnalyticsResponse(
            success=sync_result['status'] == 'completed',
            message=f"ETL synchronization {sync_result['status']}",
            data={
                'sync_result': sync_result,
                'database_stats': duckdb_manager.get_database_stats()
            }
        )

    except Exception as e:
        logger.error(f"ETL synchronization failed: {str(e)}")
        raise HTTPException(status_code=500, detail=f"ETL synchronization failed: {str(e)}")


@router.post("/sync/test", response_model=AnalyticsResponse)
async def trigger_test_sync():
    """Trigger simplified test data initialization for DuckDB."""
    try:
        logger.info("Triggering test data initialization")

        # Run simplified ETL pipeline
        sync_result = await simple_etl_pipeline.initialize_test_data()

        return AnalyticsResponse(
            success=sync_result['status'] == 'completed',
            message=f"Test data initialization {sync_result['status']}",
            data={
                'sync_result': sync_result,
                'database_stats': duckdb_manager.get_database_stats()
            }
        )

    except Exception as e:
        logger.error(f"Test data initialization failed: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Test data initialization failed: {str(e)}")


@router.get("/database/stats", response_model=AnalyticsResponse)
async def get_database_stats():
    """Get DuckDB database statistics and health metrics."""
    try:
        stats = duckdb_manager.get_database_stats()

        return AnalyticsResponse(
            success=True,
            message="Database statistics retrieved successfully",
            data=stats
        )

    except Exception as e:
        logger.error(f"Failed to get database stats: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to retrieve database stats: {str(e)}")


@router.get("/trends", response_model=AnalyticsResponse)
async def get_financial_trends(
    metric: str = Query(..., description="Metric to analyze (revenue, expenses, profit)"),
    period: str = Query("monthly", description="Period (daily, weekly, monthly, yearly)"),
    months: int = Query(12, description="Number of months to include")
):
    """Get financial trends for specified metric."""
    try:
        # Build query based on metric and period
        date_format = {
            'daily': "%Y-%m-%d",
            'weekly': "%Y-W%U",
            'monthly': "%Y-%m",
            'yearly': "%Y"
        }.get(period, "%Y-%m")

        if period == 'daily':
            group_by = "dt.time_key"
            date_col = "dt.time_key"
        elif period == 'weekly':
            group_by = "strftime('%Y-W%U', dt.time_key)"
            date_col = "strftime('%Y-W%U', dt.time_key)"
        elif period == 'monthly':
            group_by = "dt.year || '-' || CASE WHEN dt.month < 10 THEN '0' || dt.month ELSE dt.month END"
            date_col = group_by
        else:
            group_by = "dt.year"
            date_col = "dt.year"

        start_date = date.today() - timedelta(days=months * 30)

        trend_query = f"""
            SELECT
                {date_col} as period,
                SUM(CASE
                    WHEN da.account_type = 'Revenue' AND ft.transaction_type = 'Credit' THEN ft.amount_base
                    ELSE 0
                END) as revenue,
                SUM(CASE
                    WHEN da.account_type = 'Expense' AND ft.transaction_type = 'Debit' THEN ft.amount_base
                    ELSE 0
                END) as expenses,
                COUNT(*) as transaction_count
            FROM fact_transactions ft
            JOIN dim_time dt ON ft.time_key = dt.time_key
            JOIN dim_account da ON ft.account_key = da.account_key
            WHERE dt.time_key >= ?
            GROUP BY {group_by}
            ORDER BY period DESC
            LIMIT {months}
        """

        trend_result = duckdb_manager.execute_analytical_query(trend_query, [start_date])

        # Calculate profit for each period
        trend_data = []
        for _, row in trend_result.iterrows():
            revenue = float(row['revenue'])
            expenses = float(row['expenses'])
            profit = revenue - expenses

            trend_data.append({
                'period': row['period'],
                'revenue': revenue,
                'expenses': expenses,
                'profit': profit,
                'transaction_count': int(row['transaction_count'])
            })

        return AnalyticsResponse(
            success=True,
            message=f"Financial trends for {metric} retrieved successfully",
            data=trend_data
        )

    except Exception as e:
        logger.error(f"Failed to get financial trends: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to retrieve financial trends: {str(e)}")