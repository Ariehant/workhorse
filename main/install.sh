#!/bin/bash
set -e

RED='\033[0;31m'; GREEN='\033[0;32m'; YELLOW='\033[1;33m'
BLUE='\033[0;34m'; CYAN='\033[0;36m'; PURPLE='\033[0;35m'; NC='\033[0m'

echo ""
echo -e "${PURPLE}╔══════════════════════════════════════════════════════╗${NC}"
echo -e "${PURPLE}║              ⚡ WORKHORSE INSTALLER                  ║${NC}"
echo -e "${PURPLE}║         Distributed Compute Cluster Setup           ║${NC}"
echo -e "${PURPLE}╚══════════════════════════════════════════════════════╝${NC}"
echo ""

REPO_URL="https://github.com/YOUR_USERNAME/workhorse.git"
INSTALL_DIR="$HOME/workhorse"

echo -e "${BLUE}[1/5]${NC} Checking dependencies..."
if ! command -v python3 &> /dev/null; then
    echo -e "${YELLOW}  Installing Python3...${NC}"
    sudo apt update -qq && sudo apt install -y -qq python3 python3-pip git curl
else
    echo -e "${GREEN}  ✓ Python3 found${NC}"
fi

if ! command -v git &> /dev/null; then
    echo -e "${YELLOW}  Installing git...${NC}"
    sudo apt install -y -qq git
else
    echo -e "${GREEN}  ✓ Git found${NC}"
fi

echo ""
echo -e "${BLUE}[2/5]${NC} Fetching Workhorse repository..."
if [ -d "$INSTALL_DIR" ]; then
    echo -e "${YELLOW}  Existing installation found. Updating...${NC}"
    cd "$INSTALL_DIR" && git pull origin main --quiet
else
    echo -e "${YELLOW}  Cloning repository...${NC}"
    git clone "$REPO_URL" "$INSTALL_DIR" --quiet
fi
cd "$INSTALL_DIR"
echo -e "${GREEN}  ✓ Repository ready${NC}"

echo ""
echo -e "${BLUE}[3/5]${NC} Detecting hardware..."
CPU_INFO=$(grep "model name" /proc/cpuinfo | head -1 | cut -d: -f2 | xargs)
CPU_CORES=$(nproc)
RAM_GB=$(free -g | awk '/^Mem:/{print $2}')
HAS_GPU=false
if command -v nvidia-smi &> /dev/null; then
    HAS_GPU=true
    GPU_MODEL=$(nvidia-smi --query-gpu=name --format=csv,noheader 2>/dev/null | head -1)
fi

echo -e "  CPU: ${CPU_INFO}"
echo -e "  Cores: ${CPU_CORES}"
echo -e "  RAM: ${RAM_GB} GB"
if $HAS_GPU; then
    echo -e "  ${GREEN}GPU: ${GPU_MODEL}${NC}"
else
    echo -e "  ${YELLOW}GPU: Not detected${NC}"
fi

echo ""
echo -e "${BLUE}[4/5]${NC} Selecting component..."
SUGGESTED_ROLE=""
if $HAS_GPU && [ "$RAM_GB" -ge 12 ]; then
    SUGGESTED_ROLE="submaster"
    echo -e "${GREEN}  💡 Suggested: SubMaster (i7 + GPU detected)${NC}"
elif [ "$CPU_CORES" -ge 4 ]; then
    SUGGESTED_ROLE="worker"
    echo -e "${YELLOW}  💡 Suggested: Worker (CPU worker node)${NC}"
else
    SUGGESTED_ROLE="master"
    echo -e "${BLUE}  💡 Suggested: Master (Dashboard)${NC}"
fi

echo ""
echo -e "${CYAN}  Select component to install:${NC}"
echo -e "  ${GREEN}1)${NC} Master      - Web Dashboard (Laptop)"
echo -e "  ${GREEN}2)${NC} SubMaster   - Job Queue + GPU (i7 Desktop)"
echo -e "  ${GREEN}3)${NC} Worker      - Task Executor (i5 Desktop)"
echo ""

if [ "$1" == "--role" ] && [ -n "$2" ]; then
    ROLE="$2"
    echo -e "${CYAN}Quick mode: Installing as ${ROLE}${NC}"
else
    read -p "  Enter choice [1-3] (Enter for suggested): " CHOICE
    case "$CHOICE" in
        1|master|Master)   ROLE="master" ;;
        2|submaster|SubMaster) ROLE="submaster" ;;
        3|worker|Worker)    ROLE="worker" ;;
        *) ROLE="$SUGGESTED_ROLE"
           echo -e "${YELLOW}  Using suggested: ${ROLE}${NC}" ;;
    esac
fi

echo ""
echo -e "${BLUE}[5/5]${NC} Installing ${ROLE}..."
pip3 install -r requirements.txt --quiet

case "$ROLE" in
    master)
        cd "$INSTALL_DIR/master"
        chmod +x setup_laptop.sh
        ./setup_laptop.sh
        echo ""
        echo -e "${GREEN}✅ MASTER INSTALLED!${NC}"
        echo -e "${GREEN}   Dashboard: http://localhost:5000${NC}"
        echo -e "${GREEN}   Login: admin / admin123${NC}"
        ;;
    submaster)
        if ! $HAS_GPU; then
            echo -e "${YELLOW}⚠️  No NVIDIA GPU detected. Installing drivers...${NC}"
            sudo apt install -y -qq nvidia-driver-550
            echo -e "${YELLOW}⚠️  Please reboot: sudo reboot${NC}"
        fi
        cd "$INSTALL_DIR/submaster"
        chmod +x setup_i7.sh
        ./setup_i7.sh
        echo ""
        echo -e "${GREEN}✅ SUBMASTER INSTALLED!${NC}"
        echo -e "${GREEN}   API: http://$(hostname -I | awk '{print $1}'):9000${NC}"
        ;;
    worker)
        cd "$INSTALL_DIR/worker"
        chmod +x setup_i5.sh
        ./setup_i5.sh
        echo ""
        echo -e "${GREEN}✅ WORKER INSTALLED!${NC}"
        ;;
esac

echo ""
echo -e "${PURPLE}Installation Complete! 🚀${NC}"