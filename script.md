# SmogShield — Natural-Language Demo & Presentation Script (~2–3 Minutes)

## 1. Opening Hook & Chosen Vertical
"Every winter, millions of urban families face severe smog—not just from traffic and factories, but from cold-air thermal inversions that trap smoke right at breathing height during morning school runs and evening commutes. Generic advice like *'stay indoors'* doesn't help families who still have to cook, heat their homes, and travel on real-world budgets.

That's why we built **SmogShield**, a GenAI-powered assistant for the **Winter Smog & Urban Air Pollution** vertical, designed specifically for families and neighborhoods."

## 2. Landing Page Walkthrough (`/`)
"When you open **SmogShield**, you start on the landing page, which introduces why winter smog is uniquely hazardous—covering cold-air trapping, indoor pollution leaks, and neighborhood-scale emissions. From here, you can either click **Build Your Family Plan** or jump straight into a pre-configured winter city profile like Delhi NCR, Lahore, Beijing, Milan, Salt Lake City, or London."

## 3. Tailoring to Location & Household Context (`/dashboard`)
"Inside the interactive dashboard, the left panel captures your real-world context:
- Your **city or custom AQI** (with an option to pull live Open-Meteo air quality data or fall back automatically to winter presets),
- **Household vulnerability**, such as young children, older adults, asthma/COPD, or pregnancy,
- Your **home type and budget tier**—ranging from **zero-cost hacks ($0)**, to **budget DIY under $35**, up to **standard HEPA upgrades**, and
- Your **daily commute, cooking fuel, and winter heating source**."

## 4. Direct Impact Dashboard & Before/After Visuals
"As soon as you change any option, SmogShield's decision engine recalculates your plan live:
- You see your **Outdoor AQI**, PM2.5 concentration, **Winter Inversion Risk**, and a **0–100 Household Risk Score** meter.
- Right below, the **Direct Health Impact** bars compare how much PM2.5 a person inhales **without a plan** versus **with SmogShield**, showing the exact percentage drop alongside weekly CO2 and soot avoided.
- It also highlights your **Best Ventilation Window**—usually the midday dispersion hours—so families know *when* it's safest to open windows instead of letting peak morning or evening smog rush inside."

## 5. Budget-Smart Actions & Inversion-Aware Schedule
"Every recommendation card explains both **what to do** and **why it works**:
- For a **zero-cost** budget, it prioritizes a sealed clean room using damp-towel draft barriers and damp mopping instead of dry sweeping.
- For a **budget DIY** household, it recommends a box-fan and MERV-13 **Corsi-Rosenthal filter cube** for around $25–$35 instead of a $250 commercial purifier.
- For **sustainable swaps**, it targets your exact emissions—such as replacing solo cold-engine car trips with a 3-family school carpool or metro, or offloading boiling tasks from gas burners to electric kettles.
- Below that, a **5-slot daily schedule** maps these habits across morning trapping peaks, commute hours, afternoon dispersion, evening dinner prep, and overnight sleep."

## 6. Grounded GenAI Advisor & Community Multiplier
"Families can also ask follow-up questions in the **GenAI Advisor** chat—like how to set up a DIY purifier or when children can play outside. Under the hood, the assistant injects your verified household metrics into the prompt for **Google Gemini** or **OpenAI**, and automatically falls back to a **grounded local contextual engine** if no API key is configured—so it never invents metrics or medical claims.

Finally, the **Community Multiplier** slider shows what happens when 50, 200, or 1,000 households on a block adopt these habits together over a 90-day winter—translating individual routines into tonnes of CO2, kilograms of soot avoided, and equivalent car-free days."

## 7. Closing (Engineering & Reliability)
"Behind the scenes, SmogShield is built for **security, accessibility, and efficiency**: all inputs are validated and sanitized, strict Content Security Policy headers prevent script injection, the interface supports keyboard navigation and screen readers without relying on color alone, the full project is lightweight at under 1 MB, and all 13 automated unit and API tests pass."
