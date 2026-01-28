#!/bin/bash
# UGCForge Setup Script

set -e

echo "==================================="
echo "UGCForge Setup"
echo "==================================="

# Colors
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Check for required tools
echo -e "${YELLOW}Checking requirements...${NC}"

command -v python3 >/dev/null 2>&1 || { echo "Python 3 is required but not installed."; exit 1; }
command -v node >/dev/null 2>&1 || { echo "Node.js is required but not installed."; exit 1; }
command -v docker >/dev/null 2>&1 || { echo "Docker is required but not installed."; exit 1; }

echo -e "${GREEN}All requirements satisfied!${NC}"

# Get the directory of this script
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"

cd "$PROJECT_DIR"

# Create .env file if it doesn't exist
if [ ! -f .env ]; then
    echo -e "${YELLOW}Creating .env file...${NC}"
    cat > .env << 'EOF'
# UGCForge Environment Configuration

# Database
DATABASE_URL=postgresql+asyncpg://postgres:postgres@localhost:5432/ugcforge

# Redis
REDIS_URL=redis://localhost:6379/0

# Storage (MinIO for development)
S3_ENDPOINT=http://localhost:9000
S3_ACCESS_KEY=minioadmin
S3_SECRET_KEY=minioadmin
S3_BUCKET=ugcforge

# AI Services (add your keys)
ELEVENLABS_API_KEY=
OPENAI_API_KEY=
REPLICATE_API_TOKEN=

# Application
DEBUG=true
SECRET_KEY=change-me-in-production

# Plugin configuration
PLUGINS_CONFIG_PATH=./config/plugins.yaml
EOF
    echo -e "${GREEN}.env file created!${NC}"
fi

# Install backend dependencies
echo -e "${YELLOW}Installing backend dependencies...${NC}"
cd "$PROJECT_DIR/backend"
python3 -m pip install -r requirements.txt

# Install frontend dependencies
echo -e "${YELLOW}Installing frontend dependencies...${NC}"
cd "$PROJECT_DIR/frontend"
npm install

# Create models directory
mkdir -p "$PROJECT_DIR/models"

echo ""
echo -e "${GREEN}==================================="
echo "Setup Complete!"
echo "===================================${NC}"
echo ""
echo "Next steps:"
echo "1. Add your API keys to .env file"
echo "2. Start the services:"
echo "   docker-compose up -d postgres redis minio"
echo ""
echo "3. Run the backend:"
echo "   cd backend && uvicorn app.main:app --reload"
echo ""
echo "4. Run the frontend:"
echo "   cd frontend && npm run dev"
echo ""
echo "Or run everything with Docker:"
echo "   docker-compose up"
echo ""
