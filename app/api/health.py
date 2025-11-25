"""
Health check and monitoring endpoints for slow-ledg
"""

import os
import time
import psutil
from datetime import datetime
from pathlib import Path

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional, Union

from app.core.ledger import ledger, LedgerError
from app.core.config import settings


class HealthStatus(BaseModel):
    """Health status model."""
    status: str
    timestamp: datetime
    environment: str
    version: str
    uptime_seconds: float
    ledger_connected: bool
    ledger_file_exists: bool
    disk_space: dict
    memory_usage: dict
    cpu_usage: float


class DetailedHealthStatus(HealthStatus):
    """Detailed health status model."""
    database_status: str
    last_transaction_time: str = ""
    total_accounts: int = 0
    errors: list = []


router = APIRouter()


def get_uptime() -> float:
    """Get process uptime in seconds."""
    return time.time() - psutil.Process().create_time()


def get_disk_usage() -> dict:
    """Get disk usage information."""
    try:
        stat = os.statvfs("/")
        total = stat.f_frsize * stat.f_blocks
        free = stat.f_bfree * stat.f_frsize
        used = total - free

        return {
            "total_bytes": total,
            "free_bytes": free,
            "used_bytes": used,
            "total_gb": round(total / (1024**3), 2),
            "free_gb": round(free / (1024**3), 2),
            "used_gb": round(used / (1024**3), 2),
            "usage_percent": round((used / total) * 100, 2)
        }
    except Exception as e:
        return {"error": str(e)}


def get_memory_usage() -> dict:
    """Get memory usage information."""
    try:
        memory = psutil.virtual_memory()
        return {
            "total_bytes": memory.total,
            "available_bytes": memory.available,
            "used_bytes": memory.used,
            "total_gb": round(memory.total / (1024**3), 2),
            "available_gb": round(memory.available / (1024**3), 2),
            "used_gb": round(memory.used / (1024**3), 2),
            "usage_percent": round((memory.used / memory.total) * 100, 2)
        }
    except Exception as e:
        return {"error": str(e)}


def get_cpu_usage() -> float:
    """Get current CPU usage percentage."""
    try:
        return psutil.cpu_percent(interval=1)
    except Exception:
        return 0.0


def check_file_system_permissions() -> dict:
    """Check file system permissions."""
    try:
        ledger_file = Path(settings.ledger_file_path)
        ledger_dir = ledger_file.parent

        return {
            "ledger_file_exists": ledger_file.exists(),
            "ledger_dir_exists": ledger_dir.exists(),
            "ledger_file_readable": ledger_file.is_file() if ledger_file.exists() else False,
            "ledger_file_writable": os.access(ledger_file, os.W_OK) if ledger_file.exists() else False,
            "ledger_dir_readable": ledger_dir.is_dir(),
            "ledger_dir_writable": os.access(ledger_dir, os.W_OK),
        }
    except Exception as e:
        return {"error": str(e)}


@router.get("/health", response_model=HealthStatus)
async def health_check():
    """Basic health check endpoint."""
    try:
        # Check ledger connectivity
        ledger_connected = await ledger.ping()

        # Check ledger file existence
        ledger_file_exists = Path(settings.ledger_file_path).exists()

        return HealthStatus(
            status="healthy" if ledger_connected else "unhealthy",
            timestamp=datetime.now(),
            environment=settings.environment,
            version=settings.app_version,
            uptime_seconds=get_uptime(),
            ledger_connected=ledger_connected,
            ledger_file_exists=ledger_file_exists,
            disk_space=get_disk_usage(),
            memory_usage=get_memory_usage(),
            cpu_usage=get_cpu_usage()
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Health check failed: {str(e)}")


@router.get("/health/detailed", response_model=DetailedHealthStatus)
async def detailed_health_check():
    """Detailed health check endpoint."""
    try:
        # Basic health check
        ledger_connected = await ledger.ping()
        ledger_file_exists = Path(settings.ledger_file_path).exists()

        # Check file system permissions
        file_perms = check_file_system_permissions()

        # Get account count if available
        total_accounts = 0
        database_status = "unknown"
        last_transaction_time: str = ""
        errors = []

        try:
            if ledger_connected and ledger_file_exists:
                accounts = await ledger.get_accounts()
                total_accounts = len(accounts)
                database_status = "connected"

                # Try to get last transaction (this might not work with all ledger setups)
                try:
                    transactions = await ledger.get_transactions(limit=1)
                    if transactions:
                        last_transaction_time = datetime.now().isoformat()
                except Exception:
                    pass
        except Exception as e:
            errors.append(f"Database operation failed: {str(e)}")
            database_status = "error"

        # Determine overall status
        if not ledger_connected:
            overall_status = "unhealthy"
        elif not ledger_file_exists:
            overall_status = "warning"
        elif database_status == "error":
            overall_status = "degraded"
        else:
            overall_status = "healthy"

        return DetailedHealthStatus(
            status=overall_status,
            timestamp=datetime.now(),
            environment=settings.environment,
            version=settings.app_version,
            uptime_seconds=get_uptime(),
            ledger_connected=ledger_connected,
            ledger_file_exists=ledger_file_exists,
            disk_space=get_disk_usage(),
            memory_usage=get_memory_usage(),
            cpu_usage=get_cpu_usage(),
            database_status=database_status,
            last_transaction_time=last_transaction_time,
            total_accounts=total_accounts,
            errors=errors
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Detailed health check failed: {str(e)}")


@router.get("/health/system")
async def system_health():
    """System health check endpoint."""
    try:
        return {
            "timestamp": datetime.now().isoformat(),
            "environment": settings.environment,
            "uptime_seconds": get_uptime(),
            "pid": os.getpid(),
            "disk_usage": get_disk_usage(),
            "memory_usage": get_memory_usage(),
            "cpu_usage": get_cpu_usage(),
            "file_permissions": check_file_system_permissions(),
            "process_count": len(psutil.pids()),
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"System health check failed: {str(e)}")


@router.get("/metrics")
async def application_metrics():
    """Application metrics endpoint."""
    try:
        # Basic metrics
        ledger_connected = await ledger.ping()

        # Performance metrics
        uptime = get_uptime()

        # System metrics
        system_metrics = {
            "cpu_usage": get_cpu_usage(),
            "memory_usage": get_memory_usage(),
            "disk_usage": get_disk_usage(),
        }

        return {
            "timestamp": datetime.now().isoformat(),
            "environment": settings.environment,
            "version": settings.app_version,
            "uptime_seconds": uptime,
            "ledger_connected": ledger_connected,
            "system_metrics": system_metrics,
            "configuration": {
                "log_level": settings.log_level,
                "enable_cors": settings.enable_cors,
                "enable_swagger_docs": settings.enable_swagger_docs,
                "validate_responses": settings.validate_responses,
                "log_requests": settings.log_requests,
                "log_responses": settings.log_responses,
                "data_retention_days": settings.data_retention_days,
                "anonymization_enabled": settings.anonymization_enabled,
            },
            "paths": {
                "ledger_file": settings.ledger_file_path,
                "log_file": settings.log_file,
                "price_db": settings.ledger_price_db_path,
            }
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Metrics collection failed: {str(e)}")