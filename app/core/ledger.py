"""
ledger-cli wrapper for slow-ledg

Provides safe external process execution for ledger-cli commands
with proper error handling and security measures.
"""

import asyncio
import os
import re
import subprocess
import tempfile
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from typing import List, Optional, Dict, Any, Tuple
import json

from app.core.config import settings
from app.core.models_simple import (
    Transaction, Posting, Account, AccountBalance, TransactionStatus,
    Asset, InventoryItem
)
import hashlib


class LedgerError(Exception):
    """Custom exception for ledger-cli errors."""
    pass


class LedgerWrapper:
    """
    Wrapper for ledger-cli external process execution.

    Provides safe, isolated execution of ledger commands with proper
    error handling, input validation, and output parsing.
    """

    def __init__(self, ledger_file: Optional[str] = None):
        """
        Initialize ledger wrapper.

        Args:
            ledger_file: Path to ledger file (uses config default if None)
        """
        ledger_path = ledger_file or settings.ledger_file_path
        # Convert to absolute path to avoid path duplication issues
        self.ledger_file = Path(ledger_path).resolve()
        self.price_db = Path(settings.ledger_price_db_path).resolve() if settings.ledger_price_db_path else None

        # Ensure data directory exists
        self.ledger_file.parent.mkdir(parents=True, exist_ok=True)
        if self.price_db:
            self.price_db.parent.mkdir(parents=True, exist_ok=True)

        # Validate ledger command exists
        self._validate_ledger_installation()

    def _validate_ledger_installation(self):
        """Validate that ledger-cli is installed and accessible."""
        try:
            result = subprocess.run(
                ["ledger", "--version"],
                capture_output=True,
                text=True,
                timeout=10
            )
            if result.returncode != 0:
                raise LedgerError("ledger-cli not found or not working")
        except FileNotFoundError:
            raise LedgerError("ledger-cli is not installed")
        except subprocess.TimeoutExpired:
            raise LedgerError("ledger-cli timeout during version check")

    def _sanitize_input(self, input_str: str) -> str:
        """
        Sanitize input to prevent command injection.

        Args:
            input_str: Input string to sanitize

        Returns:
            Sanitized string safe for ledger-cli
        """
        # Remove dangerous characters
        dangerous_chars = [';', '&', '|', '`', '$', '(', ')', '<', '>', '"', "'"]
        for char in dangerous_chars:
            input_str = input_str.replace(char, '')

        # Allow only safe characters for ledger syntax
        # Letters, numbers, basic punctuation, spaces
        safe_pattern = r'^[a-zA-Z0-9\s\.\-_\+\*,/=:]+$'
        if not re.match(safe_pattern, input_str):
            raise LedgerError(f"Invalid characters in input: {input_str}")

        return input_str

    def _build_command(self, args: List[str]) -> List[str]:
        """
        Build ledger command with proper arguments.

        Args:
            args: List of ledger arguments

        Returns:
            Complete command list
        """
        cmd = ["ledger"]

        # Add file arguments
        if self.ledger_file.exists():
            cmd.extend(["-f", str(self.ledger_file)])

        # Add price database if configured
        if self.price_db and self.price_db.exists():
            cmd.extend(["--price-db", str(self.price_db)])

        # Add additional arguments
        cmd.extend(args)

        return cmd

    async def _execute_command(self, args: List[str], input_data: Optional[str] = None) -> Tuple[str, str, int]:
        """
        Execute ledger command asynchronously.

        Args:
            args: Ledger command arguments
            input_data: Optional input data for command

        Returns:
            Tuple of (stdout, stderr, return_code)

        Raises:
            LedgerError: If command execution fails
        """
        cmd = self._build_command(args)

        try:
            process = await asyncio.create_subprocess_exec(
                *cmd,
                stdin=asyncio.subprocess.PIPE if input_data else None,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                cwd=self.ledger_file.parent
            )

            stdout, stderr = await process.communicate(
                input=input_data.encode() if input_data else None
            )

            return stdout.decode(), stderr.decode(), process.returncode

        except asyncio.TimeoutError:
            raise LedgerError(f"Ledger command timeout: {' '.join(cmd)}")
        except Exception as e:
            raise LedgerError(f"Ledger command failed: {str(e)}")

    def _parse_account_balances(self, output: str) -> List[AccountBalance]:
        """
        Parse ledger balance output into AccountBalance objects.

        Args:
            output: Ledger balance command output

        Returns:
            List of AccountBalance objects
        """
        balances = []
        lines = output.strip().split('\n')

        for line in lines:
            line = line.strip()
            if not line or line.startswith('-'):
                continue

            # Parse balance line
            # Format: "Account Name           $1,234.56"
            parts = line.rsplit(maxsplit=1)
            if len(parts) == 2:
                account = parts[0].strip()
                balance_str = parts[1].strip()

                # Parse amount and commodity
                amount_match = re.match(r'^([^\d-]*)([-+]?\d*\.?\d+)$', balance_str)
                if amount_match:
                    commodity = amount_match.group(1).strip()
                    amount = Decimal(amount_match.group(2))

                    balances.append(AccountBalance(
                        account=account,
                        balance=amount,
                        commodity=commodity or "USD",
                        date=date.today()
                    ))

        return balances

    # Structured register format: one row per posting, US (\x1f) separated.
    # %(payee) carries the cleared/pending marker ('*' / '!') as a prefix.
    REGISTER_LINE_FORMAT = (
        "%(date)\x1f%(payee)\x1f%(code)\x1f%(note)\x1f%(account)"
        "\x1f%(amount)\x1f%(commodity)\x1f\n"
    )

    def _parse_amount(self, amount_raw: str) -> float:
        """
        Parse a ledger amount string like '-20000.00 DKK' or '−100,00 DKK'
        into a float number (commodity stripped).

        Args:
            amount_raw: Raw amount text from ledger register output

        Returns:
            Signed numeric amount
        """
        text = amount_raw.replace("\u2212", "-").replace("\u2013", "-")
        match = re.search(r"-?[\d][\d,\.\s]*", text)
        if not match:
            raise LedgerError(f"unparseable amount: {amount_raw!r}")
        return float(match.group(0).replace(",", "").replace(" ", ""))

    def _parse_register_journal(self, output: str) -> List[Dict[str, Any]]:
        """
        Parse ledger register output (REGISTER_LINE_FORMAT) into grouped
        transactions with postings[].

        Consecutive rows sharing the same (date, payee, code) belong to the
        same transaction. The txn code (ledger `(id)`) is the stable
        transaction id; the first non-empty posting note becomes the
        narration; the payee marker '*'/'!' maps to status
        cleared/pending_balance, unmarked to pending.

        Args:
            output: Ledger register command output

        Returns:
            List of transaction dicts (chronological, ascending)
        """
        transactions: List[Dict[str, Any]] = []

        for line in output.splitlines():
            if not line.strip():
                continue
            parts = line.split("\x1f")
            if len(parts) < 7:
                continue
            date_s, payee_raw, code, note, account, amount_raw, commodity = parts[:7]

            payee = payee_raw.strip()
            status = "pending"
            marker = re.match(r"^([*!])\s*", payee)
            if marker:
                status = "cleared" if marker.group(1) == "*" else "pending_balance"
                payee = payee[marker.end():].strip()

            commodity = commodity.strip() or "USD"
            posting = {
                "account": account.strip(),
                "amount": round(self._parse_amount(amount_raw), 2),
                "commodity": commodity,
            }

            key = (date_s, payee, code.strip())
            if not transactions or (
                transactions[-1]["date"], transactions[-1]["payee"], transactions[-1].get("_code", "")
            ) != key:
                transactions.append({
                    "date": date_s,
                    "payee": payee,
                    "narration": None,
                    "status": status,
                    "method": "accrual",
                    "postings": [posting],
                    "_code": code.strip(),
                })
            else:
                transactions[-1]["postings"].append(posting)

            note = note.strip()
            if note and not transactions[-1]["narration"]:
                transactions[-1]["narration"] = note

        # Stable ids: ledger txn code, else hash of date+payee+position
        for index, txn in enumerate(transactions):
            txn_id = txn.pop("_code", "")
            if not txn_id:
                txn_id = hashlib.sha256(
                    f"{txn['date']}|{txn['payee']}|{index}".encode("utf-8")
                ).hexdigest()[:12]
            txn["id"] = txn_id
            if txn["narration"] is None:
                txn["narration"] = None

        return transactions

    async def get_journal_transactions(self, account: Optional[str] = None,
                                       payee: Optional[str] = None,
                                       date_from: Optional[date] = None,
                                       date_to: Optional[date] = None,
                                       status: Optional[str] = None,
                                       method: Optional[str] = None) -> List[Dict[str, Any]]:
        """
        Get the FULL filtered journal (grouped transactions with postings[]).

        Filters are applied server-side over the complete journal so total
        counts and offset windows are correct regardless of limit.

        Args:
            account: Case-insensitive substring match on posting account names
                (a transaction matches if any of its postings matches; all of
                the transaction's postings are returned)
            payee: Case-insensitive substring match on payee
            date_from: Inclusive lower bound on the txn date (ISO YYYY-MM-DD)
            date_to: Inclusive upper bound on the txn date
            status: 'pending' | 'cleared' | 'pending_balance' (derived from
                the ledger cleared marker)
            method: 'accrual' matches every txn; 'cash' matches none — the
                journal is kept on the accrual basis, no cash-basis transform
                is performed (documented Stage-1 limitation)

        Returns:
            List of transaction dicts (contract TransactionItem shape)

        Raises:
            LedgerError: If transaction retrieval fails
        """
        try:
            args = ["reg", "--date-format", "%Y-%m-%d", "--format", self.REGISTER_LINE_FORMAT]
            stdout, stderr, returncode = await self._execute_command(args)

            if returncode != 0:
                raise LedgerError(f"Failed to get transactions: {stderr}")

            transactions = self._parse_register_journal(stdout)

            # Server-side filtering over the full journal (before pagination)
            filtered = []
            for txn in transactions:
                if payee and payee.lower() not in txn["payee"].lower():
                    continue
                if account and not any(
                    account.lower() in p["account"].lower() for p in txn["postings"]
                ):
                    continue
                txn_date = datetime.strptime(txn["date"], "%Y-%m-%d").date()
                if date_from and txn_date < date_from:
                    continue
                if date_to and txn_date > date_to:
                    continue
                if status and txn["status"] != status:
                    continue
                if method and txn["method"] != method:
                    continue
                filtered.append(txn)

            return filtered

        except LedgerError:
            raise
        except Exception as e:
            raise LedgerError(f"Failed to get transactions: {str(e)}")

    async def get_transactions(self, account: Optional[str] = None,
                              limit: int = 100, offset: int = 0) -> List[Dict[str, Any]]:
        """
        Get transactions from the ledger (grouped, account-filtered).

        Kept for backward compatibility with existing consumers; returns the
        full filtered set sliced to limit/offset.

        Args:
            account: Optional account filter
            limit: Maximum number of transactions
            offset: Number of transactions to skip

        Returns:
            List of transaction dictionaries

        Raises:
            LedgerError: If transaction retrieval fails
        """
        transactions = await self.get_journal_transactions(account=account)
        return transactions[offset:offset + limit]

    async def add_transaction(self, transaction: Transaction) -> str:
        """
        Add a transaction to the ledger.

        Args:
            transaction: Transaction to add

        Returns:
            Transaction ID or confirmation

        Raises:
            LedgerError: If transaction validation or addition fails
        """
        # Build ledger transaction string
        lines = []

        # Header
        date_str = transaction.date.strftime("%Y/%m/%d")
        lines.append(f"{date_str} {transaction.payee}")

        # Narration
        if transaction.narration:
            lines.append(f"  {transaction.narration}")

        # Postings
        for posting in transaction.postings:
            posting_line = f"  {posting.account}"
            if posting.amount is not None:
                amount_str = str(abs(posting.amount))
                if posting.amount < 0:
                    posting_line += f"  {amount_str} {posting.commodity or 'USD'}"
                else:
                    posting_line += f"  -{amount_str} {posting.commodity or 'USD'}"

            if posting.note:
                posting_line += f"  ; {posting.note}"

            lines.append(posting_line)

        # Add metadata as comments
        if transaction.metadata:
            for key, value in transaction.metadata.items():
                lines.append(f"  ; {key}: {value}")

        transaction_text = "\n".join(lines) + "\n"

        # Execute ledger command
        try:
            # Use ledger add command (if available) or append to file
            if hasattr(self, '_use_ledger_add') and self._use_ledger_add:
                stdout, stderr, returncode = await self._execute_command([], input_data=transaction_text)
            else:
                # Append directly to file (safer for simple cases)
                with open(self.ledger_file, 'a', encoding='utf-8') as f:
                    f.write(f"\n{transaction_text}")
                stdout, stderr, returncode = "", "", 0

            if returncode != 0:
                raise LedgerError(f"Failed to add transaction: {stderr}")

            # Generate transaction ID
            tx_id = f"tx_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
            return tx_id

        except Exception as e:
            raise LedgerError(f"Failed to add transaction: {str(e)}")

    async def get_accounts(self) -> List[Account]:
        """
        Get list of all accounts.

        The commodity of each account is derived from the commodity of its
        postings in the journal (fallback: the journal's most common
        commodity) instead of a hardcoded USD default.

        Returns:
            List of Account objects

        Raises:
            LedgerError: If account retrieval fails
        """
        try:
            stdout, stderr, returncode = await self._execute_command(["accounts"])

            if returncode != 0:
                raise LedgerError(f"Failed to get accounts: {stderr}")

            # Derive per-account commodities from one journal pass
            commodity_by_account: Dict[str, str] = {}
            commodity_counts: Dict[str, int] = {}
            try:
                journal = await self.get_journal_transactions()
                for txn in journal:
                    for posting in txn["postings"]:
                        commodity_by_account[posting["account"]] = posting["commodity"]
                        commodity_counts[posting["commodity"]] = (
                            commodity_counts.get(posting["commodity"], 0) + 1
                        )
            except LedgerError:
                pass  # fall back to default commodity below
            default_commodity = "USD"
            if commodity_counts:
                default_commodity = sorted(
                    commodity_counts.items(), key=lambda kv: kv[1], reverse=True
                )[0][0]

            accounts = []
            for account_name in stdout.strip().split('\n'):
                if account_name.strip():
                    # Determine account type from hierarchy
                    account_type = self._get_account_type(account_name)
                    accounts.append(Account(
                        name=account_name.strip(),
                        account_type=account_type,
                        commodity=commodity_by_account.get(account_name.strip(), default_commodity)
                    ))

            return accounts

        except Exception as e:
            raise LedgerError(f"Failed to get accounts: {str(e)}")

    async def get_account_balance(self, account: str) -> Optional[AccountBalance]:
        """
        Get balance for a specific account.

        Args:
            account: Account name

        Returns:
            AccountBalance object or None if account not found

        Raises:
            LedgerError: If balance retrieval fails
        """
        try:
            # Sanitize account name
            account = self._sanitize_input(account)

            stdout, stderr, returncode = await self._execute_command(["balance", account])

            if returncode != 0:
                return None

            balances = self._parse_account_balances(stdout)
            return balances[0] if balances else None

        except Exception as e:
            raise LedgerError(f"Failed to get account balance: {str(e)}")

    async def get_balance_sheet(self, as_of_date: Optional[date] = None) -> Dict[str, Any]:
        """
        Generate balance sheet report.

        Args:
            as_of_date: Optional date for balance sheet

        Returns:
            BalanceSheet object

        Raises:
            LedgerError: If balance sheet generation fails
        """
        try:
            args = ["balance"]

            if as_of_date:
                args.extend(["--end", as_of_date.strftime("%Y/%m/%d")])

            # Get assets, liabilities, and equity separately
            assets_output, _, _ = await self._execute_command(args + ["^Assets"])
            liabilities_output, _, _ = await self._execute_command(args + ["^Liabilities"])
            equity_output, _, _ = await self._execute_command(args + ["^Equity"])

            assets = self._parse_account_balances(assets_output)
            liabilities = self._parse_account_balances(liabilities_output)
            equity = self._parse_account_balances(equity_output)

            return {
                "as_of_date": as_of_date or date.today(),
                "assets": {"assets": assets},
                "liabilities": {"liabilities": liabilities},
                "equity": {"equity": equity},
                "total_assets": {"USD": sum(a.balance for a in assets)},
                "total_liabilities": {"USD": sum(l.balance for l in liabilities)},
                "total_equity": {"USD": sum(e.balance for e in equity)}
            }

        except Exception as e:
            raise LedgerError(f"Failed to generate balance sheet: {str(e)}")

    async def validate_double_entry(self, transaction: Transaction) -> bool:
        """
        Validate that a transaction balances.

        Args:
            transaction: Transaction to validate

        Returns:
            True if transaction balances, False otherwise
        """
        try:
            # Calculate total debits and credits
            total_debits = Decimal('0')
            total_credits = Decimal('0')

            for posting in transaction.postings:
                if posting.amount is not None:
                    if posting.amount > 0:  # Debit
                        total_debits += posting.amount
                    else:  # Credit
                        total_credits += abs(posting.amount)

            # Transaction balances if debits equal credits
            return abs(total_debits - total_credits) < Decimal('0.01')

        except Exception:
            return False

    def _get_account_type(self, account_name: str) -> str:
        """
        Determine account type from account name.

        Args:
            account_name: Account name

        Returns:
            Account type string
        """
        account_name_lower = account_name.lower()

        if any(keyword in account_name_lower for keyword in ['asset', 'cash', 'bank', 'receivable']):
            return 'assets'
        elif any(keyword in account_name_lower for keyword in ['liability', 'payable', 'debt']):
            return 'liabilities'
        elif any(keyword in account_name_lower for keyword in ['equity', 'capital', 'retained']):
            return 'equity'
        elif any(keyword in account_name_lower for keyword in ['revenue', 'income', 'sales']):
            return 'income'
        elif any(keyword in account_name_lower for keyword in ['expense', 'cost']):
            return 'expenses'
        else:
            return 'other'

    async def ping(self) -> bool:
        """
        Test ledger connectivity.

        Returns:
            True if ledger is working, False otherwise
        """
        try:
            # Use --version flag instead of 'version' subcommand
            # ledger doesn't have a 'version' subcommand, it uses --version flag
            _, _, returncode = await self._execute_command(["--version"])
            return returncode == 0
        except Exception:
            return False


# Global ledger wrapper instance
ledger = LedgerWrapper()