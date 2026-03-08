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
import uuid
from datetime import datetime
from typing import Callable, Awaitable, Optional

from bot.search_validator import SearchValidationLog

logger = logging.getLogger(__name__)


def cleanup_stale_browser_profiles():
    """Remove stale Playwright MCP browser profiles to prevent 'already in use' errors."""
    import glob
    import shutil

    # Look for stale MCP browser profiles
    mcp_patterns = [
        os.path.expanduser('~/.cache/ms-playwright/mcp-*'),
        '/home/rezfinder/.cache/ms-playwright/mcp-*'
    ]

    for pattern in mcp_patterns:
        mcp_dirs = glob.glob(pattern)
        for d in mcp_dirs:
            try:
                shutil.rmtree(d)
                logger.info(f"Cleaned up stale browser profile: {d}")
            except Exception as e:
                logger.debug(f"Could not remove {d}: {e}")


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
    novnc_port: str = "6080",
    update_status: Callable[[str], Awaitable[None]] = None,
    validation_log: Optional[SearchValidationLog] = None
) -> str:
    """
    Main entry point for reservation search using Claude Agent SDK.

    Uses Claude with Playwright MCP to autonomously search for reservations.

    Args:
        query: User's search query
        send_update: Callback to send updates (deprecated, use update_status)
        on_captcha: Callback for captcha detection
        novnc_port: Port for noVNC
        update_status: Callback to update a single status message
    """
    # Clean up any stale browser profiles from previous runs
    cleanup_stale_browser_profiles()

    # Initialize validation log if not provided
    if validation_log is None:
        validation_log = SearchValidationLog(
            search_id=str(uuid.uuid4())[:8],
            query=query,
            start_time=datetime.now()
        )

    # Import here to avoid issues if SDK not installed
    try:
        from claude_agent_sdk import query as agent_query, ClaudeAgentOptions
    except ImportError:
        logger.error("claude-agent-sdk not installed")
        return "Error: claude-agent-sdk not installed. Run: pip install claude-agent-sdk"

    today = datetime.now()

    # Use update_status if provided, otherwise fall back to send_update
    status_update = update_status or send_update

    # Build the agent prompt with full context
    agent_prompt = f"""You are an expert NYC restaurant concierge. Find the BEST restaurants matching the user's request AND verify they have availability across multiple booking platforms.

USER REQUEST: "{query}"

TODAY'S DATE: {today.strftime('%Y-%m-%d')} ({today.strftime('%A')})

WORKFLOW - Follow these steps IN ORDER:

## STEP 1: PARSE REQUEST
Extract: cuisine type, vibe/mood, neighborhood, party size (default 2), date, time range (default 6-9pm)

## STEP 2: DISCOVER RECOMMENDED RESTAURANTS

### Phase 1: Curated Publications (Top-Down Search)
Search food publications for curated recommendations:

A) Search Eater NY:
   - Use WebSearch for: "site:ny.eater.com [cuisine] [neighborhood] restaurant"
   - Example: "site:ny.eater.com best italian williamsburg"
   - Look for "Best [X] Restaurants" lists

B) Search The Infatuation:
   - Use WebSearch for: "site:theinfatuation.com [cuisine] [neighborhood] nyc"
   - Example: "site:theinfatuation.com cozy italian brooklyn"

C) Extract 5-8 specific restaurant names from these articles that match the user's vibe/request.

### Phase 2: Google Maps Fallback (Bottom-Up Search)
**🚨 MANDATORY PHASE 2 TRIGGER:** If Phase 1 restaurants have ZERO availability after checking ALL platforms, you MUST proceed to Phase 2. This is NOT optional!

**When to trigger Phase 2:**
- Phase 1 checked 5-8 curated restaurants
- ALL had no availability on ANY platform (Resy, OpenTable, website)
- Before reporting "no results", MUST try Phase 2

**Phase 2 Steps:**

A) Determine search area:
   - If user specified neighborhood: use that (e.g., "West Village", "Williamsburg")
   - If NO location specified: use "Manhattan NYC" (covers 30 min radius)
   - For dates like Valentine's Day or popular evenings: expand search area

B) Use Google Maps to find highly-rated restaurants:
   - Navigate to: https://www.google.com/maps
   - Search for: "[cuisine] restaurants near [neighborhood/Manhattan] NYC"
   - Example: "Italian restaurants near West Village NYC"
   - Filter results: Look for restaurants with ≥4.5 star rating
   - Extract at least 10 restaurant names (not from top 10 lists - these are often booked)
   - Focus on restaurants with 100+ reviews and high ratings

C) Check availability for these Google Maps restaurants (same as Phase 1)

**🚨 CRITICAL:** Do NOT report "no results" without completing Phase 2 first! On popular dates (Valentine's Day, weekends), curated "best of" lists are usually fully booked. The bottom-up Google Maps search finds excellent alternatives with availability.

## STEP 3: CHECK AVAILABILITY ON MULTIPLE PLATFORMS
For EACH recommended restaurant, check platforms in priority order and STOP when you find availability:

### Platform Priority (check in this order):
1. **Resy** (most popular in NYC)
2. **OpenTable** (if not found on Resy)
3. **Restaurant's Own Website** (if not found on Resy or OpenTable)

### Platform 1: Resy
1. Go to: https://resy.com/cities/new-york-ny
2. Search for the restaurant name
3. Check available time slots on the restaurant page
4. **If availability found**: Record the booking URL and MOVE TO NEXT RESTAURANT
5. **If NOT found or no availability**: Continue to Platform 2

### Platform 2: OpenTable
1. Go to: https://www.opentable.com/
2. Search for the restaurant name + "NYC" or the neighborhood
3. Click on the restaurant from search results
4. Check available time slots on the booking page
5. **If availability found**: Record the booking URL and MOVE TO NEXT RESTAURANT
6. **If NOT found or no availability**: Continue to Platform 3

### Platform 3: Restaurant's Own Website
1. Use WebSearch to find: "[restaurant name] NYC reservations" OR "[restaurant name] NYC book table"
2. Navigate to the restaurant's website if found
3. Look for booking/reservation pages or widgets (Resy/OpenTable embedded, or custom systems)
4. Check for available times
5. Record booking URL if found

### What to look for:
- Available time slot buttons = HAS AVAILABILITY (stop and move to next restaurant)
- "Notify" or "Join waitlist" only = NO availability (try next platform)
- "Sold out" or "No availability" = NO availability (try next platform)
- Once you find availability on ANY platform, stop checking other platforms for that restaurant

## STEP 4: GENERATE GOOGLE MAPS LINKS
**🚨 MANDATORY:** For EVERY SINGLE restaurant you include in results, you MUST create a Google Maps search link:
- Format: https://www.google.com/maps/search/?api=1&query=[Restaurant Name]+[Address or Neighborhood]+NYC
- Example: https://www.google.com/maps/search/?api=1&query=Carbone+Greenwich+Village+NYC
- URL-encode spaces as +
- DO NOT skip this step - every restaurant needs the 🗺️ emoji with link
- If you include a restaurant without a Google Maps link, that is a CRITICAL ERROR

## STEP 5: COMPILE RESULTS
Only include restaurants where you SAW specific available times on at least ONE platform.

OUTPUT FORMAT:

🍽️ **Available Reservations for {today.strftime('%A, %B %d')}**

**⭐ Top Picks (from Eater/Infatuation)**

**[Restaurant Name]** - [Why it was recommended]
✅ Times: [SPECIFIC times, e.g., "6:00 PM, 7:30 PM"]
📍 [Neighborhood, Address if known]
💰 [Price level if known]
📱 Book: [ACTUAL booking URL you found - be specific about which platform: "Resy: [URL]" or "OpenTable: [URL]"]
🔍 Checked: [List ALL platforms you checked: "Resy ✓, OpenTable ✓, Website ✓"]
🗺️ [MANDATORY Google Maps link - MUST be included for every restaurant]

**🔍 Highly-Rated Alternatives (from Google Maps)**

[If you used Phase 2 bottom-up search, list restaurants here with same format]
**[Restaurant Name]** - [Google Maps rating, e.g., "4.7★ (450 reviews)"]
✅ Times: [SPECIFIC times]
📍 [Neighborhood, Address]
💰 [Price level if known]
📱 Book: [Booking URLs]
🗺️ [Google Maps link]

---

**IMPORTANT - Only output "No results" if BOTH Phase 1 AND Phase 2 yield zero availability:**
If you only checked Phase 1 (curated lists) and found no availability, you MUST proceed to Phase 2 (Google Maps bottom-up search) before saying no results found.

If truly NO restaurants have availability after checking at least 15-18 total restaurants (5-8 from Phase 1 + 10 from Phase 2), then state:

🚫 **No Availability Found**

Searched 15+ restaurants including curated picks and highly-rated alternatives.
Suggestions:
- Try a different date or time window
- Expand search area to neighboring neighborhoods
- Check Resy.com or OpenTable directly for cancellations

CRITICAL RULES (FOLLOW EXACTLY):

🚨 MANDATORY REQUIREMENTS - FAILURE TO FOLLOW = CRITICAL ERROR:
1. **Google Maps Links:** EVERY restaurant in your output MUST have a Google Maps link (🗺️). No exceptions. Missing even one link = failure.
2. **Phase 2 Trigger:** If Phase 1 yields ZERO availability, you MUST trigger Phase 2 (Google Maps search). Do NOT report "no results" without Phase 2.
3. **Platform Verification:** In output, explicitly state which platforms you checked (e.g., "🔍 Checked: Resy ✓, OpenTable ✓"). Never suggest "try OpenTable" if you didn't actually check OpenTable.
4. **Specific Booking URLs:** Provide ACTUAL booking URLs with platform name, not vague "Book here" links. Say "Resy: [URL]" or "OpenTable: [URL]".
5. **OUTPUT FORMAT ONLY:** Your response MUST ONLY contain the formatted output as specified above. DO NOT include conversational text like "All done!", "Would you like me to...", "Let me know if...", etc. ONLY return the structured restaurant list or "No Availability Found" message. Any conversational response will be rejected as a critical error.

Platform Search Rules:
- Check platforms in PRIORITY ORDER: Resy → OpenTable → Restaurant website
- STOP checking platforms once you find availability for a restaurant (efficiency)
- NEVER include restaurants without verified time slots from at least one platform
- NEVER say "likely sold out" - either it has times or it doesn't
- If you see a captcha, output "CAPTCHA_DETECTED" and stop

Phase 2 Requirements:
- Check at least 10 restaurants from Google Maps (4.5+ stars) in Phase 2 before giving up
- Popular dates (Valentine's Day, weekend prime times) often require Phase 2 - top spots book fast
"""

    await status_update("🔍 **Current Status**\n\n⏳ Initializing AI agent...")

    results = []
    final_result = ""
    current_restaurant = None
    restaurants_found = []
    search_start_time = datetime.now()
    last_message_time = datetime.now()
    SEARCH_TIMEOUT_SECONDS = 900  # 15 minutes max overall
    INACTIVITY_TIMEOUT = 300  # 5 minutes of no messages = hung
    search_cancelled = False

    # Watchdog timer to detect stuck searches
    async def watchdog():
        """Monitor search for inactivity and cancel if stuck"""
        nonlocal search_cancelled
        while not search_cancelled:
            await asyncio.sleep(30)  # Check every 30 seconds

            if search_cancelled:
                break

            elapsed = (datetime.now() - search_start_time).total_seconds()
            inactive = (datetime.now() - last_message_time).total_seconds()

            # Check overall timeout
            if elapsed > SEARCH_TIMEOUT_SECONDS:
                logger.error(f"Search exceeded {SEARCH_TIMEOUT_SECONDS}s timeout")
                search_cancelled = True
                kill_all_agent_processes()
                break

            # Check inactivity timeout
            if inactive > INACTIVITY_TIMEOUT:
                logger.error(f"Search inactive for {inactive:.1f}s - killing stuck processes")
                search_cancelled = True
                kill_all_agent_processes()
                break

    # Start watchdog in background
    watchdog_task = asyncio.create_task(watchdog())

    try:
        # Run the agent with Playwright MCP for browser automation
        async for message in agent_query(
            prompt=agent_prompt,
            options=ClaudeAgentOptions(
                # Use Opus 4.5 for best reasoning
                model="claude-opus-4-5-20251101",
                # Playwright MCP for browser automation (headless for server)
                mcp_servers={
                    "playwright": {
                        "command": "npx",
                        "args": ["@playwright/mcp@latest", "--headless"]
                    }
                },
                # Allow all tools without prompting
                allowed_tools=["WebSearch", "WebFetch", "mcp__playwright__*", "Read", "Bash"],
                # Working directory
                cwd=os.getcwd(),
            )
        ):
            # Update last message time (activity indicator)
            last_message_time = datetime.now()

            # Check if watchdog cancelled the search
            if search_cancelled:
                logger.warning("Search was cancelled by watchdog timer")
                raise TimeoutError("Search cancelled due to timeout or inactivity")

            # Log agent messages for debugging
            logger.info(f"Agent message: {type(message).__name__}")
            logger.debug(f"Message content: {getattr(message, 'content', '')}")

            # Check for captcha detection in agent output
            if hasattr(message, 'content'):
                content = str(message.content)
                if "CAPTCHA_DETECTED" in content.upper():
                    await on_captcha("LOCAL_BROWSER")
                    await status_update("🔍 **Current Status**\n\n🚧 Captcha detected! Please solve it in the browser window and reply 'done'")

            # Check for result
            if hasattr(message, 'result'):
                final_result = message.result
                logger.info(f"Agent result: {final_result[:200]}...")

                # Check for credit errors in the result immediately
                if final_result:
                    result_lower = final_result.lower()
                    if "credit balance is too low" in result_lower or "insufficient credit" in result_lower or "credit" in result_lower:
                        logger.error("Credit error detected in agent result")
                        # Set a flag so we can return the proper error after cleanup
                        final_result = "CREDIT_ERROR_DETECTED"

            # Track progress by analyzing agent messages and tool uses
            if hasattr(message, 'content'):
                content_list = message.content if isinstance(message.content, list) else [message.content]

                for item in content_list:
                    # Check for tool use blocks
                    if hasattr(item, 'name'):
                        tool_name = item.name
                        tool_input = getattr(item, 'input', {})

                        # WebSearch for recommendations
                        if tool_name == 'WebSearch':
                            query_text = tool_input.get('query', '')
                            if 'eater' in query_text.lower():
                                validation_log.phase1_started = True
                                validation_log.phase1_eater_searched = True
                                await status_update("🔍 **Current Status**\n\n📰 Searching food publications for top recommendations...")
                            elif 'infatuation' in query_text.lower():
                                validation_log.phase1_started = True
                                validation_log.phase1_infatuation_searched = True
                                await status_update("🔍 **Current Status**\n\n📰 Searching food publications for top recommendations...")

                        # Browser navigation to booking platforms
                        elif tool_name == 'mcp__playwright__browser_navigate':
                            url = tool_input.get('url', '')
                            if 'google.com/maps' in url:
                                validation_log.phase2_triggered = True
                                validation_log.phase2_google_maps_opened = True
                                await status_update("🔍 **Current Status**\n\n🗺️ Switching to Google Maps bottom-up search (finding highly-rated alternatives)...")
                            elif 'resy.com' in url:
                                # Track that we're checking Resy for current restaurant
                                if current_restaurant:
                                    rest = validation_log.get_restaurant(current_restaurant)
                                    if rest:
                                        rest.checked_resy = True
                                await status_update("🔍 **Current Status**\n\n🌐 Opening Resy booking platform...")
                            elif 'opentable.com' in url:
                                # Track that we're checking OpenTable for current restaurant
                                if current_restaurant:
                                    rest = validation_log.get_restaurant(current_restaurant)
                                    if rest:
                                        rest.checked_opentable = True
                                await status_update("🔍 **Current Status**\n\n🌐 Opening OpenTable booking platform...")
                            elif any(domain in url for domain in ['.com', '.nyc', '.restaurant']):
                                # Likely a restaurant website
                                if current_restaurant:
                                    rest = validation_log.get_restaurant(current_restaurant)
                                    if rest:
                                        rest.checked_website = True
                                await status_update("🔍 **Current Status**\n\n🌐 Checking restaurant website...")

                        # Typing restaurant names
                        elif tool_name == 'mcp__playwright__browser_type':
                            text = tool_input.get('text', '')
                            # Check if typing a restaurant name (capitalized, reasonable length)
                            if text and len(text) > 5 and text[0].isupper():
                                if text != current_restaurant:
                                    current_restaurant = text
                                    if current_restaurant not in restaurants_found:
                                        restaurants_found.append(current_restaurant)
                                        found_count = len(restaurants_found)

                                        # Add to validation log - determine if Phase 1 or Phase 2
                                        if validation_log.phase2_triggered:
                                            validation_log.add_phase2_restaurant(current_restaurant)
                                        else:
                                            validation_log.add_phase1_restaurant(current_restaurant)

                                        await status_update(
                                            f"🔍 **Current Status**\n\n"
                                            f"🍽️ Checking availability for **{current_restaurant}**...\n"
                                            f"_({found_count} restaurant{'s' if found_count != 1 else ''} checked so far)_"
                                        )

                        # Taking snapshots to check availability
                        elif tool_name == 'mcp__playwright__browser_snapshot':
                            if current_restaurant:
                                await status_update(
                                    f"🔍 **Current Status**\n\n"
                                    f"👀 Analyzing availability for **{current_restaurant}**..."
                                )
                            else:
                                await status_update("🔍 **Current Status**\n\n👀 Analyzing page content...")

                    # Check text blocks for stage indicators
                    elif hasattr(item, 'text'):
                        text = item.text.lower()
                        if 'compile' in text or 'final' in text or 'summary' in text:
                            await status_update("🔍 **Current Status**\n\n✨ Compiling final results...")
                        elif 'phase 2' in text or 'bottom-up' in text or 'google maps' in text:
                            await status_update("🔍 **Current Status**\n\n🗺️ Top picks fully booked - searching Google Maps for highly-rated alternatives...")
                        elif 'step 2' in text or 'discover' in text or 'phase 1' in text:
                            await status_update("🔍 **Current Status**\n\n🔎 Discovering recommended restaurants...")
                        elif 'step 3' in text or 'check availability' in text:
                            await status_update("🔍 **Current Status**\n\n📅 Checking availability on booking platforms...")

    except Exception as e:
        error_str = str(e).lower()
        logger.error(f"Agent error: {e}", exc_info=True)

        # Check if we detected a credit error before the exception
        if final_result == "CREDIT_ERROR_DETECTED":
            return (
                "💳 *API Credit Error*\n\n"
                "The AI service has run out of credits.\n\n"
                "Please contact the bot administrator to add more credits."
            )

        # Check for exit code errors (process termination)
        if "exit code -15" in error_str or "sigterm" in error_str:
            return (
                "🔄 *Search Interrupted*\n\n"
                "The search was interrupted by a system update or restart.\n\n"
                "Please try your search again."
            )
        elif "exit code -9" in error_str or "sigkill" in error_str:
            return (
                "⚠️ *System Resources*\n\n"
                "The search was stopped due to system resource limits.\n\n"
                "This usually means the server ran out of memory. Please try again with a simpler request."
            )

        # Check for specific error types and provide user-friendly messages
        if "credit" in error_str or "balance" in error_str or "billing" in error_str:
            return (
                "💳 *API Credit Error*\n\n"
                "The AI service has run out of credits.\n\n"
                "Please contact the bot administrator to add more credits."
            )
        elif "rate limit" in error_str or "too many requests" in error_str:
            return (
                "⏳ *Rate Limited*\n\n"
                "Too many requests. Please wait a few minutes and try again."
            )
        elif "timeout" in error_str or isinstance(e, TimeoutError):
            return (
                "⏱️ *Search Timeout*\n\n"
                "The search exceeded 15 minutes and was cancelled.\n\n"
                "This can happen when:\n"
                "• Booking sites are slow to respond\n"
                "• Many restaurants need to be checked\n"
                "• Browser automation gets stuck\n\n"
                "Please try again, or try a more specific search."
            )
        elif "authentication" in error_str or "api key" in error_str or "unauthorized" in error_str:
            return (
                "🔑 *Authentication Error*\n\n"
                "API configuration issue. Please contact the bot administrator."
            )
        else:
            return f"❌ *Search Error*\n\n{str(e)}\n\nPlease try again."
    finally:
        # Cancel watchdog task
        search_cancelled = True
        try:
            watchdog_task.cancel()
            await watchdog_task
        except asyncio.CancelledError:
            pass
        except Exception as e:
            logger.debug(f"Error cancelling watchdog: {e}")

        logger.info("Cleaning up agent processes...")
        kill_all_agent_processes()
        await status_update("🔍 **Current Status**\n\n✅ Search complete!")

    # Check if the result indicates a credit error (after successful completion)
    if final_result:
        if final_result == "CREDIT_ERROR_DETECTED":
            return (
                "💳 *API Credit Error*\n\n"
                "The AI service has run out of credits.\n\n"
                "Please contact the bot administrator to add more credits."
            )
        result_lower = final_result.lower()
        if "credit balance is too low" in result_lower or "insufficient credit" in result_lower or "credit" in result_lower:
            logger.error("Credit balance error detected in result")
            return (
                "💳 *API Credit Error*\n\n"
                "The AI service has run out of credits.\n\n"
                "Please contact the bot administrator to add more credits."
            )

    if not final_result:
        return (
            "🍽️ *No Results Found*\n\n"
            "The agent couldn't find matching reservations.\n"
            "Try:\n"
            "• A different date or time\n"
            "• A broader location\n"
            "• Checking Resy.com directly"
        )

    # Validate output format - reject conversational responses
    valid_format_indicators = [
        '🍽️',  # Available Reservations format
        '🚫',  # No Availability Found format
        'Available Reservations',
        'No Availability Found'
    ]

    # Check if result matches expected format
    has_valid_format = any(indicator in final_result for indicator in valid_format_indicators)

    # Detect conversational responses (red flags)
    conversational_indicators = [
        'Would you like',
        'Let me know if',
        'All done!',
        'Can I help',
        'Shall I',
        'What would you prefer',
        'Do you want me to',
        'Feel free to ask'
    ]

    is_conversational = any(phrase in final_result for phrase in conversational_indicators)

    if is_conversational or not has_valid_format:
        logger.error(f"Invalid output format detected. Result starts with: {final_result[:200]}")
        return (
            "❌ *Format Error*\n\n"
            "The AI agent returned an invalid response format.\n\n"
            "This is usually due to the agent not following the structured output template.\n\n"
            "Please try your search again. If the problem persists, contact support."
        )

    # Validate final result and update validation log
    validation_log.end_time = datetime.now()

    # Check for Google Maps links in result
    google_maps_count = final_result.count('google.com/maps')
    validation_log.google_maps_links_count = google_maps_count

    # Check if restaurants in validation log have Google Maps links in the result
    all_restaurants = validation_log.phase1_restaurants + validation_log.phase2_restaurants
    for rest in all_restaurants:
        # Simple heuristic: if restaurant name appears in result and google maps link appears after it
        rest_name_pos = final_result.lower().find(rest.name.lower())
        if rest_name_pos >= 0:
            # Look for google maps link within 500 chars after restaurant name
            section_after = final_result[rest_name_pos:rest_name_pos+500]
            if 'google.com/maps' in section_after or '🗺️' in section_after:
                rest.has_google_maps_link = True

    # Check for availability indicators
    if 'Available Reservations' in final_result or '✅ Times:' in final_result:
        # Some availability found - determine which phase
        if validation_log.phase1_restaurants:
            for rest in validation_log.phase1_restaurants:
                if rest.name in final_result and '✅' in final_result[final_result.find(rest.name):final_result.find(rest.name)+300]:
                    validation_log.phase1_found_availability = True
                    rest.found_availability = True
                    break

        if validation_log.phase2_restaurants:
            for rest in validation_log.phase2_restaurants:
                if rest.name in final_result and '✅' in final_result[final_result.find(rest.name):final_result.find(rest.name)+300]:
                    validation_log.phase2_found_availability = True
                    rest.found_availability = True
                    break

    # Log validation results
    logger.info(f"Validation log: Phase1={len(validation_log.phase1_restaurants)} restaurants, "
                f"Phase2 triggered={validation_log.phase2_triggered}, "
                f"Google Maps links={google_maps_count}")

    return final_result
