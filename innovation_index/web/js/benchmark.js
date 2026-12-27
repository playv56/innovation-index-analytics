// The benchmark dialog for pillars, sub-pillars and indicators.

/**
 * 2. Benchmarking Modals (3 Levels) & Chart.js Integration
 */

function getPillarPrefix(pillarName) {
    if (!pillarName) return "1";
    const pMatch = pillarName.match(/^(\d+)/);
    if (pMatch) return pMatch[1];
    const map = {
        "Institutions": "1",
        "Human capital and research": "2",
        "Human capital & research": "2",
        "Infrastructure": "3",
        "Market sophistication": "4",
        "Business sophistication": "5",
        "Knowledge and technology outputs": "6",
        "Knowledge & technology outputs": "6",
        "Creative outputs": "7"
    };
    for (const [name, id] of Object.entries(map)) {
        if (pillarName.toLowerCase().includes(name.toLowerCase())) {
            return id;
        }
    }
    return "1";
}

// LEVEL 1: Pillar Level Benchmark (Grouped Comparison / Strengths Chart)
async function openPillarBenchmark(encodedPillarName) {
    const pillarName = decodeURIComponent(encodedPillarName);
    currentActivePillarName = pillarName;
    showModalLoading("Pillar Level", pillarName, "Sub-Pillars Benchmark Comparison");

    // Show the Scope Switch toggle next to Active Horizon
    const scopeSwitch = document.getElementById("modal-scope-switch");
    if (scopeSwitch) scopeSwitch.style.display = "inline-flex";

    const btnBmk = document.getElementById("scope-btn-benchmarks");
    const btnKeyCountries = document.getElementById("scope-btn-key-countries");
    const btnStr = document.getElementById("scope-btn-strengths");
    const btnHist = document.getElementById("scope-btn-history");
    if (btnBmk) btnBmk.className = "scope-btn is-active";
    if (btnKeyCountries) btnKeyCountries.className = "scope-btn";
    if (btnStr) btnStr.className = "scope-btn";
    if (btnHist) btnHist.className = "scope-btn";

    try {
        let data = null;
        try {
            const res = await fetch(`/api/benchmark/pillar/${encodedPillarName}?target=${latestYear}${baseParam(previousYear)}`);
            if (res.ok) {
                data = await res.json();
            }
        } catch (fetchErr) {
            console.warn("Pillar benchmark request failed:", fetchErr);
        }

        if (data) {
            cachedCurrentPillarData = data;
            renderPillarBenchmarkView(data, "benchmarks");
            setupScopeSwitchEvents();
        }
    } catch (err) {
        console.error("Error opening pillar benchmark:", err);
    }
}

function renderPillarBenchmarkView(data, viewMode = "benchmarks") {
    const ksaDs = data.datasets?.find(d => d.country === "Saudi Arabia");
    const g20Ds = data.datasets?.find(d => d.country === "G20");
    const gccDs = data.datasets?.find(d => d.country === "GCC");
    const top3Ds = data.datasets?.find(d => d.country === "Top 3");

    const ksaAvg = ksaDs && ksaDs.data.length ? (ksaDs.data.reduce((a, b) => a + b, 0) / ksaDs.data.length).toFixed(1) : "--";
    const g20Avg = g20Ds && g20Ds.data.length ? (g20Ds.data.reduce((a, b) => a + b, 0) / g20Ds.data.length).toFixed(1) : "--";
    const gccAvg = gccDs && gccDs.data.length ? (gccDs.data.reduce((a, b) => a + b, 0) / gccDs.data.length).toFixed(1) : "--";
    const top3Avg = top3Ds && top3Ds.data.length ? (top3Ds.data.reduce((a, b) => a + b, 0) / top3Ds.data.length).toFixed(1) : "--";

    currentModalBenchmarkData = {
        level: "pillar",
        name: currentActivePillarName,
        values: { "Saudi Arabia": ksaAvg, "G20": g20Avg, "GCC": gccAvg, "Top 3": top3Avg }
    };

    const modalTitle = document.getElementById("modal-title");
    const modalSub = document.getElementById("modal-subtitle");
    if (modalTitle) {
        modalTitle.textContent = currentActivePillarName;
    }
    if (modalSub) {
        if (viewMode === "history") {
            modalSub.textContent = `Saudi Arabia Sub-Pillars 5-Year Historical Trajectory (2021–${latestYear})`;
        } else if (viewMode === "strengths") {
            modalSub.textContent = "Saudi Arabia Sub-Pillars Performance & Strengths Breakdown";
        } else if (viewMode === "key-countries") {
            modalSub.textContent = "Key Benchmark Countries & Competitors";
        } else {
            modalSub.textContent = "Sub-Pillars Benchmark Comparison";
        }
    }

    if (viewMode === "history") {
        renderSubpillarsHistoryChart(data);
    } else if (viewMode === "strengths") {
        renderSubpillarsRankingChart(data);
    } else if (viewMode === "key-countries") {
        renderKeyBenchmarkCountriesTable(data);
    } else {
        // KPI pills above the chart for 4 benchmarks
        const tableContainer = document.getElementById("modal-data-table-container");
        if (tableContainer) {
            tableContainer.innerHTML = `
            <div class="pillar-kpi-pills">
                <div class="pillar-kpi-pill kpi-ksa">
                    <span class="kpi-flag" aria-hidden="true">${getCountryFlag("Saudi Arabia")}</span>
                    <div class="kpi-body">
                        <span class="kpi-label">Saudi Arabia</span>
                        <span class="kpi-value">${ksaAvg}</span>
                    </div>
                </div>
                <div class="pillar-kpi-pill kpi-gcc">
                    <span class="kpi-marker" aria-hidden="true">${getOrgMark("GCC", "org-mark-lg") || ICON_GLOBE}</span>
                    <div class="kpi-body">
                        <span class="kpi-label">GCC Avg</span>
                        <span class="kpi-value">${gccAvg}</span>
                    </div>
                </div>
                <div class="pillar-kpi-pill kpi-g20">
                    <span class="kpi-marker" aria-hidden="true">${getOrgMark("G20", "org-mark-lg") || ICON_GLOBE}</span>
                    <div class="kpi-body">
                        <span class="kpi-label">G20 Avg</span>
                        <span class="kpi-value">${g20Avg}</span>
                    </div>
                </div>
                <div class="pillar-kpi-pill kpi-top3">
                    <span class="kpi-marker" aria-hidden="true">${ICON_TOP3}</span>
                    <div class="kpi-body">
                        <span class="kpi-label">Top 3 Avg</span>
                        <span class="kpi-value">${top3Avg}</span>
                    </div>
                </div>
            </div>`;
        }
        renderRadarChart(data);
    }
}

function setupScopeSwitchEvents() {
    const btnBmk = document.getElementById("scope-btn-benchmarks");
    const btnKeyCountries = document.getElementById("scope-btn-key-countries");
    const btnStr = document.getElementById("scope-btn-strengths");
    const btnHist = document.getElementById("scope-btn-history");
    if (!btnBmk || !btnStr || btnBmk.getAttribute("data-listener-attached")) return;

    btnBmk.setAttribute("data-listener-attached", "true");
    if (btnKeyCountries) btnKeyCountries.setAttribute("data-listener-attached", "true");
    btnStr.setAttribute("data-listener-attached", "true");
    if (btnHist) btnHist.setAttribute("data-listener-attached", "true");

    const setScopeActive = (activeBtn) => {
        [btnBmk, btnKeyCountries, btnStr, btnHist].forEach(b => {
            if (b) b.className = (b === activeBtn) ? "scope-btn is-active" : "scope-btn";
        });
    };

    btnBmk.addEventListener("click", () => {
        setScopeActive(btnBmk);
        if (cachedCurrentPillarData) {
            renderPillarBenchmarkView(cachedCurrentPillarData, "benchmarks");
        }
    });

    if (btnKeyCountries) {
        btnKeyCountries.addEventListener("click", () => {
            setScopeActive(btnKeyCountries);
            if (cachedCurrentPillarData) {
                renderPillarBenchmarkView(cachedCurrentPillarData, "key-countries");
            }
        });
    }

    btnStr.addEventListener("click", () => {
        setScopeActive(btnStr);
        if (cachedCurrentPillarData) {
            renderPillarBenchmarkView(cachedCurrentPillarData, "strengths");
        }
    });

    if (btnHist) {
        btnHist.addEventListener("click", () => {
            setScopeActive(btnHist);
            if (cachedCurrentPillarData) {
                renderPillarBenchmarkView(cachedCurrentPillarData, "history");
            }
        });
    }
}

function renderSubpillarsHistoryChart(data) {
    const wrapper = document.getElementById("chart-wrapper-box");
    if (wrapper) {
        wrapper.style.position = 'relative';
        wrapper.style.minHeight = '320px';
        wrapper.style.width = '100%';
        wrapper.innerHTML = '<canvas id="benchmark-chart"></canvas>';
    }

    const canvas = document.getElementById("benchmark-chart");
    if (!canvas) return;
    const ctx = canvas.getContext("2d");

    if (subpillarsChartInstance) {
        subpillarsChartInstance.destroy();
        subpillarsChartInstance = null;
    }
    if (activeChart) {
        activeChart.destroy();
        activeChart = null;
    }

    let histData = data.historical_trends;
    let subPillars = histData?.sub_pillars || [];
    const years = histData?.years || [];

    // Modern professional palette
    const colors = [
        { stroke: "#0F172A", bg: "rgba(15, 23, 42, 0.08)" },       // Dark Slate (Primary)
        { stroke: "#0284C7", bg: "rgba(2, 132, 199, 0.08)" },      // Sky Blue
        { stroke: "#146B3A", bg: "rgba(20, 107, 58, 0.08)" },      // Emerald Green
        { stroke: "#D97706", bg: "rgba(217, 119, 6, 0.08)" },      // Amber
        { stroke: "#7C3AED", bg: "rgba(124, 58, 237, 0.08)" },     // Violet
    ];

    const datasets = subPillars.map((sp, idx) => {
        const c = colors[idx % colors.length];
        return {
            label: `${sp.code} ${sp.name}`,
            data: sp.scores,
            borderColor: c.stroke,
            backgroundColor: c.bg,
            borderWidth: 2.5,
            pointBackgroundColor: "#FFFFFF",
            pointBorderColor: c.stroke,
            pointBorderWidth: 2,
            pointRadius: 4.5,
            pointHoverRadius: 6.5,
            pointHoverBackgroundColor: c.stroke,
            pointHoverBorderColor: "#FFFFFF",
            pointHoverBorderWidth: 2,
            tension: 0.28,
            fill: false,
            spanGaps: true
        };
    });

    subpillarsChartInstance = new Chart(ctx, {
        type: "line",
        data: {
            labels: years.map(y => String(y)),
            datasets: datasets
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            interaction: {
                mode: "index",
                intersect: false
            },
            plugins: {
                legend: {
                    position: "top",
                    align: "start",
                    labels: {
                        boxWidth: 12,
                        boxHeight: 12,
                        usePointStyle: true,
                        pointStyle: "circle",
                        padding: 16,
                        font: { size: 12, family: "'Plus Jakarta Sans', sans-serif", weight: "500" },
                        color: "#334155"
                    }
                },
                tooltip: {
                    backgroundColor: "rgba(15, 23, 42, 0.95)",
                    titleFont: { size: 13, family: "'Plus Jakarta Sans', sans-serif", weight: "600" },
                    bodyFont: { size: 12, family: "'Plus Jakarta Sans', sans-serif" },
                    padding: 12,
                    cornerRadius: 8,
                    callbacks: {
                        title: (ctxList) => `Edition Year ${ctxList[0].label}`,
                        label: (c) => ` ${c.dataset.label}: ${c.raw !== null ? Number(c.raw).toFixed(2) + ' pts' : 'N/A'}`
                    }
                }
            },
            scales: {
                x: {
                    grid: {
                        display: false
                    },
                    ticks: {
                        font: { size: 12, family: "'Plus Jakarta Sans', sans-serif", weight: "600" },
                        color: "#64748B",
                        padding: 8
                    }
                },
                y: {
                    min: 0,
                    max: 100,
                    ticks: {
                        stepSize: 20,
                        font: { size: 11, family: "'Plus Jakarta Sans', sans-serif" },
                        color: "#94A3B8",
                        callback: (v) => `${v} pts`
                    },
                    grid: {
                        color: "rgba(226, 232, 240, 0.7)",
                        drawBorder: false
                    }
                }
            }
        }
    });
    activeChart = subpillarsChartInstance;

    // Render Sub-pillar 5-Year Trajectory Table below chart
    const tableContainer = document.getElementById("modal-data-table-container");
    if (tableContainer && subPillars.length > 0) {
        const baseYear = years[0] || 2021;
        const currYear = years[years.length - 1] || latestYear;
        const prevYear = years.length >= 2 ? years[years.length - 2] : (currYear - 1);

        tableContainer.innerHTML = `
            <div class="subpillar-history-table">
                <div class="subpillar-history-header">
                    <span class="subpillar-hist-title">Sub-Pillars Progression Overview (${baseYear}–${currYear})</span>
                </div>
                ${subPillars.map(sp => {
            const sBase = sp.scores && sp.scores.length > 0 ? sp.scores[0] : null;
            const sPrev = sp.scores && sp.scores.length >= 2 ? sp.scores[sp.scores.length - 2] : null;
            const sCurr = sp.scores && sp.scores.length > 0 ? sp.scores[sp.scores.length - 1] : null;
            const delta = (sCurr !== null && sPrev !== null) ? (sCurr - sPrev).toFixed(1) : null;
            const isUp = delta !== null && Number(delta) >= 0;
            return `
                        <div class="subpillar-hist-row">
                            <div class="subpillar-hist-info">
                                <span class="subpillar-hist-code">${sp.code}</span>
                                <span class="subpillar-hist-name">${sp.name}</span>
                            </div>
                            <div class="subpillar-hist-scores">
                                <div class="hist-stat-item">
                                    <span class="hist-stat-lbl">${baseYear} Base</span>
                                    <span class="hist-stat-val">${sBase !== null ? sBase : '--'}</span>
                                </div>
                                <div class="hist-stat-item">
                                    <span class="hist-stat-lbl">${prevYear} Baseline</span>
                                    <span class="hist-stat-val">${sPrev !== null ? sPrev : '--'}</span>
                                </div>
                                <div class="hist-stat-item">
                                    <span class="hist-stat-lbl">${currYear} Score</span>
                                    <span class="hist-stat-val current-val">${sCurr !== null ? sCurr : '--'}</span>
                                </div>
                                <div class="hist-stat-item">
                                    <span class="hist-stat-lbl">vs ${prevYear}</span>
                                    <span class="hist-stat-badge ${isUp ? 'pos' : 'neg'}">
                                        ${delta !== null ? (Number(delta) > 0 ? `+${delta}` : delta) : '--'}
                                    </span>
                                </div>
                            </div>
                        </div>
                    `;
        }).join("")}
            </div>
        `;
    }
}

function renderKeyBenchmarkCountriesTable(data) {
    const wrapper = document.getElementById("chart-wrapper-box");
    if (!wrapper) return;

    // Clear KPI pills if any
    const tableContainer = document.getElementById("modal-data-table-container");
    if (tableContainer) tableContainer.innerHTML = "";

    const keyData = data.key_benchmark_countries || {};
    const top3 = keyData.top3 || [];
    const ahead = keyData.ahead || [];
    const behind = keyData.behind || [];
    const ksa = keyData.ksa || {};
    const ksaScore = ksa.score !== undefined && ksa.score !== null ? Number(ksa.score) : null;

    let html = `<div class="key-benchmark-table-wrapper" style="overflow-x: auto; margin-top: 1rem; border: 1px solid rgba(0,0,0,0.05); border-radius: 8px;">
        <table class="accordion-table" style="width: 100%; border-collapse: collapse;">
            <thead style="background: #f8fafc; border-bottom: 1px solid #e2e8f0;">
                <tr>
                    <th style="padding: 12px 16px; text-align: left; font-size: 0.75rem; color: #64748b; font-weight: 600; text-transform: uppercase;">Country</th>
                    <th style="padding: 12px 16px; text-align: center; font-size: 0.75rem; color: #64748b; font-weight: 600; text-transform: uppercase;">Rank</th>
                    <th style="padding: 12px 16px; text-align: right; font-size: 0.75rem; color: #64748b; font-weight: 600; text-transform: uppercase;">Score</th>
                    <th style="padding: 12px 16px; text-align: right; font-size: 0.75rem; color: #64748b; font-weight: 600; text-transform: uppercase;">vs SA</th>
                </tr>
            </thead>
            <tbody>`;

    const renderRow = (c, isKsa = false) => {
        const cScore = c.score !== undefined && c.score !== null ? Number(c.score) : null;
        let diffStr = "--";
        let diffColor = "#64748b";
        if (!isKsa && cScore !== null && ksaScore !== null) {
            const diff = cScore - ksaScore;
            diffStr = diff > 0 ? `+${diff.toFixed(1)}` : diff.toFixed(1);
            diffColor = diff > 0 ? "#10b981" : (diff < 0 ? "#ef4444" : "#64748b");
        }

        const rowTint = isKsa ? 'background: rgba(16, 185, 129, 0.05); ' : '';
        const nameEl = isKsa ? `<strong>${getCountryWithFlag(c.country)}</strong>` : getCountryWithFlag(c.country);

        return `<tr style="${rowTint}border-bottom: 1px solid #f1f5f9;">
            <td style="padding: 12px 16px;">${nameEl}</td>
            <td style="padding: 12px 16px; text-align: center;"><span class="rank-badge ${c.rank <= 3 ? 'rank-top3' : ''}">#${c.rank || '--'}</span></td>
            <td style="padding: 12px 16px; text-align: right; font-weight: 600; color: #334155;">${cScore !== null ? cScore.toFixed(1) : '--'}</td>
            <td style="padding: 12px 16px; text-align: right; font-weight: 600; color: ${diffColor};">${diffStr}</td>
        </tr>`;
    };

    // Render Top 3
    if (top3.length > 0) {
        html += `<tr><td colspan="4" style="background: #fdf2f8; padding: 6px 16px; font-size: 0.7rem; font-weight: 700; color: #db2777; letter-spacing: 0.05em; text-transform: uppercase;">Top 3 Leaders</td></tr>`;
        top3.forEach(c => html += renderRow(c));
    }

    // Render Competitors & KSA
    html += `<tr><td colspan="4" style="background: #f0fdf4; padding: 6px 16px; font-size: 0.7rem; font-weight: 700; color: #16a34a; letter-spacing: 0.05em; text-transform: uppercase;">Saudi Arabia & Key Competitors</td></tr>`;

    if (ahead.length > 0) {
        // ahead is sorted by rank ascending (closest to 1), so index 0 is rank N-2, index 1 is N-1.
        ahead.forEach(c => html += renderRow(c));
    }

    if (ksa.country) {
        html += renderRow(ksa, true);
    }

    if (behind.length > 0) {
        behind.forEach(c => html += renderRow(c));
    }

    if (top3.length === 0 && ahead.length === 0 && behind.length === 0 && !ksa.country) {
        html += `<tr><td colspan="4" style="text-align: center; padding: 24px; color: #94a3b8;">No benchmark data available.</td></tr>`;
    }

    html += `</tbody></table></div>`;
    wrapper.innerHTML = html;
}

function renderSubpillarsRankingChart(data) {
    const wrapper = document.getElementById("chart-wrapper-box");
    if (wrapper) {
        wrapper.style.position = 'relative';
        wrapper.style.minHeight = '320px';
        wrapper.style.width = '100%';
        wrapper.innerHTML = '<canvas id="benchmark-chart"></canvas>';
    }

    const canvas = document.getElementById("benchmark-chart");
    if (!canvas) return;
    const ctx = canvas.getContext("2d");

    if (activeChart) { activeChart.destroy(); activeChart = null; }

    const ksaDs = data.datasets.find(d => d.country === "Saudi Arabia");
    if (!ksaDs) return;

    const items = data.categories.map((cat, idx) => {
        return {
            category: cat,
            score: Number(ksaDs.data[idx]) || 0.0
        };
    });

    items.sort((a, b) => b.score - a.score);

    const labels = items.map(it => it.category);
    const scores = items.map(it => it.score);

    const bgColors = items.map((it, idx) => {
        if (idx === 0) return 'rgba(16, 185, 129, 0.9)';
        if (idx === 1) return 'rgba(5, 150, 105, 0.85)';
        return 'rgba(4, 120, 87, 0.75)';
    });

    const borderColors = items.map((it, idx) => {
        if (idx === 0) return '#10b981';
        return '#059669';
    });

    activeChart = new Chart(ctx, {
        type: "bar",
        data: {
            labels: labels,
            datasets: [{
                label: "Saudi Arabia Score",
                data: scores,
                backgroundColor: bgColors,
                borderColor: borderColors,
                borderWidth: 1.5,
                borderRadius: 8,
                barPercentage: 0.55,
                categoryPercentage: 0.8
            }]
        },
        options: {
            indexAxis: 'y',
            responsive: true,
            maintainAspectRatio: false,
            scales: {
                x: {
                    beginAtZero: true,
                    suggestedMax: 100,
                    grid: {
                        color: 'rgba(0, 0, 0, 0.06)',
                        drawBorder: false
                    },
                    ticks: {
                        font: { size: 11, weight: '600' },
                        color: '#64748b',
                        stepSize: 20,
                        callback: v => `${v} pts`
                    }
                },
                y: {
                    grid: { display: false },
                    ticks: {
                        font: { size: 12, weight: '650', family: 'system-ui, sans-serif' },
                        color: '#0f172a'
                    }
                }
            },
            plugins: {
                legend: {
                    display: false
                },
                tooltip: {
                    backgroundColor: '#0f172a',
                    titleColor: '#ffffff',
                    bodyColor: '#34d399',
                    titleFont: { size: 13, weight: '700' },
                    bodyFont: { size: 12, weight: '600' },
                    padding: 12,
                    cornerRadius: 8,
                    callbacks: {
                        label: ctx => ` KSA Score: ${ctx.raw} pts (Ranked #${ctx.dataIndex + 1})`
                    }
                }
            },
            animation: { duration: 400, easing: 'easeOutQuart' }
        }
    });

    renderSubpillarsStrengthsTable(items);
}

function renderSubpillarsStrengthsTable(rankedItems) {
    const container = document.getElementById("modal-data-table-container");
    if (!container) return;

    let html = `
    <div class="subpillar-ranking-summary">
        <div class="ranking-header-bar">
            <span class="ranking-header-title">Saudi Arabia Sub-Pillars Performance Ranking</span>
            <span class="ranking-header-count">${rankedItems.length} Sub-Pillars Ranked</span>
        </div>
        <div class="ranking-cards-list">
    `;

    rankedItems.forEach((item, idx) => {
        const isTop = idx === 0;
        const isLowest = idx === rankedItems.length - 1 && rankedItems.length > 1;
        const rankBadge = isTop
            ? `<span class="rank-status-tag top-strength">🥇 Top Performing Area</span>`
            : (isLowest ? `<span class="rank-status-tag priority-area">🎯 Growth Opportunity</span>` : `<span class="rank-status-tag solid-perf">Solid Area</span>`);

        html += `
        <div class="ranking-card ${isTop ? 'card-top-strength' : ''}">
            <div class="ranking-card-left">
                <span class="rank-num-badge">#${idx + 1}</span>
                <span class="rank-cat-name">${item.category}</span>
                ${rankBadge}
            </div>
            <div class="ranking-card-right">
                <span class="rank-score-val">${item.score} <small>pts</small></span>
                <div class="rank-mini-bar-track">
                    <div class="rank-mini-bar-fill" style="width: ${Math.min(100, item.score)}%"></div>
                </div>
            </div>
        </div>
        `;
    });

    html += `</div></div>`;
    container.innerHTML = html;
}

// LEVEL 2: Sub-Pillar Level Benchmark — KSA line chart + Apple accordions
async function openSubpillarBenchmark(encodedSubpillarName) {
    const scopeSwitch = document.getElementById("modal-scope-switch");
    if (scopeSwitch) scopeSwitch.style.display = "none";

    const subName = decodeURIComponent(encodedSubpillarName);
    showModalLoading("Sub-Pillar Level", subName, "Saudi Arabia Historical Trend & Benchmark Intelligence");

    try {
        const res = await fetch(`/api/benchmark/subpillar/${encodedSubpillarName}?target=${latestYear}${baseParam(previousYear)}`);
        if (!res.ok) throw new Error("Failed to load subpillar benchmark");
        const data = await res.json();

        currentModalBenchmarkData = {
            level: "sub-pillar",
            name: subName,
            values: data.current_scores || {}
        };

        // Populate meta-row with current KSA score
        const scores = data.current_scores || {};
        const ksaScore = scores["Saudi Arabia"] ?? "--";
        const gccAvg = scores["GCC"] ?? "--";
        const g20Avg = scores["G20"] ?? "--";

        const metaRow = document.getElementById("modal-meta-row");
        if (metaRow) metaRow.style.display = "flex";
        const metaStatus = document.getElementById("meta-status");
        if (metaStatus) metaStatus.textContent = `KSA Score: ${ksaScore}`;
        const metaSub = document.getElementById("meta-subpillar");
        if (metaSub) metaSub.textContent = `GCC Avg: ${gccAvg}  •  G20 Avg: ${g20Avg}`;

        // Horizon badge
        const years = data.years || [];
        const horizonBadge = document.getElementById("chart-data-horizon-badge");
        if (horizonBadge && years.length > 0) {
            horizonBadge.textContent = `Historical Horizon (${TREND_START_YEAR}–${trendEndYear()})`;
        }

        // Render KSA-only line chart
        renderSubpillarLineChart(data.years, data.trends);

        // Build benchmark accordions from current_scores
        renderSubpillarAccordions(data);

    } catch (err) {
        console.error("Error opening subpillar benchmark:", err);
    }
}


// LEVEL 3: Indicator Level Benchmark (trend first, then the peer groups)
async function openIndicatorBenchmark(indCode) {
    const scopeSwitch = document.getElementById("modal-scope-switch");
    if (scopeSwitch) scopeSwitch.style.display = "none";

    showModalLoading("Indicator Level", `[${indCode}] Loading Indicator...`, "Fetching performance data...");

    const targetYr = currentInfoYear || latestYear;
    const baseYr = previousYear;

    let dataA = null;
    try {
        // --- Call A: the history of the indicator ---
        const resA = await fetch(`/api/trend/${indCode}?target=${targetYr}${baseParam(baseYr)}&t=${Date.now()}`);
        if (resA.ok) {
            dataA = await resA.json();
        }
    } catch (err) {
        console.warn("Historical trend query failed (possibly a new indicator):", err);
    }

    if (dataA && !dataA.error) {
        // Populate header immediately
        document.getElementById("modal-title").textContent = `[${dataA.indicator_code}] ${dataA.indicator_name}`;
        document.getElementById("modal-subtitle").textContent = `${dataA.sub_pillar} • ${dataA.pillar}`;

        const metaRow = document.getElementById("modal-meta-row");
        metaRow.style.display = "flex";
        document.getElementById("meta-status").textContent = `Status: ACTIVE`;
        document.getElementById("meta-subpillar").textContent = `Sub-pillar: ${dataA.sub_pillar}`;

        // Verdict strictly computed from the selected editions
        const trendSummary = document.getElementById("meta-trend-summary");
        if (trendSummary) {
            trendSummary.style.display = "inline-flex";
            const basisText = dataA.verdict_basis || `مقارنة ${targetYr} بـ${baseYr}`;

            if (dataA.status === "no_new_data") {
                trendSummary.className = "meta-item meta-trend-badge neutral";
                trendSummary.innerHTML = `<span>لا توجد بيانات جديدة</span> <span class="verdict-basis">(${escapeHtml(basisText)})</span>`;
            } else if (dataA.status === "definition_changed" || dataA.definition_changed) {
                trendSummary.className = "meta-item meta-trend-badge definition-changed";
                trendSummary.innerHTML = `<span>تغيّر تعريف المؤشر</span> <span class="verdict-basis">(${escapeHtml(basisText)})</span>`;
            } else if (dataA.status === "improved" || (dataA.delta_score !== null && dataA.delta_score > 0)) {
                const deltaVal = dataA.delta_score !== null && dataA.delta_score !== undefined ? dataA.delta_score : 0;
                const dStr = deltaVal > 0 ? `+${deltaVal}` : `${deltaVal}`;
                trendSummary.className = "meta-item meta-trend-badge positive";
                trendSummary.innerHTML = `<span>تحسّن ${dStr}</span> <span class="verdict-basis">(${escapeHtml(basisText)})</span>`;
            } else if (dataA.status === "declined" || (dataA.delta_score !== null && dataA.delta_score < 0)) {
                const deltaVal = dataA.delta_score !== null && dataA.delta_score !== undefined ? dataA.delta_score : 0;
                trendSummary.className = "meta-item meta-trend-badge negative";
                trendSummary.innerHTML = `<span>تراجع ${deltaVal}</span> <span class="verdict-basis">(${escapeHtml(basisText)})</span>`;
            } else if (dataA.status === "stable" || (dataA.delta_score !== null && dataA.delta_score === 0)) {
                trendSummary.className = "meta-item meta-trend-badge stable";
                trendSummary.innerHTML = `<span>مستقر (0.0)</span> <span class="verdict-basis">(${escapeHtml(basisText)})</span>`;
            } else {
                trendSummary.className = "meta-item meta-trend-badge neutral";
                trendSummary.innerHTML = `<span>لا توجد بيانات للمقارنة</span> <span class="verdict-basis">(${escapeHtml(basisText)})</span>`;
            }
        }

        // Populate KPIs
        const kpiBox = document.getElementById("modal-indicator-kpis");
        if (kpiBox) {
            kpiBox.style.display = "grid";
            const repValEl = document.getElementById("kpi-report-val");
            const repUnitEl = document.getElementById("kpi-report-unit");
            const rankValEl = document.getElementById("kpi-rank-val");
            const scoreValEl = document.getElementById("kpi-score-val");

            const curDetails = (dataA.history_details || []).find(d => Number(d.year) === Number(targetYr)) || {};
            const outdatedEl = document.getElementById("meta-outdated-badge");
            if (outdatedEl) {
                if (curDetails.outdated === 1) {
                    outdatedEl.style.display = "inline-flex";
                    outdatedEl.textContent = `بيانات متقادمة (سنة ${curDetails.data_year || targetYr})`;
                } else {
                    outdatedEl.style.display = "none";
                }
            }
            const repVal = dataA.report_value || curDetails.report_value || dataA.value || "—";
            const rankVal = curDetails.rank != null ? `#${curDetails.rank}` : (dataA.rank != null ? `#${dataA.rank}` : "—");
            const scoreVal = curDetails.score != null ? `${curDetails.score}` : (dataA.score != null ? `${dataA.score}` : "—");

            if (repValEl) repValEl.textContent = repVal;
            if (rankValEl) rankValEl.textContent = rankVal;
            if (scoreValEl) scoreValEl.textContent = scoreVal;

            if (repUnitEl) {
                const name = dataA.indicator_name || "";
                if (name.includes("% GDP")) repUnitEl.textContent = "% of GDP";
                else if (name.includes("%")) repUnitEl.textContent = "%";
                else if (name.includes("years")) repUnitEl.textContent = "Years";
                else if (name.includes("FTE")) repUnitEl.textContent = "FTE / mn pop.";
                else if (name.includes("GWh")) repUnitEl.textContent = "GWh / mn pop.";
                else if (name.includes("deal count") || name.includes("deals")) repUnitEl.textContent = "Deals / bn PPP$ GDP";
                else repUnitEl.textContent = "Score / Value";
            }
        }

        // Active Horizon based strictly on displayed/available years
        const horizonBadge = document.getElementById("chart-data-horizon-badge");
        if (horizonBadge) {
            if (dataA.horizon_range) {
                horizonBadge.textContent = `Historical Horizon (${dataA.horizon_range})`;
            } else if (dataA.displayed_years && dataA.displayed_years.length) {
                horizonBadge.textContent = `Historical Horizon (${Math.min(...dataA.displayed_years)}–${Math.max(...dataA.displayed_years)})`;
            } else {
                horizonBadge.textContent = `Active Horizon`;
            }
        }

        renderAppleStyleLineChart(dataA, targetYr, baseYr);
    } else {
        // Initialize clean chart state when no historical data exists
        chartState.labels = [];
        chartState.values = [];
        chartState.details = [];
        const trendSummary = document.getElementById("meta-trend-summary");
        if (trendSummary) trendSummary.style.display = "none";
    }

    // Show Call B Sleek Loading Spinner below chart
    const spinner = document.getElementById("rag-loading-spinner");
    if (spinner) spinner.style.display = "flex";
    const accordions = document.getElementById("benchmark-accordions-container");
    if (accordions) accordions.style.display = "none";

    // --- Call B: peer groups, leaders and neighbours ---
    fetch(`/api/benchmark/indicator/${indCode}?target=${targetYr}${baseParam(baseYr)}`)
        .then(res => res.json())
        .then(dataB => {
            if (dataB && !dataB.error) {
                // Populate/Update header metadata using dataB
                document.getElementById("modal-title").textContent = `[${dataB.indicator_code}] ${dataB.indicator_name}`;
                document.getElementById("modal-subtitle").textContent = `${dataB.sub_pillar} • ${dataB.pillar}`;

                const metaRow = document.getElementById("modal-meta-row");
                metaRow.style.display = "flex";
                document.getElementById("meta-status").textContent = `Status: ${String(dataB.status || 'ACTIVE').toUpperCase()}`;
                document.getElementById("meta-subpillar").textContent = `Sub-pillar: ${dataB.sub_pillar}`;

                if (dataB.historical_trend) {
                    const ht = dataB.historical_trend;
                    const horizonBadge = document.getElementById("chart-data-horizon-badge");
                    if (horizonBadge && ht.horizon_range) {
                        horizonBadge.textContent = `Historical Horizon (${ht.horizon_range})`;
                    }
                    renderAppleStyleLineChart(ht, targetYr, baseYr);
                }

                const provenance = document.getElementById("data-sources-provenance");
                if (provenance) provenance.style.display = "flex";

                // Hide the spinner and render the four accordions
                if (spinner) spinner.style.display = "none";
                renderBenchmarkAccordions(dataB);
            }
        })
        .catch(errB => {
            console.warn("Benchmark request failed:", errB);
            if (spinner) spinner.style.display = "none";
        });
}

function showModalLoading(levelTag, title, subtitle) {
    const modal = document.getElementById("benchmark-modal");
    if (!modal) return;
    modal.style.display = "flex";

    const badge = document.getElementById("modal-level-badge");
    if (badge) badge.textContent = levelTag;
    document.getElementById("modal-title").textContent = title;
    document.getElementById("modal-subtitle").textContent = subtitle;
    document.getElementById("modal-meta-row").style.display = "none";
    const kpiBox = document.getElementById("modal-indicator-kpis");
    if (kpiBox) kpiBox.style.display = "none";
    document.getElementById("modal-data-table-container").innerHTML = "";

    // Clear values carried over from the previously opened modal
    const trendSummary = document.getElementById("meta-trend-summary");
    if (trendSummary) {
        trendSummary.style.display = "none";
        trendSummary.textContent = "";
        trendSummary.className = "meta-item meta-trend-badge";
    }
    const outdatedEl = document.getElementById("meta-outdated-badge");
    if (outdatedEl) outdatedEl.style.display = "none";
    const horizonBadge = document.getElementById("chart-data-horizon-badge");
    if (horizonBadge) horizonBadge.textContent = "Active Horizon";

    const defBreakInfo = document.getElementById("chart-definition-break-info");
    if (defBreakInfo) {
        defBreakInfo.style.display = "none";
        defBreakInfo.innerHTML = "";
    }

    const dataNotesSec = document.getElementById("modal-data-notes-section");
    if (dataNotesSec) {
        dataNotesSec.style.display = "none";
        dataNotesSec.innerHTML = "";
    }

    // The style switch only applies to the single-series performance chart
    setChartSwitchVisible(false);
    chartState = { labels: [], values: [], label: 'Saudi Arabia' };
    comparisonState = { ksa: null, groups: [] };

    const provenance = document.getElementById("data-sources-provenance");
    if (provenance) provenance.style.display = "none";

    const spinner = document.getElementById("rag-loading-spinner");
    if (spinner) spinner.style.display = "none";

    const accordionsContainer = document.getElementById("benchmark-accordions-container");
    if (accordionsContainer) accordionsContainer.style.display = "none";

    if (activeChart) {
        activeChart.destroy();
        activeChart = null;
    }
}

function renderAppleStyleLineChart(trendData, targetYear = null, baseYear = null) {
    if (!trendData) return;
    const years = trendData.years || [];
    const values = trendData.plot_values || trendData.saudi_raw_values || trendData.saudi_ranks || trendData.saudi_scores || [];
    const details = trendData.history_details || [];
    const metricTitle = trendData.plot_metric === 'rank' ? 'Rank' : (trendData.plot_metric === 'raw_value' ? 'Raw Value' : 'Score');

    const labels = years.map(y => String(y));
    const tYr = targetYear || trendData.latest_year || latestYear;
    const bYr = baseYear || trendData.baseline_year || previousYear;
    setPerformanceSeries(labels, values, "Saudi Arabia", details, metricTitle, tYr, bYr);
    renderDefinitionBreakBanner(details);
    renderModalDataNotes(trendData, tYr, bYr);

    // Renumbered caption banner
    const renBox = document.getElementById("chart-renumbered-info");
    if (renBox) {
        if (trendData.event_type === "RENUMBERED" || trendData.renumbered_caption) {
            const caption = trendData.renumbered_caption || (trendData.history_details || []).find(d => d.renumbered_note)?.renumbered_note || "تمت إعادة ترقيم المؤشر بين الإصدارات مع استمرار السلسلة الزمنية";
            renBox.innerHTML = `<span>🔄</span><span><strong>تغير الترقيم:</strong> ${escapeHtml(caption)} (سلسلة زمنية مستمرة متصلة)</span>`;
            renBox.style.display = "flex";
        } else {
            renBox.style.display = "none";
            renBox.innerHTML = "";
        }
    }

    // Slot reuse banner
    const slotBox = document.getElementById("chart-slot-reuse-info");
    if (slotBox) {
        if (trendData.slot_reuse_detected || trendData.event_type === "SLOT_REUSE") {
            const pri = trendData.slot_reuse_info?.prior_occupants || [];
            const priorNames = pri.map(p => `«${p.name}» (${p.year})`).join('، ');
            slotBox.innerHTML = `<span>⚠️</span><div><strong>ملاحظة خانة المؤشر (Slot Reuse):</strong> شغل هذا المؤشر خانة رقمية كانت تشغلها سابقاً مؤشرات أخرى ${priorNames ? `(${escapeHtml(priorNames)})` : ''} ولا يرث بياناتها التاريخية السابقة. تبدأ سلسلته المستقلة من هذا الإصدار.</div>`;
            slotBox.style.display = "flex";
        } else {
            slotBox.style.display = "none";
            slotBox.innerHTML = "";
        }
    }

    // Normalization footnote
    const fnEl = document.getElementById("chart-normalization-footnote");
    if (fnEl) {
        fnEl.style.display = "flex";
    }
}

function renderDefinitionBreakBanner(details) {
    const box = document.getElementById("chart-definition-break-info");
    if (!box) return;
    const breaks = [];
    if (details && details.length >= 2) {
        for (let i = 0; i < details.length - 1; i++) {
            const d0 = details[i];
            const d1 = details[i + 1];
            if (d0 && d1 && d0.has_data && d1.has_data && (d1.definition_changed || d1.series_action === 'break')) {
                breaks.push(d1);
            }
        }
    }
    if (!breaks.length) {
        box.style.display = "none";
        box.innerHTML = "";
        return;
    }

    const itemsHtml = breaks.map(d => {
        const prevName = d.previous_name || '—';
        const prevSrc = d.previous_source || 'المصدر السابق';
        const prevYear = d.previous_year || (Number(d.year) - 1);

        const currName = d.name || '—';
        const currSrc = d.source || 'المصدر الحالي';
        const currYear = d.year;

        const tag = d.definition_change_tag || 'انقطاع السلسلة وتغيّر المنهجية';

        return `
            <div class="def-break-item" style="border-right: 4px solid #F59E0B; background: #FFFBEB; border-radius: 8px; padding: 12px 16px; margin-top: 12px; font-size: 13px; color: #78350F; line-height: 1.6;">
                <div style="font-weight: 700; display: flex; align-items: center; gap: 6px; margin-bottom: 6px; color: #92400E;">
                    <span>⚠️</span>
                    <span>${escapeHtml(tag)}:</span>
                </div>
                <div style="font-family: inherit; margin-bottom: 4px; padding-right: 8px;">
                    <div>• <strong>${prevYear}:</strong> ${escapeHtml(prevName)} ${prevSrc ? `(${escapeHtml(prevSrc)})` : ''}</div>
                    <div>• <strong>${currYear}+:</strong> ${escapeHtml(currName)} ${currSrc ? `(${escapeHtml(currSrc)})` : ''}</div>
                </div>
                <div style="font-weight: 600; color: #B45309; margin-top: 6px; border-top: 1px dashed rgba(217, 119, 6, 0.3); padding-top: 6px;">
                    ⚠️ غير قابلة للمقارنة المباشرة — تغيّر في المصدر والمنهجية (Not comparable — source and methodology changed).
                </div>
            </div>
        `;
    }).join('');

    box.innerHTML = `
        <div class="def-break-container">
            ${itemsHtml}
        </div>
    `;
    box.style.display = "block";
}

function renderModalDataNotes(trendData, targetYear, baseYear) {
    const box = document.getElementById("modal-data-notes-section");
    if (!box) return;

    if (!trendData) {
        box.style.display = "none";
        box.innerHTML = "";
        return;
    }

    const details = trendData.history_details || [];
    const secFlags = trendData.secondary_flags || [];

    // 1. Definition Changes across historical details
    const defBreaks = [];
    if (details && details.length >= 2) {
        for (let i = 0; i < details.length - 1; i++) {
            const d0 = details[i];
            const d1 = details[i + 1];
            if (d0 && d1 && d0.has_data && d1.has_data && (d1.definition_changed || d1.series_action === 'break')) {
                defBreaks.push({
                    fromYear: d0.year || d1.previous_year || (Number(d1.year) - 1),
                    toYear: d1.year,
                    prevName: d1.previous_name || d0.name || "—",
                    currName: d1.name || "—",
                    prevSource: d1.previous_source || d0.source || "المصدر السابق",
                    currSource: d1.source || "المصدر الحالي",
                    reasonAr: d1.change_note || d1.def_reason || "تغيرت منهجية ومصدر البيانات بين هذين الإصدارين، ولذلك لا يمكن مقارنة النتائج زمنياً بشكل مباشر.",
                    reasonEn: "Methodology and data source changed across this edition boundary; time-series scores are not directly comparable."
                });
            }
        }
    }

    // 2. Renumbering Events
    const renumberedEvents = [];
    if (details && details.length >= 2) {
        for (let i = 0; i < details.length - 1; i++) {
            const d0 = details[i];
            const d1 = details[i + 1];
            if (d0 && d1 && d1.renumbered) {
                renumberedEvents.push({
                    fromYear: d0.year || d1.previous_year || (Number(d1.year) - 1),
                    toYear: d1.year,
                    prevCode: d1.previous_code || d0.code,
                    currCode: d1.code,
                    note: d1.renumbered_note || `numbered ${d1.previous_code} in ${d0.year}, ${d1.code} from ${d1.year}`
                });
            }
        }
    }

    // 3. Status checks for active edition
    const targetDetail = details.find(d => Number(d.year) === Number(targetYear)) || {};
    const isOutdated = targetDetail.outdated === 1 || secFlags.includes("OUTDATED");
    const isRepeated = targetDetail.status === "reused_data" || secFlags.includes("NO_NEW_DATA");
    const isSlotReuse = Boolean(trendData.slot_reuse_detected || secFlags.includes("SLOT_REUSE") || trendData.event_type === "SLOT_REUSE");

    if (defBreaks.length === 0 && renumberedEvents.length === 0 && !isOutdated && !isRepeated && !isSlotReuse && secFlags.length === 0) {
        box.style.display = "none";
        box.innerHTML = "";
        return;
    }

    let html = `
        <div class="data-notes-card" style="margin-top: 1.25rem; background: #F8FAFC; border: 1px solid #E2E8F0; border-radius: 10px; padding: 16px 20px;">
            <div style="display: flex; align-items: center; gap: 8px; font-weight: 700; font-size: 0.92rem; color: #1E293B; margin-bottom: 12px;">
                <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" style="color: #475569;">
                    <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"></path>
                    <polyline points="14 2 14 8 20 8"></polyline>
                    <line x1="16" y1="13" x2="8" y2="13"></line>
                    <line x1="16" y1="17" x2="8" y2="17"></line>
                </svg>
                <span>Data Notes &amp; Methodology Highlights &bull; ملاحظات البيانات والمنهجية</span>
            </div>
            <div style="display: flex; flex-direction: column; gap: 12px;">
    `;

    // Render DEFINITION_CHANGED side by side
    defBreaks.forEach(b => {
        html += `
            <div class="data-note-item" style="background: #FFFBEB; border: 1px solid #FDE68A; border-right: 4px solid #F59E0B; border-radius: 8px; padding: 12px 14px;">
                <div style="font-weight: 700; color: #92400E; font-size: 0.88rem; margin-bottom: 6px; display: flex; align-items: center; gap: 6px;">
                    <span>⚠️</span>
                    <span>Methodology / Definition Change (${b.fromYear} &rarr; ${b.toYear}) &bull; تغيّر التعريف والمنهجية</span>
                </div>
                <div style="font-size: 0.83rem; color: #78350F; line-height: 1.5; margin-bottom: 8px;">
                    <div>${escapeHtml(b.reasonEn)}</div>
                    <div style="margin-top: 2px;">${escapeHtml(b.reasonAr)}</div>
                </div>
                <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 10px; background: #FEF3C7; padding: 8px 12px; border-radius: 6px; font-size: 0.8rem;">
                    <div>
                        <span style="font-weight: 600; color: #78350F; display: block; margin-bottom: 2px;">Previous Source (${b.fromYear}) / المصدر السابق:</span>
                        <span style="color: #451A03; font-family: inherit;">${escapeHtml(b.prevSource)}</span>
                    </div>
                    <div>
                        <span style="font-weight: 600; color: #78350F; display: block; margin-bottom: 2px;">New Source (${b.toYear}+) / المصدر الجديد:</span>
                        <span style="color: #451A03; font-family: inherit;">${escapeHtml(b.currSource)}</span>
                    </div>
                </div>
            </div>
        `;
    });

    // Render Renumbering Note
    renumberedEvents.forEach(r => {
        html += `
            <div class="data-note-item" style="background: #EFF6FF; border: 1px solid #BFDBFE; border-right: 4px solid #3B82F6; border-radius: 8px; padding: 10px 14px; font-size: 0.84rem; color: #1E40AF;">
                <div style="font-weight: 700; margin-bottom: 4px; display: flex; align-items: center; gap: 6px;">
                    <span>🔄</span>
                    <span>Indicator Renumbered (${r.fromYear} &rarr; ${r.toYear}) &bull; إعادة ترقيم المؤشر</span>
                </div>
                <div>Numbered <strong>${escapeHtml(r.prevCode)}</strong> in ${r.fromYear}, updated to <strong>${escapeHtml(r.currCode)}</strong> from ${r.toYear}. Time series is continuous and comparable.</div>
                <div style="margin-top: 2px; color: #1D4ED8;">كان مرقماً بالرمز <strong>${escapeHtml(r.prevCode)}</strong> في ${r.fromYear} وأصبح <strong>${escapeHtml(r.currCode)}</strong> في ${r.toYear}. السلسلة الزمنية مستمرة.</div>
            </div>
        `;
    });

    // Render Outdated Data Note
    if (isOutdated) {
        const dYr = targetDetail.data_year || targetYear;
        html += `
            <div class="data-note-item" style="background: #FEF2F2; border: 1px solid #FECACA; border-right: 4px solid #EF4444; border-radius: 8px; padding: 10px 14px; font-size: 0.84rem; color: #991B1B;">
                <div style="font-weight: 700; margin-bottom: 4px; display: flex; align-items: center; gap: 6px;">
                    <span>🕒</span>
                    <span>Outdated Data (${targetYear}) &bull; بيانات متقادمة</span>
                </div>
                <div>Published score in ${targetYear} relies on data from reference year ${dYr} due to data lag at the original source.</div>
                <div style="margin-top: 2px; color: #B91C1C;">تعتمد بيانات ${targetYear} على سنة مرجعية ${dYr} بسبب فارق التحديث لدى المصدر الدولي.</div>
            </div>
        `;
    }

    // Render Repeated Data Note
    if (isRepeated) {
        html += `
            <div class="data-note-item" style="background: #F1F5F9; border: 1px solid #CBD5E1; border-right: 4px solid #64748B; border-radius: 8px; padding: 10px 14px; font-size: 0.84rem; color: #334155;">
                <div style="font-weight: 700; margin-bottom: 4px; display: flex; align-items: center; gap: 6px;">
                    <span>📋</span>
                    <span>No New Data / Repeated Value &bull; بيانات مكررة</span>
                </div>
                <div>No new survey or empirical data was released for this indicator; previous edition value is carried over.</div>
                <div style="margin-top: 2px; color: #475569;">لم تصدر بيانات جديدة لهذا المؤشر في هذا الإصدار، فتم تكرار القيمة السابقة.</div>
            </div>
        `;
    }

    // Render Slot Reuse Note
    if (isSlotReuse) {
        const priors = (trendData.slot_reuse_info?.prior_occupants || []).map(p => `«${p.name}» (${p.year})`).join(', ');
        html += `
            <div class="data-note-item" style="background: #FFF7ED; border: 1px solid #FED7AA; border-right: 4px solid #F97316; border-radius: 8px; padding: 10px 14px; font-size: 0.84rem; color: #9A3412;">
                <div style="font-weight: 700; margin-bottom: 4px; display: flex; align-items: center; gap: 6px;">
                    <span>🔢</span>
                    <span>Slot Reuse (${targetYear}) &bull; إعادة استخدام الخانة الرقمية</span>
                </div>
                <div>This code slot was previously occupied by other indicator(s) ${priors ? `(${escapeHtml(priors)})` : ''} and starts a new independent series.</div>
                <div style="margin-top: 2px; color: #C2410C;">شغلت هذه الخانة الرقمية سابقاً مؤشرات أخرى، ولا يرث المؤشر الجديد بياناتها التاريخية.</div>
            </div>
        `;
    }

    html += `
            </div>
        </div>
    `;

    box.innerHTML = html;
    box.style.display = "block";
}


function renderBenchmarkAccordions(data) {
    const container = document.getElementById("benchmark-accordions-container");
    if (!container) return;

    // Feed the clustered view: Saudi Arabia against each peer group's average
    const gcc = data.gcc_benchmark || {};
    const g20 = data.g20_benchmark || {};
    const leaders = Array.isArray(data.top_3_leaders) ? data.top_3_leaders : [];
    const top3Scores = leaders.map(l => Number(l.score)).filter(v => !isNaN(v));
    const top3Avg = top3Scores.length
        ? top3Scores.reduce((a, b) => a + b, 0) / top3Scores.length
        : null;

    setPeerComparison(
        gcc.saudi_score ?? g20.saudi_score ?? (data.peer_averages || {}).saudi_score,
        [
            { label: "GCC", value: gcc.gcc_avg ?? (data.peer_averages || {}).gcc_avg },
            { label: "G20", value: g20.g20_avg ?? (data.peer_averages || {}).g20_avg },
            { label: "Top 3", value: top3Avg }
        ]
    );
    container.style.display = "flex";
    container.style.flexDirection = "column";
    container.style.gap = "14px";

    // 1. GCC Benchmark
    const gccData = data.gcc_benchmark || {};
    const gccMeta = document.getElementById("gcc-collapsed-meta");
    if (gccMeta) {
        gccMeta.innerHTML = `${getCountryFlag("Saudi Arabia")} KSA: ${gccData.saudi_score ?? '--'} (Rank #${gccData.saudi_rank ?? '--'}) &nbsp;·&nbsp; ${getOrgMark("GCC") || ''} GCC Avg: ${gccData.gcc_avg ?? '--'}`;
    }
    const gccContent = document.getElementById("gcc-accordion-content");
    if (gccContent && gccData.countries) {
        let html = `<table class="accordion-table"><thead><tr><th>Country</th><th style="text-align:center;">Rank</th><th style="text-align:right;">Score</th></tr></thead><tbody>`;
        gccData.countries.forEach(c => {
            const isKsa = c.country.includes("Saudi Arabia");
            html += `<tr class="${isKsa ? 'row-highlight-ksa' : ''}">
            <td>${getCountryWithFlag(c.country)}</td>
            <td style="text-align:center;"><span class="rank-badge">#${c.rank}</span></td>
            <td style="text-align:right; font-weight: 600;">${c.score}</td>
        </tr>`;
        });
        html += `</tbody></table>`;
        gccContent.innerHTML = html;
    }

    // 2. G20 Benchmark
    const g20Data = data.g20_benchmark || {};
    const g20Meta = document.getElementById("g20-collapsed-meta");
    if (g20Meta) {
        const g20RankDisplay = g20Data.saudi_rank_in_g20
            ? `#${g20Data.saudi_rank_in_g20} in G20`
            : `Rank #${g20Data.saudi_rank ?? '--'}`;
        g20Meta.innerHTML = `${getCountryFlag("Saudi Arabia")} KSA: ${g20Data.saudi_score ?? '--'} (${g20RankDisplay}) &nbsp;·&nbsp; ${getOrgMark("G20") || ''} G20 Avg: ${g20Data.g20_avg ?? '--'}`;
    }
    const g20Content = document.getElementById("g20-accordion-content");
    if (g20Content && g20Data.countries) {
        let html = `<table class="accordion-table"><thead><tr><th>Country</th><th style="text-align:center;">Rank</th><th style="text-align:right;">Score</th></tr></thead><tbody>`;
        g20Data.countries.forEach(c => {
            const isKsa = c.country.includes("Saudi Arabia");
            html += `<tr class="${isKsa ? 'row-highlight-ksa' : ''}">
            <td>${getCountryWithFlag(c.country)}</td>
            <td style="text-align:center;"><span class="rank-badge">#${c.rank}</span></td>
            <td style="text-align:right; font-weight: 600;">${c.score}</td>
        </tr>`;
        });
        html += `</tbody></table>`;
        g20Content.innerHTML = html;
    }

    // 3. Global Top Leaders
    const top3Content = document.getElementById("top3-accordion-content");
    const top3Title = document.getElementById("top3-accordion-title");
    const top3Meta = document.getElementById("top3-collapsed-meta");
    if (top3Content && Array.isArray(data.top_3_leaders)) {
        const leaders = data.top_3_leaders;
        const hasTie = leaders.some(l => l.is_tied);

        if (top3Title) {
            top3Title.textContent = hasTie ? `Global Top Leaders (${leaders.length} Economies)` : `Global Top 3 Leaders`;
        }

        if (top3Meta) {
            top3Meta.textContent = hasTie
                ? `Tie (${leaders.length} Leaders)`
                : `View Top 3 Global Performers`;
        }

        let html = `<div class="leaders-grid-row">`;
        leaders.forEach((item, idx) => {
            const rankNum = item.rank != null ? item.rank : (idx + 1);
            const isRank1 = rankNum === 1;
            const cls = isRank1 ? 'rank-1' : (rankNum === 2 ? 'rank-2' : 'rank-3');

            html += `
            <div class="leader-accordion-card ${item.is_tied ? 'is-tied-card' : ''}">
                <div class="leader-medal-wrap">
                    <span class="leader-medal ${cls}">#${rankNum}</span>
                    ${item.is_tied ? '<span class="tied-pill">Tied</span>' : ''}
                </div>
                <div class="leader-info">
                    <div class="leader-name">${getCountryWithFlag(item.country)}</div>
                    <div class="leader-score">${item.score !== null ? item.score : '--'} Score</div>
                </div>
            </div>
            `;
        });
        html += `</div>`;
        top3Content.innerHTML = html;
    }

    // 4. Close Competitors (+1 Ahead / -1 Behind)
    const compContent = document.getElementById("competitors-accordion-content");
    if (compContent && data.close_competitors) {
        const ahead = data.close_competitors.ahead;
        const behind = data.close_competitors.behind;
        const arrowUp = `<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><line x1="12" y1="19" x2="12" y2="5"/><polyline points="5 12 12 5 19 12"/></svg>`;
        const arrowDown = `<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><line x1="12" y1="5" x2="12" y2="19"/><polyline points="19 12 12 19 5 12"/></svg>`;
        let html = `<div class="competitors-dual-grid">`;
        if (ahead) {
            html += `
            <div class="competitor-card comp-ahead">
                <div class="comp-badge-tag ahead-tag">${arrowUp} Rank Ahead (#${ahead.rank})</div>
                <div class="comp-country-title">${getCountryWithFlag(ahead.country)}</div>
                <div class="comp-score-val">${ahead.score} Score</div>
            </div>
        `;
        }
        if (behind) {
            html += `
            <div class="competitor-card comp-behind">
                <div class="comp-badge-tag behind-tag">${arrowDown} Rank Behind (#${behind.rank})</div>
                <div class="comp-country-title">${getCountryWithFlag(behind.country)}</div>
                <div class="comp-score-val">${behind.score} Score</div>
            </div>
        `;
        }
        html += `</div>`;
        compContent.innerHTML = html;
    }
}

function renderRadarChart(data) {
    const wrapper = document.getElementById("chart-wrapper-box");
    if (wrapper) {
        wrapper.style.position = 'relative';
        wrapper.style.minHeight = '320px';
        wrapper.style.width = '100%';
        wrapper.innerHTML = '<canvas id="benchmark-chart"></canvas>';
    }

    const canvas = document.getElementById("benchmark-chart");
    if (!canvas) return;
    const ctx = canvas.getContext("2d");

    if (activeChart) { activeChart.destroy(); activeChart = null; }

    // Executive Sovereign & Formal Institutional Palette
    const palette = {
        "Saudi Arabia": {
            bg: "rgba(6, 95, 70, 0.92)",      // Sovereign Deep Emerald (#065F46)
            border: "#047857",
            hoverBg: "#064E3B"
        },
        "G20": {
            bg: "rgba(30, 58, 138, 0.88)",     // Formal Diplomatic Navy (#1E3A8A)
            border: "#1E40AF",
            hoverBg: "#172554"
        },
        "GCC": {
            bg: "rgba(180, 83, 9, 0.88)",      // Formal Gulf Heritage Bronze/Amber (#B45309)
            border: "#92400E",
            hoverBg: "#78350F"
        },
        "Top 3": {
            bg: "rgba(71, 85, 105, 0.88)",     // Executive Titanium/Steel Slate (#475569)
            border: "#334155",
            hoverBg: "#1E293B"
        }
    };

    const datasets = data.datasets.map(d => {
        const p = palette[d.country] || { bg: "rgba(100, 116, 139, 0.85)", border: "#64748b", hoverBg: "#475569" };
        return {
            label: d.country,
            data: d.data,
            backgroundColor: p.bg,
            borderColor: p.border,
            borderWidth: 1.5,
            borderRadius: 6,
            hoverBackgroundColor: p.hoverBg,
            barPercentage: 0.82,
            categoryPercentage: 0.72
        };
    });

    activeChart = new Chart(ctx, {
        type: "bar",
        data: {
            labels: data.categories,
            datasets: datasets
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            interaction: {
                mode: 'index',
                intersect: false
            },
            scales: {
                x: {
                    grid: { display: false },
                    ticks: {
                        font: { size: 11, weight: '600', family: 'system-ui, sans-serif' },
                        color: '#334155',
                        maxRotation: 0,
                        minRotation: 0,
                        callback: function (val) {
                            const label = this.getLabelForValue(val);
                            if (label && label.length > 32) {
                                return label.slice(0, 30) + '…';
                            }
                            return label;
                        }
                    }
                },
                y: {
                    beginAtZero: true,
                    suggestedMax: 100,
                    grid: {
                        color: 'rgba(0, 0, 0, 0.06)',
                        drawBorder: false
                    },
                    ticks: {
                        font: { size: 11, weight: '600' },
                        color: '#64748b',
                        stepSize: 20,
                        callback: v => `${v} pts`
                    }
                }
            },
            plugins: {
                legend: {
                    display: true,
                    position: "top",
                    align: "center",
                    labels: {
                        font: { size: 12, weight: '600' },
                        usePointStyle: true,
                        pointStyle: 'circle',
                        boxWidth: 8,
                        boxHeight: 8,
                        padding: 16,
                        color: '#0f172a'
                    }
                },
                tooltip: {
                    backgroundColor: '#0f172a',
                    titleColor: '#ffffff',
                    bodyColor: '#e2e8f0',
                    titleFont: { size: 13, weight: '700' },
                    bodyFont: { size: 12, weight: '500' },
                    padding: 12,
                    cornerRadius: 8,
                    boxPadding: 5,
                    usePointStyle: true,
                    callbacks: {
                        label: ctx => ` ${ctx.dataset.label}: ${ctx.raw} pts`
                    }
                }
            },
            animation: { duration: 400, easing: 'easeOutQuart' }
        }
    });

    // Sub-pillar score table
    renderPillarSubpillarTable(data.categories, data.datasets);
}

// KSA-only line chart for sub-pillar modals (matches indicator aesthetic)
function renderSubpillarLineChart(years, trendsMap) {
    const saudiData = (trendsMap && trendsMap["Saudi Arabia"]) ? trendsMap["Saudi Arabia"] : [];
    const { labels, values } = buildFullYearSeries(years, saudiData);
    setPerformanceSeries(labels, values, "Saudi Arabia", [], 'Score');
}

// Apple accordions for sub-pillar modal — reuses indicator accordion structure
function renderSubpillarAccordions(data) {
    if (data.gcc_benchmark && data.gcc_benchmark.countries && data.gcc_benchmark.countries.length > 0) {
        const spinner = document.getElementById("rag-loading-spinner");
        if (spinner) spinner.style.display = "none";
        renderBenchmarkAccordions(data);
        return;
    }

    const spinner = document.getElementById("rag-loading-spinner");
    if (spinner) spinner.style.display = "none";

    const gccContent = document.getElementById("gcc-accordion-content");
    if (gccContent) {
        gccContent.innerHTML = `<div style="text-align: center; padding: 20px; color: var(--text-secondary);">No GCC benchmark data available for this category.</div>`;
    }

    const g20Content = document.getElementById("g20-accordion-content");
    if (g20Content) {
        g20Content.innerHTML = `<div style="text-align: center; padding: 20px; color: var(--text-secondary);">No G20 benchmark data available for this category.</div>`;
    }
}

function renderPillarSubpillarTable(categories, datasets) {
    // appended after KPI pills in the same container — find and append
    const container = document.getElementById("modal-data-table-container");
    if (!container) return;

    let html = `<div class="pillar-subpillar-table">`;
    categories.forEach((cat, idx) => {
        const ksaDs = datasets.find(d => d.country === "Saudi Arabia");
        const gccDs = datasets.find(d => d.country === "GCC");
        const g20Ds = datasets.find(d => d.country === "G20");
        const top3Ds = datasets.find(d => d.country === "Top 3");
        const ksaVal = ksaDs ? ksaDs.data[idx] : "--";
        const gccVal = gccDs ? gccDs.data[idx] : "--";
        const g20Val = g20Ds ? g20Ds.data[idx] : "--";
        const top3Val = top3Ds ? top3Ds.data[idx] : "--";
        const gccDelta = (ksaDs && gccDs && ksaDs.data[idx] !== null && gccDs.data[idx] !== null) ? (ksaDs.data[idx] - gccDs.data[idx]).toFixed(1) : null;
        const g20Delta = (ksaDs && g20Ds && ksaDs.data[idx] !== null && g20Ds.data[idx] !== null) ? (ksaDs.data[idx] - g20Ds.data[idx]).toFixed(1) : null;
        const top3Delta = (ksaDs && top3Ds && ksaDs.data[idx] !== null && top3Ds.data[idx] !== null) ? (ksaDs.data[idx] - top3Ds.data[idx]).toFixed(1) : null;
        html += `
        <div class="psp-row">
            <span class="psp-name">${cat}</span>
            <span class="psp-score kpi-ksa-text">${ksaVal}</span>
            <span class="psp-vs">${gccDelta !== null ? `<span class="delta-tag ${gccDelta >= 0 ? 'pos' : 'neg'}">${gccDelta >= 0 ? '+' : ''}${gccDelta} vs GCC</span>` : ''}</span>
            <span class="psp-vs">${g20Delta !== null ? `<span class="delta-tag ${g20Delta >= 0 ? 'pos' : 'neg'}">${g20Delta >= 0 ? '+' : ''}${g20Delta} vs G20</span>` : ''}</span>
            <span class="psp-vs">${top3Delta !== null ? `<span class="delta-tag ${top3Delta >= 0 ? 'pos' : 'neg'}">${top3Delta >= 0 ? '+' : ''}${top3Delta} vs Top 3</span>` : ''}</span>
        </div>`;
    });
    html += `</div>`;
    container.innerHTML += html;
}
