"""
Simplified ETL Pipeline for testing DuckDB integration
"""

import logging
from datetime import datetime, date, timedelta
from typing import List, Dict, Any, Optional
import duckdb
import pandas as pd

from app.core.duckdb_manager import duckdb_manager
from app.core.config import settings

logger = logging.getLogger(__name__)


class SimpleETLPipeline:
    """Simplified ETL pipeline for initial data setup."""

    def __init__(self):
        self.duckdb = duckdb_manager

    async def initialize_test_data(self) -> Dict[str, Any]:
        """Initialize test data for DuckDB warehouse."""
        logger.info("Initializing test data for DuckDB warehouse")

        result = {
            'start_time': datetime.now().isoformat(),
            'status': 'running',
            'steps_completed': [],
            'errors': [],
            'records_processed': 0
        }

        try:
            # Step 1: Initialize schema
            self.duckdb.initialize_analytical_schema()
            result['steps_completed'].append('Schema initialization')
            logger.info("✅ Schema initialized successfully")

            # Step 2: Populate time dimension
            start_date = date.today() - timedelta(days=730)  # 2 years
            end_date = date.today() + timedelta(days=365)    # 1 year future
            self.duckdb.populate_time_dimension(start_date, end_date)
            result['steps_completed'].append('Time dimension population')
            logger.info(f"✅ Time dimension populated from {start_date} to {end_date}")

            # Step 3: Add sample accounts
            await self._add_sample_accounts()
            result['steps_completed'].append('Sample accounts added')
            logger.info("✅ Sample accounts added")

            # Step 4: Add sample currencies
            await self._add_sample_currencies()
            result['steps_completed'].append('Sample currencies added')
            logger.info("✅ Sample currencies added")

            # Step 5: Add sample transactions
            transaction_count = await self._add_sample_transactions()
            result['records_processed'] = transaction_count
            result['steps_completed'].append(f'Sample transactions added ({transaction_count} records)')
            logger.info(f"✅ Added {transaction_count} sample transactions")

            # Step 6: Update analytical views
            await self._update_views()
            result['steps_completed'].append('Analytical views updated')
            logger.info("✅ Analytical views updated")

            result['status'] = 'completed'
            result['end_time'] = datetime.now().isoformat()
            result['duration_seconds'] = (datetime.now() - datetime.fromisoformat(result['start_time'])).total_seconds()

            logger.info(f"Test data initialization completed successfully in {result['duration_seconds']:.2f}s")
            return result

        except Exception as e:
            result['status'] = 'failed'
            result['errors'].append(str(e))
            result['end_time'] = datetime.now().isoformat()
            logger.error(f"Test data initialization failed: {str(e)}")
            raise

    async def _add_sample_accounts(self):
        """Add sample account data."""
        sample_accounts = [
            {
                'account_key': 1,
                'account_id': 'assets_cash',
                'account_name': 'Assets:Cash',
                'account_type': 'Asset',
                'account_category': 'Assets',
                'account_subcategory': 'Cash',
                'parent_account_id': None,
                'currency': 'USD',
                'is_active': True
            },
            {
                'account_key': 2,
                'account_id': 'assets_bank',
                'account_name': 'Assets:Bank:Checking',
                'account_type': 'Asset',
                'account_category': 'Assets',
                'account_subcategory': 'Bank:Checking',
                'parent_account_id': 'assets_cash',
                'currency': 'USD',
                'is_active': True
            },
            {
                'account_key': 3,
                'account_id': 'revenue_sales',
                'account_name': 'Revenue:Sales',
                'account_type': 'Revenue',
                'account_category': 'Revenue',
                'account_subcategory': 'Sales',
                'parent_account_id': None,
                'currency': 'USD',
                'is_active': True
            },
            {
                'account_key': 4,
                'account_id': 'expenses_operations',
                'account_name': 'Expenses:Operations',
                'account_type': 'Expense',
                'account_category': 'Expenses',
                'account_subcategory': 'Operations',
                'parent_account_id': None,
                'currency': 'USD',
                'is_active': True
            },
            {
                'account_key': 5,
                'account_id': 'liabilities_payables',
                'account_name': 'Liabilities:Accounts Payable',
                'account_type': 'Liability',
                'account_category': 'Liabilities',
                'account_subcategory': 'Accounts Payable',
                'parent_account_id': None,
                'currency': 'USD',
                'is_active': True
            }
        ]

        df = pd.DataFrame(sample_accounts)
        with self.duckdb.get_connection() as conn:
            conn.execute("INSERT OR REPLACE INTO dim_account SELECT * FROM df;")

        return len(sample_accounts)

    async def _add_sample_currencies(self):
        """Add sample currency data."""
        sample_currencies = [
            {
                'currency_key': 1,
                'currency_code': 'USD',
                'currency_name': 'US Dollar',
                'symbol': '$',
                'is_base_currency': True
            },
            {
                'currency_key': 2,
                'currency_code': 'EUR',
                'currency_name': 'Euro',
                'symbol': '€',
                'is_base_currency': False
            }
        ]

        df = pd.DataFrame(sample_currencies)
        with self.duckdb.get_connection() as conn:
            conn.execute("INSERT OR REPLACE INTO dim_currency SELECT * FROM df;")

        return len(sample_currencies)

    async def _add_sample_transactions(self):
        """Add sample transaction data."""
        # Generate sample transactions for the last 90 days
        end_date = date.today()
        start_date = end_date - timedelta(days=90)

        transactions = []
        transaction_id = 1

        current_date = start_date
        while current_date <= end_date:
            # Generate 3-5 transactions per day
            for i in range(3):
                # Random transaction patterns
                if i % 3 == 0:  # Revenue transaction
                    transactions.append({
                        'transaction_key': transaction_id,
                        'transaction_id': f'tx_{transaction_id}',
                        'time_key': current_date,
                        'account_key': 3,  # Revenue:Sales
                        'counterparty_key': 1,  # Will be added later
                        'category_key': 1,  # Income category
                        'currency_key': 1,  # USD
                        'description': f'Sale #{i+1} on {current_date}',
                        'transaction_type': 'Credit',
                        'amount_original': 1000.0 + (i * 100),
                        'amount_base': 1000.0 + (i * 100),
                        'exchange_rate': 1.0,
                        'reference_number': f'INV-{current_date.strftime("%Y%m%d")}-{i+1}',
                        'tags': ['revenue', 'sales'],
                        'metadata': '{"source": "sample_data"}',
                        'source_system': 'sample_data'
                    })
                elif i % 3 == 1:  # Expense transaction
                    transactions.append({
                        'transaction_key': transaction_id,
                        'transaction_id': f'tx_{transaction_id}',
                        'time_key': current_date,
                        'account_key': 4,  # Expenses:Operations
                        'counterparty_key': 1,
                        'category_key': 2,  # Expense category
                        'currency_key': 1,  # USD
                        'description': f'Operating expense #{i+1} on {current_date}',
                        'transaction_type': 'Debit',
                        'amount_original': 500.0 + (i * 50),
                        'amount_base': 500.0 + (i * 50),
                        'exchange_rate': 1.0,
                        'reference_number': f'EXP-{current_date.strftime("%Y%m%d")}-{i+1}',
                        'tags': ['expense', 'operations'],
                        'metadata': '{"source": "sample_data"}',
                        'source_system': 'sample_data'
                    })
                else:  # Bank transfer
                    transactions.append({
                        'transaction_key': transaction_id,
                        'transaction_id': f'tx_{transaction_id}',
                        'time_key': current_date,
                        'account_key': 2,  # Assets:Bank:Checking
                        'counterparty_key': 1,
                        'category_key': 3,  # Transfer category
                        'currency_key': 1,  # USD
                        'description': f'Transfer #{i+1} on {current_date}',
                        'transaction_type': 'Debit' if i % 2 == 0 else 'Credit',
                        'amount_original': 200.0,
                        'amount_base': 200.0,
                        'exchange_rate': 1.0,
                        'reference_number': f'TRF-{current_date.strftime("%Y%m%d")}-{i+1}',
                        'tags': ['transfer', 'bank'],
                        'metadata': '{"source": "sample_data"}',
                        'source_system': 'sample_data'
                    })

                transaction_id += 1

            current_date += timedelta(days=1)

        # Add sample counterparties
        await self._add_sample_counterparties()

        # Insert transactions
        if transactions:
            df = pd.DataFrame(transactions)
            with self.duckdb.get_connection() as conn:
                conn.execute("INSERT OR REPLACE INTO fact_transactions SELECT * FROM df;")

        return len(transactions)

    async def _add_sample_counterparties(self):
        """Add sample counterparty data."""
        sample_counterparties = [
            {
                'counterparty_key': 1,
                'counterparty_id': 'customer_1',
                'counterparty_name': 'Sample Customer',
                'counterparty_type': 'Customer',
                'industry': 'Technology',
                'country': 'US',
                'is_active': True
            },
            {
                'counterparty_key': 2,
                'counterparty_id': 'supplier_1',
                'counterparty_name': 'Sample Supplier',
                'counterparty_type': 'Supplier',
                'industry': 'Services',
                'country': 'US',
                'is_active': True
            }
        ]

        df = pd.DataFrame(sample_counterparties)
        with self.duckdb.get_connection() as conn:
            conn.execute("INSERT OR REPLACE INTO dim_counterparty SELECT * FROM df;")

        # Add sample categories
        sample_categories = [
            {
                'category_key': 1,
                'category_id': 'income',
                'category_name': 'Income',
                'category_type': 'Income',
                'parent_category_id': None,
                'level': 1,
                'is_tax_deductible': False,
                'budget_category': True
            },
            {
                'category_key': 2,
                'category_id': 'expenses',
                'category_name': 'Expenses',
                'category_type': 'Expense',
                'parent_category_id': None,
                'level': 1,
                'is_tax_deductible': True,
                'budget_category': True
            },
            {
                'category_key': 3,
                'category_id': 'transfers',
                'category_name': 'Transfers',
                'category_type': 'Transfer',
                'parent_category_id': None,
                'level': 1,
                'is_tax_deductible': False,
                'budget_category': False
            }
        ]

        df = pd.DataFrame(sample_categories)
        with self.duckdb.get_connection() as conn:
            conn.execute("INSERT OR REPLACE INTO dim_category SELECT * FROM df;")

        return len(sample_counterparties) + len(sample_categories)

    async def _update_views(self):
        """Update analytical views and optimize performance."""
        with self.duckdb.get_connection() as conn:
            try:
                # Update statistics
                conn.execute("ANALYZE;")

                # Optimize tables
                tables = ['dim_time', 'dim_account', 'dim_counterparty', 'dim_category',
                         'dim_currency', 'fact_transactions']

                for table in tables:
                    try:
                        conn.execute(f"PRAGMA optimize('{table}');")
                    except Exception as e:
                        logger.warning(f"Failed to optimize table {table}: {str(e)}")

            except Exception as e:
                logger.warning(f"Failed to update views: {str(e)}")


# Global simple ETL pipeline instance
simple_etl_pipeline = SimpleETLPipeline()