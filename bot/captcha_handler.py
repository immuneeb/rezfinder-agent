"""
Captcha Handler - Manages captcha detection and user notification flow.
"""

import asyncio
import logging
from typing import Optional

logger = logging.getLogger(__name__)


class CaptchaHandler:
    """
    Handles captcha detection and coordinates with user to solve them.

    Flow:
    1. Agent detects captcha/auth wall
    2. Handler sends noVNC link to user via Telegram
    3. Handler waits for user to reply "done"
    4. Agent resumes browsing
    """

    def __init__(self):
        # Track which users are currently solving captchas
        self._waiting_users: dict[int, asyncio.Event] = {}

    def set_waiting(self, user_id: int) -> None:
        """Mark user as waiting to solve a captcha."""
        self._waiting_users[user_id] = asyncio.Event()
        logger.info(f"User {user_id} is now solving a captcha")

    def is_waiting_for_user(self, user_id: int) -> bool:
        """Check if we're waiting for this user to solve a captcha."""
        return user_id in self._waiting_users and not self._waiting_users[user_id].is_set()

    def mark_captcha_solved(self, user_id: int) -> None:
        """Mark the captcha as solved by the user."""
        if user_id in self._waiting_users:
            self._waiting_users[user_id].set()
            logger.info(f"User {user_id} has solved the captcha")

    async def wait_for_solution(self, user_id: int, timeout: float = 120) -> bool:
        """
        Wait for the user to solve the captcha.

        Args:
            user_id: The Telegram user ID
            timeout: Maximum seconds to wait

        Returns:
            True if solved, False if timed out
        """
        if user_id not in self._waiting_users:
            return True

        try:
            await asyncio.wait_for(
                self._waiting_users[user_id].wait(),
                timeout=timeout
            )
            return True
        except asyncio.TimeoutError:
            logger.warning(f"Captcha timeout for user {user_id}")
            return False

    def clear_user(self, user_id: int) -> None:
        """Clear user from waiting state."""
        if user_id in self._waiting_users:
            del self._waiting_users[user_id]


def get_novnc_url(host: str = "localhost", port: str = "6080") -> str:
    """
    Generate the noVNC URL for the user to access the browser.

    Args:
        host: The host where noVNC is running
        port: The noVNC port

    Returns:
        The full noVNC URL with autoconnect
    """
    return f"http://{host}:{port}/vnc.html?autoconnect=true"


def detect_captcha_in_page(page_content: str) -> bool:
    """
    Check if page content contains captcha indicators.

    Args:
        page_content: The HTML or text content of the page

    Returns:
        True if captcha detected
    """
    captcha_indicators = [
        "verify you are human",
        "i'm not a robot",
        "captcha",
        "security check",
        "prove you're human",
        "are you a robot",
        "bot detection",
        "cloudflare",
        "challenge-running",
        "cf-browser-verification",
        "recaptcha",
        "hcaptcha",
    ]

    content_lower = page_content.lower()
    return any(indicator in content_lower for indicator in captcha_indicators)


def detect_auth_wall(page_content: str) -> bool:
    """
    Check if page content contains authentication/login walls.

    Args:
        page_content: The HTML or text content of the page

    Returns:
        True if auth wall detected
    """
    auth_indicators = [
        "sign in to continue",
        "log in to continue",
        "please log in",
        "create an account",
        "sign up to",
        "login required",
        "authentication required",
    ]

    content_lower = page_content.lower()
    return any(indicator in content_lower for indicator in auth_indicators)
