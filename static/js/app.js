"use strict";

(() => {
  let latestPlan = null;
  let activeCategory = "all";

  const form = document.getElementById("profile-form");
  const chatForm = document.getElementById("chat-form");
  const chatInput = document.getElementById("chat-question");
  const chatLog = document.getElementById("chat-log");
  const recList = document.getElementById("recommendations-list");
  const scheduleList = document.getElementById("schedule-list");
  const filterButtons = document.querySelectorAll(".filter-btn");
  const promptChips = document.querySelectorAll(".prompt-chip");
  const communitySlider = document.getElementById("community-slider");

  function collectProfile() {
    const sensitive = Array.from(
      form.querySelectorAll('input[name="sensitive_groups"]:checked')
    ).map((el) => el.value);

    const aqiRaw = document.getElementById("aqi-input").value.trim();

    return {
      location: document.getElementById("location").value,
      aqi: aqiRaw === "" ? null : Number(aqiRaw),
      household_size: Number(document.getElementById("household-size").value || 4),
      use_live_aqi: document.getElementById("use-live-aqi").checked,
      sensitive_groups: sensitive,
      home_type: document.getElementById("home-type").value,
      budget_tier: document.getElementById("budget-tier").value,
      commute_mode: document.getElementById("commute-mode").value,
      cooking_fuel: document.getElementById("cooking-fuel").value,
      heating_source: document.getElementById("heating-source").value,
    };
  }

  function applySeverityClass(badge, tier) {
    badge.className = "severity-badge";
    const lower = (tier || "").toLowerCase();
    if (lower === "good") {
      badge.classList.add("severity-good");
    } else if (lower === "moderate") {
      badge.classList.add("severity-moderate");
    } else if (lower === "poor") {
      badge.classList.add("severity-poor");
    } else {
      badge.classList.add("severity-severe");
    }
  }

  function renderPlan(plan) {
    latestPlan = plan;
    const aq = plan.air_quality;
    const imp = plan.impact_summary;

    document.getElementById("aq-meta-text").textContent =
      `${aq.location} • Temp ${aq.temperature_c ?? "--"}°C • Source: ${aq.source.replace(/_/g, " ")}`;

    const badge = document.getElementById("severity-badge");
    badge.textContent = `${aq.severity_tier} (AQI ${aq.aqi})`;
    applySeverityClass(badge, aq.severity_tier);

    document.getElementById("metric-aqi").textContent =
      `${aq.aqi} (${aq.pm25_ug_m3} µg/m³)`;
    document.getElementById("metric-inversion").textContent =
      `Inversion Risk: ${aq.inversion_risk}`;

    document.getElementById("metric-risk").textContent =
      `${imp.household_risk_score} / 100`;
    document.getElementById("risk-meter").value = imp.household_risk_score;
    document.getElementById("metric-risk-label").textContent = imp.risk_label;

    document.getElementById("metric-exposure").textContent =
      `${imp.baseline_daily_pm25_inhaled_ug} → ${imp.projected_daily_pm25_inhaled_ug} µg`;
    document.getElementById("metric-exposure-drop").textContent =
      `-${imp.exposure_reduction_pct}% inhaled/day`;

    document.getElementById("metric-emissions").textContent =
      `${imp.weekly_co2_saved_kg} kg CO₂/wk`;
    document.getElementById("metric-pm25-avoided").textContent =
      `${imp.weekly_pm25_emissions_avoided_g} g soot avoided/wk`;

    // Before vs After comparison bars (accessible native <progress>)
    const baseVal = Math.max(1, imp.baseline_daily_pm25_inhaled_ug);
    const barBaseline = document.getElementById("bar-baseline");
    const barProjected = document.getElementById("bar-projected");
    barBaseline.max = baseVal;
    barBaseline.value = baseVal;
    barProjected.max = baseVal;
    barProjected.value = imp.projected_daily_pm25_inhaled_ug;

    document.getElementById("val-baseline").textContent = `${imp.baseline_daily_pm25_inhaled_ug} µg`;
    document.getElementById("val-projected").textContent = `${imp.projected_daily_pm25_inhaled_ug} µg`;
    document.getElementById("compare-pct-pill").textContent = `-${imp.exposure_reduction_pct}% exposure`;

    document.getElementById("ventilation-window").textContent =
      `${aq.best_ventilation_window} (Avoid outdoor peaks: ${aq.peak_smog_hours})`;

    document.getElementById("medical-disclaimer").textContent = plan.medical_disclaimer;

    renderRecommendations();
    renderSchedule(plan.daily_schedule);
    updateCommunityImpact();
  }

  function formatCategoryLabel(category) {
    const map = {
      indoor_air_hack: "Indoor Air Hack",
      daily_routine: "Daily Routine",
      sustainable_alternative: "Sustainable Swap",
      community_action: "Community Action",
    };
    return map[category] || category;
  }

  function renderRecommendations() {
    if (!latestPlan) return;
    recList.textContent = "";

    const filtered = latestPlan.recommendations.filter(
      (item) => activeCategory === "all" || item.category === activeCategory
    );

    if (filtered.length === 0) {
      const empty = document.createElement("p");
      empty.textContent = "No actions matched this filter for your current setup.";
      recList.appendChild(empty);
      return;
    }

    filtered.forEach((rec) => {
      const card = document.createElement("article");
      card.className = `rec-card cat-${rec.category}`;

      const top = document.createElement("div");
      top.className = "rec-top";

      const title = document.createElement("h3");
      title.className = "rec-title";
      title.textContent = rec.title;

      const tags = document.createElement("div");
      tags.className = "rec-tags";

      const catPill = document.createElement("span");
      catPill.className = "pill";
      catPill.textContent = formatCategoryLabel(rec.category);

      const costPill = document.createElement("span");
      costPill.className = "pill";
      costPill.textContent = `${rec.effort} • ${rec.cost_tier}`;

      const impactPill = document.createElement("span");
      impactPill.className = "pill pill-impact";
      impactPill.textContent = `-${rec.direct_impact.pm25_exposure_reduction_pct}% PM2.5 exposure`;

      tags.append(catPill, costPill, impactPill);
      top.append(title, tags);

      const summary = document.createElement("p");
      summary.className = "rec-summary";
      summary.textContent = rec.summary;

      const why = document.createElement("p");
      why.className = "rec-why";
      why.textContent = `Why it works: ${rec.why_it_matters}`;

      const impactRow = document.createElement("div");
      impactRow.className = "rec-impact-row";

      const co2Span = document.createElement("span");
      co2Span.textContent = `🌿 CO₂ avoided: ${rec.direct_impact.co2_saved_kg_week} kg/wk`;

      const pmSpan = document.createElement("span");
      pmSpan.textContent = `💨 Soot avoided: ${rec.direct_impact.pm25_avoided_g_week} g/wk`;

      const costSpan = document.createElement("span");
      costSpan.textContent = `💰 ${rec.direct_impact.monthly_cost_note}`;

      impactRow.append(co2Span, pmSpan, costSpan);
      card.append(top, summary, why, impactRow);
      recList.appendChild(card);
    });
  }

  function renderSchedule(slots) {
    scheduleList.textContent = "";
    slots.forEach((slot) => {
      const row = document.createElement("div");
      row.className = "schedule-item";

      const time = document.createElement("div");
      time.className = "schedule-time";
      time.textContent = slot.time_window;

      const body = document.createElement("div");
      const act = document.createElement("div");
      act.className = "schedule-activity";
      act.textContent = slot.activity;
      const guide = document.createElement("div");
      guide.className = "schedule-guidance";
      guide.textContent = slot.guidance;
      body.append(act, guide);

      const risk = document.createElement("span");
      risk.className = "severity-badge";
      risk.textContent = slot.risk_level;
      if (slot.risk_level === "Safe") {
        risk.classList.add("severity-good");
      } else if (slot.risk_level === "Caution") {
        risk.classList.add("severity-moderate");
      } else {
        risk.classList.add("severity-severe");
      }

      row.append(time, body, risk);
      scheduleList.appendChild(row);
    });
  }

  function appendChatMessage(role, text, metaText) {
    const bubble = document.createElement("div");
    bubble.className = `chat-msg ${role === "user" ? "chat-user" : "chat-assistant"}`;
    bubble.textContent = text;

    if (metaText) {
      const meta = document.createElement("span");
      meta.className = "chat-meta";
      meta.textContent = metaText;
      bubble.appendChild(meta);
    }

    chatLog.appendChild(bubble);
    chatLog.scrollTop = chatLog.scrollHeight;
  }

  async function refreshPlan() {
    const profile = collectProfile();
    const res = await fetch("/api/plan", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(profile),
    });
    if (!res.ok) return;
    const plan = await res.json();
    renderPlan(plan);
  }

  async function updateCommunityImpact() {
    const households = Number(communitySlider.value || 50);
    document.getElementById("community-count").textContent = String(households);

    const res = await fetch("/api/community-impact", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        households,
        profile: collectProfile(),
      }),
    });
    if (!res.ok) return;
    const data = await res.json();
    document.getElementById("comm-co2").textContent = `${data.seasonal_co2_saved_tonnes} tonnes`;
    document.getElementById("comm-pm25").textContent = `${data.seasonal_pm25_avoided_kg} kg`;
    document.getElementById("comm-cars").textContent = `${data.equivalent_car_free_days.toLocaleString()} days`;
  }

  async function sendQuestion(questionText) {
    const clean = (questionText || "").trim();
    if (!clean) return;

    appendChatMessage("user", clean);
    chatInput.value = "";

    const sendBtn = document.getElementById("chat-send-btn");
    sendBtn.disabled = true;
    sendBtn.textContent = "Thinking...";

    try {
      const res = await fetch("/api/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          question: clean,
          profile: collectProfile(),
        }),
      });
      const data = await res.json();
      if (!res.ok) {
        appendChatMessage("assistant", data.error || "Unable to process question right now.");
      } else {
        appendChatMessage(
          "assistant",
          data.reply,
          `Grounded response via ${data.engine.replace(/_/g, " ")}`
        );
      }
    } catch (_err) {
      appendChatMessage("assistant", "Network error while contacting SmogShield backend.");
    } finally {
      sendBtn.disabled = false;
      sendBtn.textContent = "Ask Advisor";
    }
  }

  async function loadHealth() {
    const statusText = document.getElementById("engine-status-text");
    try {
      const res = await fetch("/api/health");
      if (!res.ok) return;
      const data = await res.json();
      statusText.textContent = data.ai_engine === "local_contextual_engine"
        ? "AI Engine: Grounded Local Synthesizer"
        : `AI Engine: Live ${data.ai_engine.toUpperCase()}`;
    } catch (_err) {
      statusText.textContent = "AI Engine: Offline";
    }
  }

  form.addEventListener("submit", (e) => {
    e.preventDefault();
    refreshPlan();
  });

  // Live updates when changing dropdowns or checkboxes
  form.addEventListener("change", () => {
    refreshPlan();
  });

  chatForm.addEventListener("submit", (e) => {
    e.preventDefault();
    sendQuestion(chatInput.value);
  });

  filterButtons.forEach((btn) => {
    btn.addEventListener("click", () => {
      filterButtons.forEach((b) => {
        b.classList.remove("active");
        b.setAttribute("aria-pressed", "false");
      });
      btn.classList.add("active");
      btn.setAttribute("aria-pressed", "true");
      activeCategory = btn.dataset.category || "all";
      renderRecommendations();
    });
  });

  promptChips.forEach((chip) => {
    chip.addEventListener("click", () => {
      sendQuestion(chip.dataset.prompt || chip.textContent);
    });
  });

  communitySlider.addEventListener("input", () => {
    document.getElementById("community-count").textContent = communitySlider.value;
  });
  communitySlider.addEventListener("change", updateCommunityImpact);

  // Pre-select city from ?city= query parameter if provided from landing page
  const params = new URLSearchParams(window.location.search);
  const requestedCity = params.get("city");
  if (requestedCity) {
    const locationSelect = document.getElementById("location");
    const matchingOption = Array.from(locationSelect.options).find(
      (opt) => opt.value === requestedCity
    );
    if (matchingOption) {
      locationSelect.value = requestedCity;
    }
  }

  // Initialize on load
  loadHealth();
  refreshPlan().then(() => {
    appendChatMessage(
      "assistant",
      "Welcome! Change any city, fuel, commute, or budget setting on the left to watch your impact update live—or ask me about DIY air purifiers, window ventilation, school commutes, or neighborhood action.",
      "SmogShield Ready"
    );
  });
})();
