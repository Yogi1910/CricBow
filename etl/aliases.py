"""Build-time team / venue normalisation (canonical names for analytics)."""
from __future__ import annotations

# Franchise continuity + spelling — match historical app CSV conventions.
TEAM_ALIASES: dict[str, str] = {
    "Royal Challengers Bengaluru": "Royal Challengers Bangalore",
    "Kings XI Punjab": "Punjab Kings",
    "Delhi Daredevils": "Delhi Capitals",
    " Rising Pune Supergiant": "Rising Pune Supergiant",
    "Rising Pune Supergiants": "Rising Pune Supergiant",
    " Delhi Daredevils": "Delhi Capitals",
}

VENUE_ALIASES: dict[str, str] = {
    "Arun Jaitley Stadium": "Arun Jaitley Stadium Delhi",
    "Arun Jaitley Stadium, Delhi": "Arun Jaitley Stadium Delhi",
    "Feroz Shah Kotla": "Arun Jaitley Stadium Delhi",
    "Barabati Stadium": "Barsapara Cricket Stadium Guwahati",
    "Barsapara Cricket Stadium, Guwahati": "Barsapara Cricket Stadium Guwahati",
    "Bharat Ratna Shri Atal Bihari Vajpayee Ekana Cricket Stadium, Lucknow": (
        "Bharat Ratna Shri Atal Bihari Vajpayee Ekana Cricket Stadium Lucknow"
    ),
    "Brabourne Stadium": "Brabourne Stadium Mumbai",
    "Brabourne Stadium, Mumbai": "Brabourne Stadium Mumbai",
    "Dr DY Patil Sports Academy": "Dr DY Patil Sports Academy Mumbai",
    "Dr DY Patil Sports Academy, Mumbai": "Dr DY Patil Sports Academy Mumbai",
    "Eden Gardens, Kolkata": "Eden Gardens Kolkata",
    "Himachal Pradesh Cricket Association Stadium, Dharamsala": (
        "Himachal Pradesh Cricket Association Stadium Dharamsala"
    ),
    "M Chinnaswamy Stadium": "M Chinnaswamy Stadium Bengaluru",
    "M Chinnaswamy Stadium, Bengaluru": "M Chinnaswamy Stadium Bengaluru",
    "M.Chinnaswamy Stadium": "M Chinnaswamy Stadium Bengaluru",
    "MA Chidambaram Stadium": "MA Chidambaram Stadium Chepauk Chennai",
    "MA Chidambaram Stadium, Chepauk": "MA Chidambaram Stadium Chepauk Chennai",
    "MA Chidambaram Stadium, Chepauk, Chennai": "MA Chidambaram Stadium Chepauk Chennai",
    "Maharashtra Cricket Association Stadium": "Maharashtra Cricket Association Stadium Pune",
    "Maharashtra Cricket Association Stadium, Pune": (
        "Maharashtra Cricket Association Stadium Pune"
    ),
    "Narendra Modi Stadium, Ahmedabad": "Narendra Modi Stadium Ahmedabad",
    "Punjab Cricket Association IS Bindra Stadium": (
        "Punjab Cricket Association IS Bindra Stadium Mohali Chandigarh"
    ),
    "Punjab Cricket Association IS Bindra Stadium, Mohali": (
        "Punjab Cricket Association IS Bindra Stadium Mohali Chandigarh"
    ),
    "Punjab Cricket Association IS Bindra Stadium, Mohali, Chandigarh": (
        "Punjab Cricket Association IS Bindra Stadium Mohali Chandigarh"
    ),
    "Punjab Cricket Association Stadium, Mohali": (
        "Punjab Cricket Association IS Bindra Stadium Mohali Chandigarh"
    ),
    "Rajiv Gandhi International Stadium": (
        "Rajiv Gandhi International Stadium Uppal Hyderabad"
    ),
    "Rajiv Gandhi International Stadium, Uppal": (
        "Rajiv Gandhi International Stadium Uppal Hyderabad"
    ),
    "Rajiv Gandhi International Stadium, Uppal, Hyderabad": (
        "Rajiv Gandhi International Stadium Uppal Hyderabad"
    ),
    "Sardar Patel Stadium, Motera": "Sardar Patel Stadium Motera",
    "Saurashtra Cricket Association Stadium": "Saurashtra Cricket Association Stadium",
    "Sawai Mansingh Stadium": "Sawai Mansingh Stadium Jaipur",
    "Sawai Mansingh Stadium, Jaipur": "Sawai Mansingh Stadium Jaipur",
    "Vidarbha Cricket Association Stadium, Jamtha": (
        "Vidarbha Cricket Association Stadium Jamtha"
    ),
    "Wankhede Stadium": "Wankhede Stadium Mumbai",
    "Wankhede Stadium, Mumbai": "Wankhede Stadium Mumbai",
    "Zayed Cricket Stadium, Abu Dhabi": "Zayed Cricket Stadium Abu Dhabi",
}


def normalize_team(name: str | None) -> str:
    if name is None:
        return ""
    text = str(name).strip()
    return TEAM_ALIASES.get(text, text)


def normalize_venue(name: str | None) -> str:
    if name is None:
        return ""
    text = str(name).strip()
    return VENUE_ALIASES.get(text, text)


def normalize_season(season) -> str:
    """Map Cricsheet seasons like 2007/08 → 2008 (app uses calendar end year)."""
    if season is None:
        return ""
    text = str(season).strip()
    if text == "2020/21":
        return "2020"
    if "/" in text:
        left, right = text.split("/", 1)
        if len(right) == 2 and len(left) >= 2:
            return left[:2] + right
        return right or left
    return text
