"""Context-aware decision engine for winter smog routines, IAQ hacks, and impact math."""

from typing import Dict, List

from src.air_quality import resolve_air_quality_context
from src.models import (
    ActionItem,
    AirQualityContext,
    DirectImpact,
    HouseholdProfile,
    ImpactSummary,
    ScheduleSlot,
    TailoredPlan,
)


MEDICAL_DISCLAIMER = (
    "Guidance is informational and based on environmental engineering & public health "
    "exposure principles. Consult a physician for asthma action plans or acute symptoms "
    "such as wheezing, persistent cough, or shortness of breath."
)


def compute_household_risk_score(profile: HouseholdProfile, aq: AirQualityContext) -> int:
    """Compute a 0-100 risk score combining outdoor AQI, vulnerability, and indoor sources."""
    # Base outdoor AQI contribution (up to 55 points)
    aqi_points = min(55.0, (aq.aqi / 350.0) * 55.0)

    # Sensitive group multipliers
    group_weights = {
        "respiratory": 16,
        "children": 10,
        "elderly": 10,
        "pregnant": 8,
    }
    vulnerability_points = sum(group_weights.get(g, 0) for g in profile.sensitive_groups)
    vulnerability_points = min(28, vulnerability_points)

    # Indoor & commute emission contribution
    indoor_points = 0
    if profile.cooking_fuel == "biomass_wood":
        indoor_points += 14
    elif profile.cooking_fuel in {"lpg_gas", "piped_gas"}:
        indoor_points += 5

    if profile.heating_source == "biomass_coal":
        indoor_points += 14
    elif profile.heating_source == "gas_heater":
        indoor_points += 6

    if profile.commute_mode in {"two_wheeler", "walk_cycle"} and aq.aqi > 150:
        indoor_points += 6

    total = round(min(100.0, max(5.0, aqi_points + vulnerability_points + indoor_points)))
    return int(total)


def classify_risk_label(score: int) -> str:
    """Map numeric risk score to plain-language urgency tier."""
    if score >= 80:
        return "Critical Exposure Risk"
    if score >= 60:
        return "High Exposure Risk"
    if score >= 35:
        return "Moderate Exposure Risk"
    return "Low Exposure Risk"


def build_daily_schedule(profile: HouseholdProfile, aq: AirQualityContext) -> List[ScheduleSlot]:
    """Build a time-of-day routine tailored to winter thermal inversion dynamics."""
    has_kids = "children" in profile.sensitive_groups
    has_vulnerable = bool(profile.sensitive_groups)
    high_aqi = aq.aqi > 200
    poor_aqi = aq.aqi > 100

    morning_risk = "Avoid Outdoor" if high_aqi else ("Caution" if poor_aqi else "Safe")
    morning_guidance = (
        "Peak winter radiation inversion traps vehicle exhaust near ground level. "
        + (
            "Keep children's morning play indoors; use a fitted N95/KF94 mask for school transit."
            if has_kids and poor_aqi
            else "Shift morning jogging/walks to indoor stretching or afternoon hours."
            if poor_aqi
            else "Light outdoor activity is fine; watch local morning haze."
        )
    )

    midday_risk = "Caution" if aq.aqi > 280 else "Safe"
    if aq.aqi > 300:
        midday_guidance = (
            "Even at midday, outdoor PM2.5 remains severe. Keep windows sealed and run HEPA/DIY "
            "box-fan filtration; limit outdoor errands to essential trips with N95 masks."
        )
    elif aq.aqi > 150:
        midday_guidance = (
            f"Best dispersion window ({aq.best_ventilation_window}). Open opposite windows for "
            "10–15 minutes to flush CO2 if outdoor air looks clearer, then seal and filter."
        )
    else:
        midday_guidance = (
            f"Safest window ({aq.best_ventilation_window}) for cross-ventilation, errands, "
            "and outdoor time for children or elderly family members."
        )

    commute_note = {
        "petrol_car": "Enable cabin air-recirculation mode in slow traffic; avoid cold-engine idling.",
        "diesel_car": "Use cabin recirculation mode and consider carpooling/metro on high-AQI days.",
        "two_wheeler": "Wear a snug N95/FFP2 mask under your helmet; choose side streets off diesel corridors.",
        "public_transit": "Wait slightly back from road curbs while boarding; wear an N95 in crowded stations.",
        "walk_cycle": "Use N95 mask when AQI > 120 and route through parks/residential lanes.",
        "wfh": "Stay indoors with clean-air zone active; avoid peak-hour errands.",
    }.get(profile.commute_mode, "Minimize roadside wait times.")

    evening_risk = "Avoid Outdoor" if aq.aqi > 180 else ("Caution" if aq.aqi > 90 else "Safe")
    evening_guidance = (
        "Sunset cools the ground rapidly, locking evening traffic and cooking smoke under an "
        "inversion lid. "
        + (
            "Run kitchen exhaust or crack kitchen window briefly while cooking with lids on, "
            "then run bedroom filtration overnight."
            if not high_aqi
            else "Close all exterior vents, place damp towel draft-stoppers under leaky doors, "
            "and run bedroom air filtration before sleep."
        )
    )

    sleep_guidance = (
        "Set bedroom air cleaner to medium-quiet speed and wet-wipe dusty surfaces earlier in "
        "the day so settled PM2.5 isn't re-inhaled during 8 hours of sleep."
        if has_vulnerable or poor_aqi
        else "Keep bedroom cool and dust-free; crack a window only if outdoor AQI is under 80."
    )

    return [
        ScheduleSlot(
            time_window="06:00 – 10:30",
            activity="Morning Inversion Peak & School/Work Start",
            guidance=morning_guidance,
            risk_level=morning_risk,
        ),
        ScheduleSlot(
            time_window="10:30 – 13:30",
            activity="Commute & Errand Window",
            guidance=commute_note,
            risk_level="Caution" if poor_aqi else "Safe",
        ),
        ScheduleSlot(
            time_window="13:30 – 16:00",
            activity="Afternoon Dispersion & Ventilation Window",
            guidance=midday_guidance,
            risk_level=midday_risk,
        ),
        ScheduleSlot(
            time_window="17:30 – 22:00",
            activity="Evening Smog Trap & Dinner Prep",
            guidance=evening_guidance,
            risk_level=evening_risk,
        ),
        ScheduleSlot(
            time_window="22:00 – 06:00",
            activity="Overnight Clean-Air Sleep Zone",
            guidance=sleep_guidance,
            risk_level="Safe",
        ),
    ]


def build_recommendations(profile: HouseholdProfile, aq: AirQualityContext) -> List[ActionItem]:
    """Generate and prioritize tailored recommendations with quantified direct impacts."""
    items: List[ActionItem] = []
    high_aqi = aq.aqi > 180
    severe_aqi = aq.aqi > 280
    has_sensitive = bool(profile.sensitive_groups)

    # 1. Indoor Air Quality (IAQ) Hacks — tailored to budget_tier & home_type
    if profile.budget_tier == "zero_cost":
        items.append(
            ActionItem(
                id="iaq_wet_towel_seal",
                category="indoor_air_hack",
                title="Create a Sealed 'Clean Room' with Wet-Towel Draft Barriers",
                summary=(
                    "Designate one bedroom for children/elderly, block under-door and window-sill "
                    "gaps with damp rolled towels or painter's tape, and keep interior doors shut."
                ),
                why_it_matters=(
                    "Leaky frames allow outdoor PM2.5 to infiltrate at 60–75% of outdoor levels. "
                    "Draft sealing cuts infiltration spikes during evening inversion surges."
                ),
                direct_impact=DirectImpact(
                    pm25_exposure_reduction_pct=18 if high_aqi else 10,
                    co2_saved_kg_week=0.0,
                    pm25_avoided_g_week=0.0,
                    monthly_cost_note="$0 (uses existing towels/cloth)",
                ),
                effort="Quick Win",
                cost_tier="Free",
                priority_score=92 if high_aqi else 75,
            )
        )
    elif profile.budget_tier == "budget_diy":
        items.append(
            ActionItem(
                id="iaq_corsi_rosenthal",
                category="indoor_air_hack",
                title="Build a DIY Box-Fan + MERV-13 Filter Cube (Corsi-Rosenthal Box)",
                summary=(
                    "Tape a 20x20 MERV-13 furnace filter (or 4 filters in a cube) onto a standard "
                    "box fan in your main bedroom or living room and run it on low/medium."
                ),
                why_it_matters=(
                    "Lab tests show a single-fan MERV-13 DIY purifier delivers 250–400 CFM clean air, "
                    "matching $250 commercial HEPA purifiers at ~15% of the cost."
                ),
                direct_impact=DirectImpact(
                    pm25_exposure_reduction_pct=45 if high_aqi else 35,
                    co2_saved_kg_week=0.0,
                    pm25_avoided_g_week=0.0,
                    monthly_cost_note="~$25–35 one-time build; ~$2/mo electricity",
                ),
                effort="Moderate",
                cost_tier="Low Cost (<$25)",
                priority_score=98 if high_aqi else 84,
            )
        )
    else:
        items.append(
            ActionItem(
                id="iaq_hepa_cadr",
                category="indoor_air_hack",
                title="Run True HEPA H13 Purifier Sized for 4+ Air Changes/Hour",
                summary=(
                    f"Keep a True HEPA purifier running continuously on Auto/Medium in your "
                    f"{'shared main room' if profile.home_type == 'shared_housing' else 'primary sleeping zone'}, "
                    "and replace pre-filters every 30 days during winter."
                ),
                why_it_matters=(
                    "True HEPA H13 captures 99.97% of 0.3-micron soot particles; steady medium speed "
                    "prevents indoor PM2.5 from climbing above 25 ug/m3 even when outdoor AQI > 300."
                ),
                direct_impact=DirectImpact(
                    pm25_exposure_reduction_pct=52 if high_aqi else 40,
                    co2_saved_kg_week=0.0,
                    pm25_avoided_g_week=0.0,
                    monthly_cost_note="~$4–7/mo electricity + seasonal filter upkeep",
                ),
                effort="Quick Win",
                cost_tier="Upgrade",
                priority_score=99 if high_aqi else 86,
            )
        )

    items.append(
        ActionItem(
            id="iaq_wet_mop",
            category="indoor_air_hack",
            title="Switch from Dry Sweeping to Damp Mopping & Entryway Shoe-Off",
            summary=(
                "Replace dry brooms with damp microfiber mopping every 1–2 days, keep outdoor "
                "shoes at the door, and avoid burning incense, candles, or mosquito coils indoors."
            ),
            why_it_matters=(
                "Dry sweeping re-suspends settled soot and heavy metals directly into children's "
                "breathing height (0.5–1.2m). Eliminating indoor smoke avoids 40–150 ug/m3 spikes."
            ),
            direct_impact=DirectImpact(
                pm25_exposure_reduction_pct=15,
                co2_saved_kg_week=0.4,
                pm25_avoided_g_week=3.2,
                monthly_cost_note="$0 (replaces dry sweeping)",
            ),
            effort="Quick Win",
            cost_tier="Free",
            priority_score=89 if "children" in profile.sensitive_groups else 78,
        )
    )

    # 2. Low-Emission Daily Routines
    items.append(
        ActionItem(
            id="routine_inversion_shift",
            category="daily_routine",
            title="Align Outdoor Errands & Ventilation to Afternoon Dispersion",
            summary=(
                f"Move outdoor walks, grocery runs, and airing-out to {aq.best_ventilation_window}. "
                "Avoid outdoor exercise between 06:00–10:30 and after 18:30."
            ),
            why_it_matters=(
                "Morning/evening cold air pins tailpipe and biomass smoke near street level; "
                "afternoon sunlight raises the boundary layer and dilutes ground PM2.5 by 25–45%."
            ),
            direct_impact=DirectImpact(
                pm25_exposure_reduction_pct=22 if aq.inversion_risk == "High" else 14,
                co2_saved_kg_week=0.0,
                pm25_avoided_g_week=0.0,
                monthly_cost_note="$0 (schedule shift)",
            ),
            effort="Quick Win",
            cost_tier="Free",
            priority_score=94 if aq.inversion_risk == "High" else 80,
        )
    )

    if aq.aqi > 120 or has_sensitive:
        items.append(
            ActionItem(
                id="routine_n95_protocol",
                category="daily_routine",
                title="Use Fit-Checked N95/FFP2/KF94 Masks for Roadside & Commute Trips",
                summary=(
                    "Keep reusable N95/KF94 masks (with nose-wire pinched tight) by the front door "
                    "for every member over age 2 whenever outdoor AQI exceeds 150."
                ),
                why_it_matters=(
                    "Cloth and surgical masks leak 50–70% of fine PM2.5 around the cheeks. A fitted "
                    "N95 filters ~90–95% of outdoor soot particles during commutes."
                ),
                direct_impact=DirectImpact(
                    pm25_exposure_reduction_pct=28 if aq.aqi > 150 else 12,
                    co2_saved_kg_week=0.0,
                    pm25_avoided_g_week=0.0,
                    monthly_cost_note="~$6–12/mo for family mask rotation",
                ),
                effort="Quick Win",
                cost_tier="Low Cost (<$25)",
                priority_score=95 if severe_aqi else 82,
            )
        )

    # 3. Sustainable Alternatives — tailored to cooking_fuel, heating_source, and commute_mode
    if profile.cooking_fuel == "biomass_wood":
        items.append(
            ActionItem(
                id="alt_clean_cooking_urgent",
                category="sustainable_alternative",
                title="Transition from Wood/Biomass Stoves to LPG or Electric Induction",
                summary=(
                    "Eliminate indoor wood, dung, or charcoal cooking; prioritize a single-burner "
                    "electric induction cooktop or subsidized LPG cylinder with cross-ventilation."
                ),
                why_it_matters=(
                    "Solid-fuel cooking generates indoor PM2.5 spikes of 400–1,200 ug/m3—far worse "
                    "than outdoor smog—and drives both household lung illness and neighborhood haze."
                ),
                direct_impact=DirectImpact(
                    pm25_exposure_reduction_pct=48,
                    co2_saved_kg_week=14.5,
                    pm25_avoided_g_week=95.0,
                    monthly_cost_note="Lowers fuel-collection burden; eligible for clean-fuel subsidies",
                ),
                effort="Habit Shift",
                cost_tier="Low Cost (<$25)" if profile.budget_tier != "standard" else "Upgrade",
                priority_score=100,
            )
        )
    elif profile.cooking_fuel in {"lpg_gas", "piped_gas"}:
        items.append(
            ActionItem(
                id="alt_induction_offload",
                category="sustainable_alternative",
                title="Offload Boiling & Steaming to Electric Kettle/Induction + Cook with Lids",
                summary=(
                    "Use an electric kettle, rice cooker, or induction hotplate for water/tea/dal "
                    "instead of open gas burners, keep lids on pots, and run exhaust for 10 mins post-cook."
                ),
                why_it_matters=(
                    "Gas burners emit NO2 and ultrafine particles trapped inside sealed winter homes. "
                    "Offloading boiling cuts indoor combustion pollutants by ~35% and reduces cooking time."
                ),
                direct_impact=DirectImpact(
                    pm25_exposure_reduction_pct=14,
                    co2_saved_kg_week=3.2,
                    pm25_avoided_g_week=4.8,
                    monthly_cost_note="Saves ~$3–6/mo on gas refills",
                ),
                effort="Quick Win",
                cost_tier="Free" if profile.budget_tier == "zero_cost" else "Low Cost (<$25)",
                priority_score=85,
            )
        )

    if profile.heating_source == "biomass_coal":
        items.append(
            ActionItem(
                id="alt_clean_heating",
                category="sustainable_alternative",
                title="Replace Coal/Wood Heaters with Layering & Oil-Filled Electric Radiators",
                summary=(
                    "Stop burning coal, wood, or waste indoors/on balconies; layer thermal clothing "
                    "and heat only the occupied bedroom with an oil-filled electric radiator."
                ),
                why_it_matters=(
                    "Indoor coal/wood braziers emit dangerous PM2.5 and carbon monoxide while fueling "
                    "street-level winter smog across the entire block."
                ),
                direct_impact=DirectImpact(
                    pm25_exposure_reduction_pct=40,
                    co2_saved_kg_week=18.0,
                    pm25_avoided_g_week=110.0,
                    monthly_cost_note="Targeted single-room heating prevents whole-home energy waste",
                ),
                effort="Moderate",
                cost_tier="Upgrade",
                priority_score=99,
            )
        )

    if profile.commute_mode in {"petrol_car", "diesel_car"}:
        is_diesel = profile.commute_mode == "diesel_car"
        items.append(
            ActionItem(
                id="alt_commute_swap",
                category="sustainable_alternative",
                title="Swap 3 Solo Car Trips/Week for Metro, Bus, or 3-Person Carpool",
                summary=(
                    "Replace solo peak-hour driving with metro/rail, neighborhood carpool, or "
                    "batched midday errands; never idle a cold engine for warm-up."
                ),
                why_it_matters=(
                    "Cold winter engines emit 2–3x higher particulate matter in the first 3 km. "
                    + (
                        "Diesel exhaust is a primary source of carcinogenic black carbon PM2.5."
                        if is_diesel
                        else "Dropping 3 solo commutes cuts tailpipe soot right at breathing height."
                    )
                ),
                direct_impact=DirectImpact(
                    pm25_exposure_reduction_pct=12,
                    co2_saved_kg_week=16.8 if is_diesel else 13.5,
                    pm25_avoided_g_week=14.2 if is_diesel else 6.4,
                    monthly_cost_note="Saves ~$28–55/mo in fuel & parking",
                ),
                effort="Habit Shift",
                cost_tier="Free",
                priority_score=91 if is_diesel else 87,
            )
        )
    elif profile.commute_mode == "two_wheeler":
        items.append(
            ActionItem(
                id="alt_twowheeler_transit",
                category="sustainable_alternative",
                title="Shift High-AQI Two-Wheeler Commutes to Electric Transit / E-Shuttle",
                summary=(
                    "On AQI > 200 days, switch from open two-wheeler riding to metro/bus or "
                    "an enclosed carpool; maintain correct tire pressure to cut brake/road dust."
                ),
                why_it_matters=(
                    "Two-wheeler riders inhale 2–4x more roadside PM2.5 than indoor commuters due "
                    "to direct exhaust-plume proximity and higher breathing rate."
                ),
                direct_impact=DirectImpact(
                    pm25_exposure_reduction_pct=24,
                    co2_saved_kg_week=4.8,
                    pm25_avoided_g_week=5.5,
                    monthly_cost_note="Roughly cost-neutral vs petrol",
                ),
                effort="Moderate",
                cost_tier="Free",
                priority_score=88 if high_aqi else 76,
            )
        )

    # 4. Community Action — shared neighborhood impact
    items.append(
        ActionItem(
            id="community_zero_burn_bus",
            category="community_action",
            title="Start a 'Clean-Air School Carpool / Anti-Burning' Block Pledge",
            summary=(
                "Coordinate a 4-family school rotation to remove 3 morning cars per trip, turn off "
                "engines at school gates, and compost dry leaves instead of winter bonfires."
            ),
            why_it_matters=(
                "A single pile of burning garden leaves emits as much PM2.5 as hundreds of cars. "
                "Neighborhood carpool + zero-burning pledges visibly lower morning school-zone smog."
            ),
            direct_impact=DirectImpact(
                pm25_exposure_reduction_pct=10,
                co2_saved_kg_week=21.0,
                pm25_avoided_g_week=38.0,
                monthly_cost_note="Saves each family ~$20–35/mo in school-run fuel",
            ),
            effort="Habit Shift",
            cost_tier="Free",
            priority_score=83 if "children" in profile.sensitive_groups else 74,
        )
    )

    items.sort(key=lambda item: item.priority_score, reverse=True)
    return items


def compute_impact_summary(
    profile: HouseholdProfile,
    aq: AirQualityContext,
    recommendations: List[ActionItem],
) -> ImpactSummary:
    """Estimate daily inhaled PM2.5 before/after plan and weekly emissions avoided."""
    # Average daily inhaled air volume per person ~15 m3/day
    daily_air_m3 = 15.0

    # Baseline indoor infiltration factor (~0.68 in unsealed winter homes)
    infiltration = 0.68
    indoor_source_addon = 0.0
    if profile.cooking_fuel == "biomass_wood":
        indoor_source_addon += 95.0
    elif profile.cooking_fuel in {"lpg_gas", "piped_gas"}:
        indoor_source_addon += 14.0

    if profile.heating_source == "biomass_coal":
        indoor_source_addon += 85.0
    elif profile.heating_source == "gas_heater":
        indoor_source_addon += 18.0

    # Commute exposure weighting (outdoor fraction of day)
    outdoor_hours = 1.5
    if profile.commute_mode == "wfh":
        outdoor_hours = 0.4
    elif profile.commute_mode in {"two_wheeler", "walk_cycle"}:
        outdoor_hours = 2.2

    indoor_hours = 24.0 - outdoor_hours
    effective_conc = (
        (aq.pm25_ug_m3 * (outdoor_hours / 24.0))
        + ((aq.pm25_ug_m3 * infiltration + indoor_source_addon) * (indoor_hours / 24.0))
    )
    baseline_daily_ug = round(effective_conc * daily_air_m3, 1)

    # Combine exposure reductions multiplicatively (diminishing returns, capped at 78%)
    remaining_fraction = 1.0
    for rec in recommendations[:5]:
        frac = max(0.0, min(0.6, rec.direct_impact.pm25_exposure_reduction_pct / 100.0))
        remaining_fraction *= (1.0 - frac * 0.65)
    reduction_pct = round(min(78.0, (1.0 - remaining_fraction) * 100.0), 1)

    projected_daily_ug = round(baseline_daily_ug * (1.0 - reduction_pct / 100.0), 1)
    weekly_co2 = round(sum(r.direct_impact.co2_saved_kg_week for r in recommendations), 1)
    weekly_pm25 = round(sum(r.direct_impact.pm25_avoided_g_week for r in recommendations), 1)

    risk_score = compute_household_risk_score(profile, aq)
    return ImpactSummary(
        baseline_daily_pm25_inhaled_ug=baseline_daily_ug,
        projected_daily_pm25_inhaled_ug=projected_daily_ug,
        exposure_reduction_pct=reduction_pct,
        weekly_co2_saved_kg=weekly_co2,
        weekly_pm25_emissions_avoided_g=weekly_pm25,
        household_risk_score=risk_score,
        risk_label=classify_risk_label(risk_score),
    )


def generate_tailored_plan(profile: HouseholdProfile) -> TailoredPlan:
    """Run the full SmogShield decision pipeline for a household profile."""
    aq = resolve_air_quality_context(
        location=profile.location,
        explicit_aqi=profile.aqi,
        use_live_aqi=profile.use_live_aqi,
    )
    schedule = build_daily_schedule(profile, aq)
    recommendations = build_recommendations(profile, aq)
    impact = compute_impact_summary(profile, aq, recommendations)

    return TailoredPlan(
        profile=profile,
        air_quality=aq,
        impact_summary=impact,
        daily_schedule=schedule,
        recommendations=recommendations,
        medical_disclaimer=MEDICAL_DISCLAIMER,
    )


def calculate_community_impact(
    num_households: int,
    weekly_co2_per_household_kg: float,
    weekly_pm25_per_household_g: float,
) -> Dict[str, float]:
    """Scale household savings to neighborhood/community level over a 90-day winter season."""
    households = max(1, min(100000, int(num_households)))
    winter_weeks = 12.8  # ~90 winter smog days
    seasonal_co2_tonnes = round((households * weekly_co2_per_household_kg * winter_weeks) / 1000.0, 2)
    seasonal_pm25_kg = round((households * weekly_pm25_per_household_g * winter_weeks) / 1000.0, 2)
    car_days_equivalent = round((seasonal_co2_tonnes * 1000.0) / 4.6, 0)  # ~4.6 kg CO2/day avg car
    return {
        "households": households,
        "seasonal_co2_saved_tonnes": seasonal_co2_tonnes,
        "seasonal_pm25_avoided_kg": seasonal_pm25_kg,
        "equivalent_car_free_days": int(car_days_equivalent),
    }
