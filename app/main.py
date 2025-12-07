"""
Main FastAPI application for slow-ledg
"""

import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.core.config import settings
from app.core.ledger import ledger, LedgerError


# Configure logging
logging.basicConfig(
    level=getattr(logging, settings.log_level.upper()),
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    filename=settings.log_file
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager."""
    # Startup
    logger.info("Starting slow-ledg API")
    try:
        # Test ledger connectivity (skip for testing)
        try:
            if await ledger.ping():
                logger.info("Ledger connectivity confirmed")
            else:
                logger.warning("Ledger connectivity failed - continuing in demo mode")
        except Exception as ledger_error:
            logger.warning(f"Ledger test failed: {str(ledger_error)} - continuing in demo mode")

        # Ensure data directory exists
        ledger.ledger_file.parent.mkdir(parents=True, exist_ok=True)
        logger.info(f"Ledger file: {ledger.ledger_file}")

        yield

    except Exception as e:
        logger.error(f"Startup failed: {str(e)}")
        raise

    # Shutdown
    logger.info("Shutting down slow-ledg API")


# Create FastAPI app
app = FastAPI(
    title=settings.app_name,
    description="FastAPI wrapper around ledger-cli providing comprehensive accounting functionality",
    version=settings.app_version,
    lifespan=lifespan,
    docs_url="/docs" if settings.enable_swagger_docs else None,
    redoc_url="/redoc" if settings.enable_swagger_docs else None
)

# Add CORS middleware (production configurable)
if settings.enable_cors:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],  # Configure appropriately for production
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )


# Exception handlers
@app.exception_handler(LedgerError)
async def ledger_exception_handler(request, exc: LedgerError):
    """Handle ledger-cli specific errors."""
    logger.error(f"Ledger error: {str(exc)}")
    return JSONResponse(
        status_code=500,
        content={
            "success": False,
            "message": "Ledger operation failed",
            "errors": [str(exc)]
        }
    )


@app.exception_handler(Exception)
async def general_exception_handler(request, exc: Exception):
    """Handle general exceptions."""
    logger.error(f"Unexpected error: {str(exc)}", exc_info=True)
    return JSONResponse(
        status_code=500,
        content={
            "success": False,
            "message": "Internal server error",
            "errors": [str(exc)] if settings.debug else ["An unexpected error occurred"]
        }
    )


# Health check endpoint
@app.get("/health")
async def health_check():
    """Health check endpoint."""
    ledger_status = await ledger.ping()
    return {
        "status": "healthy" if ledger_status else "unhealthy",
        "ledger_connected": ledger_status,
        "version": settings.app_version
    }


# Root endpoint
@app.get("/")
async def root():
    """Root endpoint with API information."""
    return {
        "name": settings.app_name,
        "version": settings.app_version,
        "description": "FastAPI wrapper around ledger-cli",
        "docs_url": "/docs",
        "redoc_url": "/redoc"
    }


# Import API routers
from app.api import simple, health, analytics, templates, transactions, accounts, reports

# Include routers
app.include_router(
    simple.router,
    prefix=f"{settings.api_prefix}",
    tags=["accounting"]
)

app.include_router(
    health.router,
    prefix="/health",
    tags=["health"]
)

app.include_router(
    analytics.router,
    prefix=f"{settings.api_prefix}/analytics",
    tags=["analytics", "business-intelligence"]
)

app.include_router(
    templates.router,
    prefix=f"{settings.api_prefix}",
    tags=["templates", "account-charter", "business-setup"]
)

app.include_router(
    transactions.router,
    prefix=f"{settings.api_prefix}/transactions",
    tags=["transactions"]
)

app.include_router(
    accounts.router,
    prefix=f"{settings.api_prefix}/accounts",
    tags=["accounts"]
)

app.include_router(
    reports.router,
    prefix=f"{settings.api_prefix}/reports",
    tags=["reports"]
)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host=settings.api_host,
        port=settings.api_port,
        reload=settings.debug,
        log_level=settings.log_level.lower()
    )