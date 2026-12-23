"""
Simplified API endpoints for slow-ledg integration testing.

NOTE: the former mock GET/POST /transactions and GET /accounts endpoints
were removed (transaction-feed integration contract, gap B-1/B-2): they
were registered before the real routers and shadowed
/api/v1/transactions and /api/v1/accounts with mock "Mock Vendor" data —
the root cause of the OKI-69 mock feed.
"""

from typing import Dict, Any, Optional, List

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.core.ledger import ledger, LedgerError


# Simple response models
class HealthResponse(BaseModel):
    status: str
    ledger_connected: bool
    version: str


router = APIRouter()


@router.get("/health", response_model=HealthResponse)
async def health_check():
    """Health check endpoint."""
    try:
        is_healthy = await ledger.ping()
        return HealthResponse(
            status="healthy" if is_healthy else "unhealthy",
            ledger_connected=is_healthy,
            version="0.1.0"
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/")
async def root():
    """Root endpoint."""
    return {
        "name": "slow-ledg",
        "version": "0.1.0",
        "description": "FastAPI wrapper around ledger-cli",
        "status": "operational"
    }
