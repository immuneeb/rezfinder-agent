#!/bin/bash
# RezFinder Server Setup Script
# Run this on your DigitalOcean droplet

set -e

echo "=========================================="
echo "  RezFinder Server Setup"
echo "=========================================="

# Update system
echo "[1/8] Updating system..."
apt-get update -qq
apt-get upgrade -y -qq

# Install dependencies
echo "[2/8] Installing dependencies..."
apt-get install -y -qq \
    python3.11 \
    python3.11-venv \
    python3-pip \
    nodejs \
    npm \
    git \
    curl \
    wget \
    libnss3 \
    libatk1.0-0 \
    libatk-bridge2.0-0 \
    libcups2 \
    libdrm2 \
    libxkbcommon0 \
    libxcomposite1 \
    libxdamage1 \
    libxrandr2 \
    libgbm1 \
    libasound2 \
    libpango-1.0-0 \
    libcairo2

# Create app directory
echo "[3/8] Creating app directory..."
mkdir -p /app
cd /app

# Create the bot files
echo "[4/8] Creating bot files..."

# Create directory structure
mkdir -p bot

# Create .env file — fill in your own tokens
cat > .env << 'ENVFILE'
TELEGRAM_BOT_TOKEN=your-telegram-bot-token
ANTHROPIC_API_KEY=your-anthropic-api-key
NOVNC_PORT=6080
ENVFILE

# Create bot/__init__.py
touch bot/__init__.py

# Create captcha_handler.py
cat > bot/captcha_handler.py << 'CAPTCHAFILE'
"""Captcha detection and handling."""
import asyncio
from typing import Dict

def detect_captcha_in_page(content: str) -> bool:
    """Check if page content contains captcha indicators."""
    captcha_indicators = [
        "captcha", "recaptcha", "hcaptcha",
        "verify you are human", "robot check",
        "security check", "prove you're not a robot"
    ]
    content_lower = content.lower()
    return any(indicator in content_lower for indicator in captcha_indicators)

def get_novnc_url(host: str, port: str) -> str:
    """Generate noVNC URL for remote browser access."""
    return f"http://{host}:{port}/vnc.html?autoconnect=true"

class CaptchaHandler:
    """Handle captcha detection and user notification."""

    def __init__(self):
        self._waiting_users: Dict[int, asyncio.Event] = {}

    def set_waiting(self, user_id: int):
        """Mark user as waiting for captcha solution."""
        self._waiting_users[user_id] = asyncio.Event()

    def is_waiting_for_user(self, user_id: int) -> bool:
        """Check if we're waiting for user to solve captcha."""
        return user_id in self._waiting_users

    def mark_captcha_solved(self, user_id: int):
        """Mark captcha as solved by user."""
        if user_id in self._waiting_users:
            self._waiting_users[user_id].set()

    async def wait_for_solution(self, user_id: int, timeout: int = 120):
        """Wait for user to solve captcha."""
        if user_id in self._waiting_users:
            try:
                await asyncio.wait_for(
                    self._waiting_users[user_id].wait(),
                    timeout=timeout
                )
            except asyncio.TimeoutError:
                pass

    def clear_user(self, user_id: int):
        """Clear user's captcha state."""
        self._waiting_users.pop(user_id, None)
CAPTCHAFILE

# Create venues.py (minimal)
cat > bot/venues.py << 'VENUESFILE'
"""Venue configurations - mostly unused, agent searches dynamically."""
SAMPLE_VENUES = {}

def detect_cuisine_type(query: str) -> str:
    """Detect cuisine type from query."""
    query_lower = query.lower()
    cuisines = {
        "italian": ["italian", "pasta", "pizza"],
        "japanese": ["japanese", "sushi", "ramen"],
        "french": ["french", "bistro"],
        "mexican": ["mexican", "tacos"],
        "steakhouse": ["steakhouse", "steak"],
    }
    for cuisine, keywords in cuisines.items():
        if any(kw in query_lower for kw in keywords):
            return cuisine
    return "general"

def get_venues_for_query(query: str) -> list:
    return []
VENUESFILE

# Create main.py
cat > bot/main.py << 'MAINFILE'
"""
RezFinder Telegram Bot - Main Entry Point

A Telegram bot that finds restaurant/bar reservations using Claude Agent SDK
with browser automation and noVNC for captcha solving.
"""

import os
import asyncio
import logging
from dotenv import load_dotenv
from telegram import Update
from typing import Dict
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    filters,
    ContextTypes,
)

from bot.agent_workflow import run_reservation_search, kill_all_agent_processes
from bot.captcha_handler import CaptchaHandler

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# Get tokens from environment
TELEGRAM_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
NOVNC_PORT = os.getenv("NOVNC_PORT", "6080")

# Track active searches per user
active_searches: Dict[int, bool] = {}

# Captcha handler instance
captcha_handler = CaptchaHandler()


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /start command."""
    welcome_message = """
*Welcome to RezFinder!*

I help you find reservations at NYC's best restaurants, bars, and venues.

*How to use:*
Just tell me what you're looking for! For example:
• "Find me an Italian restaurant for 4 on Friday 7pm"
• "Cozy date night spot in West Village for Saturday"
• "Steakhouse near Midtown for a business dinner"
• "Jazz bar for 2 tomorrow around 8pm"

*Commands:*
/start - Show this welcome message
/help - Get help and tips
/cancel - Cancel current search
/stop - Force kill all background processes

Let's find you the perfect spot!
"""
    await update.message.reply_text(welcome_message, parse_mode="Markdown")


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /help command."""
    help_message = """
*RezFinder Help*

*What I can do:*
• Search restaurants and venues for availability
• Check Resy, OpenTable, and venue websites
• Handle booking site captchas

*Tips for best results:*
• Include *type/vibe*: "Italian", "steakhouse", "romantic", "business"
• Include *party size*: "for 2", "table for 4"
• Include *date*: "Friday", "tomorrow", "Jan 15th"
• Include *time*: "7pm", "around 8", "dinner"
• Include *location*: "West Village", "Midtown", "near [address]"

*Example requests:*
• "Cozy Italian for 2 in West Village, Friday 7-9pm"
• "Business steakhouse near Grand Central for 4"
• "Trendy sushi spot downtown Saturday night"
• "Jazz bar in the Village for tomorrow"

*Captcha Handling:*
When a booking site shows a captcha, check the browser window on your computer and solve it, then reply "done".
"""
    await update.message.reply_text(help_message, parse_mode="Markdown")


async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /cancel command."""
    user_id = update.effective_user.id

    if user_id in active_searches and active_searches[user_id]:
        active_searches[user_id] = False
        # Kill any running agent processes
        kill_all_agent_processes()
        await update.message.reply_text("🛑 Search cancelled. All agent processes killed.")
    else:
        await update.message.reply_text("No active search to cancel.")


async def stop(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /stop command - force kill all agent processes."""
    user_id = update.effective_user.id

    # Mark any active search as cancelled
    if user_id in active_searches:
        active_searches[user_id] = False

    # Force kill all agent processes
    killed = kill_all_agent_processes()

    await update.message.reply_text(
        "🛑 *All Processes Stopped*\n\n"
        "✅ Killed: Claude agents, Playwright, Chromium browsers\n"
        "✅ Search state cleared\n\n"
        "You can start a new search anytime.",
        parse_mode="Markdown"
    )


async def handle_done(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle 'done' message for captcha completion."""
    user_id = update.effective_user.id

    if captcha_handler.is_waiting_for_user(user_id):
        captcha_handler.mark_captcha_solved(user_id)
        await update.message.reply_text("✅ Thanks! Continuing search...")
    else:
        # Treat as a regular message
        await handle_message(update, context)


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle incoming messages - reservation requests."""
    user_id = update.effective_user.id
    chat_id = update.effective_chat.id
    message_text = update.message.text

    # Check for "done" response to captcha
    if message_text.lower().strip() in ["done", "ready", "solved", "cleared", "ok"]:
        if captcha_handler.is_waiting_for_user(user_id):
            captcha_handler.mark_captcha_solved(user_id)
            await update.message.reply_text("✅ Thanks! Continuing search...")
            return

    # Check if user already has an active search
    if user_id in active_searches and active_searches[user_id]:
        await update.message.reply_text(
            "⏳ You already have a search in progress. "
            "Use /cancel to stop it first."
        )
        return

    # Mark search as active
    active_searches[user_id] = True

    try:
        # Send initial acknowledgment
        await update.message.reply_text(
            f"🔍 *Searching for reservations...*\n\n"
            f"📝 Your request: _{message_text}_\n\n"
            f"This may take a minute while I check availability.",
            parse_mode="Markdown"
        )

        # Define callback for sending messages during search
        async def send_update(text: str, parse_mode: str = "Markdown"):
            await context.bot.send_message(
                chat_id=chat_id,
                text=text,
                parse_mode=parse_mode
            )

        # Define callback for captcha notification
        async def on_captcha(novnc_url: str):
            captcha_handler.set_waiting(user_id)

            if novnc_url == "LOCAL_BROWSER":
                # Local mode - browser is on user's screen
                await context.bot.send_message(
                    chat_id=chat_id,
                    text=(
                        "🚧 *Captcha detected!*\n\n"
                        "Please check the browser window on your computer "
                        "and solve the captcha.\n\n"
                        "Reply *done* when you've cleared it."
                    ),
                    parse_mode="Markdown"
                )
            else:
                # Docker mode - use noVNC link
                await context.bot.send_message(
                    chat_id=chat_id,
                    text=(
                        f"🚧 *Captcha detected!*\n\n"
                        f"Please tap the link below to solve it:\n"
                        f"👉 {novnc_url}\n\n"
                        f"Reply *done* when you've cleared it."
                    ),
                    parse_mode="Markdown"
                )
            # Wait for user to solve captcha (with timeout)
            await captcha_handler.wait_for_solution(user_id, timeout=120)

        # Run the reservation search
        results = await run_reservation_search(
            query=message_text,
            send_update=send_update,
            on_captcha=on_captcha,
            novnc_port=NOVNC_PORT
        )

        # Send final results
        await update.message.reply_text(results, parse_mode="Markdown")

    except asyncio.CancelledError:
        await update.message.reply_text("🛑 Search was cancelled.")
    except Exception as e:
        logger.error(f"Error during search: {e}", exc_info=True)
        await update.message.reply_text(
            f"❌ An error occurred during the search:\n`{str(e)}`\n\n"
            "Please try again or use /help for assistance.",
            parse_mode="Markdown"
        )
    finally:
        # Mark search as complete
        active_searches[user_id] = False
        captcha_handler.clear_user(user_id)


def main() -> None:
    """Start the bot."""
    if not TELEGRAM_TOKEN:
        raise ValueError("TELEGRAM_BOT_TOKEN not set in environment")

    # Create application
    application = Application.builder().token(TELEGRAM_TOKEN).build()

    # Add handlers
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(CommandHandler("cancel", cancel))
    application.add_handler(CommandHandler("stop", stop))

    # Message handler for all text messages
    application.add_handler(
        MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message)
    )

    # Start the bot
    logger.info("Starting RezFinder bot...")
    application.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
MAINFILE

# Create agent_workflow.py
cat > bot/agent_workflow.py << 'AGENTFILE'
"""
Agent Workflow - Claude Agent SDK powered reservation search.

Uses the Claude Agent SDK with Playwright MCP for browser automation
in a proper agentic loop.
"""

import os
import asyncio
import logging
import subprocess
import signal
from datetime import datetime
from typing import Callable, Awaitable

logger = logging.getLogger(__name__)


def kill_all_agent_processes():
    """Kill all Claude agent and Playwright processes."""
    killed = []

    # Kill patterns for agent-related processes
    patterns = [
        "claude",
        "playwright",
        "chromium",
        "npx.*mcp",
    ]

    for pattern in patterns:
        try:
            result = subprocess.run(
                ["pkill", "-9", "-f", pattern],
                capture_output=True,
                timeout=5
            )
            if result.returncode == 0:
                killed.append(pattern)
        except Exception as e:
            logger.debug(f"Error killing {pattern}: {e}")

    logger.info(f"Killed processes matching: {killed}")
    return killed


async def run_reservation_search(
    query: str,
    send_update: Callable[[str], Awaitable[None]],
    on_captcha: Callable[[str], Awaitable[None]],
    novnc_port: str = "6080"
) -> str:
    """
    Main entry point for reservation search using Claude Agent SDK.

    Uses Claude with Playwright MCP to autonomously search for reservations.
    """
    # Import here to avoid issues if SDK not installed
    try:
        from claude_agent_sdk import query as agent_query, ClaudeAgentOptions
    except ImportError:
        logger.error("claude-agent-sdk not installed")
        return "Error: claude-agent-sdk not installed. Run: pip install claude-agent-sdk"

    today = datetime.now()

    # Build the agent prompt with full context
    agent_prompt = f"""You are an expert NYC restaurant concierge. Find the BEST restaurants matching the user's request AND verify they have availability.

USER REQUEST: "{query}"

TODAY'S DATE: {today.strftime('%Y-%m-%d')} ({today.strftime('%A')})

WORKFLOW - Follow these steps IN ORDER:

## STEP 1: PARSE REQUEST
Extract: cuisine type, vibe/mood, neighborhood, party size (default 2), date, time range (default 6-9pm)

## STEP 2: DISCOVER RECOMMENDED RESTAURANTS
Search food publications for curated recommendations:

A) Search Eater NY:
   - Use WebSearch for: "site:ny.eater.com [cuisine] [neighborhood] restaurant"
   - Example: "site:ny.eater.com best italian williamsburg"
   - Look for "Best [X] Restaurants" lists

B) Search The Infatuation:
   - Use WebSearch for: "site:theinfatuation.com [cuisine] [neighborhood] nyc"
   - Example: "site:theinfatuation.com cozy italian brooklyn"

C) Extract 5-8 specific restaurant names from these articles that match the user's vibe/request.

## STEP 3: CHECK AVAILABILITY ON RESY
For EACH recommended restaurant, use Resy's search:

1. Go to: https://resy.com/cities/new-york-ny
2. Click on the search box (magnifying glass icon)
3. Type the restaurant name
4. Click on the matching result from the dropdown
5. On the restaurant page, take a snapshot to see available times

IMPORTANT: Do NOT guess URLs. Always use Resy's search to find restaurants.

What to look for on the restaurant page:
- Available time slot buttons (e.g., "6:00 PM", "7:30 PM") = HAS AVAILABILITY
- "Notify" button only = NO availability
- "No availability" message = NO availability
- Grey/disabled times = NO availability

Only record restaurants with ACTUAL clickable time slots in the user's time window.

## STEP 4: ALSO CHECK RESY SEARCH
Additionally, search Resy directly for the neighborhood:
- Navigate to: https://resy.com/cities/[neighborhood-slug]?date={today.strftime('%Y-%m-%d')}&seats=2
- Neighborhood slugs: williamsburg-brooklyn-ny, west-village-new-york-ny, soho-new-york-ny, lower-east-side-new-york-ny, etc.
- Find any other restaurants showing availability

## STEP 5: COMPILE RESULTS
Only include restaurants where you SAW specific available times.

OUTPUT FORMAT:

🍽️ **Available Reservations for {today.strftime('%A, %B %d')}**

**⭐ Top Picks (from Eater/Infatuation)**

**[Restaurant Name]** - [Why it was recommended]
✅ Times: [SPECIFIC times, e.g., "6:00 PM, 7:30 PM"]
📍 [Neighborhood]
💰 [Price level if known]
🔗 [Resy URL]

**🔍 Also Available**

[Other restaurants found on Resy with availability]

---

If NO restaurants have availability, clearly state that and suggest:
- Trying a different date
- Expanding the time window
- Checking a neighboring area

CRITICAL RULES:
- NEVER include restaurants without verified time slots
- NEVER say "likely sold out" - either it has times or it doesn't
- If you see a captcha, output "CAPTCHA_DETECTED" and stop
"""

    await send_update(f"🤖 Starting AI-powered search for: _{query}_")

    results = []
    final_result = ""

    try:
        # Run the agent with Playwright MCP for browser automation
        async for message in agent_query(
            prompt=agent_prompt,
            options=ClaudeAgentOptions(
                # Use Opus 4.5 for best reasoning
                model="claude-opus-4-5-20251101",
                # Playwright MCP for browser automation
                mcp_servers={
                    "playwright": {
                        "command": "npx",
                        "args": ["@playwright/mcp@latest"]
                    }
                },
                # Bypass all permission checks - run autonomously
                permission_mode="bypassPermissions",
                # Working directory
                cwd=os.getcwd(),
            )
        ):
            # Log agent messages for debugging
            logger.info(f"Agent message: {type(message).__name__}")

            # Check for captcha detection in agent output
            if hasattr(message, 'content'):
                content = str(message.content)
                if "CAPTCHA_DETECTED" in content.upper():
                    await on_captcha("LOCAL_BROWSER")
                    await send_update("🚧 Captcha detected! Please solve it in the browser window and reply 'done'")

            # Check for result
            if hasattr(message, 'result'):
                final_result = message.result
                logger.info(f"Agent result: {final_result[:200]}...")

            # Send progress updates for tool uses
            if hasattr(message, 'type') and message.type == 'tool_use':
                tool_name = getattr(message, 'name', 'tool')
                if 'navigate' in tool_name:
                    await send_update("🌐 Navigating to booking site...")
                elif 'snapshot' in tool_name:
                    await send_update("👀 Analyzing page content...")
                elif 'click' in tool_name:
                    await send_update("🖱️ Interacting with page...")

    except Exception as e:
        logger.error(f"Agent error: {e}", exc_info=True)
        return f"❌ Search error: {str(e)}\n\nPlease try again or check the logs."
    finally:
        # Always cleanup agent processes after completion
        logger.info("Cleaning up agent processes...")
        kill_all_agent_processes()
        await send_update("🧹 Search complete. All agent processes cleaned up.")

    if not final_result:
        return (
            "🍽️ *No Results Found*\n\n"
            "The agent couldn't find matching reservations.\n"
            "Try:\n"
            "• A different date or time\n"
            "• A broader location\n"
            "• Checking Resy.com directly"
        )

    return final_result
AGENTFILE

echo "[5/8] Setting up Python environment..."
cd /app
python3.11 -m venv venv
source venv/bin/activate

pip install --upgrade pip
pip install \
    python-telegram-bot \
    python-dotenv \
    playwright \
    anthropic \
    claude-agent-sdk

# Install Playwright browsers
echo "[6/8] Installing Playwright browsers..."
playwright install chromium
playwright install-deps chromium

echo "[7/8] Creating systemd service..."
cat > /etc/systemd/system/rezfinder.service << 'SERVICEFILE'
[Unit]
Description=RezFinder Telegram Bot
After=network.target

[Service]
Type=simple
User=root
WorkingDirectory=/app
Environment=PATH=/app/venv/bin:/usr/local/bin:/usr/bin:/bin
ExecStart=/app/venv/bin/python -m bot.main
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
SERVICEFILE

echo "[8/8] Setup complete!"
echo ""
echo "=========================================="
echo "  All Files Created!"
echo "=========================================="
echo ""
echo "Starting RezFinder bot service..."
echo ""
systemctl daemon-reload
systemctl enable rezfinder
systemctl start rezfinder
echo ""
echo "=========================================="
echo "  Bot is now running!"
echo "=========================================="
echo ""
echo "Check status:"
echo "   systemctl status rezfinder"
echo ""
echo "View logs:"
echo "   journalctl -u rezfinder -f"
echo ""
echo "Restart bot:"
echo "   systemctl restart rezfinder"
echo ""
echo "=========================================="
