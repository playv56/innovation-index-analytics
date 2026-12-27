// Overview, indicator list, navigation and search.

// With one stored edition there is no baseline, and the server then compares nothing.
function baseParam(year) {
    return year ? `&base=${year}` : "";
}

/**
 * 1. API Data Fetching & Dashboard Renderers
 */
async function loadDashboardData(targetYear = latestYear, baseYear = previousYear) {
    if (targetYear) latestYear = Number(targetYear);
    previousYear = baseYear ? Number(baseYear) : null;

    // Synchronize URL query parameters for shareability
    if (window.history && window.history.replaceState) {
        const urlParams = new URLSearchParams(window.location.search);
        urlParams.set("target", String(latestYear));
        if (previousYear) urlParams.set("base", String(previousYear));
        else urlParams.delete("base");
        window.history.replaceState({}, "", `${window.location.pathname}?${urlParams.toString()}`);
    }

    // Update active comparison basis label in status card
    const basisEl = document.getElementById("status-comparison-basis");
    if (basisEl) basisEl.textContent = previousYear ? `GII ${latestYear} vs GII ${previousYear}` : `GII ${latestYear}`;

    // Update active year chips
    const foundChipsEl = document.getElementById("years-found-chips");
    if (foundChipsEl) {
        foundChipsEl.querySelectorAll(".chip").forEach(chip => {
            const isMatch = chip.textContent.includes(String(latestYear));
            chip.className = `chip ${isMatch ? 'chip-success' : 'chip-neutral'}`;
        });
    }

    // Pre-cache indicator_info for the active edition year
    await fetchIndicatorInfo(latestYear);

    await Promise.all([
        fetchOverview(latestYear, previousYear),
        fetchPillars(latestYear, previousYear),
        fetchComparisonCounts(latestYear, previousYear),
    ]);

    // Load executive report in background without blocking the UI
    openExecutiveReport(true, latestYear, previousYear).catch(err => console.warn('Executive report background load error:', err));
}

function getRankTier(rank) {
    if (rank === null || rank === undefined || rank === "N/A" || rank === "--") return null;
    const num = typeof rank === 'string' ? parseInt(rank.replace(/[^0-9]/g, ''), 10) : Number(rank);
    if (isNaN(num)) return null;
    if (num < 35) return { tier: 'green', label: '< 35' };
    if (num <= 70) return { tier: 'orange', label: '35–70' };
    if (num <= 105) return { tier: 'light-red', label: '70–105' };
    return { tier: 'dark-red', label: '≥ 105' };
}

async function fetchOverview(targetYear = latestYear, baseYear = previousYear) {
    try {
        const url = `/api/overview?target=${targetYear}${baseParam(baseYear)}&t=${Date.now()}`;
        const res = await fetch(url, { cache: "no-store" });
        if (!res.ok) {
            throw new Error(`Overview API returned HTTP ${res.status}`);
        }
        const data = await res.json();
        if (!data) return;

        // Column 1: GII Rank — display bare number
        let cleanRankNum = "—";
        if (data.overall_rank !== undefined && data.overall_rank !== null) {
            cleanRankNum = String(data.overall_rank);
        } else if (data.rank) {
            const match = String(data.rank).match(/\d+/);
            if (match) cleanRankNum = match[0];
        }
        const rankElem = document.getElementById("stat-rank");
        if (rankElem) rankElem.textContent = cleanRankNum;

        const totalEconomiesElem = document.getElementById("stat-rank-total");
        if (totalEconomiesElem && data.total_economies) {
            totalEconomiesElem.textContent = data.total_economies;
        }

        // Column 2: Output rank & Input rank — bare numbers + dynamic tier coloring
        const paintRank = (id, rank) => {
            const el = document.getElementById(id);
            if (!el) return;
            el.textContent = rank ?? "—";
            const tier = getRankTier(rank);
            const tile = el.closest(".tile");
            tile.classList.remove("tier-green", "tier-orange", "tier-light-red", "tier-dark-red");
            if (tier) tile.classList.add(`tier-${tier.tier}`);
        };
        paintRank("stat-output-rank", data.output_rank);
        paintRank("stat-input-rank", data.input_rank);

        // Column 3: Income & Region
        const incomeElem = document.getElementById("stat-income-group");
        if (incomeElem) incomeElem.textContent = data.income_group || "—";

        const regionElem = document.getElementById("stat-region");
        if (regionElem) regionElem.textContent = data.region || "—";
        const regionNote = document.getElementById("stat-region-name");
        if (regionNote) regionNote.textContent = data.region_name || "";

        // Column 4: Population, GDP (bn), GDP per capita
        const popElem = document.getElementById("stat-pop");
        if (popElem) {
            if (data.population_millions != null) {
                popElem.textContent = Number(data.population_millions).toLocaleString('en-US', { maximumFractionDigits: 1 });
            } else {
                popElem.textContent = '—';
            }
        }

        const gdpElem = document.getElementById("stat-gdp");
        if (gdpElem) {
            if (data.gdp_billions != null) {
                gdpElem.textContent = Number(data.gdp_billions).toLocaleString('en-US', { maximumFractionDigits: 1 });
            } else {
                gdpElem.textContent = '—';
            }
        }

        const capitaElem = document.getElementById("stat-gdp-capita");
        if (capitaElem) {
            if (data.gdp_per_capita != null) {
                capitaElem.textContent = Number(data.gdp_per_capita).toLocaleString('en-US', { maximumFractionDigits: 0 });
            } else {
                capitaElem.textContent = '—';
            }
        }

        // Column 5: Indicators (static IDs, updated from DB counts)
        const indicatorsElem = document.getElementById("stat-indicators");
        if (indicatorsElem && data.total_indicators) indicatorsElem.textContent = data.total_indicators;

        lastOverview = data;
        paintRankBlock(data);
        renderComparisonBasis(data);

        // Update Overview info buttons for GII and Sub-indices
        const spotLabel = document.querySelector(".spot-label");
        if (spotLabel) {
            spotLabel.innerHTML = `Global Innovation Index ${renderInfoButtonHtml('GII', 'Global Innovation Index')}`;
        }
        const inLabel = document.querySelector(".tile-input-rank .tile-label");
        if (inLabel) {
            inLabel.innerHTML = `Input rank ${renderInfoButtonHtml('IN', 'Innovation Input Sub-index')}`;
        }
        const outLabel = document.querySelector(".tile-output-rank .tile-label");
        if (outLabel) {
            outLabel.innerHTML = `Output rank ${renderInfoButtonHtml('OUT', 'Innovation Output Sub-index')}`;
        }

        // Dataset status in the app bar
        const edition = document.getElementById("ds-edition-mini");
        if (edition && data.latest_year) edition.textContent = `GII ${data.latest_year}`;

        // System status chip mirrors the engine state
        const sysChip = document.getElementById("sys-status");
        const sysLabel = document.getElementById("sys-status-label");
        if (sysChip && sysLabel) {
            sysChip.classList.toggle("is-degraded", !data.dataset_ready);
            sysLabel.textContent = data.dataset_ready ? t("status.online") : t("status.degraded");
        }

        const yearNote = document.getElementById("stat-year-note");
        if (yearNote && data.latest_year) yearNote.textContent = data.latest_year;

        // Reference stamp follows the edition rather than being hard-coded
        if (data.latest_year) {
            latestYear = Number(data.latest_year);
        }

    } catch (err) {
        console.error("Error fetching overview metrics:", err);
    }
}

async function fetchPillars(targetYear = latestYear, baseYear = previousYear) {
    const container = document.getElementById("pillars-container");
    if (!container) return;
    container.innerHTML = `<div class="apple-spinner" style="margin: 40px auto;"></div>`;

    try {
        await fetchIndicatorInfo(targetYear);
        const url = `/api/pillars?target=${targetYear}${baseParam(baseYear)}`;
        const res = await fetch(url);
        if (!res.ok) throw new Error("Failed to fetch pillars data");
        const data = await res.json();

        const pillars = data.pillars || [];
        renderPillars(pillars, baseYear, data.total_economies);
        buildIndicatorIndex(pillars);
        renderLoadedSummary(lastOverview, pillars);
    } catch (err) {
        container.innerHTML = `<div style="text-align: center; padding: 20px; color: var(--text-secondary);">Error loading pillars data.</div>`;
        console.error("Error fetching pillars:", err);
    }
}

async function fetchComparisonCounts(targetYear = latestYear, baseYear = previousYear) {
    try {
        const url = `/api/comparison?target=${targetYear}${baseParam(baseYear)}`;
        const res = await fetch(url);
        if (!res.ok) return;
        const cmp = await res.json();
        if (cmp && cmp.counts) {
            const countsSummary = document.getElementById("status-counts-summary");
            if (countsSummary) {
                countsSummary.style.display = "block";
                const c = cmp.counts;
                const setC = (id, val) => {
                    const el = document.getElementById(id);
                    if (el) el.textContent = val !== undefined ? val : 0;
                };
                setC("cnt-improved", c.improved);
                setC("cnt-declined", c.declined);
                setC("cnt-stable", c.stable);
                setC("cnt-new", c.new);
                setC("cnt-discontinued", c.discontinued);

                const stableCompEl = document.getElementById("cnt-stable-comp");
                if (stableCompEl) {
                    if (c.stable_comparable !== undefined) {
                        stableCompEl.style.display = "inline";
                        stableCompEl.textContent = `(${c.stable_comparable} compared)`;
                    } else {
                        stableCompEl.style.display = "none";
                    }
                }
            }
        }
    } catch (e) {
        console.error("Failed to fetch comparison counts:", e);
    }
}

// Stroke arrow icons for status pills
const ICON_ARROW_UP = `<svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><line x1="12" y1="19" x2="12" y2="5"/><polyline points="5 12 12 5 19 12"/></svg>`;
const ICON_ARROW_DOWN = `<svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><line x1="12" y1="5" x2="12" y2="19"/><polyline points="19 12 12 19 5 12"/></svg>`;
const ICON_GLOBE = `<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="10"/><line x1="2" y1="12" x2="22" y2="12"/><path d="M12 2a15.3 15.3 0 0 1 4 10 15.3 15.3 0 0 1-4 10 15.3 15.3 0 0 1-4-10 15.3 15.3 0 0 1 4-10z"/></svg>`;
const ICON_AWARD = `<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="8" r="6"/><path d="M15.477 12.89L17 22l-5-3-5 3 1.523-9.11"/></svg>`;
const ICON_ARROW_RIGHT = `<svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><line x1="5" y1="12" x2="19" y2="12"/><polyline points="12 5 19 12 12 19"/></svg>`;
const ICON_TOP3 = `<svg viewBox="0 0 24 24" aria-hidden="true" width="14" height="14"><rect x="9" y="7" width="6" height="14" rx="1" fill="currentColor"/><rect x="2.5" y="12" width="6" height="9" rx="1" fill="currentColor" opacity="0.7"/><rect x="15.5" y="15" width="6" height="6" rx="1" fill="currentColor" opacity="0.5"/><path d="M12 2.4l1.15 2.33 2.57.37-1.86 1.81.44 2.56L12 8.26 9.7 9.47l.44-2.56-1.86-1.81 2.57-.37z" fill="currentColor"/></svg>`;

// Single Unified Map of Primary Statuses (Single Source of Truth)
const PRIMARY_STATUS_MAP = {
    improved: {
        id: "improved",
        label: "Improved",
        label_ar: "تحسّن",
        icon: ICON_ARROW_UP,
        cssClass: "improved"
    },
    declined: {
        id: "declined",
        label: "Declined",
        label_ar: "تراجع",
        icon: ICON_ARROW_DOWN,
        cssClass: "declined"
    },
    stable: {
        id: "stable",
        label: "Stable",
        label_ar: "مستقر",
        icon: ICON_ARROW_RIGHT,
        cssClass: "stable"
    },
    new: {
        id: "new",
        label: "New",
        label_ar: "جديد",
        icon: "",
        cssClass: "new"
    },
    discontinued: {
        id: "discontinued",
        label: "Discontinued",
        label_ar: "ملغي",
        icon: "",
        cssClass: "discontinued"
    }
};

// Formally defined Tier-2 secondary flags vocabulary (Shared with backend)
const TIER_2_FLAGS = {
    NOT_COMPARABLE: { label: "Not Comparable", label_ar: "غير قابل للمقارنة المباشرة" },
    NO_DATA: { label: "No Data", label_ar: "لا توجد بيانات متاحة في أحد الإصدارين" },
    NO_NEW_DATA: { label: "No New Data", label_ar: "بيانات مكررة من سنة سابقة" },
    DEFINITION_CHANGED: { label: "Definition Changed", label_ar: "تغير في التعريف أو المنهجية" },
    RENUMBERED: { label: "Renumbered", label_ar: "تغير ترقيم المؤشر بين الإصدارين" },
    SLOT_REUSE: { label: "Slot Reused", label_ar: "إعادة استخدام الخانة لمؤشر جديد" },
    OUTDATED: { label: "Outdated Data", label_ar: "بيانات سابقة لم تُحدث في هذا الإصدار" }
};

function getTrendMicroBadge(ind) {
    // Determine raw status
    let rawStatus = String(ind.primary_status || ind.comparison_status || ind.status || "").toLowerCase();
    if (rawStatus === "archived") rawStatus = "discontinued";

    // Map strictly to one of the 5 primary statuses
    let primaryKey = "stable";
    if (["improved", "declined", "stable", "new", "discontinued"].includes(rawStatus)) {
        primaryKey = rawStatus;
    }

    const conf = PRIMARY_STATUS_MAP[primaryKey] || PRIMARY_STATUS_MAP.stable;
    const iconHtml = conf.icon ? `${conf.icon} ` : "";

    // Check if not comparable (definition changed, no data, no new data, etc.)
    const isComparable = ind.comparable !== false &&
                         ind.comparison_available !== false &&
                         !ind.definition_changed &&
                         !ind.definition_change_tag &&
                         !["no_data", "no_new_data", "no_comparison"].includes(rawStatus) &&
                         !(ind.secondary_flags && ind.secondary_flags.includes("NOT_COMPARABLE"));

    let dotHtml = "";
    if (!isComparable && primaryKey === "stable") {
        let reason = "Not directly comparable";
        if (ind.definition_changed || ind.definition_change_tag || (ind.secondary_flags && ind.secondary_flags.includes("DEFINITION_CHANGED"))) {
            reason = "Methodology or definition changed vs baseline edition — scores not comparable";
        } else if (rawStatus === "no_new_data" || (ind.secondary_flags && ind.secondary_flags.includes("NO_NEW_DATA"))) {
            reason = "No new data (repeated data from previous year) — scores not comparable";
        } else if (rawStatus === "no_data" || (ind.secondary_flags && ind.secondary_flags.includes("NO_DATA"))) {
            reason = "No data available in one of the compared editions — scores not comparable";
        }
        dotHtml = `<span class="not-comparable-dot" title="${escapeHtml(reason)}"></span>`;
    }

    return `<span class="trend-micro-badge ${conf.cssClass}">${dotHtml}${iconHtml}${conf.label}</span>`;
}

/* ============================================================
   Comparison basis banner
   Names the two editions every arrow on the page refers to, and
   warns when the active edition is not the newest one on record.
   Values come straight from /api/overview.
   ============================================================ */
function renderComparisonBasis(data) {
    if (!data) return;

    const host = document.getElementById("sec-overview");
    if (!host) return;

    let bar = document.getElementById("comparison-basis-bar");
    if (!bar) {
        bar = document.createElement("div");
        bar.id = "comparison-basis-bar";
        host.insertBefore(bar, host.firstChild);
    }

    const basis = data.comparison_basis
        || (data.previous_year
            ? `GII ${data.latest_year} vs GII ${data.previous_year}`
            : `GII ${data.latest_year}`);

    const isOlder = data.is_newest_edition === false;
    const noBaseline = !data.previous_year;

    bar.className = "comparison-basis-bar"
        + (isOlder ? " is-older-edition" : "")
        + (noBaseline ? " is-no-baseline" : "");

    let detail;
    const rankThresh = data.rank_threshold || 2;
    if (noBaseline) {
        detail = `<span class="basis-note">No earlier edition is stored, so no trends were computed.</span>`;
    } else {
        detail = `<span class="basis-note">Every Improved / Declined / Stable badge below refers to rank movements (threshold: ±${rankThresh} ranks).</span>`;
    }

    const warn = isOlder
        ? `<span class="basis-warn">Viewing GII ${data.active_year || data.latest_year} — not the newest edition on record (GII ${data.newest_stored_year}).</span>`
        : "";

    bar.innerHTML = `<strong class="basis-title">${basis}</strong>${detail}${warn}`;
}

function formatScoreValue(val) {
    if (val === null || val === undefined || val === 'N/A' || val === '—' || val === '' || val === 'n/a') return '—';
    if (typeof val === 'string' && val.includes(',')) return escapeHtml(val);
    const num = Number(val);
    if (isNaN(num)) return escapeHtml(String(val));
    if (Math.abs(num) >= 1000) {
        return num.toLocaleString('en-US', { minimumFractionDigits: 1, maximumFractionDigits: 1 });
    }
    return num.toFixed(1);
}

function formatRankNumber(rank) {
    if (rank === null || rank === undefined || rank === 'N/A' || rank === '—' || String(rank).trim() === '') return '—';
    const num = typeof rank === 'string' ? parseInt(rank.replace(/[^0-9]/g, ''), 10) : Number(rank);
    if (isNaN(num)) return escapeHtml(String(rank));
    return String(num);
}

function renderScoreDeltaHtml(delta, prev, baseYear, isComparable = true) {
    if (isComparable === false || delta === null || delta === undefined || isNaN(Number(delta))) {
        if (isComparable === false) {
            return `<span class="score-delta delta-muted" title="Methodology changed or not comparable &mdash; no score delta">&mdash;</span>`;
        }
        return '';
    }
    const num = Number(delta);
    const titleText = (prev !== null && prev !== undefined && baseYear) ? `vs ${baseYear} (${formatScoreValue(prev)})` : `Score delta: ${num > 0 ? '+' : ''}${num.toFixed(1)}`;
    if (num > 0) {
        return `<span class="score-delta delta-pos" title="${escapeHtml(titleText)}">+${num.toFixed(1)}</span>`;
    } else if (num < 0) {
        return `<span class="score-delta delta-neg" title="${escapeHtml(titleText)}">${num.toFixed(1)}</span>`;
    } else {
        return `<span class="score-delta delta-zero" title="${escapeHtml(titleText)}">0.0</span>`;
    }
}

function renderRankDeltaHtml(delta, prev, baseYear, isComparable = true) {
    if (isComparable === false || delta === null || delta === undefined || isNaN(Number(delta))) {
        if (isComparable === false) {
            return `<span class="rank-delta delta-muted" title="Methodology changed or not comparable &mdash; no rank delta">&mdash;</span>`;
        }
        return '';
    }
    const num = Number(delta);
    const titleText = (prev !== null && prev !== undefined && baseYear) ? `Previous in ${baseYear}: #${prev}` : `Rank delta: ${num > 0 ? '+' : ''}${num}`;
    if (num > 0) {
        return `<span class="rank-delta delta-pos" title="${escapeHtml(titleText)}">&#9650;${num}</span>`;
    } else if (num < 0) {
        return `<span class="rank-delta delta-neg" title="${escapeHtml(titleText)}">&#9660;${Math.abs(num)}</span>`;
    } else {
        return `<span class="rank-delta delta-zero" title="${escapeHtml(titleText)}">&mdash;</span>`;
    }
}

function renderPillars(pillars, baseYear = previousYear, totalEconomiesArg = null) {
    const container = document.getElementById("pillars-container");
    if (!container) return;
    container.innerHTML = "";

    const totalEconomies = Number(totalEconomiesArg || lastOverview?.total_economies || document.getElementById('stat-rank-total')?.textContent) || 156;

    pillars.forEach((pillar, idx) => {
        const pillarNum = idx + 1;
        const subCount = pillar.sub_pillars ? pillar.sub_pillars.length : 0;
        const pCleanName = sanitizeIndicatorName(pillar.name);
        const pCode = String(pillar.code || pillarNum);
        const pInfoBtn = renderInfoButtonHtml(pCode, pillar.name);

        const card = document.createElement("div");
        card.className = `glass-card pillar-card ${idx === 0 ? "expanded" : ""}`;

        // Header
        const header = document.createElement("div");
        header.className = "pillar-header";
        header.innerHTML = `
            <div class="pillar-title-group">
                <div class="pillar-number-badge">${pillarNum}</div>
                <h3 class="pillar-title">${escapeHtml(pCleanName)}${pInfoBtn}</h3>
                <span class="pillar-radar-link" data-pillar-name="${encodeURIComponent(pillar.name)}">
                    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
                        <rect x="3" y="12" width="4" height="8" rx="1"/>
                        <rect x="10" y="6" width="4" height="14" rx="1"/>
                        <rect x="17" y="2" width="4" height="18" rx="1"/>
                    </svg>
                    Benchmarks
                    <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polyline points="9 18 15 12 9 6"/></svg>
                </span>
            </div>
            <div class="pillar-meta" style="display: flex; align-items: center; gap: 1.5rem;">
                <div style="display: flex; gap: 1.5rem; align-items: center;">
                    <div style="display: flex; flex-direction: column; align-items: flex-end; gap: 2px; min-width: 80px;">
                        <span class="col-head" style="font-size: 0.72rem; line-height: 1; padding: 0; text-transform: lowercase; color: #64748B;">score</span>
                        <div class="metric-pair">
                            <span class="val-main">${formatScoreValue(pillar.score)}</span>
                            ${renderScoreDeltaHtml(pillar.delta_score, pillar.prev_score, baseYear)}
                        </div>
                    </div>
                    <div style="display: flex; flex-direction: column; align-items: flex-end; gap: 2px; min-width: 85px;">
                        <span class="col-head" style="font-size: 0.72rem; line-height: 1; padding: 0; text-transform: lowercase; color: #64748B;">rank / ${totalEconomies}</span>
                        <div class="metric-pair">
                            <span class="val-main">${formatRankNumber(pillar.rank)}</span>
                            ${renderRankDeltaHtml(pillar.delta_rank, pillar.prev_rank, baseYear)}
                        </div>
                    </div>
                </div>
                <div style="display: flex; align-items: center; gap: 0.5rem;">
                    <span class="pillar-sub-count">${subCount} Sub-pillars</span>
                    <svg class="chevron-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
                        <path d="M19 9l-7 7-7-7"/>
                    </svg>
                </div>
            </div>
        `;

        // Body with Sub-pillars and Indicators
        const body = document.createElement("div");
        body.className = "pillar-body";

        if (pillar.sub_pillars) {
            pillar.sub_pillars.forEach(sub => {
                const subBlock = document.createElement("div");
                subBlock.className = "subpillar-block";

                const spCleanName = sanitizeIndicatorName(sub.name);
                const spCode = sub.code || "";
                const spInfoBtn = renderInfoButtonHtml(spCode, sub.name);

                const subHeader = document.createElement("div");
                subHeader.className = "subpillar-header";
                subHeader.innerHTML = `
                    <span class="subpillar-title" data-subpillar-name="${encodeURIComponent(sub.name)}">
                        ${getSubpillarIcon(sub.name)}
                        <span class="subpillar-name-text">${escapeHtml(spCleanName)}</span>
                        ${spInfoBtn}
                        <span class="benchmark-link-icon" aria-hidden="true">
                            <svg width="11" height="11" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><line x1="7" y1="17" x2="17" y2="7"/><polyline points="7 7 17 7 17 17"/></svg>
                        </span>
                    </span>
                    <div class="subpillar-col-headers">
                        <div class="col-head-score" style="display: flex; flex-direction: column; align-items: flex-end; gap: 2px;">
                            <span class="col-head" style="width: auto; text-transform: lowercase; color: #64748B;">score</span>
                            <div class="metric-pair">
                                <span class="val-main">${formatScoreValue(sub.score)}</span>
                                ${renderScoreDeltaHtml(sub.delta_score, sub.prev_score, baseYear)}
                            </div>
                        </div>
                        <div class="col-head-rank" style="display: flex; flex-direction: column; align-items: flex-end; gap: 2px;">
                            <span class="col-head" style="width: auto; text-transform: lowercase; color: #64748B;">rank / ${totalEconomies}</span>
                            <div class="metric-pair">
                                <span class="val-main">${formatRankNumber(sub.rank)}</span>
                                ${renderRankDeltaHtml(sub.delta_rank, sub.prev_rank, baseYear)}
                            </div>
                        </div>
                    </div>
                `;
                subBlock.appendChild(subHeader);

                const indList = document.createElement("div");
                indList.className = "indicators-list";

                if (sub.indicators) {
                    sub.indicators.forEach(ind => {
                        const row = document.createElement("div");
                        const isArchived = ind.status === "archived";
                        const isNew = ind.status === "new";

                        row.className = `indicator-row ${isArchived ? "row-archived" : ""}`;
                        row.style.cursor = "pointer";
                        row.setAttribute("data-indicator-code", ind.code);

                        const trendBadgeHtml = getTrendMicroBadge(ind);
                        const indCleanName = sanitizeIndicatorName(ind.name);
                        const indInfoBtn = renderInfoButtonHtml(ind.code, ind.name);

                        row.innerHTML = `
                            <button class="indicator-code-btn" type="button">
                                ${escapeHtml(ind.code)}
                            </button>
                            <div class="indicator-name">
                                <span>${escapeHtml(indCleanName)}</span>
                                ${indInfoBtn}
                                ${trendBadgeHtml}
                            </div>
                            <div class="indicator-value">
                                <div class="metric-pair">
                                    <span class="val-main">${formatScoreValue(ind.score !== null && ind.score !== undefined ? ind.score : ind.value)}</span>
                                    ${renderScoreDeltaHtml(ind.delta_score, ind.prev_score, baseYear, ind.comparable)}
                                </div>
                            </div>
                            <div class="indicator-meta">
                                <div class="metric-pair">
                                    <span class="val-main">${formatRankNumber(ind.rank)}</span>
                                    ${renderRankDeltaHtml(ind.delta_rank, ind.prev_rank, baseYear, ind.comparable)}
                                </div>
                            </div>
                        `;

                        indList.appendChild(row);
                    });
                }

                subBlock.appendChild(indList);
                body.appendChild(subBlock);
            });
        }

        card.appendChild(header);
        card.appendChild(body);
        container.appendChild(card);
    });
}

function setupPillarsEventDelegation() {
    const container = document.getElementById("pillars-container");
    if (!container || container.dataset.delegationAttached) return;
    container.dataset.delegationAttached = "true";

    container.addEventListener("click", (e) => {
        // 0. Info Button Click -> openIndicatorInfoPopover
        const infoBtn = e.target.closest(".gii-info-btn");
        if (infoBtn) {
            e.stopPropagation();
            e.preventDefault();
            const code = infoBtn.getAttribute("data-info-code");
            if (code) openIndicatorInfoPopover(code, infoBtn);
            return;
        }

        // 1. Radar Benchmark Link on Pillar Header
        const radarBtn = e.target.closest(".pillar-radar-link");
        if (radarBtn) {
            e.stopPropagation();
            const pillarName = radarBtn.getAttribute("data-pillar-name");
            if (pillarName) openPillarBenchmark(pillarName);
            return;
        }

        // 2. Subpillar Benchmark Link
        const subpillarBtn = e.target.closest(".subpillar-title");
        if (subpillarBtn) {
            e.stopPropagation();
            const subpillarName = subpillarBtn.getAttribute("data-subpillar-name");
            if (subpillarName) openSubpillarBenchmark(subpillarName);
            return;
        }

        // 3. Indicator Row Click -> openIndicatorBenchmark
        const indicatorRow = e.target.closest(".indicator-row");
        if (indicatorRow) {
            e.stopPropagation();
            const code = indicatorRow.getAttribute("data-indicator-code");
            if (code) openIndicatorBenchmark(code);
            return;
        }

        // 4. Pillar Header Click -> Toggle expanded class on card
        const header = e.target.closest(".pillar-header");
        if (header) {
            const card = header.closest(".pillar-card");
            if (card) {
                card.classList.toggle("expanded");
            }
            return;
        }
    });
}


/* ============================================================
   Static UI copy — the platform is English-only
   ============================================================ */
const UI_TEXT = {
    "status.online": "Dataset ready",
    "status.degraded": "No dataset",
    "search.none": "No indicators match."
};

function t(key) {
    return UI_TEXT[key] || key;
}

function setupHeroActions() {
    const viewDash = document.getElementById('btn-view-dashboard');
    if (viewDash) {
        viewDash.addEventListener('click', () => {
            document.getElementById('sec-overview')?.scrollIntoView({ behavior: 'smooth', block: 'start' });
        });
    }
}

/* ---- Header nav highlighting ---- */
function setupSectionNav() {
    const links = [...document.querySelectorAll('.navitem')];
    if (!links.length) return;

    links.forEach(link => {
        link.addEventListener('click', (e) => {
            const targetId = link.getAttribute('data-nav');
            if (targetId === 'sec-executive-report') {
                e.preventDefault();
                openExecutiveReport();
                return;
            }
            const targetSec = document.getElementById(targetId);
            if (targetSec && targetSec.style.display !== 'none') {
                e.preventDefault();
                targetSec.scrollIntoView({ behavior: 'smooth' });
                links.forEach(l => l.classList.toggle('is-active', l === link));
            } else if (targetId === 'sec-ingestion') {
                e.preventDefault();
                const targetSecIngestion = document.getElementById('sec-ingestion');
                if (targetSecIngestion) {
                    targetSecIngestion.scrollIntoView({ behavior: 'smooth' });
                    links.forEach(l => l.classList.toggle('is-active', l === link));
                }
            } else {
                e.preventDefault();
                links.forEach(l => l.classList.toggle('is-active', l === link));
                openDashboardSection(targetId);
            }
        });
    });

    const sections = links.map(l => document.getElementById(l.getAttribute('data-nav'))).filter(Boolean);
    if (!('IntersectionObserver' in window) || !sections.length) return;

    const io = new IntersectionObserver(entries => {
        entries.forEach(e => {
            if (!e.isIntersecting || e.target.style.display === 'none') return;
            links.forEach(l => l.classList.toggle('is-active', l.getAttribute('data-nav') === e.target.id));
        });
    }, { rootMargin: '-45% 0px -50% 0px' });
    sections.forEach(sec => io.observe(sec));
}


/* ============================================================
   Search and rank block
   All values below come from data already loaded by the app.
   ============================================================ */

let flatIndicators = [];

function renderLoadedSummary(overview, pillars) {
    const set = (id, v) => {
        const el = document.getElementById(id);
        if (el && v !== undefined && v !== null) el.textContent = v;
    };

    if (overview && overview.latest_year) {
        set('ds-edition-mini', `GII ${overview.latest_year}`);
    }
}

function buildIndicatorIndex(pillars) {
    flatIndicators = [];
    (pillars || []).forEach(p => (p.sub_pillars || []).forEach(sp => (sp.indicators || []).forEach(ind => {
        const v = Number(ind.value);
        flatIndicators.push({
            code: ind.code || '',
            name: ind.name || '',
            pillar: p.name || '',
            subPillar: sp.name || '',
            value: ind.value === null || isNaN(v) ? null : v
        });
    })));
}

/* ---- Header search over the loaded indicators ---- */
function setupSearch() {
    const input = document.getElementById('global-search');
    const results = document.getElementById('qsearch-results');
    if (!input || !results) return;

    const close = () => { results.hidden = true; };

    // The indicators are fetched with the dashboard, which may not be open yet.
    let loading = null;
    input.addEventListener('input', async () => {
        if (!flatIndicators.length && latestYear) {
            loading ??= fetchPillars().finally(() => { loading = null; });
            await loading;
        }
        const q = input.value.trim().toLowerCase();
        if (!q) return close();

        const hits = flatIndicators
            .filter(i => `${i.code} ${i.name}`.toLowerCase().includes(q))
            .slice(0, 8);

        results.hidden = false;
        results.innerHTML = hits.length
            ? hits.map(i => `<div class="qs-item" data-open="${i.code}">
                    <span class="qs-code">${escapeHtml(i.code)}</span>
                    <span class="qs-name">${escapeHtml(sanitizeIndicatorName(i.name))}</span>
                    <span class="qs-val">${i.value === null ? '—' : i.value}</span>
                 </div>`).join('')
            : `<div class="qs-empty">${t('search.none')}</div>`;
    });

    results.addEventListener('click', e => {
        const item = e.target.closest('[data-open]');
        if (!item) return;
        close();
        input.value = '';
        openIndicatorBenchmark(item.getAttribute('data-open'));
    });

    document.addEventListener('click', e => {
        if (!e.target.closest('.qsearch')) close();
    });
}


/* ---- Rank and its neighbours: five ahead, Saudi Arabia, five behind ---- */
function paintRankBlock(data) {
    const rank = data.overall_rank ?? "—";
    const score = data.overall_score;
    const g20Avg = data.g20_average_score;

    // Format values nicely (whole number if close to one, else 1 decimal)
    const formatScore = (val) => {
        if (val === null || val === undefined || isNaN(Number(val))) return '—';
        const num = Number(val);
        return Math.abs(num - Math.round(num)) < 0.05 ? String(Math.round(num)) : num.toFixed(1);
    };

    // Update headline Saudi Arabia score card with the flag
    const pctEl = document.getElementById('rank-percentile');
    if (pctEl) {
        pctEl.className = 'spot-score-card';
        pctEl.innerHTML = `
            <span class="spot-score-flag fi-sa fi" aria-hidden="true"></span>
            <div class="spot-score-content">
                <span class="spot-score-label">Saudi Arabia score ≈</span>
                <span class="spot-score-value saudi-val">${formatScore(score)}</span>
            </div>
        `;
    }

    // Update headline Average G20 score card with the G20 badge
    const deltaEl = document.getElementById('rank-delta');
    if (deltaEl) {
        deltaEl.removeAttribute('hidden');
        deltaEl.className = 'spot-score-card';
        deltaEl.innerHTML = `
            <div class="g20-logo-wrapper"><img src="assets/g20.svg" alt="G20" class="spot-score-icon g20-img" aria-hidden="true"></div>
            <div class="spot-score-content">
                <span class="spot-score-label">Average G20 score ≈</span>
                <span class="spot-score-value g20-val">${formatScore(g20Avg)}</span>
            </div>
        `;
    }

    // Update center label dynamically
    const centerLabel = document.getElementById('corridor-center-label');
    if (centerLabel) {
        centerLabel.innerHTML = `Saudi Arabia (#${rank})`;
    }

    // Render 11-country Peer Rank Corridor (5 Ahead + Saudi Arabia + 5 Behind)
    const corridorTrack = document.getElementById('rank-corridor-track');
    if (corridorTrack) {
        const corridorList = data.rank_peer_corridor || [];

        let html = "";
        corridorList.forEach(c => {
            const isSaudi = c.is_saudi || c.country === "Saudi Arabia";
            const flag = getCountryFlag(c.country);
            const countryShort = getCountryShortName(c.country);
            html += `
                <div class="corridor-node ${isSaudi ? 'node-saudi' : (c.rank < rank ? 'node-ahead' : 'node-behind')}" title="${escapeHtml(c.country)}: #${c.rank} (Score ${c.score})">
                    <span class="node-rank-badge">#${c.rank}</span>
                    <span class="node-flag">${flag}</span>
                    <span class="node-country-name">${escapeHtml(countryShort)}</span>
                    <span class="node-score-val">${c.score}</span>
                </div>
            `;
        });
        corridorTrack.innerHTML = html;
        // On a phone the strip scrolls, so start with the home economy in the middle.
        const home = corridorTrack.querySelector('.node-saudi');
        if (home) {
            corridorTrack.scrollLeft = home.offsetLeft - corridorTrack.offsetLeft
                - (corridorTrack.clientWidth - home.offsetWidth) / 2;
        }
    }
}


function getSubpillarIcon(name) {
    const n = String(name || "").toLowerCase();
    let innerSvg = '';

    if (n.includes("political")) {
        innerSvg = '<line x1="3" y1="22" x2="21" y2="22"/><line x1="6" y1="18" x2="6" y2="11"/><line x1="10" y1="18" x2="10" y2="11"/><line x1="14" y1="18" x2="14" y2="11"/><line x1="18" y1="18" x2="18" y2="11"/><polygon points="12 2 3 7 21 7"/>'; // Government landmark building
    } else if (n.includes("regulatory")) {
        innerSvg = '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M9 10h6M9 14h6"/>'; // Document
    } else if (n.includes("business environment")) {
        innerSvg = '<rect x="2" y="7" width="20" height="14" rx="2" ry="2"/><path d="M16 21V5a2 2 0 0 0-2-2h-4a2 2 0 0 0-2 2v16"/>'; // Briefcase
    } else if (n.includes("tertiary")) {
        innerSvg = '<path d="M22 10v6M2 10l10-5 10 5-10 5z"/><path d="M6 12v5c0 2 2 3 6 3s6-1 6-3v-5"/>'; // Graduation cap
    } else if (n.includes("education")) {
        innerSvg = '<path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20"/><path d="M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z"/>'; // Book
    } else if (n.includes("research") || n.includes("development")) {
        innerSvg = '<path d="M4.5 16.5c-1.5 1.26-2.5 3.19-2.5 5.5h20c0-2.31-1-4.24-2.5-5.5"/><circle cx="12" cy="7" r="4"/><path d="M12 11v5"/>'; // Scientist/microscope concept
    } else if (n.includes("ict")) {
        innerSvg = '<rect x="2" y="2" width="20" height="8" rx="2"/><rect x="2" y="14" width="20" height="8" rx="2"/><line x1="6" y1="6" x2="6.01" y2="6"/><line x1="6" y1="18" x2="6.01" y2="18"/>'; // Server
    } else if (n.includes("infrastructure")) {
        innerSvg = '<rect x="3" y="3" width="18" height="18" rx="2"/><path d="M9 3v18M15 3v18M3 9h18M3 15h18"/>'; // Grid
    } else if (n.includes("sustainability") || n.includes("ecological")) {
        innerSvg = '<path d="M2 12h20M12 2a15.3 15.3 0 0 1 4 10 15.3 15.3 0 0 1-4 10 15.3 15.3 0 0 1-4-10 15.3 15.3 0 0 1 4-10z"/><circle cx="12" cy="12" r="10"/>'; // Globe
    } else if (n.includes("credit")) {
        innerSvg = '<rect x="2" y="5" width="20" height="14" rx="2"/><line x1="2" y1="10" x2="22" y2="10"/><path d="M7 15h.01M11 15h.01"/>'; // Card
    } else if (n.includes("investment")) {
        innerSvg = '<path d="M12 20V10M18 20V4M6 20v-4"/><path d="M3 20h18"/>'; // Bar chart
    } else if (n.includes("trade") || n.includes("diversification") || n.includes("market scale")) {
        innerSvg = '<path d="M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5l2 3h9a2 2 0 0 1 2 2z"/>'; // Folder
    } else if (n.includes("workers") || n.includes("knowledge")) {
        innerSvg = '<path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/>'; // User
    } else if (n.includes("linkage")) {
        innerSvg = '<path d="M10 13a5 5 0 0 0 7.54.54l3-3a5 5 0 0 0-7.07-7.07l-1.72 1.71"/><path d="M14 11a5 5 0 0 0-7.54-.54l-3 3a5 5 0 0 0 7.07 7.07l1.71-1.71"/>'; // Link
    } else if (n.includes("absorption")) {
        innerSvg = '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4M7 10l5 5 5-5M12 15V3"/>'; // Import
    } else if (n.includes("creation")) {
        innerSvg = '<path d="M15 14c.2-1 .7-1.7 1.5-2.5 1-.9 1.5-2.2 1.5-3.5A6 6 0 0 0 6 8c0 1 .6 2.2 1.5 3.5.7.7 1.5 1.5 1.5 2.5M9 18h6M10 22h4"/>'; // Lightbulb
    } else if (n.includes("impact")) {
        innerSvg = '<polyline points="22 12 18 12 15 21 9 3 6 12 2 12"/>'; // Activity
    } else if (n.includes("diffusion")) {
        innerSvg = '<line x1="22" y1="2" x2="11" y2="13"/><polygon points="22 2 15 22 11 13 2 9 22 2"/>'; // Send
    } else if (n.includes("intangible") || n.includes("assets")) {
        innerSvg = '<circle cx="7.5" cy="15.5" r="5.5"/><path d="M21 2l-6 6M15.5 7.5L14 9M18.5 4.5L17 6M21 2h-4v4"/>'; // Key
    } else if (n.includes("creative") || n.includes("online")) {
        innerSvg = '<rect x="2" y="3" width="20" height="14" rx="2" ry="2"/><line x1="8" y1="21" x2="16" y2="21"/><line x1="12" y1="17" x2="12" y2="21"/>'; // Device
    } else {
        innerSvg = '<line x1="18" y1="20" x2="18" y2="10"/><line x1="12" y1="20" x2="12" y2="4"/><line x1="6" y1="20" x2="6" y2="14"/>'; // Generic chart lines
    }

    return `<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" class="subpillar-icon" aria-hidden="true">${innerSvg}</svg>`;
}

/* ============================================================
   5. Strategic Intervention & Executive Diagnostics Engine
   ============================================================ */
