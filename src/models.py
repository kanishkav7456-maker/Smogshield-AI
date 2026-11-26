"""Data models and input validation for SmogShield."""

from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Optional


VALID_SENSITIVE_GROUPS = {"children", "elderly", "respiratory", "pregnant"}
VALID_HOME_TYPES = {"apartment", "independent_house", "shared_housing"}
VALID_BUDGET_TIERS = {"zero_cost", "budget_diy", "standard"}
VALID_COMMUTE_MODES = {
    "petrol_car",
    "diesel_car",
    "two_wheeler",
    "public_transit",
    "walk_cycle",
    "wfh",
}
VALID_COOKING_FUELS = {
    "lpg_gas",
    "piped_gas",
    "induction_electric",
    "biomass_wood",
}
VALID_HEATING_SOURCES = {
    "none",
    "electric_heater",
    "gas_heater",
    "biomass_coal",
    "heat_pump",
}


def clamp_int(value: Any, min_val: int, max_val: int, default: int) -> int:
    """Safely convert value to an integer clamped within [min_val, max_val]."""
    try:
        parsed = int(float(value))
    except (TypeError, ValueError):
        return default
    return max(min_val, min(max_val, parsed))


def sanitize_text(value: Any, max_len: int = 120, default: str = "") -> str:
    """Strip control characters and limit length for user-supplied strings."""
    if not isinstance(value, str):
        return default
    cleaned = "".join(ch for ch in value if ch.isprintable() and ch not in "\r\n\t")
    cleaned = " ".join(cleaned.split())
    return cleaned[:max_len] if cleaned else default


@dataclass
class HouseholdProfile:
    """Represents a family's location, vulnerability, home, and lifestyle context."""

    location: str = "Delhi NCR, India"
    aqi: Optional[int] = None
    household_size: int = 4
    sensitive_groups: List[str] = field(default_factory=lambda: ["children"])
    home_type: str = "apartment"
    budget_tier: str = "budget_diy"
    commute_mode: str = "petrol_car"
    cooking_fuel: str = "lpg_gas"
    heating_source: str = "none"
    use_live_aqi: bool = False

    @classmethod
    def from_dict(cls, payload: Optional[Dict[str, Any]]) -> "HouseholdProfile":
        """Validate and construct a HouseholdProfile from untrusted JSON input."""
        if not isinstance(payload, dict):
            payload = {}

        location = sanitize_text(payload.get("location"), max_len=80, default="Delhi NCR, India")

        raw_aqi = payload.get("aqi")
        aqi = None
        if raw_aqi is not None and str(raw_aqi).strip() != "":
            aqi = clamp_int(raw_aqi, 0, 999, 180)

        household_size = clamp_int(payload.get("household_size"), 1, 20, 4)

        raw_groups = payload.get("sensitive_groups", [])
        if not isinstance(raw_groups, list):
            raw_groups = []
        sensitive_groups = [
            g for g in raw_groups if isinstance(g, str) and g in VALID_SENSITIVE_GROUPS
        ]

        home_type = payload.get("home_type", "apartment")
        if home_type not in VALID_HOME_TYPES:
            home_type = "apartment"

        budget_tier = payload.get("budget_tier", "budget_diy")
        if budget_tier not in VALID_BUDGET_TIERS:
            budget_tier = "budget_diy"

        commute_mode = payload.get("commute_mode", "petrol_car")
        if commute_mode not in VALID_COMMUTE_MODES:
            commute_mode = "petrol_car"

        cooking_fuel = payload.get("cooking_fuel", "lpg_gas")
        if cooking_fuel not in VALID_COOKING_FUELS:
            cooking_fuel = "lpg_gas"

        heating_source = payload.get("heating_source", "none")
        if heating_source not in VALID_HEATING_SOURCES:
            heating_source = "none"

        use_live_aqi = bool(payload.get("use_live_aqi", False))

        return cls(
            location=location,
            aqi=aqi,
            household_size=household_size,
            sensitive_groups=sensitive_groups,
            home_type=home_type,
            budget_tier=budget_tier,
            commute_mode=commute_mode,
            cooking_fuel=cooking_fuel,
            heating_source=heating_source,
            use_live_aqi=use_live_aqi,
        )

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class AirQualityContext:
    """Normalized air quality and winter thermal inversion metadata."""

    location: str
    aqi: int
    pm25_ug_m3: float
    severity_tier: str
    inversion_risk: str
    best_ventilation_window: str
    peak_smog_hours: str
    source: str
    temperature_c: Optional[float] = None

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class DirectImpact:
    """Quantified health, emissions, and financial impact of a single recommendation."""

    pm25_exposure_reduction_pct: int
    co2_saved_kg_week: float
    pm25_avoided_g_week: float
    monthly_cost_note: str

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class ActionItem:
    """A single tailored recommendation with clear cause-and-effect explanation."""

    id: str
    category: str
    title: str
    summary: str
    why_it_matters: str
    direct_impact: DirectImpact
    effort: str
    cost_tier: str
    priority_score: int

    def to_dict(self) -> Dict[str, Any]:
        data = asdict(self)
        return data


@dataclass
class ScheduleSlot:
    """Time-of-day guidance adapted to winter smog inversion cycles."""

    time_window: str
    activity: str
    guidance: str
    risk_level: str

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class ImpactSummary:
    """Aggregated household impact comparing baseline vs. tailored routine."""

    baseline_daily_pm25_inhaled_ug: float
    projected_daily_pm25_inhaled_ug: float
    exposure_reduction_pct: float
    weekly_co2_saved_kg: float
    weekly_pm25_emissions_avoided_g: float
    household_risk_score: int
    risk_label: str

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class TailoredPlan:
    """Complete decision-engine output for a household."""

    profile: HouseholdProfile
    air_quality: AirQualityContext
    impact_summary: ImpactSummary
    daily_schedule: List[ScheduleSlot]
    recommendations: List[ActionItem]
    medical_disclaimer: str

    def to_dict(self) -> Dict[str, Any]:
        return {
            "profile": self.profile.to_dict(),
            "air_quality": self.air_quality.to_dict(),
            "impact_summary": self.impact_summary.to_dict(),
            "daily_schedule": [slot.to_dict() for slot in self.daily_schedule],
            "recommendations": [rec.to_dict() for rec in self.recommendations],
            "medical_disclaimer": self.medical_disclaimer,
        }
