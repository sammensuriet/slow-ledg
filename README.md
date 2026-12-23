# slow-ledg

A minimal FastAPI wrapper around ledger-cli providing comprehensive accounting functionality through external process execution.

## Overview

slow-ledg is an open-source proof-of-concept that exposes ledger-cli's powerful double-entry bookkeeping capabilities via a clean REST API. It serves as the foundation for commercial accounting intelligence solutions.

## Features

### Core Accounting
- **Transaction Management**: Full CRUD operations for double-entry bookkeeping
- **Chart of Accounts**: Account hierarchy and categorization
- **Cash & Accrual Methods**: Support for both accounting methodologies
- **Balance Validation**: Automated double-entry validation

### Advanced Functionality
- **Asset Management**: Fixed asset tracking with depreciation
- **Multi-Currency**: Multiple currency support with exchange rates
- **Inventory Management**: Stock tracking with costing methods (FIFO, LIFO, Average)
- **Financial Reporting**: Balance sheets, income statements, cash flow

### Technical Features
- **FastAPI Framework**: Modern async Python web framework
- **Auto-documentation**: OpenAPI/Swagger documentation included
- **GDPR Compliance**: Data protection and privacy features
- **Process Isolation**: Safe ledger-cli external process execution

## Architecture

```
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│   FastAPI       │───▶│ ledger-cli      │───▶│   Ledger Files  │
│   REST API      │    │ External        │    │   (.dat, .idx)  │
│                 │    │ Process         │    │                 │
└─────────────────┘    └─────────────────┘    └─────────────────┘
```

## Quick Start

### Prerequisites
- Python 3.8+
- ledger-cli (https://www.ledger-cli.org/)

### Installation

```bash
# Clone the repository
git clone https://github.com/your-org/slow-ledg.git
cd slow-ledg

# Install dependencies
pip install -r requirements.txt

# Install ledger-cli if not already installed
# Ubuntu/Debian: sudo apt-get install ledger
# macOS: brew install ledger
# Other: https://www.ledger-cli.org/install.html
```

### Running

```bash
# Development server
uvicorn main:app --reload --host 0.0.0.0 --port 8000

# Production server
uvicorn main:app --host 0.0.0.0 --port 8000
```

The API will be available at http://localhost:8000
Auto-documentation at http://localhost:8000/docs

### Configuration (environment variables)

| Variable | Default | Purpose |
|---|---|---|
| `LEDGER_FILE_PATH` | (unset; wrapper refuses to start without it) | Path to the ledger-cli journal file |
| `API_PREFIX` | `/api/v1` | URL prefix for all API routes |
| `API_PORT` | `8000` | Documented server port (passed to uvicorn `--port`) |
| `ENABLE_CORS` | `true` (non-prod) | Enable CORS (`allow_origins=["*"]`) |
| `ENABLE_SWAGGER_DOCS` | `false` in prod | Serve `/docs` and `/openapi.json` |
| (commodity fallback) | journal's most common commodity, else `USD` | Commodity reported for accounts without postings |

**Security note:** the API has NO authentication (known gap B-11). Do not
expose it beyond trusted networks; the SvelteKit dashboard reaches it via
SSR server-side calls only.

### Serving the real OKI journal (okfibi)

The production deployment for OK IT Consulting ApS serves the OKI-4
catch-up journal from the okfibi repo (`config/oki/journal-2025-12_2026-11.json`,
84 validated txns, 2025-12..2026-11, DKK), converted to ledger-cli format:

```bash
# 1. Convert the okfibi journal to a ledger file (validates balance + bank aggregates)
python3 scripts/convert_okfibi_journal.py \
    --journal /path/to/okfibi/config/oki/journal-2025-12_2026-11.json \
    --out data/production.ledger

# 2. Run the API against it
LEDGER_FILE_PATH=$PWD/data/production.ledger API_PREFIX=/api/v1 \
    uvicorn app.main:app --host 0.0.0.0 --port 8000
```

The converter fails loudly if any transaction does not balance or if the
bank aggregates (5711/5712 nets) drift from the journal's reconciled
constants.

#### Journal feed endpoint (transaction-feed integration contract)

`GET /api/v1/transactions` returns grouped transactions with postings[],
filtered BEFORE pagination (`total` = size of the fully filtered set):

```json
{
  "items": [{
    "id": "oki4-0001",
    "date": "2025-12-16",
    "payee": "Selskabskapital OK IT Consulting ApS",
    "narration": "oki4-0001: Selskabskapital OK IT Consulting ApS",
    "status": "cleared",
    "method": "accrual",
    "postings": [
      {"account": "Equity:300000 Egenkapital", "amount": -20000.0, "commodity": "DKK"},
      {"account": "Assets:5711 Lunar hovedkonto", "amount": 20000.0, "commodity": "DKK"}
    ]
  }],
  "total": 84, "limit": 100, "offset": 0, "has_more": false
}
```

Query params (all optional): `account` (case-insensitive substring on
posting account names — a txn matches if ANY posting matches, all postings
are returned), `payee` (substring), `date_from` / `date_to` (inclusive,
ISO `YYYY-MM-DD`), `status` (`pending` / `cleared` / `pending_balance`,
derived from the ledger `*` / `!` markers), `method` (`accrual` matches
everything; `cash` matches nothing — the journal is accrual-basis and no
cash transform is performed, a documented Stage-1 limitation), `limit`
(1..1000, default 100), `offset`.

`GET /api/v1/accounts` lists the chart of accounts with the commodity
derived from each account's postings.

### API Endpoints

### Transactions
- `POST /transactions` - Create transaction
- `GET /transactions` - List transactions
- `GET /transactions/{id}` - Get transaction
- `PUT /transactions/{id}` - Update transaction
- `DELETE /transactions/{id}` - Delete transaction

### Accounts
- `GET /accounts` - List chart of accounts
- `POST /accounts` - Create account
- `GET /accounts/{id}` - Get account details
- `GET /accounts/{id}/balance` - Get account balance

### Assets
- `GET /assets` - List assets
- `POST /assets` - Register asset
- `POST /assets/{id}/depreciate` - Record depreciation

### Currencies
- `GET /currencies` - List supported currencies
- `GET /currencies/{code}/rate` - Get exchange rate
- `PUT /currencies/{code}/rate` - Update exchange rate

### Inventory
- `GET /inventory` - List inventory items
- `POST /inventory` - Add inventory item
- `POST /inventory/{id}/adjust` - Adjust stock

### Reports
- `GET /reports/balance-sheet` - Generate balance sheet
- `GET /reports/income-statement` - Generate income statement
- `GET /reports/cash-flow` - Generate cash flow statement

## Usage Example

```python
import requests

# Base URL
base_url = "http://localhost:8000"

# Create a transaction
transaction_data = {
    "date": "2025-01-12",
    "payee": "Office Supplies Store",
    "postings": [
        {"account": "expenses:office", "amount": "50.00 USD"},
        {"account": "assets:checking", "amount": "-50.00 USD"}
    ]
}
response = requests.post(f"{base_url}/transactions", json=transaction_data)
transaction_id = response.json()["id"]

# Get account balance
balance_response = requests.get(f"{base_url}/accounts/expenses:office/balance")
print(f"Office expenses: {balance_response.json()['balance']}")
```

## Development

### Project Structure
```
slow-ledg/
├── app/
│   ├── __init__.py
│   ├── main.py              # FastAPI application
│   ├── api/                 # API route definitions
│   │   ├── __init__.py
│   │   ├── transactions.py
│   │   ├── accounts.py
│   │   ├── assets.py
│   │   ├── currencies.py
│   │   ├── inventory.py
│   │   └── reports.py
│   ├── core/                # Business logic
│   │   ├── __init__.py
│   │   ├── ledger.py        # ledger-cli wrapper
│   │   ├── models.py        # Pydantic models
│   │   └── config.py        # Configuration
│   └── utils/               # Utility functions
│       ├── __init__.py
│       ├── validation.py    # Input validation
│       └── gdpr.py         # GDPR compliance
├── tests/                   # Test suite
├── requirements.txt         # Python dependencies
├── README.md               # This file
└── .gitignore             # Git ignore file
```

### Running Tests
```bash
# Run all tests
pytest

# Run with coverage
pytest --cov=app

# Run specific test file
pytest tests/test_transactions.py
```

## Configuration

Configuration is handled via environment variables:

```bash
# Ledger file location
LEDGER_FILE_PATH=/path/to/ledger.dat

# Exchange rate API (optional)
EXCHANGE_RATE_API_KEY=your_api_key

# GDPR settings
DATA_RETENTION_DAYS=2555  # 7 years
ANONYMIZATION_ENABLED=true
```

## GDPR Compliance

This implementation includes built-in GDPR compliance features:
- Data protection by design
- Right to deletion functionality
- Data retention policies
- Audit logging
- Consent management

## Contributing

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'Add amazing feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

## License

This project is licensed under the MIT License - see the LICENSE file for details.

## Commercial Integration

slow-ledg is designed as a foundation for commercial accounting solutions. It provides:
- Clean IP boundaries for proprietary extensions
- Comprehensive API for integration
- Validated ledger-cli integration
- GDPR-compliant foundation

For commercial integration guidance, see the [Integration Guide](docs/COMMERCIAL_INTEGRATION.md).

## Support

- Documentation: [Wiki](https://github.com/your-org/slow-ledg/wiki)
- Issues: [GitHub Issues](https://github.com/your-org/slow-ledg/issues)
- Discussions: [GitHub Discussions](https://github.com/your-org/slow-ledg/discussions)