"""
ETL Pipeline for extracting ledger-cli data and loading into DuckDB analytical warehouse
"""

import logging
import re
from datetime import datetime, date, timedelta
from typing import List, Dict, Any, Optional, Tuple
import pandas as pd
from pathlib import Path

from app.core.ledger import ledger
from app.core.duckdb_manager import duckdb_manager
from app.core.config import settings

logger = logging.getLogger(__name__)


class ETLPipeline:
    """Extract, Transform, Load pipeline for financial data."""

    def __init__(self):
        self.ledger_client = ledger
        self.duckdb = duckdb_manager
        self.sync_status = {}

    async def run_full_sync(self, start_date: Optional[date] = None, end_date: Optional[date] = None) -> Dict[str, Any]:
        """Run complete ETL pipeline synchronization."""
        logger.info("Starting full ETL synchronization")

        sync_start = datetime.now()
        results = {
            'start_time': sync_start.isoformat(),
            'status': 'running',
            'steps_completed': [],
            'errors': [],
            'records_processed': 0
        }

        try:
            # Step 1: Initialize DuckDB schema
            self.duckdb.initialize_analytical_schema()
            results['steps_completed'].append('Schema initialization')

            # Step 2: Populate time dimension
            if not start_date:
                start_date = date.today() - timedelta(days=365*2)  # 2 years ago
            if not end_date:
                end_date = date.today() + timedelta(days=365)  # 1 year in future

            self.duckdb.populate_time_dimension(start_date, end_date)
            results['steps_completed'].append('Time dimension population')

            # Step 3: Extract and load dimensions
            await self._extract_and_load_dimensions()
            results['steps_completed'].append('Dimension extraction and loading')

            # Step 4: Extract and load transactions (fact table)
            transaction_count = await self._extract_and_load_transactions(start_date, end_date)
            results['records_processed'] = transaction_count
            results['steps_completed'].append('Transaction extraction and loading')

            # Step 5: Calculate and store account balances
            await self._calculate_account_balances(start_date, end_date)
            results['steps_completed'].append('Account balance calculation')

            # Step 6: Update materialized views and optimizations
            await self._update_analytical_views()
            results['steps_completed'].append('Analytical view updates')

            results['status'] = 'completed'
            results['end_time'] = datetime.now().isoformat()
            results['duration_seconds'] = (datetime.now() - sync_start).total_seconds()

            logger.info(f"ETL synchronization completed successfully in {results['duration_seconds']:.2f}s")
            return results

        except Exception as e:
            results['status'] = 'failed'
            results['errors'].append(str(e))
            results['end_time'] = datetime.now().isoformat()
            logger.error(f"ETL synchronization failed: {str(e)}")
            raise

    async def _extract_and_load_dimensions(self):
        """Extract and load dimension tables from ledger data."""
        logger.info("Extracting and loading dimension data")

        # Extract accounts
        accounts = await self.ledger.get_accounts()
        await self._load_account_dimension(accounts)

        # Extract categories (if available)
        # Note: ledger-cli doesn't have explicit categories, so we'll derive from payees/descriptions
        categories = await self._derive_categories_from_transactions()
        await self._load_category_dimension(categories)

        # Load default currencies
        await self._load_currency_dimension()

        # Load counterparties (derived from payees)
        counterparties = await self._derive_counterparties_from_transactions()
        await self._load_counterparty_dimension(counterparties)

    async def _load_account_dimension(self, accounts: List[str]) -> int:
        """Load account dimension table."""
        logger.info(f"Loading {len(accounts)} accounts into dimension table")

        account_records = []
        for i, account_name in enumerate(accounts):
            # Determine account type from name
            account_type = self._classify_account_type(account_name)
            account_category = self._extract_account_category(account_name)

            # Generate account hierarchy
            parent_account = self._extract_parent_account(account_name)

            account_records.append({
                'account_key': i + 1,
                'account_id': account_name.replace(':', '_'),  # Replace colons for ID
                'account_name': account_name,
                'account_type': account_type,
                'account_category': account_category,
                'account_subcategory': self._extract_subcategory(account_name),
                'parent_account_id': parent_account.replace(':', '_') if parent_account else None,
                'currency': 'USD',  # Default currency
                'is_active': True
            })

        if account_records:
            df = pd.DataFrame(account_records)
            with self.duckdb.get_connection() as conn:
                conn.execute("INSERT OR REPLACE INTO dim_account SELECT * FROM df;")

        return len(account_records)

    async def _load_category_dimension(self, categories: List[Dict]) -> int:
        """Load category dimension table."""
        logger.info(f"Loading {len(categories)} categories into dimension table")

        if not categories:
            # Create default categories
            categories = [
                {'category_id': 'income', 'category_name': 'Income', 'category_type': 'Income', 'level': 1},
                {'category_id': 'expenses', 'category_name': 'Expenses', 'category_type': 'Expense', 'level': 1},
                {'category_id': 'transfers', 'category_name': 'Transfers', 'category_type': 'Transfer', 'level': 1},
            ]

        category_records = []
        for i, category in enumerate(categories):
            category_records.append({
                'category_key': i + 1,
                'category_id': category['category_id'],
                'category_name': category['category_name'],
                'category_type': category['category_type'],
                'parent_category_id': category.get('parent_category_id'),
                'level': category.get('level', 1),
                'is_tax_deductible': category.get('category_type') == 'Expense',
                'budget_category': category.get('budget_category', False)
            })

        if category_records:
            df = pd.DataFrame(category_records)
            with self.duckdb.get_connection() as conn:
                conn.execute("INSERT OR REPLACE INTO dim_category SELECT * FROM df;")

        return len(category_records)

    async def _load_currency_dimension(self):
        """Load currency dimension table."""
        logger.info("Loading currency dimension table")

        currencies = [
            {'currency_key': 1, 'currency_code': 'USD', 'currency_name': 'US Dollar', 'symbol': '$', 'is_base_currency': True},
            {'currency_key': 2, 'currency_code': 'EUR', 'currency_name': 'Euro', 'symbol': '€', 'is_base_currency': False},
            {'currency_key': 3, 'currency_code': 'GBP', 'currency_name': 'British Pound', 'symbol': '£', 'is_base_currency': False},
            {'currency_key': 4, 'currency_code': 'JPY', 'currency_name': 'Japanese Yen', 'symbol': '¥', 'is_base_currency': False},
            {'currency_key': 5, 'currency_code': 'CAD', 'currency_name': 'Canadian Dollar', 'symbol': 'C$', 'is_base_currency': False},
            {'currency_key': 6, 'currency_code': 'AUD', 'currency_name': 'Australian Dollar', 'symbol': 'A$', 'is_base_currency': False},
        ]

        df = pd.DataFrame(currencies)
        with self.duckdb.get_connection() as conn:
            conn.execute("INSERT OR REPLACE INTO dim_currency SELECT * FROM df;")

        logger.info(f"Loaded {len(currencies)} currencies")

    async def _load_counterparty_dimension(self, counterparties: List[str]) -> int:
        """Load counterparty dimension table."""
        logger.info(f"Loading {len(counterparties)} counterparties into dimension table")

        counterparty_records = []
        for i, counterparty_name in enumerate(counterparties):
            counterparty_type = self._classify_counterparty_type(counterparty_name)

            counterparty_records.append({
                'counterparty_key': i + 1,
                'counterparty_id': f"cp_{i + 1}",
                'counterparty_name': counterparty_name,
                'counterparty_type': counterparty_type,
                'industry': 'Unknown',
                'country': 'Unknown',
                'is_active': True
            })

        if counterparty_records:
            df = pd.DataFrame(counterparty_records)
            with self.duckdb.get_connection() as conn:
                conn.execute("INSERT OR REPLACE INTO dim_counterparty SELECT * FROM df;")

        return len(counterparty_records)

    async def _extract_and_load_transactions(self, start_date: date, end_date: date) -> int:
        """Extract transactions from ledger and load into fact table."""
        logger.info(f"Extracting transactions from {start_date} to {end_date}")

        try:
            # Get transactions from ledger-cli
            transactions = await self.ledger.get_transactions(start_date=start_date, end_date=end_date)
            logger.info(f"Retrieved {len(transactions)} transactions from ledger")

            if not transactions:
                logger.warning("No transactions retrieved from ledger-cli")
                return 0

            # Transform transactions for analytical schema
            transaction_records = await self._transform_transactions(transactions)
            logger.info(f"Transformed {len(transaction_records)} transaction records")

            # Load into DuckDB fact table
            if transaction_records:
                df = pd.DataFrame(transaction_records)
                with self.duckdb.get_connection() as conn:
                    conn.execute("INSERT OR REPLACE INTO fact_transactions SELECT * FROM df;")

            return len(transaction_records)

        except Exception as e:
            logger.error(f"Failed to extract/load transactions: {str(e)}")
            raise

    async def _transform_transactions(self, transactions: List[Dict]) -> List[Dict]:
        """Transform ledger transactions into analytical fact table format."""
        transformed = []

        # Get dimension mappings
        account_mapping = await self._get_account_mapping()
        category_mapping = await self._get_category_mapping()
        counterparty_mapping = await self._get_counterparty_mapping()
        currency_mapping = await self._get_currency_mapping()

        for tx in transactions:
            try:
                # Parse transaction data
                transaction_date = self._parse_transaction_date(tx.get('date', ''))
                if not transaction_date:
                    continue

                # Extract amount and type
                amount_data = self._parse_transaction_amount(tx.get('amount', ''))
                if not amount_data:
                    continue

                # Get dimension keys
                account_key = account_mapping.get(tx.get('account', ''), 1)
                category_key = self._get_category_for_transaction(tx, category_mapping)
                counterparty_key = counterparty_mapping.get(tx.get('payee', 'Unknown'), 1)
                currency_key = currency_mapping.get(tx.get('currency', 'USD'), 1)

                # Extract tags and metadata
                tags = self._extract_tags(tx.get('description', ''))
                metadata = {
                    'original_transaction': tx,
                    'source': 'ledger-cli',
                    'extraction_timestamp': datetime.now().isoformat()
                }

                transformed.append({
                    'transaction_key': len(transformed) + 1,
                    'transaction_id': tx.get('id', f"tx_{len(transformed) + 1}"),
                    'time_key': transaction_date,
                    'account_key': account_key,
                    'counterparty_key': counterparty_key,
                    'category_key': category_key,
                    'currency_key': currency_key,
                    'description': tx.get('description', ''),
                    'transaction_type': amount_data['type'],  # 'Credit' or 'Debit'
                    'amount_original': amount_data['amount'],
                    'amount_base': amount_data['amount'],  # TODO: Apply currency conversion
                    'exchange_rate': 1.0,  # TODO: Get actual exchange rate
                    'reference_number': tx.get('reference', ''),
                    'tags': tags,
                    'metadata': str(metadata),  # Convert to string for DuckDB
                    'source_system': 'ledger-cli'
                })

            except Exception as e:
                logger.warning(f"Failed to transform transaction {tx.get('id', 'unknown')}: {str(e)}")
                continue

        return transformed

    async def _calculate_account_balances(self, start_date: date, end_date: date):
        """Calculate and store account balances for the period."""
        logger.info("Calculating account balances")

        balance_query = """
            INSERT OR REPLACE INTO fact_account_balances
            SELECT
                ROW_NUMBER() OVER (ORDER BY time_key, account_key) as balance_key,
                time_key,
                account_key,
                COALESCE(opening_balance, 0) as opening_balance,
                COALESCE(closing_balance, 0) as closing_balance,
                COALESCE(net_change, 0) as net_change,
                COALESCE(debit_total, 0) as debit_total,
                COALESCE(credit_total, 0) as credit_total,
                COALESCE(transaction_count, 0) as transaction_count,
                1 as currency_key,  -- TODO: Get actual currency key
                CURRENT_TIMESTAMP as created_at
            FROM (
                SELECT
                    dt.time_key,
                    da.account_key,
                    LAG(ft.amount_base, 0) OVER (PARTITION BY da.account_key ORDER BY dt.time_key) as opening_balance,
                    SUM(ft.amount_base) OVER (PARTITION BY da.account_key ORDER BY dt.time_key ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) as closing_balance,
                    COALESCE(SUM(CASE WHEN ft.transaction_type = 'Debit' THEN ft.amount_base ELSE 0 END), 0) as net_change,
                    COALESCE(SUM(CASE WHEN ft.transaction_type = 'Debit' THEN ft.amount_base ELSE 0 END), 0) as debit_total,
                    COALESCE(SUM(CASE WHEN ft.transaction_type = 'Credit' THEN ft.amount_base ELSE 0 END), 0) as credit_total,
                    COUNT(ft.transaction_key) as transaction_count
                FROM dim_time dt
                CROSS JOIN dim_account da
                LEFT JOIN fact_transactions ft ON dt.time_key = ft.time_key AND da.account_key = ft.account_key
                WHERE dt.time_key BETWEEN ? AND ?
                AND da.is_active = TRUE
                GROUP BY dt.time_key, da.account_key
            ) balances;
        """

        with self.duckdb.get_connection() as conn:
            conn.execute(balance_query, [start_date, end_date])

        logger.info("Account balances calculated successfully")

    async def _update_analytical_views(self):
        """Update materialized views and perform optimizations."""
        logger.info("Updating analytical views and performing optimizations")

        with self.duckdb.get_connection() as conn:
            # Update statistics for better query performance
            conn.execute("ANALYZE;")

            # Optimize table storage
            tables = ['fact_transactions', 'fact_account_balances', 'fact_budgets',
                     'dim_account', 'dim_time', 'dim_category', 'dim_counterparty']

            for table in tables:
                try:
                    conn.execute(f"PRAGMA optimize('{table}');")
                except Exception as e:
                    logger.warning(f"Failed to optimize table {table}: {str(e)}")

        logger.info("Analytical views updated successfully")

    def _classify_account_type(self, account_name: str) -> str:
        """Classify account type based on name patterns."""
        account_lower = account_name.lower()

        if any(keyword in account_lower for keyword in ['asset', 'cash', 'bank', 'accounts receivable', 'inventory']):
            return 'Asset'
        elif any(keyword in account_lower for keyword in ['liability', 'accounts payable', 'loan', 'debt']):
            return 'Liability'
        elif any(keyword in account_lower for keyword in ['equity', 'capital', 'retained']):
            return 'Equity'
        elif any(keyword in account_lower for keyword in ['revenue', 'income', 'sales']):
            return 'Revenue'
        elif any(keyword in account_lower for keyword in ['expense', 'cost']):
            return 'Expense'
        else:
            return 'Asset'  # Default classification

    def _extract_account_category(self, account_name: str) -> str:
        """Extract account category from account name."""
        # Extract the top-level category (before first colon)
        parts = account_name.split(':')
        return parts[0] if parts else 'Uncategorized'

    def _extract_subcategory(self, account_name: str) -> str:
        """Extract subcategory from account name."""
        parts = account_name.split(':')
        return parts[-1] if len(parts) > 1 else ''

    def _extract_parent_account(self, account_name: str) -> Optional[str]:
        """Extract parent account from account name."""
        parts = account_name.split(':')
        return ':'.join(parts[:-1]) if len(parts) > 1 else None

    def _classify_counterparty_type(self, counterparty_name: str) -> str:
        """Classify counterparty type based on name patterns."""
        name_lower = counterparty_name.lower()

        if any(keyword in name_lower for keyword in ['salary', 'payroll', 'wage']):
            return 'Employee'
        elif any(keyword in name_lower for keyword in ['rent', 'utility', 'supplier', 'vendor']):
            return 'Supplier'
        elif any(keyword in name_lower for keyword in ['customer', 'client', 'sales']):
            return 'Customer'
        elif any(keyword in name_lower for keyword in ['bank', 'transfer']):
            return 'Bank'
        elif any(keyword in name_lower for keyword in ['tax', 'government']):
            return 'Government'
        else:
            return 'Other'

    def _parse_transaction_date(self, date_str: str) -> Optional[date]:
        """Parse transaction date from various formats."""
        if not date_str:
            return None

        try:
            # Try common date formats
            for fmt in ['%Y-%m-%d', '%Y/%m/%d', '%d/%m/%Y', '%m/%d/%Y']:
                try:
                    return datetime.strptime(date_str.split(' ')[0], fmt).date()
                except ValueError:
                    continue

            # Fallback to ledger format parsing
            return datetime.fromisoformat(date_str.split(' ')[0]).date()
        except Exception:
            logger.warning(f"Could not parse date: {date_str}")
            return None

    def _parse_transaction_amount(self, amount_str: str) -> Optional[Dict]:
        """Parse transaction amount and determine type."""
        if not amount_str:
            return None

        try:
            # Remove currency symbols and extract numeric value
            clean_amount = re.sub(r'[^\d.-]', '', amount_str)
            amount = float(clean_amount)

            # Determine transaction type (this would need more sophisticated logic)
            # For now, assume positive amounts are debits, negative are credits
            transaction_type = 'Debit' if amount >= 0 else 'Credit'

            return {
                'amount': abs(amount),
                'type': transaction_type
            }
        except Exception as e:
            logger.warning(f"Could not parse amount: {amount_str} - {str(e)}")
            return None

    def _extract_tags(self, description: str) -> List[str]:
        """Extract tags from transaction description."""
        if not description:
            return []

        # Simple tag extraction - look for hashtags or keywords
        tags = []

        # Extract hashtags
        hashtags = re.findall(r'#(\w+)', description)
        tags.extend(hashtags)

        # Extract common keywords as tags
        keywords = ['recurring', 'business', 'personal', 'tax', 'urgent']
        for keyword in keywords:
            if keyword.lower() in description.lower():
                tags.append(keyword)

        return tags

    async def _derive_categories_from_transactions(self) -> List[Dict]:
        """Derive categories from existing transaction patterns."""
        # This would analyze transaction descriptions and payees to create meaningful categories
        # For now, return basic categories
        return [
            {'category_id': 'income', 'category_name': 'Income', 'category_type': 'Income', 'level': 1},
            {'category_id': 'expenses', 'category_name': 'Expenses', 'category_type': 'Expense', 'level': 1},
            {'category_id': 'business_income', 'category_name': 'Business Income', 'category_type': 'Income', 'level': 2, 'parent_category_id': 'income'},
            {'category_id': 'personal_income', 'category_name': 'Personal Income', 'category_type': 'Income', 'level': 2, 'parent_category_id': 'income'},
            {'category_id': 'operating_expenses', 'category_name': 'Operating Expenses', 'category_type': 'Expense', 'level': 2, 'parent_category_id': 'expenses'},
            {'category_id': 'capital_expenses', 'category_name': 'Capital Expenses', 'category_type': 'Expense', 'level': 2, 'parent_category_id': 'expenses'},
        ]

    async def _derive_counterparties_from_transactions(self) -> List[str]:
        """Derive unique counterparties from transaction payees."""
        try:
            # Get recent transactions to extract payees
            transactions = await self.ledger.get_transactions(limit=1000)
            payees = set()

            for tx in transactions:
                payee = tx.get('payee')
                if payee and payee.strip():
                    payees.add(payee.strip())

            # Add some default counterparties
            payees.update(['Unknown', 'Cash', 'Bank Transfer', 'Internal Transfer'])

            return sorted(list(payees))

        except Exception as e:
            logger.warning(f"Could not derive counterparties: {str(e)}")
            return ['Unknown', 'Cash', 'Bank Transfer']

    async def _get_account_mapping(self) -> Dict[str, int]:
        """Get mapping from account names to account keys."""
        try:
            with self.duckdb.get_connection() as conn:
                result = conn.execute("SELECT account_name, account_key FROM dim_account").fetchall()
                return {row[0]: row[1] for row in result}
        except Exception:
            return {}

    async def _get_category_mapping(self) -> Dict[str, int]:
        """Get mapping from category names to category keys."""
        try:
            with self.duckdb.get_connection() as conn:
                result = conn.execute("SELECT category_name, category_key FROM dim_category").fetchall()
                return {row[0]: row[1] for row in result}
        except Exception:
            return {}

    async def _get_counterparty_mapping(self) -> Dict[str, int]:
        """Get mapping from counterparty names to counterparty keys."""
        try:
            with self.duckdb.get_connection() as conn:
                result = conn.execute("SELECT counterparty_name, counterparty_key FROM dim_counterparty").fetchall()
                return {row[0]: row[1] for row in result}
        except Exception:
            return {}

    async def _get_currency_mapping(self) -> Dict[str, int]:
        """Get mapping from currency codes to currency keys."""
        try:
            with self.duckdb.get_connection() as conn:
                result = conn.execute("SELECT currency_code, currency_key FROM dim_currency").fetchall()
                return {row[0]: row[1] for row in result}
        except Exception:
            return {}

    def _get_category_for_transaction(self, transaction: Dict, category_mapping: Dict) -> int:
        """Determine appropriate category for a transaction."""
        # Simple categorization based on account type and description
        account_name = transaction.get('account', '').lower()
        description = transaction.get('description', '').lower()

        # Default category
        default_category = 2  # Assuming 'expenses' is category_key 2

        if any(keyword in account_name for keyword in ['revenue', 'income', 'sales']):
            return category_mapping.get('Income', default_category)
        elif any(keyword in description for keyword in ['salary', 'payroll']):
            return category_mapping.get('Operating Expenses', default_category)
        else:
            return default_category


# Global ETL pipeline instance
etl_pipeline = ETLPipeline()