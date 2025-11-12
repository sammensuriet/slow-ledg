"""
Basic API tests for slow-ledg
"""

import pytest
from fastapi.testclient import TestClient
from unittest.mock import AsyncMock, patch

from app.main import app


class TestHealthEndpoints:
    """Test health and status endpoints."""

    def setup_method(self):
        """Set up test client."""
        self.client = TestClient(app)

    def test_root_endpoint(self):
        """Test root endpoint."""
        response = self.client.get("/")
        assert response.status_code == 200
        data = response.json()
        assert data["name"] == "slow-ledg"
        assert "version" in data
        assert "docs_url" in data

    @patch('app.core.ledger.LedgerWrapper.ping')
    def test_health_check_healthy(self, mock_ping):
        """Test health check when ledger is healthy."""
        mock_ping.return_value = True

        response = self.client.get("/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"
        assert data["ledger_connected"] is True

    @patch('app.core.ledger.LedgerWrapper.ping')
    def test_health_check_unhealthy(self, mock_ping):
        """Test health check when ledger is unhealthy."""
        mock_ping.return_value = False

        response = self.client.get("/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "unhealthy"
        assert data["ledger_connected"] is False

    def test_docs_endpoint(self):
        """Test documentation endpoint."""
        response = self.client.get("/docs")
        assert response.status_code == 200
        assert "text/html" in response.headers["content-type"]


class TestTransactionsAPI:
    """Test transaction endpoints."""

    def setup_method(self):
        """Set up test client."""
        self.client = TestClient(app)

    def test_ping_transactions(self):
        """Test transaction service ping."""
        with patch('app.core.ledger.LedgerWrapper.ping') as mock_ping:
            mock_ping.return_value = True

            response = self.client.get("/api/v1/transactions/ping")
            assert response.status_code == 200
            data = response.json()
            assert data["service"] == "transactions"
            assert data["ledger_connected"] is True

    def test_create_transaction_invalid_data(self):
        """Test creating transaction with invalid data."""
        invalid_transaction = {
            "date": "invalid-date",
            "payee": "",  # Empty payee
            "postings": []  # No postings
        }

        response = self.client.post("/api/v1/transactions/", json=invalid_transaction)
        assert response.status_code == 422  # Validation error

    def test_list_transactions(self):
        """Test listing transactions."""
        with patch('app.core.ledger.LedgerWrapper.get_transactions') as mock_get:
            mock_get.return_value = []

            response = self.client.get("/api/v1/transactions/")
            assert response.status_code == 200
            data = response.json()
            assert "items" in data
            assert "total" in data
            assert "limit" in data
            assert "offset" in data


class TestAccountsAPI:
    """Test account endpoints."""

    def setup_method(self):
        """Set up test client."""
        self.client = TestClient(app)

    def test_list_accounts(self):
        """Test listing accounts."""
        with patch('app.core.ledger.LedgerWrapper.get_accounts') as mock_get:
            mock_get.return_value = []

            response = self.client.get("/api/v1/accounts/")
            assert response.status_code == 200
            data = response.json()
            assert "items" in data
            assert "total" in data

    def test_get_nonexistent_account(self):
        """Test getting non-existent account."""
        with patch('app.core.ledger.LedgerWrapper.get_accounts') as mock_get:
            mock_get.return_value = []  # No accounts

            response = self.client.get("/api/v1/accounts/NonExistentAccount")
            assert response.status_code == 404

    def test_list_account_types(self):
        """Test listing account types."""
        response = self.client.get("/api/v1/accounts/types/list")
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert isinstance(data["data"], list)
        assert len(data["data"]) > 0


class TestReportsAPI:
    """Test report endpoints."""

    def setup_method(self):
        """Set up test client."""
        self.client = TestClient(app)

    def test_get_balance_sheet(self):
        """Test balance sheet generation."""
        with patch('app.core.ledger.LedgerWrapper.get_balance_sheet') as mock_balance:
            mock_balance.return_value = {
                "as_of_date": "2025-01-12",
                "assets": {"assets": []},
                "liabilities": {"liabilities": []},
                "equity": {"equity": []},
                "total_assets": {"USD": 0},
                "total_liabilities": {"USD": 0},
                "total_equity": {"USD": 0}
            }

            response = self.client.get("/api/v1/reports/balance-sheet")
            assert response.status_code == 200
            data = response.json()
            assert data["success"] is True
            assert "data" in data

    def test_get_income_statement(self):
        """Test income statement generation."""
        response = self.client.get("/api/v1/reports/income-statement")
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert "data" in data

    def test_list_available_reports(self):
        """Test listing available reports."""
        response = self.client.get("/api/v1/reports/available-reports")
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert isinstance(data["data"], list)
        assert len(data["data"]) > 0

        # Check for expected reports
        report_ids = [report["id"] for report in data["data"]]
        expected_reports = ["balance-sheet", "income-statement", "cash-flow", "trial-balance"]
        for report_id in expected_reports:
            assert report_id in report_ids


if __name__ == "__main__":
    pytest.main([__file__, "-v"])