"""Air quality presets, AQI/PM2.5 conversions, and optional live Open-Meteo lookup."""

import json
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Dict, List, Optional, Tuple

from src.models import AirQualityContext


CITY_PRESETS: Dict[str, Dict[str, Any]] = {
    "Delhi NCR, India": {
        "lat": 28.6139,
        "lon": 77.2090,
        "default_aqi": 345,
        "temperature_c": 13.0,
        "inversion_risk": "High",
        "notes": "Severe winter radiation inversion & regional biomass/traffic trapping.",
    },
    "Lahore, Pakistan": {
        "lat": 31.5204,
        "lon": 74.3587,
        "default_aqi": 315,
        "temperature_c": 14.0,
        "inversion_risk": "High",
        "notes": "Persistent cold-air dome trapping urban diesel, kiln, and crop smoke.",
    },
    "Beijing, China": {
        "lat": 39.9042,
        "lon": 116.4074,
        "default_aqi": 165,
        "temperature_c": 2.0,
        "inversion_risk": "Moderate",
        "notes": "Winter heating season episodes aggravated by calm winds.",
    },
    "Salt Lake City, USA": {
        "lat": 40.7608,
        "lon": -111.8910,
        "default_aqi": 138,
        "temperature_c": -1.0,
        "inversion_risk": "High",
        "notes": "Mountain-basin cold pool inversion trapping valley vehicle emissions.",
    },
    "Milan (Po Valley), Italy": {
        "lat": 45.4642,
        "lon": 9.1900,
        "default_aqi": 145,
        "temperature_c": 4.0,
        "inversion_risk": "High",
        "notes": "Alpine-sheltered basin stagnates winter traffic and wood-stove PM2.5.",
    },
    "Bengaluru, India": {
        "lat": 12.9716,
        "lon": 77.5946,
        "default_aqi": 95,
        "temperature_c": 20.0,
        "inversion_risk": "Low",
        "notes": "Morning traffic corridors accumulate moderate winter haze.",
    },
    "London, UK": {
        "lat": 51.5074,
        "lon": -0.1278,
        "default_aqi": 78,
        "temperature_c": 6.0,
        "inversion_risk": "Moderate",
        "notes": "Calm winter high-pressure days elevate NO2 and wood-burning PM2.5.",
    },
}

# US EPA PM2.5 (ug/m3) to AQI breakpoints: (c_low, c_high, i_low, i_high)
PM25_BREAKPOINTS: List[Tuple[float, float, int, int]] = [
    (0.0, 9.0, 0, 50),
    (9.1, 35.4, 51, 100),
    (35.5, 55.4, 101, 150),
    (55.5, 125.4, 151, 200),
    (125.5, 225.4, 201, 300),
    (225.5, 500.4, 301, 500),
]

_LIVE_CACHE: Dict[str, Tuple[float, Dict[str, Any]]] = {}
_CACHE_TTL_SECONDS = 900  # 15 minutes


def pm25_to_aqi(pm25: float) -> int:
    """Convert PM2.5 concentration (ug/m3) to US EPA AQI scale."""
    val = max(0.0, round(float(pm25), 1))
    for c_low, c_high, i_low, i_high in PM25_BREAKPOINTS:
        if c_low <= val <= c_high:
            return round(((i_high - i_low) / (c_high - c_low)) * (val - c_low) + i_low)
    return min(999, round(500 + (val - 500.4) * 0.8))


def aqi_to_pm25(aqi: int) -> float:
    """Estimate PM2.5 concentration (ug/m3) from an AQI value."""
    val = max(0, min(999, int(aqi)))
    for c_low, c_high, i_low, i_high in PM25_BREAKPOINTS:
        if i_low <= val <= i_high:
            pm25 = ((val - i_low) / (i_high - i_low)) * (c_high - c_low) + c_low
            return round(pm25, 1)
    return round(225.5 + (val - 301) * 1.1, 1)


def classify_aqi_severity(aqi: int) -> str:
    """Classify AQI into clear actionable severity tiers."""
    if aqi <= 50:
        return "Good"
    if aqi <= 100:
        return "Moderate"
    if aqi <= 200:
        return "Poor"
    if aqi <= 300:
        return "Very Poor"
    return "Severe"


def compute_inversion_windows(aqi: int, temperature_c: Optional[float]) -> Tuple[str, str, str]:
    """Return (inversion_risk, best_ventilation_window, peak_smog_hours)."""
    if aqi >= 250 or (temperature_c is not None and temperature_c <= 8.0 and aqi >= 140):
        inversion_risk = "High"
    elif aqi >= 110 or (temperature_c is not None and temperature_c <= 14.0):
        inversion_risk = "Moderate"
    else:
        inversion_risk = "Low"

    if aqi > 300:
        best_window = "Keep windows sealed; use filtered air (brief 10-min purge at 14:30 only if indoor smoke builds)"
    elif aqi > 200:
        best_window = "14:00 – 15:30 (15-min cross-ventilation only; keep purifier running)"
    elif aqi > 100:
        best_window = "13:30 – 16:00 (Peak afternoon mixing lowers ground-level PM2.5)"
    else:
        best_window = "11:00 – 17:00 (Safe natural ventilation window)"

    peak_hours = "06:00 – 10:30 & 18:30 – 23:30"
    return inversion_risk, best_window, peak_hours


def _fetch_open_meteo_live(lat: float, lon: float) -> Optional[Dict[str, Any]]:
    """Fetch live PM2.5 and US AQI from Open-Meteo (no key required) with TTL cache."""
    cache_key = f"{lat:.3f},{lon:.3f}"
    now = time.time()
    cached = _LIVE_CACHE.get(cache_key)
    if cached and (now - cached[0]) < _CACHE_TTL_SECONDS:
        return cached[1]

    query = urllib.parse.urlencode(
        {
            "latitude": f"{lat:.4f}",
            "longitude": f"{lon:.4f}",
            "current": "pm2_5,us_aqi",
        }
    )
    url = f"https://air-quality-api.open-meteo.com/v1/air-quality?{query}"
    req = urllib.request.Request(url, headers={"User-Agent": "SmogShield/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=4.0) as resp:
            if resp.status != 200:
                return None
            data = json.loads(resp.read().decode("utf-8"))
            current = data.get("current", {})
            pm25 = current.get("pm2_5")
            us_aqi = current.get("us_aqi")
            if pm25 is None and us_aqi is None:
                return None
            result = {
                "pm25": round(float(pm25), 1) if pm25 is not None else aqi_to_pm25(int(us_aqi)),
                "aqi": int(us_aqi) if us_aqi is not None else pm25_to_aqi(float(pm25)),
            }
            _LIVE_CACHE[cache_key] = (now, result)
            return result
    except (urllib.error.URLError, TimeoutError, ValueError, OSError):
        return None


def list_city_presets() -> List[Dict[str, Any]]:
    """Return preset city profiles for frontend selection."""
    return [
        {
            "name": name,
            "default_aqi": info["default_aqi"],
            "pm25_ug_m3": aqi_to_pm25(info["default_aqi"]),
            "severity_tier": classify_aqi_severity(info["default_aqi"]),
            "temperature_c": info["temperature_c"],
            "inversion_risk": info["inversion_risk"],
            "notes": info["notes"],
        }
        for name, info in CITY_PRESETS.items()
    ]


def resolve_air_quality_context(
    location: str,
    explicit_aqi: Optional[int] = None,
    use_live_aqi: bool = False,
) -> AirQualityContext:
    """Build an AirQualityContext from user input, presets, or optional live fetch."""
    preset = CITY_PRESETS.get(location)
    temperature_c = preset["temperature_c"] if preset else 12.0

    if explicit_aqi is not None:
        aqi = explicit_aqi
        pm25 = aqi_to_pm25(aqi)
        source = "custom"
    elif use_live_aqi and preset is not None:
        live = _fetch_open_meteo_live(preset["lat"], preset["lon"])
        if live is not None:
            aqi = live["aqi"]
            pm25 = live["pm25"]
            source = "live_open_meteo"
        else:
            aqi = preset["default_aqi"]
            pm25 = aqi_to_pm25(aqi)
            source = "preset_fallback"
    elif preset is not None:
        aqi = preset["default_aqi"]
        pm25 = aqi_to_pm25(aqi)
        source = "preset"
    else:
        aqi = 180
        pm25 = aqi_to_pm25(aqi)
        source = "custom_default"

    severity = classify_aqi_severity(aqi)
    inversion_risk, best_window, peak_hours = compute_inversion_windows(aqi, temperature_c)
    if preset and explicit_aqi is None and source == "preset":
        inversion_risk = preset["inversion_risk"]

    return AirQualityContext(
        location=location,
        aqi=aqi,
        pm25_ug_m3=pm25,
        severity_tier=severity,
        inversion_risk=inversion_risk,
        best_ventilation_window=best_window,
        peak_smog_hours=peak_hours,
        source=source,
        temperature_c=temperature_c,
    )
