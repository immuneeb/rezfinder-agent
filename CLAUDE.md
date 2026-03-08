# RezFinder - AI Restaurant Reservation Concierge

## Overview
A Telegram bot that uses Claude Agent SDK (Opus 4.5) to find restaurant reservations in NYC. It searches food publications (Eater, Infatuation) for curated recommendations, then verifies real-time availability on Resy, OpenTable, and restaurant websites using browser automation.

## Architecture
```
User (Telegram) → Bot (Python) → Claude Agent SDK (Opus 4.5)
                                        ↓
                              ┌─────────────────┐
                              │  Agentic Loop   │
                              │  Think → Act    │
                              │  Observe ←──    │
                              └─────────────────┘
                                        ↓
                              Playwright MCP (Browser)
                                        ↓
                         Eater/Infatuation → Resy/OpenTable Search
```

## Key Files
- `bot/main.py` - Telegram bot entry point, command handlers
- `bot/agent_workflow.py` - Claude Agent SDK workflow with Opus 4.5
- `bot/captcha_handler.py` - Captcha detection and user notification
- `bot/venues.py` - Static venue data (fallback, mostly unused)
- `bot/search_validator.py` - Search validation and logging system

## Agent Workflow (in agent_workflow.py)
1. **Parse Request** - Extract cuisine, vibe, location, party size, date, time
2. **Phase 1: Discover Restaurants** - WebSearch Eater NY and The Infatuation for recommendations
3. **Phase 2: Google Maps Fallback** - If Phase 1 yields no availability, search Google Maps for highly-rated alternatives
4. **Verify Availability** - Check Resy, OpenTable, and restaurant websites for each restaurant
5. **Compile Results** - Only return restaurants with actual clickable time slots
6. **Cleanup** - Kill all agent/browser processes after completion

## Telegram Commands
- `/start` - Welcome message
- `/help` - Usage tips
- `/cancel` - Cancel current search + kill processes
- `/stop` - Force kill all agent/browser processes (use if stuck)

## Environment Variables (.env)
```
TELEGRAM_BOT_TOKEN=your-telegram-bot-token
ANTHROPIC_API_KEY=your-anthropic-api-key
NOVNC_PORT=6080
VNC_PORT=5900
DISPLAY=:99
```

## Running Locally
```bash
# Requires Python 3.11+
source venv/bin/activate
python run_local.py
# or
python -m bot.main
```

## Docker Deployment
```bash
docker-compose build
docker-compose up -d
```

## DigitalOcean Deployment
Use `setup_server.sh` on a fresh Ubuntu droplet (1GB+ RAM recommended).

### Service Management
```bash
systemctl status rezfinder
journalctl -u rezfinder -f
systemctl restart rezfinder
```

## Known Issues & Fixes
- 512MB RAM droplets are too small for Chromium (use 1GB+)
- `--dangerously-skip-permissions` cannot run as root - use non-root user or `allowed_tools`
- **Playwright MCP args:** Use `["@playwright/mcp@latest", "--headless"]`
- **Stale browser profiles:** Auto-cleaned by `cleanup_stale_browser_profiles()` at start of each search
