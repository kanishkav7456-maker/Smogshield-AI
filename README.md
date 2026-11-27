# SmogShield — GenAI Winter Smog & Urban Air Quality Assistant

**Live Deployment:** https://smogshield-ai-6e39.onrender.com

**SmogShield** is a lightweight, GenAI-powered assistant that helps families and communities navigate severe winter smog and urban air pollution. It recommends low-emission daily routines, budget-aware indoor air quality (IAQ) hacks, and sustainable commute/cooking/heating alternatives tailored to the user's location and household lifestyle—while clearly quantifying the direct health, emission, and cost impact of every choice.

---

## 1. Chosen Vertical

**Vertical:** **Winter Smog & Urban Air Pollution — Families & Communities**

Urban winter smog differs from year-round pollution because **cold-air thermal inversions** trap tailpipe exhaust, wood/coal heating smoke, and crop/leaf-burning particulates close to ground level during early mornings and evenings. Families—especially households with young children, older adults, pregnant members, or asthma/COPD—need practical, affordable, time-sensitive guidance rather than generic "stay indoors" alerts.

---

## 2. Approach and Logic

SmogShield combines a **deterministic environmental & exposure decision engine** with a **grounded GenAI conversational layer**:

1. **Air Quality & Thermal Inversion Modeling (`src/air_quality.py`)**
   - Supports curated winter smog city presets (Delhi NCR, Lahore, Beijing, Milan/Po Valley, Salt Lake City, Bengaluru, London), custom AQI overrides (0–999), and optional live **Open-Meteo Air Quality API** lookups (no key required, 15-minute in-memory TTL cache, automatic fallback if offline).
   - Converts between US EPA AQI and $\text{PM}_{2.5}$ ($\mu\text{g/m}^3$) using standard piecewise linear breakpoints.
   - Computes winter inversion risk (`Low` / `Moderate` / `High`) and identifies the **Afternoon Dispersion & Ventilation Window** vs. peak morning/evening smog trapping hours.

2. **Context-Aware Decision Engine (`src/decision_engine.py`)**
   - **Household Risk Score (0–100):** Combines outdoor AQI severity, sensitive-group multipliers (children, elderly, respiratory conditions, pregnancy), indoor combustion sources (wood/biomass, gas, coal), and commute exposure.
   - **Budget- & Lifestyle-Tailored Recommendations:**
     - *Zero-Cost ($0):* Wet-towel under-door draft barriers to create a sealed "clean room," damp mopping vs. dry sweeping, and inversion-aligned schedule shifts.
     - *Budget DIY (<$35):* Box-fan + MERV-13 **Corsi-Rosenthal** filter cube (~250–400 CFM clean air delivery at ~15% the cost of commercial HEPA).
     - *Standard Upgrade:* Sized True HEPA H13 filtration (4+ air changes/hour).
     - *Sustainable Alternatives:* Tailored to exact `commute_mode` (metro/carpool swaps, avoiding cold-start idling), `cooking_fuel` (urgent clean-cooking transitions for biomass, or electric kettle/induction boiling offload for gas homes), and `heating_source`.
     - *Community Action:* School carpool rotations and zero leaf/trash burning pledges, paired with a **90-Day Winter Community Multiplier** simulator.
   - **Quantified Direct Impact:** Estimates daily inhaled $\text{PM}_{2.5}$ ($\mu\text{g/day}$) before and after adopting the plan, percentage exposure reduction, weekly $\text{CO}_2$ avoided ($\text{kg/week}$), weekly $\text{PM}_{2.5}$ soot avoided ($\text{g/week}$), and monthly cost impact.

3. **Grounded GenAI Assistant (`src/genai_client.py`)**
   - **Hybrid Architecture:** Supports live **Google Gemini** (`GEMINI_API_KEY`) or **OpenAI** (`OPENAI_API_KEY`) via standard-library HTTPS calls—AND includes a rich **Grounded Local Contextual Engine** when no API key is configured, so the app works immediately out of the box.
   - **Anti-Hallucination Grounding:** Injects the exact verified JSON metrics from the decision engine into the system prompt so the assistant cites consistent AQI, exposure, and emission figures without inventing medical prescriptions.

---

## 3. How the Solution Works

```text
User Context (City/AQI, Sensitive Groups, Home, Budget, Commute, Cooking, Heating)
        │
        ▼
[src/air_quality.py] ──► Resolves AQI, PM2.5, Inversion Risk & Ventilation Window
        │
        ▼
[src/decision_engine.py] ──► Scores Risk, Builds 5-Slot Daily Schedule, Ranks Tailored
        │                    Actions & Calculates Exposure / CO2 / PM2.5 Impact
        ▼
[src/genai_client.py] ──► Grounds Gemini / OpenAI / Local Synthesizer on Verified Plan
        │
        ▼
[src/server.py + Accessible Web UI] ──► Interactive Dashboard, Chat & Community Simulator
```

### Project Structure
- `run.py` — Application entrypoint (`127.0.0.1:5000`).
- `src/models.py` — Typed dataclasses, input sanitization, and numeric clamping.
- `src/air_quality.py` — City presets, EPA $\text{PM}_{2.5}$/AQI conversion, inversion windows, Open-Meteo client.
- `src/decision_engine.py` — Vulnerability scoring, schedule builder, action catalog, impact math.
- `src/genai_client.py` — Gemini/OpenAI REST integrations + grounded local conversational engine.
- `src/server.py` — Flask app with JSON API (`/api/health`, `/api/cities`, `/api/plan`, `/api/chat`, `/api/community-impact`) and security headers.
- `templates/landing.html`, `static/css/landing.css` — Landing page (`/`).
- `templates/index.html`, `static/css/styles.css`, `static/js/app.js` — WCAG-focused, CSP-compliant interactive dashboard (`/dashboard`).
- `tests/` — Automated unit and Flask integration tests.

---

## 4. Quickstart & Usage

### Prerequisites
- Python 3.10+ (tested on Python 3.13)
- `Flask>=3.0.0`

### Setup & Run
```bash
pip install -r requirements.txt
python run.py
```
Then open `http://127.0.0.1:5000` in your browser.

### Optional Live GenAI Configuration
Copy `.env.example` to `.env` or set environment variables before running:
- `GEMINI_API_KEY` (uses `gemini-2.5-flash` by default)
- `OPENAI_API_KEY` (uses `gpt-4o-mini` by default)

If neither key is set, SmogShield automatically runs with its **Grounded Local Contextual Engine**.

### Running Tests
```bash
python -m unittest discover -s tests -v
```

---

## 5. Engineering Focus Areas

- **Security:** API keys are read strictly from environment variables and never exposed to the client; strict payload size cap (`64 KB`), input sanitization/clamping, `textContent`-only DOM updates (XSS-safe), and security headers (`Content-Security-Policy`, `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`).
- **Efficiency:** Zero heavy frontend build dependencies (`node_modules`-free), minimal Python dependency footprint (`Flask` only), and a 15-minute TTL cache on live Open-Meteo requests. Repository size is well under 1 MB.
- **Accessibility:** Skip-to-content link, semantic landmarks, `<fieldset>`/`<legend>` grouping, `aria-live="polite"` dynamic announcements, WCAG AA color contrast, color + text severity badges, keyboard focus outlines, and `prefers-reduced-motion` support.

---

## 6. Assumptions Made

1. **Exposure Estimation Model:** Baseline daily inhaled $\text{PM}_{2.5}$ assumes an average breathing volume of $15\text{ m}^3/\text{day}$, a winter indoor infiltration factor of $0.68$ for typical unsealed urban housing, and additive indoor concentration penalties for unvented gas, wood/biomass, or coal cooking/heating. Combined action reductions apply multiplicative diminishing returns capped at $78\%$ to avoid unrealistic over-promising.
2. **Inversion Timing:** Morning (`06:00–10:30`) and evening (`17:30–22:00`) peaks reflect typical mid-latitude/subtropical winter radiation inversion patterns; unusual wind storms or wildfire plumes may shift hourly dispersion.
3. **Emissions Benchmarks:** Carpool/transit $\text{CO}_2$ and $\text{PM}_{2.5}$ savings assume average urban trip lengths (~12 km round-trip, 3 swapped trips/week) and standard light-duty petrol/diesel emission factors; community seasonal totals use a 90-day (~12.8-week) winter smog season.
4. **Informational Scope:** SmogShield provides environmental engineering and exposure-reduction guidance, not medical diagnosis or clinical asthma treatment.
