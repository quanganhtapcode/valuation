#!/bin/bash
# Setup systemd service & timer on VPS

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo "=============================================="
echo "SETUP SYSTEMD SERVICE & TIMER"
echo "=============================================="

# 1. Copy service & timer files to systemd
echo "1. Installing service & timer files..."
sudo cp "$SCRIPT_DIR/stock-fetch.service" /etc/systemd/system/
sudo cp "$SCRIPT_DIR/stock-fetch.timer" /etc/systemd/system/
sudo cp "$SCRIPT_DIR/market-ai-takeaways.service" /etc/systemd/system/
sudo cp "$SCRIPT_DIR/market-ai-takeaways.timer" /etc/systemd/system/
sudo cp "$SCRIPT_DIR/earnings-telegram.service" /etc/systemd/system/
sudo cp "$SCRIPT_DIR/earnings-telegram.timer" /etc/systemd/system/
sudo cp "$SCRIPT_DIR/vps-storage-clean.service" "$SCRIPT_DIR/vps-storage-clean.timer" /etc/systemd/system/
sudo cp "$SCRIPT_DIR/valuation-next-cache.service" "$SCRIPT_DIR/valuation-next-cache.timer" /etc/systemd/system/
sudo cp "$SCRIPT_DIR/vps-storage-monitor.service" "$SCRIPT_DIR/vps-storage-monitor.timer" /etc/systemd/system/
sudo cp "$SCRIPT_DIR/valuation-data-backup.service" "$SCRIPT_DIR/valuation-data-backup.timer" /etc/systemd/system/
sudo cp "$SCRIPT_DIR/valuation-backup-health.service" "$SCRIPT_DIR/valuation-backup-health.timer" /etc/systemd/system/
sudo cp "$SCRIPT_DIR/p2p-history.service" "$SCRIPT_DIR/p2p-history.timer" /etc/systemd/system/

# 2. Reload systemd
echo "2. Reloading systemd daemon..."
sudo systemctl daemon-reload

# 3. Enable timer (auto-start on boot)
echo "3. Enabling timer..."
sudo systemctl enable stock-fetch.timer
sudo systemctl enable market-ai-takeaways.timer
sudo systemctl enable earnings-telegram.timer

# 4. Start timer
echo "4. Starting timer..."
sudo systemctl start stock-fetch.timer
sudo systemctl start market-ai-takeaways.timer
sudo systemctl start earnings-telegram.timer
sudo systemctl enable --now vps-storage-clean.timer vps-storage-monitor.timer valuation-next-cache.timer
sudo systemctl enable --now valuation-data-backup.timer
sudo systemctl enable --now valuation-backup-health.timer
sudo systemctl enable --now p2p-history.timer

# 5. Check status
echo ""
echo "=============================================="
echo "STATUS"
echo "=============================================="
sudo systemctl status stock-fetch.timer --no-pager
sudo systemctl status market-ai-takeaways.timer --no-pager
sudo systemctl status earnings-telegram.timer --no-pager
echo ""
echo "Next scheduled run:"
sudo systemctl list-timers stock-fetch.timer --no-pager
sudo systemctl list-timers market-ai-takeaways.timer --no-pager
sudo systemctl list-timers earnings-telegram.timer --no-pager

echo ""
echo "=============================================="
echo "COMMANDS"
echo "=============================================="
echo "Check timer status:  sudo systemctl status stock-fetch.timer"
echo "Check service logs:  sudo journalctl -u stock-fetch.service -f"
echo "Run now (manual):    sudo systemctl start stock-fetch.service"
echo "Check AI timer:      sudo systemctl status market-ai-takeaways.timer"
echo "Run AI now:          sudo systemctl start market-ai-takeaways.service"
echo "Run earnings alert:   sudo systemctl start earnings-telegram.service"
echo "Stop timer:          sudo systemctl stop stock-fetch.timer"
echo "Disable timer:       sudo systemctl disable stock-fetch.timer"
echo ""
echo "✅ Setup completed!"
