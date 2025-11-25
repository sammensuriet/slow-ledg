#!/bin/bash
# Production startup script for slow-ledg service

set -e

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

echo -e "${BLUE}🚀 Starting slow-ledg Production Service${NC}"

# Check if production environment file exists
if [ ! -f ".env.production" ]; then
    echo -e "${RED}❌ .env.production file not found!${NC}"
    echo -e "${YELLOW}📋 Copy .env.production to .env and configure for production${NC}"
    exit 1
fi

# Use production environment
export SLOWLEDG_ENVIRONMENT=production

# Create required directories
echo -e "${BLUE}📁 Creating production directories...${NC}"
mkdir -p /opt/slow-ledg/data
mkdir -p /opt/slow-ledg/logs
mkdir -p /opt/slow-ledg/backups

# Check if ledger file exists, create from template if not
if [ ! -f "/opt/slow-ledg/data/production.ledger" ]; then
    echo -e "${YELLOW}📋 Production ledger file not found, creating from template...${NC}"
    cp data/production.ledger /opt/slow-ledg/data/production.ledger
fi

# Set proper permissions
chmod 755 /opt/slow-ledg/data
chmod 644 /opt/slow-ledg/data/production.ledger
chmod 755 /opt/slow-ledg/logs

# Check if ledger is installed
if ! command -v ledger &> /dev/null; then
    echo -e "${RED}❌ Ledger CLI not found! Please install ledger-cli${NC}"
    exit 1
fi

# Test ledger configuration
echo -e "${BLUE}🧪 Testing ledger configuration...${NC}"
if ledger -f /opt/slow-ledg/data/production.ledger balance &> /dev/null; then
    echo -e "${GREEN}✅ Ledger configuration test passed${NC}"
else
    echo -e "${YELLOW}⚠️  Ledger configuration test failed, but continuing...${NC}"
fi

# Start the service
echo -e "${BLUE}🌟 Starting FastAPI service on port 9501...${NC}"
export SLOWLEDG_ENVIRONMENT=production
uv run uvicorn app.main:app \
    --host 0.0.0.0 \
    --port 9501 \
    --workers 1 \
    --access-log \
    --log-level info