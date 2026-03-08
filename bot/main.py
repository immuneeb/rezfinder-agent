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
from bot.search_validator import SearchValidationLog, get_latest_log, set_log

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

    # Check for "Show the work" or "Logs" command
    if message_text.lower().strip() in ["show the work", "logs", "show work", "validation", "show logs"]:
        validation_log = get_latest_log(user_id)
        if validation_log:
            summary = validation_log.generate_summary()
            await update.message.reply_text(f"```\n{summary}\n```", parse_mode="Markdown")
        else:
            await update.message.reply_text(
                "No search logs available. Run a search first, then use 'Show the work' to see validation details."
            )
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

    # Store message ID for editing
    status_message = None

    try:
        # Send initial status message
        status_message = await update.message.reply_text(
            f"🔍 **Current Status**\n\n"
            f"📝 Request: _{message_text}_\n\n"
            f"⏳ Starting search...",
            parse_mode="Markdown"
        )

        # Define callback for sending messages during search (deprecated)
        async def send_update(text: str, parse_mode: str = "Markdown"):
            await context.bot.send_message(
                chat_id=chat_id,
                text=text,
                parse_mode=parse_mode
            )

        # Define callback for updating status message
        async def update_status(text: str):
            nonlocal status_message
            if status_message:
                try:
                    await context.bot.edit_message_text(
                        chat_id=chat_id,
                        message_id=status_message.message_id,
                        text=text,
                        parse_mode="Markdown"
                    )
                except Exception as e:
                    # If edit fails (e.g., message unchanged), log and continue
                    logger.debug(f"Could not edit status message: {e}")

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

        # Create validation log for this search
        from datetime import datetime
        import uuid
        validation_log = SearchValidationLog(
            search_id=str(uuid.uuid4())[:8],
            query=message_text,
            start_time=datetime.now()
        )

        # Run the reservation search
        results = await run_reservation_search(
            query=message_text,
            send_update=send_update,
            on_captcha=on_captcha,
            novnc_port=NOVNC_PORT,
            update_status=update_status,
            validation_log=validation_log
        )

        # Store validation log for this user
        set_log(user_id, validation_log)

        # Delete the status message
        if status_message:
            try:
                await context.bot.delete_message(
                    chat_id=chat_id,
                    message_id=status_message.message_id
                )
            except Exception as e:
                logger.debug(f"Could not delete status message: {e}")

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
