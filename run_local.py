#!/usr/bin/env python3
"""
Run RezFinder bot locally on macOS (without Docker).

This script runs the Telegram bot with a headed browser that you can see.
When a captcha appears, you interact with the browser directly on your screen.
"""

import os
import sys
import subprocess

def main():
    # Check if we're in a virtual environment
    if not hasattr(sys, 'real_prefix') and not (hasattr(sys, 'base_prefix') and sys.base_prefix != sys.prefix):
        print("⚠️  Not in a virtual environment. Creating one...")
        subprocess.run([sys.executable, "-m", "venv", "venv"], check=True)
        print("✅ Virtual environment created. Please run:")
        print("   source venv/bin/activate")
        print("   pip install -r requirements.txt")
        print("   playwright install chromium")
        print("   python run_local.py")
        sys.exit(0)

    # Load environment variables
    from dotenv import load_dotenv
    load_dotenv()

    # Check for required environment variables
    if not os.getenv("TELEGRAM_BOT_TOKEN"):
        print("❌ TELEGRAM_BOT_TOKEN not found in .env")
        sys.exit(1)

    if not os.getenv("ANTHROPIC_API_KEY"):
        print("❌ ANTHROPIC_API_KEY not found in .env")
        sys.exit(1)

    print("🎷 Starting RezFinder Bot...")
    print("📱 Open Telegram and message your bot to test!")
    print("🖥️  The browser will open on your screen when searching.")
    print("⌨️  Press Ctrl+C to stop.\n")

    # Run the bot
    from bot.main import main as run_bot
    run_bot()


if __name__ == "__main__":
    main()
