"""
Search Validation & Logging System

Tracks agent actions during restaurant search to ensure:
1. Phase 2 (Google Maps) is triggered when Phase 1 fails
2. Google Maps links are generated for all restaurants
3. All platforms (Resy, OpenTable, website) are checked as claimed

User can retrieve logs by sending "Show the work" or "Logs" after a search.
"""

from dataclasses import dataclass, field
from typing import List, Dict, Optional
from datetime import datetime
import json


@dataclass
class RestaurantCheck:
    """Tracks checks for a single restaurant"""
    name: str
    checked_resy: bool = False
    checked_opentable: bool = False
    checked_website: bool = False
    found_availability: bool = False
    availability_source: Optional[str] = None  # Which platform had availability
    has_google_maps_link: bool = False

    def platforms_checked(self) -> List[str]:
        """Return list of platforms actually checked"""
        platforms = []
        if self.checked_resy:
            platforms.append("Resy")
        if self.checked_opentable:
            platforms.append("OpenTable")
        if self.checked_website:
            platforms.append("Website")
        return platforms

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "checked_resy": self.checked_resy,
            "checked_opentable": self.checked_opentable,
            "checked_website": self.checked_website,
            "found_availability": self.found_availability,
            "availability_source": self.availability_source,
            "has_google_maps_link": self.has_google_maps_link,
            "platforms_checked": self.platforms_checked()
        }


@dataclass
class SearchValidationLog:
    """Tracks the entire search process"""
    search_id: str
    query: str
    start_time: datetime
    end_time: Optional[datetime] = None

    # Phase 1 tracking
    phase1_started: bool = False
    phase1_eater_searched: bool = False
    phase1_infatuation_searched: bool = False
    phase1_restaurants: List[RestaurantCheck] = field(default_factory=list)
    phase1_found_availability: bool = False

    # Phase 2 tracking
    phase2_triggered: bool = False
    phase2_google_maps_opened: bool = False
    phase2_restaurants: List[RestaurantCheck] = field(default_factory=list)
    phase2_found_availability: bool = False

    # Overall validation
    google_maps_links_count: int = 0
    missing_google_maps_links: List[str] = field(default_factory=list)

    # Issues detected
    issues: List[str] = field(default_factory=list)

    def add_phase1_restaurant(self, name: str) -> RestaurantCheck:
        """Add a restaurant to Phase 1 tracking"""
        rest = RestaurantCheck(name=name)
        self.phase1_restaurants.append(rest)
        return rest

    def add_phase2_restaurant(self, name: str) -> RestaurantCheck:
        """Add a restaurant to Phase 2 tracking"""
        rest = RestaurantCheck(name=name)
        self.phase2_restaurants.append(rest)
        return rest

    def get_restaurant(self, name: str) -> Optional[RestaurantCheck]:
        """Find restaurant in Phase 1 or Phase 2"""
        for rest in self.phase1_restaurants:
            if rest.name.lower() == name.lower():
                return rest
        for rest in self.phase2_restaurants:
            if rest.name.lower() == name.lower():
                return rest
        return None

    def validate(self) -> List[str]:
        """Run validation checks and return list of issues"""
        issues = []

        # Check if Phase 2 was triggered when needed
        if self.phase1_started and not self.phase1_found_availability and not self.phase2_triggered:
            issues.append("❌ Phase 2 (Google Maps fallback) was NOT triggered despite Phase 1 finding no availability")

        # Check for missing Google Maps links
        all_restaurants = self.phase1_restaurants + self.phase2_restaurants
        for rest in all_restaurants:
            if not rest.has_google_maps_link:
                issues.append(f"❌ Missing Google Maps link for: {rest.name}")
                self.missing_google_maps_links.append(rest.name)

        # Check for incomplete platform checks
        for rest in all_restaurants:
            if rest.found_availability and rest.availability_source:
                # If availability found, we should have stopped checking other platforms (OK)
                pass
            elif not rest.found_availability:
                # If no availability, should have checked all platforms
                if not (rest.checked_resy and rest.checked_opentable and rest.checked_website):
                    platforms_checked = rest.platforms_checked()
                    if len(platforms_checked) < 3:
                        issues.append(f"⚠️ {rest.name}: Only checked {platforms_checked}, should check all 3 platforms when no availability")

        self.issues = issues
        return issues

    def generate_summary(self) -> str:
        """Generate human-readable summary for 'Show the work' command"""
        summary = []
        summary.append("=" * 60)
        summary.append("🔍 SEARCH VALIDATION REPORT")
        summary.append("=" * 60)
        summary.append(f"Query: {self.query}")
        summary.append(f"Search ID: {self.search_id}")
        if self.end_time:
            duration = (self.end_time - self.start_time).total_seconds()
            summary.append(f"Duration: {duration:.1f} seconds")
        summary.append("")

        # Phase 1 Summary
        summary.append("📊 PHASE 1: Curated Lists (Eater/Infatuation)")
        summary.append(f"   Started: {'✅ Yes' if self.phase1_started else '❌ No'}")
        summary.append(f"   Eater searched: {'✅ Yes' if self.phase1_eater_searched else '❌ No'}")
        summary.append(f"   Infatuation searched: {'✅ Yes' if self.phase1_infatuation_searched else '❌ No'}")
        summary.append(f"   Restaurants checked: {len(self.phase1_restaurants)}")

        if self.phase1_restaurants:
            for rest in self.phase1_restaurants:
                platforms = ", ".join(rest.platforms_checked())
                avail_status = f"✅ Found on {rest.availability_source}" if rest.found_availability else "❌ No availability"
                maps_status = "🗺️ ✅" if rest.has_google_maps_link else "🗺️ ❌"
                summary.append(f"      • {rest.name}: {platforms} | {avail_status} | {maps_status}")

        summary.append(f"   Found availability: {'✅ Yes' if self.phase1_found_availability else '❌ No'}")
        summary.append("")

        # Phase 2 Summary
        summary.append("🗺️ PHASE 2: Google Maps Bottom-Up Search")
        summary.append(f"   Should trigger: {'✅ Yes (Phase 1 found nothing)' if not self.phase1_found_availability else '❌ No (Phase 1 found results)'}")
        summary.append(f"   Actually triggered: {'✅ Yes' if self.phase2_triggered else '❌ No'}")

        if self.phase2_triggered:
            summary.append(f"   Google Maps opened: {'✅ Yes' if self.phase2_google_maps_opened else '❌ No'}")
            summary.append(f"   Restaurants checked: {len(self.phase2_restaurants)}")

            if self.phase2_restaurants:
                for rest in self.phase2_restaurants:
                    platforms = ", ".join(rest.platforms_checked())
                    avail_status = f"✅ Found on {rest.availability_source}" if rest.found_availability else "❌ No availability"
                    maps_status = "🗺️ ✅" if rest.has_google_maps_link else "🗺️ ❌"
                    summary.append(f"      • {rest.name}: {platforms} | {avail_status} | {maps_status}")

            summary.append(f"   Found availability: {'✅ Yes' if self.phase2_found_availability else '❌ No'}")
        summary.append("")

        # Validation Results
        issues = self.validate()
        summary.append("✓ VALIDATION RESULTS")
        if not issues:
            summary.append("   ✅ All validation checks passed!")
        else:
            summary.append(f"   ⚠️ Found {len(issues)} issue(s):")
            for issue in issues:
                summary.append(f"   {issue}")

        summary.append("")
        summary.append("=" * 60)

        return "\n".join(summary)

    def to_json(self) -> str:
        """Serialize to JSON for storage"""
        data = {
            "search_id": self.search_id,
            "query": self.query,
            "start_time": self.start_time.isoformat(),
            "end_time": self.end_time.isoformat() if self.end_time else None,
            "phase1_started": self.phase1_started,
            "phase1_eater_searched": self.phase1_eater_searched,
            "phase1_infatuation_searched": self.phase1_infatuation_searched,
            "phase1_restaurants": [r.to_dict() for r in self.phase1_restaurants],
            "phase1_found_availability": self.phase1_found_availability,
            "phase2_triggered": self.phase2_triggered,
            "phase2_google_maps_opened": self.phase2_google_maps_opened,
            "phase2_restaurants": [r.to_dict() for r in self.phase2_restaurants],
            "phase2_found_availability": self.phase2_found_availability,
            "google_maps_links_count": self.google_maps_links_count,
            "missing_google_maps_links": self.missing_google_maps_links,
            "issues": self.issues
        }
        return json.dumps(data, indent=2)

    @classmethod
    def from_json(cls, json_str: str) -> 'SearchValidationLog':
        """Deserialize from JSON"""
        data = json.loads(json_str)
        log = cls(
            search_id=data["search_id"],
            query=data["query"],
            start_time=datetime.fromisoformat(data["start_time"]),
            end_time=datetime.fromisoformat(data["end_time"]) if data["end_time"] else None
        )
        log.phase1_started = data["phase1_started"]
        log.phase1_eater_searched = data["phase1_eater_searched"]
        log.phase1_infatuation_searched = data["phase1_infatuation_searched"]
        log.phase1_found_availability = data["phase1_found_availability"]
        log.phase2_triggered = data["phase2_triggered"]
        log.phase2_google_maps_opened = data["phase2_google_maps_opened"]
        log.phase2_found_availability = data["phase2_found_availability"]
        log.google_maps_links_count = data["google_maps_links_count"]
        log.missing_google_maps_links = data["missing_google_maps_links"]
        log.issues = data["issues"]

        # Reconstruct restaurant checks
        for rest_data in data["phase1_restaurants"]:
            rest = RestaurantCheck(name=rest_data["name"])
            rest.checked_resy = rest_data["checked_resy"]
            rest.checked_opentable = rest_data["checked_opentable"]
            rest.checked_website = rest_data["checked_website"]
            rest.found_availability = rest_data["found_availability"]
            rest.availability_source = rest_data.get("availability_source")
            rest.has_google_maps_link = rest_data["has_google_maps_link"]
            log.phase1_restaurants.append(rest)

        for rest_data in data["phase2_restaurants"]:
            rest = RestaurantCheck(name=rest_data["name"])
            rest.checked_resy = rest_data["checked_resy"]
            rest.checked_opentable = rest_data["checked_opentable"]
            rest.checked_website = rest_data["checked_website"]
            rest.found_availability = rest_data["found_availability"]
            rest.availability_source = rest_data.get("availability_source")
            rest.has_google_maps_link = rest_data["has_google_maps_link"]
            log.phase2_restaurants.append(rest)

        return log


# Global store for validation logs (keyed by user_id)
validation_logs: Dict[int, SearchValidationLog] = {}


def get_latest_log(user_id: int) -> Optional[SearchValidationLog]:
    """Get the most recent validation log for a user"""
    return validation_logs.get(user_id)


def set_log(user_id: int, log: SearchValidationLog):
    """Store validation log for a user"""
    validation_logs[user_id] = log
