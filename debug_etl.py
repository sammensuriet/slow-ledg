#!/usr/bin/env python3
"""
Debug script to initialize DuckDB schema and test ETL pipeline
"""

import duckdb
import pandas as pd
from datetime import date, timedelta
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def initialize_schema():
    """Initialize DuckDB schema manually"""
    print("=== Initializing DuckDB Schema ===")

    conn = duckdb.connect('./tmp/slow-ledg/data/warehouse.duckdb')

    # Enable extensions
    conn.execute("INSTALL httpfs;")
    conn.execute("LOAD httpfs;")

    print("Creating dimension tables...")

    # Create dim_time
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
    print("✅ dim_time created")

    # Create dim_account
    conn.execute("""
        CREATE TABLE IF NOT EXISTS dim_account (
            account_key INTEGER PRIMARY KEY,
            account_id VARCHAR(100) UNIQUE,
            account_name VARCHAR(255),
            account_type VARCHAR(50),
            account_category VARCHAR(100),
            account_subcategory VARCHAR(100),
            parent_account_id VARCHAR(100),
            currency VARCHAR(3) DEFAULT 'USD',
            is_active BOOLEAN DEFAULT TRUE,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
    """)
    print("✅ dim_account created")

    # Create dim_counterparty
    conn.execute("""
        CREATE TABLE IF NOT EXISTS dim_counterparty (
            counterparty_key INTEGER PRIMARY KEY,
            counterparty_id VARCHAR(100) UNIQUE,
            counterparty_name VARCHAR(255),
            counterparty_type VARCHAR(50),
            industry VARCHAR(100),
            country VARCHAR(3),
            tax_id VARCHAR(50),
            is_active BOOLEAN DEFAULT TRUE,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
    """)
    print("✅ dim_counterparty created")

    # Create dim_category
    conn.execute("""
        CREATE TABLE IF NOT EXISTS dim_category (
            category_key INTEGER PRIMARY KEY,
            category_id VARCHAR(100) UNIQUE,
            category_name VARCHAR(255),
            category_type VARCHAR(50),
            parent_category_id VARCHAR(100),
            level INTEGER,
            is_tax_deductible BOOLEAN DEFAULT FALSE,
            budget_category BOOLEAN DEFAULT FALSE,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
    """)
    print("✅ dim_category created")

    # Create dim_currency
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
    print("✅ dim_currency created")

    # Create fact_transactions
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
            transaction_type VARCHAR(50),
            amount_original DECIMAL(15,2),
            amount_base DECIMAL(15,2),
            exchange_rate DECIMAL(10,6),
            reference_number VARCHAR(100),
            tags TEXT,
            metadata TEXT,
            source_system VARCHAR(50) DEFAULT 'manual',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (time_key) REFERENCES dim_time(time_key),
            FOREIGN KEY (account_key) REFERENCES dim_account(account_key),
            FOREIGN KEY (counterparty_key) REFERENCES dim_counterparty(counterparty_key),
            FOREIGN KEY (category_key) REFERENCES dim_category(category_key),
            FOREIGN KEY (currency_key) REFERENCES dim_currency(currency_key)
        );
    """)
    print("✅ fact_transactions created")

    # Create fact_account_balances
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
    print("✅ fact_account_balances created")

    # Create fact_budgets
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
    print("✅ fact_budgets created")

    # Create indexes
    print("Creating indexes...")
    indexes = [
        "CREATE INDEX IF NOT EXISTS idx_fact_transactions_time_key ON fact_transactions(time_key);",
        "CREATE INDEX IF NOT EXISTS idx_fact_transactions_account_key ON fact_transactions(account_key);",
        "CREATE INDEX IF NOT EXISTS idx_fact_transactions_category_key ON fact_transactions(category_key);",
        "CREATE INDEX IF NOT EXISTS idx_fact_account_balances_time_key ON fact_account_balances(time_key);",
        "CREATE INDEX IF NOT EXISTS idx_fact_account_balances_account_key ON fact_account_balances(account_key);"
    ]

    for index_sql in indexes:
        try:
            conn.execute(index_sql)
        except Exception as e:
            logger.warning(f"Failed to create index: {e}")

    print("✅ Indexes created")

    conn.close()
    print("=== Schema Initialization Complete ===")

def populate_test_data():
    """Populate test data with simple approach"""
    print("\n=== Populating Test Data ===")

    conn = duckdb.connect('./tmp/slow-ledg/data/warehouse.duckdb')

    # Populate time dimension
    print("Populating time dimension...")
    start_date = date.today() - timedelta(days=90)
    end_date = date.today() + timedelta(days=30)

    time_records = []
    current_date = start_date
    while current_date <= end_date:
        time_records.append({
            'time_key': current_date,
            'day_of_week': current_date.weekday() + 1,
            'day_of_month': current_date.day,
            'day_of_year': current_date.timetuple().tm_yday,
            'week_of_year': current_date.isocalendar()[1],
            'month': current_date.month,
            'quarter': ((current_date.month - 1) // 3) + 1,
            'year': current_date.year,
            'is_weekend': current_date.weekday() >= 5,
            'is_holiday': False,
            'season': 'Q1' if current_date.month <= 3 else 'Q2' if current_date.month <= 6 else 'Q3' if current_date.month <= 9 else 'Q4',
            'fiscal_year': current_date.year,
            'fiscal_quarter': ((current_date.month - 1) // 3) + 1,
            'fiscal_month': current_date.month,
            'created_at': pd.Timestamp.now()  # Add the missing created_at column
        })
        current_date += timedelta(days=1)

    if time_records:
        df = pd.DataFrame(time_records)
        conn.execute("INSERT INTO dim_time SELECT * FROM df;")
        print(f"✅ Inserted {len(time_records)} time records")

    # Populate accounts
    print("Populating accounts...")
    accounts = [
        {'account_key': 1, 'account_id': 'assets_cash', 'account_name': 'Assets:Cash', 'account_type': 'Asset', 'account_category': 'Assets', 'account_subcategory': 'Cash', 'parent_account_id': None, 'currency': 'USD', 'is_active': True, 'created_at': pd.Timestamp.now(), 'updated_at': pd.Timestamp.now()},
        {'account_key': 2, 'account_id': 'assets_bank', 'account_name': 'Assets:Bank:Checking', 'account_type': 'Asset', 'account_category': 'Assets', 'account_subcategory': 'Bank:Checking', 'parent_account_id': 'assets_cash', 'currency': 'USD', 'is_active': True, 'created_at': pd.Timestamp.now(), 'updated_at': pd.Timestamp.now()},
        {'account_key': 3, 'account_id': 'revenue_sales', 'account_name': 'Revenue:Sales', 'account_type': 'Revenue', 'account_category': 'Revenue', 'account_subcategory': 'Sales', 'parent_account_id': None, 'currency': 'USD', 'is_active': True, 'created_at': pd.Timestamp.now(), 'updated_at': pd.Timestamp.now()},
        {'account_key': 4, 'account_id': 'expenses_operations', 'account_name': 'Expenses:Operations', 'account_type': 'Expense', 'account_category': 'Expenses', 'account_subcategory': 'Operations', 'parent_account_id': None, 'currency': 'USD', 'is_active': True, 'created_at': pd.Timestamp.now(), 'updated_at': pd.Timestamp.now()},
        {'account_key': 5, 'account_id': 'liabilities_payables', 'account_name': 'Liabilities:Accounts Payable', 'account_type': 'Liability', 'account_category': 'Liabilities', 'account_subcategory': 'Accounts Payable', 'parent_account_id': None, 'currency': 'USD', 'is_active': True, 'created_at': pd.Timestamp.now(), 'updated_at': pd.Timestamp.now()}
    ]

    df = pd.DataFrame(accounts)
    conn.execute("INSERT INTO dim_account SELECT * FROM df;")
    print(f"✅ Inserted {len(accounts)} accounts")

    # Populate currencies
    print("Populating currencies...")
    currencies = [
        {'currency_key': 1, 'currency_code': 'USD', 'currency_name': 'US Dollar', 'symbol': '$', 'is_base_currency': True, 'created_at': pd.Timestamp.now()},
        {'currency_key': 2, 'currency_code': 'EUR', 'currency_name': 'Euro', 'symbol': '€', 'is_base_currency': False, 'created_at': pd.Timestamp.now()}
    ]

    df = pd.DataFrame(currencies)
    conn.execute("INSERT INTO dim_currency SELECT * FROM df;")
    print(f"✅ Inserted {len(currencies)} currencies")

    # Populate categories
    print("Populating categories...")
    categories = [
        {'category_key': 1, 'category_id': 'income', 'category_name': 'Income', 'category_type': 'Income', 'parent_category_id': None, 'level': 1, 'is_tax_deductible': False, 'budget_category': True, 'created_at': pd.Timestamp.now(), 'updated_at': pd.Timestamp.now()},
        {'category_key': 2, 'category_id': 'expenses', 'category_name': 'Expenses', 'category_type': 'Expense', 'parent_category_id': None, 'level': 1, 'is_tax_deductible': True, 'budget_category': True, 'created_at': pd.Timestamp.now(), 'updated_at': pd.Timestamp.now()},
        {'category_key': 3, 'category_id': 'transfers', 'category_name': 'Transfers', 'category_type': 'Transfer', 'parent_category_id': None, 'level': 1, 'is_tax_deductible': False, 'budget_category': False, 'created_at': pd.Timestamp.now(), 'updated_at': pd.Timestamp.now()}
    ]

    df = pd.DataFrame(categories)
    conn.execute("INSERT INTO dim_category SELECT * FROM df;")
    print(f"✅ Inserted {len(categories)} categories")

    # Populate counterparties
    print("Populating counterparties...")
    counterparties = [
        {'counterparty_key': 1, 'counterparty_id': 'customer_1', 'counterparty_name': 'Sample Customer', 'counterparty_type': 'Customer', 'industry': 'Technology', 'country': 'US', 'tax_id': None, 'is_active': True, 'created_at': pd.Timestamp.now(), 'updated_at': pd.Timestamp.now()},
        {'counterparty_key': 2, 'counterparty_id': 'supplier_1', 'counterparty_name': 'Sample Supplier', 'counterparty_type': 'Supplier', 'industry': 'Services', 'country': 'US', 'tax_id': None, 'is_active': True, 'created_at': pd.Timestamp.now(), 'updated_at': pd.Timestamp.now()}
    ]

    df = pd.DataFrame(counterparties)
    conn.execute("INSERT INTO dim_counterparty SELECT * FROM df;")
    print(f"✅ Inserted {len(counterparties)} counterparties")

    # Populate sample transactions
    print("Populating sample transactions...")
    transactions = []
    transaction_id = 1

    for i in range(30):  # 30 sample transactions
        current_date = date.today() - timedelta(days=i)

        # Mix of different transaction types
        if i % 3 == 0:  # Revenue
            transactions.append({
                'transaction_key': transaction_id,
                'transaction_id': f'tx_{transaction_id}',
                'time_key': current_date,
                'account_key': 3,  # Revenue:Sales
                'counterparty_key': 1,  # Customer
                'category_key': 1,  # Income
                'currency_key': 1,  # USD
                'description': f'Sale #{i+1}',
                'transaction_type': 'Credit',
                'amount_original': 1000.0 + (i * 100),
                'amount_base': 1000.0 + (i * 100),
                'exchange_rate': 1.0,
                'reference_number': f'INV-{current_date.strftime("%Y%m%d")}-{i+1}',
                'tags': 'revenue,sales',
                'metadata': '{"source": "sample_data"}',
                'source_system': 'sample',
                'created_at': pd.Timestamp.now(),
                'updated_at': pd.Timestamp.now()
            })
        elif i % 3 == 1:  # Expense
            transactions.append({
                'transaction_key': transaction_id,
                'transaction_id': f'tx_{transaction_id}',
                'time_key': current_date,
                'account_key': 4,  # Expenses:Operations
                'counterparty_key': 2,  # Supplier
                'category_key': 2,  # Expenses
                'currency_key': 1,  # USD
                'description': f'Expense #{i+1}',
                'transaction_type': 'Debit',
                'amount_original': 500.0 + (i * 50),
                'amount_base': 500.0 + (i * 50),
                'exchange_rate': 1.0,
                'reference_number': f'EXP-{current_date.strftime("%Y%m%d")}-{i+1}',
                'tags': 'expense,operations',
                'metadata': '{"source": "sample_data"}',
                'source_system': 'sample',
                'created_at': pd.Timestamp.now(),
                'updated_at': pd.Timestamp.now()
            })
        else:  # Transfer
            transactions.append({
                'transaction_key': transaction_id,
                'transaction_id': f'tx_{transaction_id}',
                'time_key': current_date,
                'account_key': 2,  # Assets:Bank:Checking
                'counterparty_key': 1,  # Self
                'category_key': 3,  # Transfers
                'currency_key': 1,  # USD
                'description': f'Transfer #{i+1}',
                'transaction_type': 'Debit' if i % 2 == 0 else 'Credit',
                'amount_original': 200.0,
                'amount_base': 200.0,
                'exchange_rate': 1.0,
                'reference_number': f'TRF-{current_date.strftime("%Y%m%d")}-{i+1}',
                'tags': 'transfer',
                'metadata': '{"source": "sample_data"}',
                'source_system': 'sample',
                'created_at': pd.Timestamp.now(),
                'updated_at': pd.Timestamp.now()
            })

        transaction_id += 1

    if transactions:
        df = pd.DataFrame(transactions)
        conn.execute("INSERT INTO fact_transactions SELECT * FROM df;")
        print(f"✅ Inserted {len(transactions)} transactions")

    conn.close()
    print("=== Test Data Population Complete ===")

def test_warehouse():
    """Test the populated warehouse"""
    print("\n=== Testing Warehouse ===")

    conn = duckdb.connect('./tmp/slow-ledg/data/warehouse.duckdb')

    # Test table counts
    print("Table row counts:")
    tables = ['dim_time', 'dim_account', 'dim_counterparty', 'dim_category', 'dim_currency', 'fact_transactions']
    for table in tables:
        try:
            result = conn.execute(f"SELECT COUNT(*) as count FROM {table}").fetchone()
            print(f"  {table}: {result[0] if result else 0} rows")
        except Exception as e:
            print(f"  {table}: Error - {e}")

    # Test sample query
    print("\nSample query - transactions by type:")
    try:
        result = conn.execute("""
            SELECT
                ft.transaction_type,
                COUNT(*) as count,
                SUM(ft.amount_base) as total
            FROM fact_transactions ft
            GROUP BY ft.transaction_type
            ORDER BY ft.transaction_type
        """).fetchall()

        for row in result:
            print(f"  {row[0]}: {row[1]} transactions, Total: ${row[2]:,.2f}")
    except Exception as e:
        print(f"Error: {e}")

    conn.close()
    print("=== Testing Complete ===")

if __name__ == "__main__":
    try:
        initialize_schema()
        populate_test_data()
        test_warehouse()
        print("\n🎯 ETL Debug Script Completed Successfully!")
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()