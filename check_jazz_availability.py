#!/usr/bin/env python3
"""
Jazz/Listening Bar Availability Checker
Checks availability for Fri Jan 2nd, 6-8pm, party of 2
"""

import json
import asyncio
from playwright.async_api import async_playwright, TimeoutError as PlaywrightTimeoutError

# Target criteria
TARGET_DATE = "2025-01-02"  # Friday, January 2nd
TARGET_PARTY_SIZE = 2
TARGET_TIME_RANGE = ("18:00", "20:00")  # 6pm - 8pm

VENUES = [
    {
        "name": "The Django",
        "url": "https://resy.com/cities/new-york-ny/venues/the-django",
        "type": "resy"
    },
    {
        "name": "Mezzrow",
        "url": "https://www.smallslive.com/events/",
        "type": "smallslive"
    },
    {
        "name": "Smalls Jazz Club",
        "url": "https://www.smallslive.com/events/",
        "type": "smallslive"
    },
    {
        "name": "Close Up",
        "url": "https://www.closeupnyc.com/calendar",
        "type": "closeup"
    }
]


async def check_captcha_and_wait(page):
    """Check for CAPTCHA or auth walls and wait for user intervention."""
    captcha_indicators = ["verify you are human", "captcha", "i'm not a robot", "security check"]
    page_text = await page.content()

    for indicator in captcha_indicators:
        if indicator.lower() in page_text.lower():
            print("\n>> 🛑 CAPTCHA OR AUTH WALL DETECTED.")
            print(">> Please interact with the browser window to unblock.")
            input(">> Press ENTER in this terminal once you have cleared the obstacle to continue...")
            await asyncio.sleep(2)
            return True
    return False


async def check_django_resy(page):
    """Check The Django availability on Resy."""
    result = {"restaurant": "The Django", "location": "TriBeCa", "available_times": [], "notes": ""}

    try:
        print("\n🎷 Checking The Django (Resy)...")
        await page.goto("https://resy.com/cities/new-york-ny/venues/the-django?date=2025-01-02&seats=2",
                       wait_until="networkidle", timeout=30000)

        await check_captcha_and_wait(page)

        # Wait for time slots to load
        await asyncio.sleep(3)

        # Try to find available time slots
        try:
            # Resy uses buttons for time slots
            time_buttons = await page.query_selector_all('button[data-test="time-slot"]')
            if not time_buttons:
                time_buttons = await page.query_selector_all('.ReservationButton')
            if not time_buttons:
                time_buttons = await page.query_selector_all('[class*="TimeSlot"]')

            for btn in time_buttons:
                time_text = await btn.inner_text()
                # Check if time is between 6-8pm
                if any(t in time_text for t in ["6:", "7:", "6 ", "7 "]):
                    if "PM" in time_text.upper() or "pm" in time_text:
                        result["available_times"].append(time_text.strip())

            if not result["available_times"]:
                # Try getting all visible text for debugging
                content = await page.inner_text("body")
                if "no times available" in content.lower() or "sold out" in content.lower():
                    result["notes"] = "No availability for this date/time"
                else:
                    result["notes"] = "Could not parse times - check manually"

        except PlaywrightTimeoutError:
            await check_captcha_and_wait(page)
            result["notes"] = "Timeout - may need manual check"

    except Exception as e:
        result["notes"] = f"Error: {str(e)}"

    print(json.dumps(result, indent=2))
    return result


async def check_smallslive(page, venue_name):
    """Check Smalls/Mezzrow availability on SmallsLive."""
    result = {"restaurant": venue_name, "location": "Greenwich Village", "available_times": [], "shows": [], "notes": ""}

    try:
        print(f"\n🎷 Checking {venue_name} (SmallsLive)...")

        # SmallsLive calendar shows events by date
        await page.goto("https://www.smallslive.com/events/", wait_until="networkidle", timeout=30000)

        await check_captcha_and_wait(page)
        await asyncio.sleep(3)

        # Look for January 2nd events
        try:
            # Find links or elements containing the date
            all_text = await page.inner_text("body")

            # Look for events on Jan 2
            events = await page.query_selector_all('a[href*="event"]')

            for event in events:
                event_text = await event.inner_text()
                href = await event.get_attribute("href")

                # Check if this event is on Jan 2 and at the right venue
                if ("jan" in event_text.lower() and "2" in event_text) or "01-02" in str(href) or "01/02" in str(href):
                    if venue_name.lower().replace(" ", "") in event_text.lower().replace(" ", "") or venue_name == "Mezzrow":
                        # Check time - look for 6pm, 7pm, 7:30pm etc.
                        if any(t in event_text for t in ["6:", "7:", "6pm", "7pm", "6 pm", "7 pm", "6PM", "7PM"]):
                            result["shows"].append(event_text.strip()[:100])

            if not result["shows"]:
                result["notes"] = "No shows found in 6-8pm window - check site directly"

        except PlaywrightTimeoutError:
            await check_captcha_and_wait(page)
            result["notes"] = "Timeout - may need manual check"

    except Exception as e:
        result["notes"] = f"Error: {str(e)}"

    print(json.dumps(result, indent=2))
    return result


async def check_closeup(page):
    """Check Close Up availability."""
    result = {"restaurant": "Close Up", "location": "Lower East Side", "available_times": [], "shows": [], "notes": ""}

    try:
        print("\n🎷 Checking Close Up...")
        await page.goto("https://www.closeupnyc.com/calendar", wait_until="networkidle", timeout=30000)

        await check_captcha_and_wait(page)
        await asyncio.sleep(3)

        try:
            # Look for January 2nd events on the calendar
            all_text = await page.inner_text("body")

            # The calendar should show events - look for Jan 2
            events = await page.query_selector_all('[class*="event"], [class*="calendar"], a[href*="event"]')

            for event in events:
                event_text = await event.inner_text()
                if "jan" in event_text.lower() and "2" in event_text:
                    result["shows"].append(event_text.strip()[:100])

            # Also check for any visible show times
            if "january 2" in all_text.lower() or "jan 2" in all_text.lower():
                result["notes"] = "Shows available on Jan 2 - see calendar"
            elif not result["shows"]:
                result["notes"] = "Calendar loaded - check manually for Jan 2 shows"

        except PlaywrightTimeoutError:
            await check_captcha_and_wait(page)
            result["notes"] = "Timeout - may need manual check"

    except Exception as e:
        result["notes"] = f"Error: {str(e)}"

    print(json.dumps(result, indent=2))
    return result


async def main():
    print("=" * 60)
    print("🎺 Jazz/Listening Bar Availability Checker")
    print("📅 Date: Friday, January 2nd, 2025")
    print("👥 Party Size: 2")
    print("🕕 Time: 6:00 PM - 8:00 PM")
    print("=" * 60)

    async with async_playwright() as p:
        browser = await p.chromium.launch(
            headless=False,
            slow_mo=500
        )

        context = await browser.new_context(
            viewport={"width": 1280, "height": 720},
            user_agent="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        )

        page = await context.new_page()

        results = []

        # Check The Django (Resy)
        django_result = await check_django_resy(page)
        results.append(django_result)

        # Check Mezzrow
        mezzrow_result = await check_smallslive(page, "Mezzrow")
        results.append(mezzrow_result)

        # Check Smalls
        smalls_result = await check_smallslive(page, "Smalls Jazz Club")
        results.append(smalls_result)

        # Check Close Up
        closeup_result = await check_closeup(page)
        results.append(closeup_result)

        print("\n" + "=" * 60)
        print("📊 SUMMARY OF RESULTS")
        print("=" * 60)
        print(json.dumps(results, indent=2))

        print("\n>> Browser will stay open for 30 seconds for manual verification...")
        print(">> You can interact with the browser to check availability manually.")
        await asyncio.sleep(30)

        await browser.close()

        return results


if __name__ == "__main__":
    asyncio.run(main())
