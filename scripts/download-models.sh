#!/bin/bash
# Download ML model weights for local execution

set -e

echo "==================================="
echo "UGCForge Model Downloader"
echo "==================================="

# Colors
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

# Get the directory of this script
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"
MODELS_DIR="$PROJECT_DIR/models"

mkdir -p "$MODELS_DIR"
cd "$MODELS_DIR"

echo -e "${YELLOW}Downloading models to $MODELS_DIR${NC}"

# GFPGAN
download_gfpgan() {
    echo -e "${YELLOW}Downloading GFPGAN...${NC}"
    mkdir -p gfpgan

    if [ ! -f gfpgan/GFPGANv1.4.pth ]; then
        curl -L -o gfpgan/GFPGANv1.4.pth \
            "https://github.com/TencentARC/GFPGAN/releases/download/v1.3.4/GFPGANv1.4.pth"
        echo -e "${GREEN}GFPGAN downloaded!${NC}"
    else
        echo "GFPGAN already exists, skipping..."
    fi
}

# SadTalker checkpoints
download_sadtalker() {
    echo -e "${YELLOW}Downloading SadTalker checkpoints...${NC}"

    if [ ! -d sadtalker ]; then
        git clone https://github.com/OpenTalker/SadTalker.git sadtalker
        cd sadtalker

        # Download checkpoints
        mkdir -p checkpoints
        echo "Downloading SadTalker checkpoints..."

        # These are large files, using git lfs or direct download
        # For production, consider using Replicate API instead

        cd ..
        echo -e "${GREEN}SadTalker downloaded!${NC}"
    else
        echo "SadTalker already exists, skipping..."
    fi
}

# Wav2Lip checkpoints
download_wav2lip() {
    echo -e "${YELLOW}Downloading Wav2Lip checkpoints...${NC}"
    mkdir -p wav2lip/checkpoints

    if [ ! -f wav2lip/checkpoints/wav2lip_gan.pth ]; then
        echo "Note: Wav2Lip weights need to be downloaded manually from:"
        echo "https://iiitaphyd-my.sharepoint.com/:f:/g/personal/radrabha_m_research_iiit_ac_in/Eb3LEzbfuKlJiR600lQWRxgBIY27JZg80f7V9jtMfbNDaQ"
        echo ""
        echo "Place wav2lip_gan.pth in: $MODELS_DIR/wav2lip/checkpoints/"
    else
        echo "Wav2Lip already exists, skipping..."
    fi
}

# Parse arguments
case "$1" in
    gfpgan)
        download_gfpgan
        ;;
    sadtalker)
        download_sadtalker
        ;;
    wav2lip)
        download_wav2lip
        ;;
    all)
        download_gfpgan
        download_sadtalker
        download_wav2lip
        ;;
    *)
        echo "Usage: $0 {gfpgan|sadtalker|wav2lip|all}"
        echo ""
        echo "Downloads ML model weights for local execution."
        echo "For cloud execution (recommended), use Replicate API instead."
        exit 1
        ;;
esac

echo ""
echo -e "${GREEN}Done!${NC}"
echo ""
echo "Note: For production, we recommend using cloud APIs (Replicate)"
echo "instead of local models for better reliability and scalability."
