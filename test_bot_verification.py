#!/usr/bin/env python3
"""
Bot Verification Script

Tests the RezFinder bot logic directly without requiring Telegram.
This script can be run to verify the bot is working correctly.
"""

import asyncio
import sys
import os
from datetime import datetime

# Add bot directory to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from bot.agent_workflow import run_reservation_search


class TestResults:
    """Tracks test results"""
    def __init__(self):
        self.status_updates = []
        self.captcha_triggered = False

    def record_status(self, message):
        """Record status update"""
        timestamp = datetime.now().strftime("%H:%M:%S")
        self.status_updates.append(f"[{timestamp}] {message}")
        print(f"📍 Status: {message}")

    def record_captcha(self, url):
        """Record captcha detection"""
        self.captcha_triggered = True
        print(f"🚧 Captcha detected: {url}")


async def test_simple_search():
    """Test a simple restaurant search"""
    print("\n" + "="*80)
    print("TEST 1: Simple Restaurant Search")
    print("="*80)

    test_results = TestResults()

    # Test query
    query = "Find me Italian restaurants in West Village for 2 on Friday 7pm"
    print(f"\n🔍 Query: {query}\n")

    # Create callbacks
    async def send_update(text, parse_mode="Markdown"):
        print(f"💬 Update: {text[:100]}...")

    async def update_status(text):
        cleaned = text.replace("🔍 **Current Status**\n\n", "")
        test_results.record_status(cleaned)

    async def on_captcha(url):
        test_results.record_captcha(url)

    # Run search
    try:
        print("⏳ Starting search...")
        start_time = datetime.now()

        result = await run_reservation_search(
            query=query,
            send_update=send_update,
            on_captcha=on_captcha,
            novnc_port="6080",
            update_status=update_status
        )

        end_time = datetime.now()
        duration = (end_time - start_time).total_seconds()

        print("\n" + "="*80)
        print("RESULTS")
        print("="*80)
        print(f"\n⏱️  Duration: {duration:.1f} seconds")
        print(f"📊 Status updates: {len(test_results.status_updates)}")
        print(f"🚧 Captcha triggered: {test_results.captcha_triggered}")

        print("\n📝 Result:\n")
        print(result)

        # Check result quality
        print("\n" + "="*80)
        print("QUALITY CHECKS")
        print("="*80)

        checks = {
            "Has restaurant names": "**" in result or "Restaurant" in result,
            "Has availability times": "PM" in result or "AM" in result,
            "Has Google Maps link": "google.com/maps" in result or "🗺️" in result,
            "Has booking link": "resy.com" in result or "opentable.com" in result or "Book:" in result,
            "Has location info": "📍" in result or "Village" in result or "NYC" in result,
            "Not an error": "Error" not in result or "Available" in result,
        }

        passed = 0
        for check, result_bool in checks.items():
            status = "✅" if result_bool else "❌"
            print(f"{status} {check}")
            if result_bool:
                passed += 1

        print(f"\n🎯 Score: {passed}/{len(checks)} checks passed")

        if passed >= len(checks) * 0.7:  # 70% threshold
            print("✅ TEST PASSED")
            return True
        else:
            print("❌ TEST FAILED - Not enough quality checks passed")
            return False

    except Exception as e:
        print(f"\n❌ TEST FAILED with exception: {e}")
        import traceback
        traceback.print_exc()
        return False


async def test_error_handling():
    """Test error handling with invalid input"""
    print("\n" + "="*80)
    print("TEST 2: Error Handling")
    print("="*80)

    # Test with empty query
    query = ""
    print(f"\n🔍 Query: '{query}' (empty)\n")

    async def send_update(text, parse_mode="Markdown"):
        pass
    async def update_status(text):
        cleaned = text.replace('🔍 **Current Status**\n\n', '')
        print(f"📍 Status: {cleaned}")
    async def on_captcha(url):
        pass

    try:
        result = await run_reservation_search(
            query=query,
            send_update=send_update,
            on_captcha=on_captcha,
            novnc_port="6080",
            update_status=update_status
        )

        print(f"\n📝 Result: {result[:200]}...")

        # Should handle gracefully
        if "error" in result.lower() or "no results" in result.lower() or result.strip():
            print("✅ TEST PASSED - Handled gracefully")
            return True
        else:
            print("❌ TEST FAILED - No clear response")
            return False

    except Exception as e:
        print(f"❌ TEST FAILED with exception: {e}")
        return False


async def main():
    """Run all tests"""
    print("\n" + "="*80)
    print("🤖 REZFINDER BOT VERIFICATION SCRIPT")
    print("="*80)
    print(f"📅 Date: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"🖥️  Python: {sys.version.split()[0]}")

    # Check environment
    print("\n🔍 Checking environment...")
    checks = {
        "ANTHROPIC_API_KEY": os.getenv("ANTHROPIC_API_KEY"),
        "bot/agent_workflow.py": os.path.exists("bot/agent_workflow.py"),
        "bot/main.py": os.path.exists("bot/main.py"),
    }

    for key, value in checks.items():
        status = "✅" if value else "❌"
        display = "SET" if key.startswith("ANTHROPIC") else ("EXISTS" if value else "MISSING")
        print(f"{status} {key}: {display}")

    if not all(checks.values()):
        print("\n❌ Environment checks failed. Please fix issues above.")
        return

    # Run tests
    results = []

    # Test 1: Simple search (this will take a few minutes)
    print("\n⚠️  WARNING: Test 1 will take 2-5 minutes to complete...")
    print("Press Ctrl+C to skip to Test 2\n")
    try:
        result1 = await asyncio.wait_for(test_simple_search(), timeout=600)
        results.append(("Simple Search", result1))
    except asyncio.TimeoutError:
        print("⏱️  Test 1 timed out after 10 minutes")
        results.append(("Simple Search", False))
    except KeyboardInterrupt:
        print("\n⏭️  Skipping Test 1...")
        results.append(("Simple Search", None))

    # Test 2: Error handling (fast)
    result2 = await test_error_handling()
    results.append(("Error Handling", result2))

    # Summary
    print("\n" + "="*80)
    print("📊 FINAL SUMMARY")
    print("="*80)

    for test_name, result in results:
        if result is True:
            print(f"✅ {test_name}: PASSED")
        elif result is False:
            print(f"❌ {test_name}: FAILED")
        else:
            print(f"⏭️  {test_name}: SKIPPED")

    passed = sum(1 for _, r in results if r is True)
    total = len([r for _, r in results if r is not None])

    if total > 0:
        print(f"\n🎯 Overall: {passed}/{total} tests passed")
        if passed == total:
            print("✅ ALL TESTS PASSED")
        elif passed >= total * 0.5:
            print("⚠️  SOME TESTS PASSED")
        else:
            print("❌ MOST TESTS FAILED")
    else:
        print("\n⏭️  All tests were skipped")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n\n⏹️  Verification interrupted by user")
        sys.exit(0)
