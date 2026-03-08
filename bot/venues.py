"""
Venue configurations and discovery for NYC restaurants/bars.
"""

# Popular NYC venues organized by type - used as fallback/suggestions
SAMPLE_VENUES = {
    "italian": [
        {"name": "Carbone", "url": "https://resy.com/cities/new-york-ny/venues/carbone", "location": "Greenwich Village", "type": "resy", "address": "181 Thompson St", "rating": 4.7, "price": "$$$$"},
        {"name": "L'Artusi", "url": "https://resy.com/cities/new-york-ny/venues/lartusi", "location": "West Village", "type": "resy", "address": "228 W 10th St", "rating": 4.6, "price": "$$$"},
        {"name": "Via Carota", "url": "https://resy.com/cities/new-york-ny/venues/via-carota", "location": "West Village", "type": "resy", "address": "51 Grove St", "rating": 4.5, "price": "$$$"},
        {"name": "Don Angie", "url": "https://resy.com/cities/new-york-ny/venues/don-angie", "location": "West Village", "type": "resy", "address": "103 Greenwich Ave", "rating": 4.6, "price": "$$$"},
    ],
    "steakhouse": [
        {"name": "Peter Luger", "url": "https://www.opentable.com/peter-luger-steak-house", "location": "Williamsburg", "type": "opentable", "address": "178 Broadway, Brooklyn", "rating": 4.4, "price": "$$$$"},
        {"name": "Cote", "url": "https://resy.com/cities/new-york-ny/venues/cote", "location": "Flatiron", "type": "resy", "address": "16 W 22nd St", "rating": 4.7, "price": "$$$$"},
        {"name": "Keens Steakhouse", "url": "https://www.opentable.com/keens-steakhouse", "location": "Midtown", "type": "opentable", "address": "72 W 36th St", "rating": 4.5, "price": "$$$$"},
        {"name": "Wolfgang's Steakhouse", "url": "https://www.opentable.com/wolfgangs-steakhouse-midtown", "location": "Midtown", "type": "opentable", "address": "409 Greenwich St", "rating": 4.4, "price": "$$$$"},
    ],
    "sushi": [
        {"name": "Sushi Nakazawa", "url": "https://resy.com/cities/new-york-ny/venues/sushi-nakazawa", "location": "West Village", "type": "resy", "address": "23 Commerce St", "rating": 4.8, "price": "$$$$"},
        {"name": "Shuko", "url": "https://resy.com/cities/new-york-ny/venues/shuko", "location": "Union Square", "type": "resy", "address": "47 E 12th St", "rating": 4.7, "price": "$$$$"},
        {"name": "Sugarfish", "url": "https://resy.com/cities/new-york-ny/venues/sugarfish-flatiron", "location": "Flatiron", "type": "resy", "address": "33 E 20th St", "rating": 4.5, "price": "$$$"},
    ],
    "french": [
        {"name": "Le Coucou", "url": "https://resy.com/cities/new-york-ny/venues/le-coucou", "location": "SoHo", "type": "resy", "address": "138 Lafayette St", "rating": 4.6, "price": "$$$$"},
        {"name": "Balthazar", "url": "https://resy.com/cities/new-york-ny/venues/balthazar", "location": "SoHo", "type": "resy", "address": "80 Spring St", "rating": 4.4, "price": "$$$"},
        {"name": "Le Bernardin", "url": "https://www.opentable.com/le-bernardin", "location": "Midtown", "type": "opentable", "address": "155 W 51st St", "rating": 4.8, "price": "$$$$"},
    ],
    "jazz": [
        {"name": "Mezzrow", "url": "https://www.smallslive.com/", "location": "West Village", "type": "smallslive", "address": "163 W 10th St", "rating": 4.8, "price": "$$"},
        {"name": "Smalls Jazz Club", "url": "https://www.smallslive.com/", "location": "West Village", "type": "smallslive", "address": "183 W 10th St", "rating": 4.7, "price": "$$"},
        {"name": "The Django", "url": "https://resy.com/cities/new-york-ny/venues/the-django", "location": "TriBeCa", "type": "resy", "address": "2 Avenue of the Americas", "rating": 4.4, "price": "$$$"},
        {"name": "Blue Note", "url": "https://www.bluenotejazz.com/nyc/", "location": "Greenwich Village", "type": "bluenote", "address": "131 W 3rd St", "rating": 4.5, "price": "$$$"},
    ],
    "romantic": [
        {"name": "One If By Land, Two If By Sea", "url": "https://resy.com/cities/new-york-ny/venues/one-if-by-land-two-if-by-sea", "location": "West Village", "type": "resy", "address": "17 Barrow St", "rating": 4.5, "price": "$$$$"},
        {"name": "The River Cafe", "url": "https://www.opentable.com/the-river-cafe", "location": "Brooklyn", "type": "opentable", "address": "1 Water St, Brooklyn", "rating": 4.6, "price": "$$$$"},
        {"name": "Gramercy Tavern", "url": "https://resy.com/cities/new-york-ny/venues/gramercy-tavern", "location": "Gramercy", "type": "resy", "address": "42 E 20th St", "rating": 4.6, "price": "$$$$"},
    ],
    "trendy": [
        {"name": "Tatiana", "url": "https://resy.com/cities/new-york-ny/venues/tatiana", "location": "Lincoln Center", "type": "resy", "address": "10 Lincoln Center Plaza", "rating": 4.5, "price": "$$$"},
        {"name": "Four Horsemen", "url": "https://resy.com/cities/new-york-ny/venues/four-horsemen", "location": "Williamsburg", "type": "resy", "address": "295 Grand St, Brooklyn", "rating": 4.6, "price": "$$$"},
        {"name": "Dhamaka", "url": "https://resy.com/cities/new-york-ny/venues/dhamaka", "location": "Lower East Side", "type": "resy", "address": "119 Delancey St", "rating": 4.5, "price": "$$"},
    ],
}

# Neighborhoods mapping for location parsing
NEIGHBORHOODS = {
    "village": ["Greenwich Village", "West Village", "East Village"],
    "west village": ["West Village"],
    "greenwich": ["Greenwich Village"],
    "east village": ["East Village"],
    "tribeca": ["TriBeCa"],
    "soho": ["SoHo"],
    "les": ["Lower East Side"],
    "lower east side": ["Lower East Side"],
    "midtown": ["Midtown"],
    "downtown": ["TriBeCa", "SoHo", "Greenwich Village", "West Village", "East Village", "Lower East Side", "Financial District"],
    "uptown": ["Upper West Side", "Upper East Side"],
    "uws": ["Upper West Side"],
    "ues": ["Upper East Side"],
    "flatiron": ["Flatiron"],
    "gramercy": ["Gramercy"],
    "chelsea": ["Chelsea"],
    "williamsburg": ["Williamsburg"],
    "brooklyn": ["Williamsburg", "Brooklyn Heights", "DUMBO", "Park Slope"],
}

# Cuisine/vibe keywords to category mapping
CUISINE_KEYWORDS = {
    "italian": ["italian", "pasta", "pizza", "trattoria"],
    "steakhouse": ["steakhouse", "steak", "meat", "beef", "chophouse"],
    "sushi": ["sushi", "japanese", "omakase", "sashimi"],
    "french": ["french", "bistro", "brasserie"],
    "jazz": ["jazz", "listening bar", "live music", "blues"],
    "romantic": ["romantic", "date night", "intimate", "cozy"],
    "trendy": ["trendy", "hot", "new", "buzzy", "hip"],
}


def detect_cuisine_type(query: str) -> str:
    """Detect cuisine/venue type from query."""
    query_lower = query.lower()
    for cuisine, keywords in CUISINE_KEYWORDS.items():
        if any(kw in query_lower for kw in keywords):
            return cuisine
    return "general"


def get_venues_for_query(query: str) -> list:
    """Get relevant venues based on the query."""
    cuisine = detect_cuisine_type(query)

    if cuisine in SAMPLE_VENUES:
        return SAMPLE_VENUES[cuisine]

    # For general queries, return a mix
    all_venues = []
    for venues in SAMPLE_VENUES.values():
        all_venues.extend(venues[:2])  # Take top 2 from each category
    return all_venues[:6]  # Return max 6


def build_resy_search_url(cuisine: str, location: str, date: str, party_size: int) -> str:
    """Build a Resy search URL."""
    base = "https://resy.com/cities/new-york-ny"

    # Map cuisine to Resy cuisine filter
    cuisine_map = {
        "italian": "italian",
        "steakhouse": "steakhouse",
        "sushi": "japanese",
        "french": "french",
        "romantic": "",  # Use neighborhood filter
    }

    cuisine_param = cuisine_map.get(cuisine, "")

    url = f"{base}?date={date}&seats={party_size}"
    if cuisine_param:
        url += f"&cuisine={cuisine_param}"

    return url


def build_opentable_search_url(cuisine: str, location: str, date: str, time: str, party_size: int) -> str:
    """Build an OpenTable search URL."""
    base = "https://www.opentable.com/s"

    # Format: /s?covers=2&dateTime=2025-01-03T19:00&term=italian&near=new%20york
    url = f"{base}?covers={party_size}&dateTime={date}T{time}&near=new%20york"
    if cuisine and cuisine != "general":
        url += f"&term={cuisine}"

    return url
