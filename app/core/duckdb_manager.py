"""
DuckDB analytical warehouse manager for financial data
"""

import os
import logging
from datetime import datetime, date
from pathlib import Path
from typing import List, Dict, Any, Optional, Tuple
import duckdb
import pandas as pd
from contextlib import contextmanager

from app.core.config import settings
from app.core.ledger import LedgerError

logger = logging.getLogger(__name__)


class DuckDBManager:
    """Manages DuckDB analytical database for financial data warehouse."""

    def __init__(self):
        self.db_path = getattr(settings, 'duckdb_path', './tmp/slow-ledg/data/warehouse.duckdb')
        self.connection = None
        self._ensure_database_directory()

    def _ensure_database_directory(self):
        """Ensure DuckDB database directory exists."""
        db_dir = Path(self.db_path).parent
        db_dir.mkdir(parents=True, exist_ok=True)

    @contextmanager
    def get_connection(self):
        """Context manager for DuckDB connections."""
        try:
            conn = duckdb.connect(self.db_path)
            yield conn
        except Exception as e:
            logger.error(f"DuckDB connection error: {str(e)}")
            raise
        finally:
            if 'conn' in locals():
                conn.close()

    def initialize_analytical_schema(self):
        """Initialize the analytical data warehouse schema."""
        logger.info("Initializing DuckDB analytical schema")

        with self.get_connection() as conn:
            # Enable extensions
            conn.execute("INSTALL httpfs;")
            conn.execute("LOAD httpfs;")
            conn.execute("INSTALL fts;")
            conn.execute("LOAD fts;")

            # Create analytical schema
            self._create_dimension_tables(conn)
            self._create_fact_tables(conn)
            self._create_analytical_views(conn)
            self._create_performance_optimizations(conn)

        logger.info("DuckDB analytical schema initialized successfully")

    def _create_dimension_tables(self, conn):
        """Create dimension tables for star schema."""

        # Time dimension
        conn.execute("""
            CREATE TABLE IF NOT EXISTS dim_time (
                time_key DATE PRIMARY KEY,
                day_of_week INTEGER,
                day_of_month INTEGER,
                day_of_year INTEGER,
                week_of_year INTEGER,
                month INTEGER,
                quarter INTEGER,
                year INTEGER,
                is_weekend BOOLEAN,
                is_holiday BOOLEAN,
                season VARCHAR(20),
                fiscal_year INTEGER,
                fiscal_quarter INTEGER,
                fiscal_month INTEGER,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        """)

        # Account dimension
        conn.execute("""
            CREATE TABLE IF NOT EXISTS dim_account (
                account_key INTEGER PRIMARY KEY,
                account_id VARCHAR(100) UNIQUE,
                account_name VARCHAR(255),
                account_type VARCHAR(50), -- Asset, Liability, Equity, Revenue, Expense
                account_category VARCHAR(100),
                account_subcategory VARCHAR(100),
                parent_account_id VARCHAR(100),
                currency VARCHAR(3) DEFAULT 'USD',
                is_active BOOLEAN DEFAULT TRUE,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        """)

        # Counterparty dimension
        conn.execute("""
            CREATE TABLE IF NOT EXISTS dim_counterparty (
                counterparty_key INTEGER PRIMARY KEY,
                counterparty_id VARCHAR(100) UNIQUE,
                counterparty_name VARCHAR(255),
                counterparty_type VARCHAR(50), -- Customer, Supplier, Employee, etc.
                industry VARCHAR(100),
                country VARCHAR(3),
                tax_id VARCHAR(50),
                is_active BOOLEAN DEFAULT TRUE,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        """)

        # Category dimension
        conn.execute("""
            CREATE TABLE IF NOT EXISTS dim_category (
                category_key INTEGER PRIMARY KEY,
                category_id VARCHAR(100) UNIQUE,
                category_name VARCHAR(255),
                category_type VARCHAR(50), -- Income, Expense, Transfer
                parent_category_id VARCHAR(100),
                level INTEGER,
                is_tax_deductible BOOLEAN DEFAULT FALSE,
                budget_category BOOLEAN DEFAULT FALSE,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        """)

        # Currency dimension
        conn.execute("""
            CREATE TABLE IF NOT EXISTS dim_currency (
                currency_key INTEGER PRIMARY KEY,
                currency_code VARCHAR(3) UNIQUE,
                currency_name VARCHAR(100),
                symbol VARCHAR(10),
                is_base_currency BOOLEAN DEFAULT FALSE,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        """)

    def _create_fact_tables(self, conn):
        """Create fact tables for analytical processing."""

        # Transaction fact table
        conn.execute("""
            CREATE TABLE IF NOT EXISTS fact_transactions (
                transaction_key BIGINT PRIMARY KEY,
                transaction_id VARCHAR(100) UNIQUE,
                time_key DATE,
                account_key INTEGER,
                counterparty_key INTEGER,
                category_key INTEGER,
                currency_key INTEGER,
                description TEXT,
                transaction_type VARCHAR(50), -- Credit, Debit
                amount_original DECIMAL(15,2),
                amount_base DECIMAL(15,2), -- Converted to base currency
                exchange_rate DECIMAL(10,6),
                reference_number VARCHAR(100),
                tags TEXT[], -- DuckDB array type
                metadata JSON,
                source_system VARCHAR(50) DEFAULT 'ledger-cli',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (time_key) REFERENCES dim_time(time_key),
                FOREIGN KEY (account_key) REFERENCES dim_account(account_key),
                FOREIGN KEY (counterparty_key) REFERENCES dim_counterparty(counterparty_key),
                FOREIGN KEY (category_key) REFERENCES dim_category(category_key),
                FOREIGN KEY (currency_key) REFERENCES dim_currency(currency_key)
            );
        """)

        # Account balance fact table (monthly snapshots)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS fact_account_balances (
                balance_key BIGINT PRIMARY KEY,
                time_key DATE,
                account_key INTEGER,
                opening_balance DECIMAL(15,2),
                closing_balance DECIMAL(15,2),
                net_change DECIMAL(15,2),
                debit_total DECIMAL(15,2),
                credit_total DECIMAL(15,2),
                transaction_count INTEGER,
                currency_key INTEGER,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (time_key) REFERENCES dim_time(time_key),
                FOREIGN KEY (account_key) REFERENCES dim_account(account_key),
                FOREIGN KEY (currency_key) REFERENCES dim_currency(currency_key)
            );
        """)

        # Budget fact table
        conn.execute("""
            CREATE TABLE IF NOT EXISTS fact_budgets (
                budget_key BIGINT PRIMARY KEY,
                budget_id VARCHAR(100) UNIQUE,
                time_key DATE,
                account_key INTEGER,
                category_key INTEGER,
                budgeted_amount DECIMAL(15,2),
                actual_amount DECIMAL(15,2),
                variance DECIMAL(15,2),
                variance_percentage DECIMAL(5,2),
                currency_key INTEGER,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (time_key) REFERENCES dim_time(time_key),
                FOREIGN KEY (account_key) REFERENCES dim_account(account_key),
                FOREIGN KEY (category_key) REFERENCES dim_category(category_key),
                FOREIGN KEY (currency_key) REFERENCES dim_currency(currency_key)
            );
        """)

    def _create_analytical_views(self, conn):
        """Create pre-computed analytical views for performance."""

        # Transaction analysis view
        conn.execute("""
            CREATE OR REPLACE VIEW v_transaction_analysis AS
            SELECT
                ft.transaction_id,
                ft.description,
                ft.amount_base,
                ft.transaction_type,
                dt.month,
                dt.quarter,
                dt.year,
                da.account_name,
                da.account_type,
                da.account_category,
                dc.category_name,
                dc.category_type,
                dcp.counterparty_name,
                dcur.currency_code,
                ft.created_at
            FROM fact_transactions ft
            JOIN dim_time dt ON ft.time_key = dt.time_key
            JOIN dim_account da ON ft.account_key = da.account_key
            LEFT JOIN dim_category dc ON ft.category_key = dc.category_key
            LEFT JOIN dim_counterparty dcp ON ft.counterparty_key = dcp.counterparty_key
            JOIN dim_currency dcur ON ft.currency_key = dcur.currency_key
            WHERE da.is_active = TRUE;
        """)

        # Monthly performance view
        conn.execute("""
            CREATE OR REPLACE VIEW v_monthly_performance AS
            SELECT
                dt.year,
                dt.month,
                da.account_type,
                da.account_category,
                SUM(CASE WHEN ft.transaction_type = 'Debit' THEN ft.amount_base ELSE 0 END) as total_debits,
                SUM(CASE WHEN ft.transaction_type = 'Credit' THEN ft.amount_base ELSE 0 END) as total_credits,
                COUNT(*) as transaction_count,
                AVG(ft.amount_base) as avg_transaction_amount
            FROM fact_transactions ft
            JOIN dim_time dt ON ft.time_key = dt.time_key
            JOIN dim_account da ON ft.account_key = da.account_key
            GROUP BY dt.year, dt.month, da.account_type, da.account_category
            ORDER BY dt.year, dt.month;
        """)

        # Account balance trends view
        conn.execute("""
            CREATE OR REPLACE VIEW v_balance_trends AS
            SELECT
                dt.year,
                dt.quarter,
                da.account_name,
                da.account_type,
                fab.closing_balance,
                fab.net_change,
                LAG(fab.closing_balance) OVER (PARTITION BY fab.account_key ORDER BY dt.year, dt.quarter) as previous_balance,
                ((fab.closing_balance - LAG(fab.closing_balance) OVER (PARTITION BY fab.account_key ORDER BY dt.year, dt.quarter)) /
                 NULLIF(LAG(fab.closing_balance) OVER (PARTITION BY fab.account_key ORDER BY dt.year, dt.quarter), 0)) * 100 as balance_change_percentage
            FROM fact_account_balances fab
            JOIN dim_time dt ON fab.time_key = dt.time_key
            JOIN dim_account da ON fab.account_key = da.account_key
            WHERE da.is_active = TRUE
            ORDER BY dt.year, dt.quarter, da.account_name;
        """)

        # Budget vs actual analysis view
        conn.execute("""
            CREATE OR REPLACE VIEW v_budget_vs_actual AS
            SELECT
                dt.year,
                dt.month,
                da.account_name,
                dc.category_name,
                fb.budgeted_amount,
                fb.actual_amount,
                fb.variance,
                fb.variance_percentage,
                CASE
                    WHEN fb.variance <= 0 THEN 'Under Budget'
                    WHEN fb.variance <= fb.budgeted_amount * 0.1 THEN 'On Target'
                    ELSE 'Over Budget'
                END as budget_status
            FROM fact_budgets fb
            JOIN dim_time dt ON fb.time_key = dt.time_key
            JOIN dim_account da ON fb.account_key = da.account_key
            JOIN dim_category dc ON fb.category_key = dc.category_key
            ORDER BY dt.year, dt.month, da.account_name;
        """)

    def _create_performance_optimizations(self, conn):
        """Create indexes and performance optimizations."""

        # Primary key indexes (already created by PRIMARY KEY constraints)

        # Foreign key indexes
        indexes = [
            "CREATE INDEX IF NOT EXISTS idx_fact_transactions_time_key ON fact_transactions(time_key);",
            "CREATE INDEX IF NOT EXISTS idx_fact_transactions_account_key ON fact_transactions(account_key);",
            "CREATE INDEX IF NOT EXISTS idx_fact_transactions_category_key ON fact_transactions(category_key);",
            "CREATE INDEX IF NOT EXISTS idx_fact_transactions_counterparty_key ON fact_transactions(counterparty_key);",
            "CREATE INDEX IF NOT EXISTS idx_fact_account_balances_time_key ON fact_account_balances(time_key);",
            "CREATE INDEX IF NOT EXISTS idx_fact_account_balances_account_key ON fact_account_balances(account_key);",
            "CREATE INDEX IF NOT EXISTS idx_fact_budgets_time_key ON fact_budgets(time_key);",
        ]

        for index_sql in indexes:
            try:
                conn.execute(index_sql)
            except Exception as e:
                logger.warning(f"Failed to create index: {str(e)}")

        # Set pragmas for performance
        conn.execute("PRAGMA threads=4;")
        conn.execute("PRAGMA memory_limit='1GB';")

    def populate_time_dimension(self, start_date: date, end_date: date):
        """Populate the time dimension table with date records."""
        logger.info(f"Populating time dimension from {start_date} to {end_date}")

        current_date = start_date
        time_records = []

        while current_date <= end_date:
            # Determine season based on month (Northern Hemisphere)
            month = current_date.month
            if month in [12, 1, 2]:
                season = "Winter"
            elif month in [3, 4, 5]:
                season = "Spring"
            elif month in [6, 7, 8]:
                season = "Summer"
            else:
                season = "Fall"

            # Calculate fiscal year (assuming fiscal year starts in April)
            fiscal_year = current_date.year if month >= 4 else current_date.year - 1
            if month >= 4:
                fiscal_quarter = ((month - 4) // 3) + 1
                fiscal_month = month - 3
            else:
                fiscal_quarter = ((month + 8) // 3) + 1
                fiscal_month = month + 9

            time_records.append({
                'time_key': current_date,
                'day_of_week': current_date.weekday() + 1,  # Monday=1, Sunday=7
                'day_of_month': current_date.day,
                'day_of_year': current_date.timetuple().tm_yday,
                'week_of_year': current_date.isocalendar()[1],
                'month': current_date.month,
                'quarter': ((current_date.month - 1) // 3) + 1,
                'year': current_date.year,
                'is_weekend': current_date.weekday() >= 5,
                'is_holiday': False,  # TODO: Implement holiday calendar
                'season': season,
                'fiscal_year': fiscal_year,
                'fiscal_quarter': fiscal_quarter,
                'fiscal_month': fiscal_month
            })

            current_date += pd.Timedelta(days=1)

        # Insert in batches
        if time_records:
            df = pd.DataFrame(time_records)
            with self.get_connection() as conn:
                conn.execute("INSERT OR REPLACE INTO dim_time SELECT * FROM df;")

        logger.info(f"Populated {len(time_records)} time dimension records")

    def execute_analytical_query(self, query: str, params: Optional[Dict] = None) -> pd.DataFrame:
        """Execute analytical query and return results as DataFrame."""
        try:
            with self.get_connection() as conn:
                if params:
                    result = conn.execute(query, params).df()
                else:
                    result = conn.execute(query).df()
                return result
        except Exception as e:
            logger.error(f"Analytical query failed: {str(e)}")
            raise LedgerError(f"Analytical query failed: {str(e)}")

    def get_financial_kpis(self, start_date: Optional[date] = None, end_date: Optional[date] = None) -> Dict[str, Any]:
        """Calculate key financial performance indicators."""

        # Default to current month if no dates provided
        if not start_date:
            start_date = date.today().replace(day=1)
        if not end_date:
            end_date = date.today()

        kpis = {}

        # Revenue KPIs
        revenue_query = """
            SELECT
                SUM(CASE WHEN da.account_type = 'Revenue' THEN ft.amount_base ELSE 0 END) as total_revenue,
                COUNT(DISTINCT ft.transaction_id) as revenue_transactions,
                AVG(CASE WHEN da.account_type = 'Revenue' THEN ft.amount_base ELSE NULL END) as avg_revenue_per_transaction
            FROM fact_transactions ft
            JOIN dim_time dt ON ft.time_key = dt.time_key
            JOIN dim_account da ON ft.account_key = da.account_key
            WHERE dt.time_key BETWEEN ? AND ?
        """

        revenue_result = self.execute_analytical_query(revenue_query, [start_date, end_date])
        if not revenue_result.empty:
            kpis['revenue'] = {
                'total_revenue': float(revenue_result.iloc[0]['total_revenue'] or 0),
                'transaction_count': int(revenue_result.iloc[0]['revenue_transactions'] or 0),
                'avg_transaction_amount': float(revenue_result.iloc[0]['avg_revenue_per_transaction'] or 0)
            }

        # Expense KPIs
        expense_query = """
            SELECT
                SUM(CASE WHEN da.account_type = 'Expense' THEN ft.amount_base ELSE 0 END) as total_expenses,
                COUNT(DISTINCT ft.transaction_id) as expense_transactions,
                AVG(CASE WHEN da.account_type = 'Expense' THEN ft.amount_base ELSE NULL END) as avg_expense_per_transaction
            FROM fact_transactions ft
            JOIN dim_time dt ON ft.time_key = dt.time_key
            JOIN dim_account da ON ft.account_key = da.account_key
            WHERE dt.time_key BETWEEN ? AND ?
        """

        expense_result = self.execute_analytical_query(expense_query, [start_date, end_date])
        if not expense_result.empty:
            kpis['expenses'] = {
                'total_expenses': float(expense_result.iloc[0]['total_expenses'] or 0),
                'transaction_count': int(expense_result.iloc[0]['expense_transactions'] or 0),
                'avg_transaction_amount': float(expense_result.iloc[0]['avg_expense_per_transaction'] or 0)
            }

        # Calculate profit
        total_revenue = kpis.get('revenue', {}).get('total_revenue', 0)
        total_expenses = kpis.get('expenses', {}).get('total_expenses', 0)
        kpis['profit'] = {
            'net_profit': total_revenue - total_expenses,
            'profit_margin': ((total_revenue - total_expenses) / total_revenue * 100) if total_revenue > 0 else 0
        }

        # Cash flow metrics
        cash_flow_query = """
            SELECT
                SUM(CASE WHEN ft.transaction_type = 'Debit' AND da.account_type IN ('Asset', 'Expense') THEN ft.amount_base ELSE 0 END) as cash_outflow,
                SUM(CASE WHEN ft.transaction_type = 'Credit' AND da.account_type IN ('Asset', 'Revenue') THEN ft.amount_base ELSE 0 END) as cash_inflow,
                COUNT(DISTINCT ft.transaction_id) as total_transactions
            FROM fact_transactions ft
            JOIN dim_time dt ON ft.time_key = dt.time_key
            JOIN dim_account da ON ft.account_key = da.account_key
            WHERE dt.time_key BETWEEN ? AND ?
            AND (da.account_type IN ('Asset', 'Liability', 'Equity', 'Revenue', 'Expense'))
        """

        cash_flow_result = self.execute_analytical_query(cash_flow_query, [start_date, end_date])
        if not cash_flow_result.empty:
            kpis['cash_flow'] = {
                'cash_inflow': float(cash_flow_result.iloc[0]['cash_inflow'] or 0),
                'cash_outflow': float(cash_flow_result.iloc[0]['cash_outflow'] or 0),
                'net_cash_flow': float((cash_flow_result.iloc[0]['cash_inflow'] or 0) - (cash_flow_result.iloc[0]['cash_outflow'] or 0)),
                'transaction_volume': int(cash_flow_result.iloc[0]['total_transactions'] or 0)
            }

        return kpis

    def get_database_stats(self) -> Dict[str, Any]:
        """Get database statistics and health metrics."""
        stats = {}

        with self.get_connection() as conn:
            # Table row counts
            tables = ['dim_time', 'dim_account', 'dim_counterparty', 'dim_category', 'dim_currency',
                     'fact_transactions', 'fact_account_balances', 'fact_budgets']

            for table in tables:
                try:
                    result = conn.execute(f"SELECT COUNT(*) as count FROM {table}").fetchone()
                    stats[f'{table}_rows'] = result[0] if result else 0
                except Exception as e:
                    stats[f'{table}_rows'] = f"Error: {str(e)}"

            # Database size
            try:
                result = conn.execute("PRAGMA database_size;").fetchone()
                stats['database_size_bytes'] = result[0] if result else 0
            except Exception:
                stats['database_size_bytes'] = "Unknown"

        stats['database_path'] = self.db_path
        stats['last_updated'] = datetime.now().isoformat()

        return stats


# Global DuckDB manager instance
duckdb_manager = DuckDBManager()