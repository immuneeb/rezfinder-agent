"""
Tests for output format validation in agent_workflow.py

These tests verify that the bot rejects conversational responses and only accepts
properly formatted restaurant search results.
"""

from typing import Tuple
import pytest


def validate_output_format(result: str) -> Tuple[bool, str]:
    """
    Validate that the output matches expected format.
    Returns (is_valid, error_message)
    """
    if not result:
        return False, "Empty result"

    # Check for valid format indicators
    valid_format_indicators = [
        '🍽️',  # Available Reservations format
        '🚫',  # No Availability Found format
        'Available Reservations',
        'No Availability Found'
    ]

    has_valid_format = any(indicator in result for indicator in valid_format_indicators)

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

    is_conversational = any(phrase in result for phrase in conversational_indicators)

    if is_conversational:
        return False, "Contains conversational text"

    if not has_valid_format:
        return False, "Missing required format indicators"

    return True, "Valid format"


class TestOutputValidation:
    """Test cases for output format validation"""

    def test_valid_format_with_results(self):
        """Test that valid formatted output with results is accepted"""
        valid_output = """🍽️ **Available Reservations for Friday, January 29**

**⭐ Top Picks (from Eater/Infatuation)**

**Carbone** - Classic Italian-American in Greenwich Village
✅ Times: 6:00 PM, 7:30 PM, 9:00 PM
📍 Greenwich Village, 181 Thompson St
💰 $$$$
📱 Book: Resy: https://resy.com/cities/ny/carbone
🔍 Checked: Resy ✓, OpenTable ✓
🗺️ https://google.com/maps/search/?api=1&query=Carbone+Greenwich+Village+NYC
"""
        is_valid, msg = validate_output_format(valid_output)
        assert is_valid, f"Valid output rejected: {msg}"

    def test_valid_format_no_results(self):
        """Test that valid 'no results' format is accepted"""
        valid_output = """🚫 **No Availability Found**

Searched 15+ restaurants including curated picks and highly-rated alternatives.
Suggestions:
- Try a different date or time window
- Expand search area to neighboring neighborhoods
- Check Resy.com or OpenTable directly for cancellations
"""
        is_valid, msg = validate_output_format(valid_output)
        assert is_valid, f"Valid no-results output rejected: {msg}"

    def test_conversational_response_rejected(self):
        """Test that conversational responses are rejected"""
        conversational_output = "All done! Would you like me to check any other restaurants or help you make a reservation at Miss Ada?"
        is_valid, msg = validate_output_format(conversational_output)
        assert not is_valid, "Conversational response was incorrectly accepted"
        assert "conversational" in msg.lower(), f"Wrong error message: {msg}"

    def test_conversational_with_let_me_know(self):
        """Test rejection of 'Let me know if' phrases"""
        conversational_output = "I found some restaurants. Let me know if you need more options!"
        is_valid, msg = validate_output_format(conversational_output)
        assert not is_valid, "Conversational response was incorrectly accepted"

    def test_conversational_with_can_i_help(self):
        """Test rejection of 'Can I help' phrases"""
        conversational_output = "Can I help you with anything else?"
        is_valid, msg = validate_output_format(conversational_output)
        assert not is_valid, "Conversational response was incorrectly accepted"

    def test_missing_format_indicators(self):
        """Test that output without format indicators is rejected"""
        invalid_output = """Here are some restaurants I found:

Carbone - Italian restaurant
Times available at 6pm and 7pm
"""
        is_valid, msg = validate_output_format(invalid_output)
        assert not is_valid, "Output without format indicators was incorrectly accepted"
        assert "format indicators" in msg.lower(), f"Wrong error message: {msg}"

    def test_empty_result(self):
        """Test that empty results are rejected"""
        is_valid, msg = validate_output_format("")
        assert not is_valid, "Empty result was incorrectly accepted"
        assert "empty" in msg.lower(), f"Wrong error message: {msg}"

    def test_valid_with_alternative_emoji(self):
        """Test that output with alternative emoji format is accepted"""
        valid_output = """🚫 **No Availability Found**

Checked multiple restaurants but none had availability.
"""
        is_valid, msg = validate_output_format(valid_output)
        assert is_valid, f"Valid output with 🚫 emoji rejected: {msg}"


if __name__ == "__main__":
    # Run tests manually
    test = TestOutputValidation()

    print("Running output validation tests...\n")

    tests = [
        ("Valid format with results", test.test_valid_format_with_results),
        ("Valid format no results", test.test_valid_format_no_results),
        ("Reject conversational response", test.test_conversational_response_rejected),
        ("Reject 'Let me know if'", test.test_conversational_with_let_me_know),
        ("Reject 'Can I help'", test.test_conversational_with_can_i_help),
        ("Reject missing format indicators", test.test_missing_format_indicators),
        ("Reject empty result", test.test_empty_result),
        ("Accept alternative emoji", test.test_valid_with_alternative_emoji),
    ]

    passed = 0
    failed = 0

    for name, test_func in tests:
        try:
            test_func()
            print(f"✅ PASS: {name}")
            passed += 1
        except AssertionError as e:
            print(f"❌ FAIL: {name}")
            print(f"   {str(e)}")
            failed += 1

    print(f"\n{'='*60}")
    print(f"Results: {passed} passed, {failed} failed")
    print(f"{'='*60}")

    if failed > 0:
        exit(1)
