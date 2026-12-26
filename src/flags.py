"""ISO country code to flag emoji and readable name helpers."""

from __future__ import annotations

COUNTRY_NAMES: dict[str, str] = {
    "US": "United States",
    "DE": "Germany",
    "NL": "Netherlands",
    "GB": "United Kingdom",
    "FR": "France",
    "CA": "Canada",
    "FI": "Finland",
    "SE": "Sweden",
    "CH": "Switzerland",
    "PL": "Poland",
    "AT": "Austria",
    "SG": "Singapore",
    "JP": "Japan",
    "KR": "South Korea",
    "HK": "Hong Kong",
    "TW": "Taiwan",
    "TR": "Turkey",
    "RU": "Russia",
    "UA": "Ukraine",
    "IR": "Iran",
    "AE": "UAE",
    "IN": "India",
    "AU": "Australia",
    "IT": "Italy",
    "ES": "Spain",
    "NO": "Norway",
    "DK": "Denmark",
    "BE": "Belgium",
    "CZ": "Czechia",
    "RO": "Romania",
    "BG": "Bulgaria",
    "HU": "Hungary",
    "IE": "Ireland",
    "LU": "Luxembourg",
    "EE": "Estonia",
    "LV": "Latvia",
    "LT": "Lithuania",
    "BR": "Brazil",
    "MX": "Mexico",
    "AR": "Argentina",
    "ZA": "South Africa",
    "IL": "Israel",
    "ID": "Indonesia",
    "MY": "Malaysia",
    "TH": "Thailand",
    "VN": "Vietnam",
    "PH": "Philippines",
    "XX": "Unknown",
}


def country_code_to_flag(code: str | None) -> str:
    """Convert a 2-letter ISO country code into its Unicode flag emoji."""
    if not code or len(code) != 2 or not code.isalpha():
        return "🌐"
    upper = code.upper()
    if upper == "XX":
        return "🌐"
    return chr(0x1F1E6 + ord(upper[0]) - ord("A")) + chr(0x1F1E6 + ord(upper[1]) - ord("A"))


def country_name(code: str | None) -> str:
    """Return a friendly country name for a 2-letter ISO code."""
    if not code:
        return "Unknown"
    upper = code.upper()
    return COUNTRY_NAMES.get(upper, upper)
