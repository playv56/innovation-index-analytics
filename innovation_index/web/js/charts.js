// Colours, chart plugins and the performance chart.

// ─── Design token Colors (mirrors :root in styles.css) ────────────────
const C = {
    // Enterprise slate palette — the focus series is near-black, everything
    // it is compared against is a muted light gray.
    slate900: '#0F172A',   // Saudi Arabia / current period
    slate700: '#334155',
    slate400: '#94A3B8',
    slate200: '#E2E8F0',   // peer groups / previous periods
    slate100: '#F1F5F9',

    // Saudi Arabia in peer comparisons
    saudiGreen: '#146B3A',
    saudiGreenDark: '#0E5A2F',
    grid: 'rgba(0, 0, 0, 0.04)',

    // Names the rest of the file already references, remapped to the palette
    accentPurple: '#0F172A',
    accentCyan: '#64748B',
    accentLime: '#94A3B8',
    accentOrange: '#CBD5E1',
    deepCosmos: '#334155',
    nebulaPurple: '#0F172A',
    neonCircuit: '#14804A',
    pulseRed: '#A32B1C',
    black: '#0F172A',
    white: '#FFFFFF',
    neutralGray: '#94A3B8',
    gray16: 'rgba(130, 140, 153, 0.16)',
    gray24: 'rgba(130, 140, 153, 0.24)',
    gray08: 'rgba(130, 140, 153, 0.08)',
};

// Series color order
const SERIES_COLORS = [
    C.accentPurple,
    C.accentCyan,
    C.accentLime,
    C.accentOrange,
    C.deepCosmos,
    C.nebulaPurple,
    C.neonCircuit,
    C.pulseRed,
];

// ─── Global Chart.js Defaults ───────────────────────────────────────────────
Chart.defaults.font.family = '-apple-system, BlinkMacSystemFont, "SF Pro Text", "Helvetica Neue", Helvetica, Arial, sans-serif';
Chart.defaults.font.size = 12;
Chart.defaults.color = '#94A3B8';
Chart.defaults.borderColor = 'rgba(0, 0, 0, 0.04)';
Chart.defaults.maintainAspectRatio = false;

// ─── Chart helpers ──────────────────────────────────────────────────────────
// 1px vertical guide under the hovered point — keeps reading a value precise
// without adding a second gridline system.
const crosshairPlugin = {
    id: 'crosshair',
    afterDatasetsDraw(chart) {
        const active = chart.tooltip?.getActiveElements?.() || [];
        if (!active.length) return;
        const { ctx, chartArea } = chart;
        const x = active[0].element.x;
        ctx.save();
        ctx.beginPath();
        ctx.setLineDash([3, 3]);
        ctx.lineWidth = 1;
        ctx.strokeStyle = 'rgba(130, 140, 153, 0.36)';
        ctx.moveTo(x, chartArea.top);
        ctx.lineTo(x, chartArea.bottom);
        ctx.stroke();
        ctx.restore();
    }
};

// Value labels printed on the plot — with these, the y-axis becomes redundant
// and the chart reads like a printed report figure.
const valueLabelPlugin = {
    id: 'valueLabels',
    afterDatasetsDraw(chart) {
        const { ctx } = chart;
        const style = chart.$chartStyle;
        const clustered = style === 'clustered';
        const isLine = chart.config.type === 'line';
        const offset = isLine ? 22 : 12;

        ctx.save();
        ctx.textAlign = 'center';
        ctx.textBaseline = 'bottom';

        chart.data.datasets.forEach((ds, dsIndex) => {
            const meta = chart.getDatasetMeta(dsIndex);
            if (!meta || !meta.data || meta.hidden) return;

            meta.data.forEach((el, i) => {
                const v = ds.data[i];
                if (v === null || v === undefined || isNaN(Number(v))) return;

                const yr = Number(chartState.labels?.[i]);
                const targetYr = Number(chartState.targetYear || latestYear);
                const baseYr = Number(chartState.baseYear || previousYear);
                const isSelected = (yr === targetYr || yr === baseYr);
                const emphasise = clustered ? dsIndex === 0 : isSelected;

                ctx.font = `${emphasise ? '700' : '600'} ${clustered ? 12 : 13}px ${Chart.defaults.font.family}`;
                ctx.fillStyle = emphasise
                    ? (clustered ? C.saudiGreen : C.slate900)
                    : '#64748B';

                const numVal = Number(v);
                let text = numVal % 1 === 0 ? String(numVal) : (Math.abs(numVal) < 10 ? numVal.toFixed(2) : numVal.toFixed(1));
                text = text.replace(/\.00$/, '').replace(/(\.[1-9])0$/, '$1');

                const area = chart.chartArea;
                const half = ctx.measureText(text).width / 2;
                let x = el.x;
                if (area) {
                    if (x - half < area.left) x = area.left + half;
                    if (x + half > area.right) x = area.right - half;
                }

                let y = el.y - offset;
                if (area && y - 4 < area.top) y = el.y + offset + 12;

                ctx.lineJoin = 'round';
                ctx.lineWidth = 3;
                ctx.strokeStyle = C.white;
                ctx.strokeText(text, x, y);
                ctx.fillText(text, x, y);
            });
        });
        ctx.restore();
    }
};

const definitionBreakDividerPlugin = {
    id: 'definitionBreakDivider',
    afterDatasetsDraw(chart) {
        const { ctx, chartArea } = chart;
        if (!chartArea || !chartState.details || chartState.details.length < 2) return;
        const meta = chart.getDatasetMeta(0);
        if (!meta || !meta.data || !meta.data.length) return;

        const maxSegments = chartState.details.length - 1;
        const seenTransitions = new Set();
        let markerCount = 0;

        for (let i = 0; i < chartState.details.length - 1; i++) {
            const d0 = chartState.details[i];
            const d1 = chartState.details[i + 1];
            if (d0 && d1 && d0.has_data && d1.has_data && (d1.definition_changed || d1.series_action === 'break')) {
                const transKey = `${d0.year || i}->${d1.year || (i + 1)}`;
                if (seenTransitions.has(transKey)) {
                    console.warn(`[GII Chart] Duplicate definition change marker suppressed on transition ${transKey}`);
                    continue;
                }
                if (markerCount >= maxSegments) {
                    console.warn(`[GII Chart] Definition change markers exceeded available segments (${markerCount} >= ${maxSegments})`);
                    break;
                }
                seenTransitions.add(transKey);
                markerCount++;

                const el0 = meta.data[i];
                const el1 = meta.data[i + 1];
                if (!el0 || !el1) continue;

                const midX = (el0.x + el1.x) / 2;

                ctx.save();
                // Vertical dashed divider line
                ctx.beginPath();
                ctx.setLineDash([4, 4]);
                ctx.strokeStyle = '#F59E0B';
                ctx.lineWidth = 1.5;
                ctx.moveTo(midX, chartArea.top + 24);
                ctx.lineTo(midX, chartArea.bottom);
                ctx.stroke();

                // "🟡 Definition changed" pill badge
                const label = "🟡 Definition changed";
                ctx.font = '700 11px "Plus Jakarta Sans", "IBM Plex Sans Arabic", sans-serif';
                const textWidth = ctx.measureText(label).width;
                const pillW = textWidth + 16;
                const pillH = 22;
                const pillX = midX - pillW / 2;
                const pillY = chartArea.top + 1;

                ctx.fillStyle = '#FEF3C7';
                ctx.strokeStyle = '#F59E0B';
                ctx.lineWidth = 1.2;
                ctx.setLineDash([]);
                ctx.beginPath();
                if (ctx.roundRect) {
                    ctx.roundRect(pillX, pillY, pillW, pillH, 6);
                } else {
                    ctx.rect(pillX, pillY, pillW, pillH);
                }
                ctx.fill();
                ctx.stroke();

                ctx.fillStyle = '#92400E';
                ctx.textAlign = 'center';
                ctx.textBaseline = 'middle';
                ctx.fillText(label, midX, pillY + pillH / 2);

                ctx.restore();
            }
        }
    }
};

// Soft vertical wash under the trend line: accent fading to transparent
function makeAreaFill(hex) {
    let cached = null, cachedBottom = null;
    return function (context) {
        const { ctx, chartArea } = context.chart;
        if (!chartArea) return 'rgba(0,0,0,0)';
        if (!cached || cachedBottom !== chartArea.bottom) {
            const g = ctx.createLinearGradient(0, chartArea.top, 0, chartArea.bottom);
            // Deliberately shallow: 10% at the top, clean to nothing at the base
            g.addColorStop(0, hexToRgba(hex, 0.10));
            g.addColorStop(1, hexToRgba(hex, 0));
            cached = g;
            cachedBottom = chartArea.bottom;
        }
        return cached;
    };
}

function hexToRgba(hex, alpha) {
    const h = hex.replace('#', '');
    const r = parseInt(h.substring(0, 2), 16);
    const g = parseInt(h.substring(2, 4), 16);
    const b = parseInt(h.substring(4, 6), 16);
    return `rgba(${r}, ${g}, ${b}, ${alpha})`;
}

// Latest period carries the accent; earlier periods stay neutral so the eye
// lands on the current value first.
const isLastPoint = (ctx) => {
    if (!ctx || !ctx.dataset || !ctx.dataset.data) return false;
    return ctx.dataIndex === ctx.dataset.data.length - 1;
};
const columnFill = (ctx) => (isLastPoint(ctx) ? C.slate900 : C.slate200);
const columnHoverFill = (ctx) => (isLastPoint(ctx) ? C.slate700 : '#CBD5E1');
const dotFill = (ctx) => (isLastPoint(ctx) ? C.slate900 : C.slate400);

// Shared axis + tooltip options for every performance chart
function trendChartOptions(style) {
    const showYAxis = style === 'area';
    const clustered = style === 'clustered';
    return {
        responsive: true,
        maintainAspectRatio: false,
        layout: { padding: { top: 34, right: 20, bottom: 0, left: 20 } },
        interaction: { mode: 'index', intersect: false },
        plugins: {
            legend: {
                display: clustered,
                position: 'bottom',
                labels: {
                    usePointStyle: true,
                    pointStyle: 'circle',
                    boxWidth: 8,
                    boxHeight: 8,
                    padding: 18,
                    color: C.slate700,
                    font: { size: 12, weight: '500' }
                }
            },
            tooltip: {
                enabled: false,
                external: function (context) {
                    let tooltipEl = document.getElementById('chartjs-custom-tooltip');
                    if (!tooltipEl) {
                        tooltipEl = document.createElement('div');
                        tooltipEl.id = 'chartjs-custom-tooltip';
                        tooltipEl.className = 'chartjs-custom-tooltip';
                        document.body.appendChild(tooltipEl);
                    }

                    const tooltipModel = context.tooltip;
                    if (tooltipModel.opacity === 0) {
                        tooltipEl.style.opacity = '0';
                        return;
                    }

                    if (tooltipModel.body) {
                        const dataPoint = tooltipModel.dataPoints?.[0];
                        if (dataPoint) {
                            const idx = dataPoint.dataIndex;
                            const yr = dataPoint.label;
                            const d = chartState.details?.[idx];

                            let html = '';
                            const statusPill = d?.status_ar ? `<span class="tooltip-status-pill">${d.status_ar}</span>` : '';
                            html += `<div class="chartjs-tooltip-header"><span>${yr}</span>${statusPill}</div>`;

                            if (d) {
                                if (d.code) {
                                    html += `<div class="chartjs-tooltip-row"><span class="tooltip-label">الرمز المنشور (NUM)</span><span class="tooltip-val" style="font-weight:700;">[${escapeHtml(d.code)}]</span></div>`;
                                }
                                if (d.name) {
                                    html += `<div class="chartjs-tooltip-row"><span class="tooltip-label">المسمى (NAME)</span><span class="tooltip-val" style="font-size:11.5px;max-width:170px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">${escapeHtml(d.name)}</span></div>`;
                                }
                                if (d.report_value !== null && d.report_value !== undefined && d.report_value !== 'N/A') {
                                    html += `<div class="chartjs-tooltip-row"><span class="tooltip-label">قيمة التقرير (Score/Value)</span><span class="tooltip-val" style="font-weight:700;color:#2563EB;">${d.report_value}</span></div>`;
                                } else if (d.raw_value !== null && d.raw_value !== undefined) {
                                    html += `<div class="chartjs-tooltip-row"><span class="tooltip-label">القيمة الفعلية</span><span class="tooltip-val">${d.raw_value}</span></div>`;
                                }
                                if (d.score !== null && d.score !== undefined) {
                                    html += `<div class="chartjs-tooltip-row"><span class="tooltip-label">الدرجة المعيارية (0–100)</span><span class="tooltip-val">${d.score}</span></div>`;
                                }
                                if (d.rank !== null && d.rank !== undefined) {
                                    html += `<div class="chartjs-tooltip-row"><span class="tooltip-label">الترتيب العالمي</span><span class="tooltip-val">#${d.rank}</span></div>`;
                                }
                                if (d.source) {
                                    html += `<div class="chartjs-tooltip-row"><span class="tooltip-label">المصدر (SOURCE)</span><span class="tooltip-val" style="font-weight:400;font-size:11px;max-width:170px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;"><span dir="ltr">${escapeHtml(d.source)}</span></span></div>`;
                                }

                                if (d.renumbered_note) {
                                    html += `<div class="chartjs-tooltip-divider"></div><div class="chartjs-tooltip-notice tooltip-notice-info"><div class="tooltip-notice-header">🔄 إعادة ترقيم المؤشر</div><div class="tooltip-notice-body">${escapeHtml(d.renumbered_note)}</div></div>`;
                                }

                                const warningText = d.definition_change_reason_ar || d.change_note;
                                if (warningText && (d.definition_changed || d.series_action === 'break')) {
                                    html += `<div class="chartjs-tooltip-divider"></div>`;
                                    html += `
                                        <div class="chartjs-tooltip-notice tooltip-notice-break">
                                            <div class="tooltip-notice-header">⚠️ انقطاع منهجي (Break)</div>
                                            <div class="tooltip-notice-body">${escapeHtml(warningText)}</div>
                                        </div>
                                    `;
                                }
                            } else {
                                html += `<div class="chartjs-tooltip-row"><span class="tooltip-label">القيمة</span><span class="tooltip-val">${dataPoint.raw}</span></div>`;
                            }

                            tooltipEl.innerHTML = html;
                        }
                    }

                    const position = context.chart.canvas.getBoundingClientRect();
                    tooltipEl.style.opacity = '1';

                    const tooltipWidth = 280;
                    let left = position.left + window.pageXOffset + tooltipModel.caretX + 15;
                    if (left + tooltipWidth > window.innerWidth - 20) {
                        left = position.left + window.pageXOffset + tooltipModel.caretX - tooltipWidth - 15;
                    }
                    const top = position.top + window.pageYOffset + tooltipModel.caretY - 20;

                    tooltipEl.style.left = Math.max(10, left) + 'px';
                    tooltipEl.style.top = Math.max(10, top) + 'px';
                }
            }
        },
        scales: {
            y: showYAxis
                ? {
                    grid: { color: C.grid, drawTicks: false, drawBorder: false },
                    border: { display: false },
                    grace: '15%',
                    ticks: { maxTicksLimit: 5, padding: 12, color: C.slate400, font: { size: 11 } }
                }
                : { display: false, beginAtZero: true, grace: '14%' },
            x: {
                grid: { display: false },
                border: { color: C.slate200 },
                ticks: {
                    padding: 10,
                    color: C.slate400,
                    font: { size: 11, weight: clustered ? '600' : '500' }
                }
            }
        },
        animation: { duration: 450, easing: 'easeOutQuart' }
    };
}

// ─── Performance chart: three interchangeable styles ────────────────────────
// The reader picks the style; the data behind it never changes.
const CHART_STYLES = ['area', 'column', 'clustered'];
let currentChartStyle = 'area';
let chartState = { labels: [], values: [], label: 'Saudi Arabia', details: [], metricTitle: 'Raw Value' };

// Peer comparison used by the clustered view: Saudi Arabia set against each
// benchmark group's average. Populated when benchmark data loads.
let comparisonState = { ksa: null, groups: [] };

try {
    const savedStyle = window.localStorage.getItem('index-chart-style');
    if (savedStyle && CHART_STYLES.includes(savedStyle) && savedStyle !== 'column') {
        currentChartStyle = savedStyle;
    } else {
        currentChartStyle = 'area';
        window.localStorage.setItem('index-chart-style', 'area');
    }
} catch (e) { /* storage unavailable — keep the default style */ }

function buildChartConfig(style) {
    const labels = chartState.labels;
    const values = chartState.values;

    if (style === 'area') {
        const isSelectedPoint = (ctx) => {
            if (!ctx || !ctx.dataset || !ctx.dataset.data) return false;
            const idx = ctx.dataIndex;
            const yr = Number(chartState.labels?.[idx]);
            const targetYr = Number(chartState.targetYear || latestYear);
            const baseYr = Number(chartState.baseYear || previousYear);
            return yr === targetYr || yr === baseYr;
        };

        const isBreakSegment = (i0, i1) => {
            const d0 = chartState.details?.[i0];
            const d1 = chartState.details?.[i1];
            return Boolean(d0 && d1 && d0.has_data && d1.has_data && (d1.definition_changed || d1.series_action === 'break'));
        };

        const datasets = [{
            label: chartState.label,
            data: values,
            borderColor: '#2563EB',
            backgroundColor: makeAreaFill('#2563EB'),
            borderWidth: 2.5,
            borderJoinStyle: 'round',
            borderCapStyle: 'round',
            fill: true,
            tension: 0.25,
            spanGaps: false,
            segment: {
                borderColor: (ctx) => {
                    const i0 = ctx.p0DataIndex;
                    const i1 = ctx.p1DataIndex;
                    if (isBreakSegment(i0, i1)) {
                        return '#F59E0B'; // Amber line across definition break
                    }
                    const yr0 = Number(chartState.labels?.[i0]);
                    const yr1 = Number(chartState.labels?.[i1]);
                    const targetYr = Number(chartState.targetYear || latestYear);
                    const baseYr = Number(chartState.baseYear || previousYear);
                    const minSel = Math.min(targetYr, baseYr);
                    const maxSel = Math.max(targetYr, baseYr);
                    const inSelectedRange = (yr0 >= minSel && yr1 <= maxSel);
                    return inSelectedRange ? '#2563EB' : 'rgba(37, 99, 235, 0.4)';
                },
                borderDash: (ctx) => {
                    const i0 = ctx.p0DataIndex;
                    const i1 = ctx.p1DataIndex;
                    return isBreakSegment(i0, i1) ? [6, 4] : undefined;
                },
                borderWidth: (ctx) => {
                    const i0 = ctx.p0DataIndex;
                    const i1 = ctx.p1DataIndex;
                    if (isBreakSegment(i0, i1)) return 2.5;
                    const yr0 = Number(chartState.labels?.[i0]);
                    const yr1 = Number(chartState.labels?.[i1]);
                    const targetYr = Number(chartState.targetYear || latestYear);
                    const baseYr = Number(chartState.baseYear || previousYear);
                    const minSel = Math.min(targetYr, baseYr);
                    const maxSel = Math.max(targetYr, baseYr);
                    const inSelectedRange = (yr0 >= minSel && yr1 <= maxSel);
                    return inSelectedRange ? 3 : 2;
                }
            },
            pointRadius: (ctx) => (isSelectedPoint(ctx) ? 6.5 : (ctx.raw !== null ? 4.5 : 0)),
            pointHoverRadius: (ctx) => (isSelectedPoint(ctx) ? 8.5 : (ctx.raw !== null ? 6 : 0)),
            pointBackgroundColor: (ctx) => {
                const idx = ctx.dataIndex;
                const d = chartState.details?.[idx];
                if (d && (d.definition_changed || d.series_action === 'break')) return '#F59E0B';
                return isSelectedPoint(ctx) ? '#2563EB' : '#FFFFFF';
            },
            pointBorderColor: (ctx) => {
                const idx = ctx.dataIndex;
                const d = chartState.details?.[idx];
                if (d && (d.definition_changed || d.series_action === 'break')) return '#D97706';
                return isSelectedPoint(ctx) ? '#2563EB' : 'rgba(37, 99, 235, 0.5)';
            },
            pointBorderWidth: (ctx) => (isSelectedPoint(ctx) ? 2.5 : 2),
            pointHoverBackgroundColor: '#2563EB',
            pointHoverBorderColor: C.white,
            pointHoverBorderWidth: 2
        }];

        return {
            type: 'line',
            data: {
                labels: labels,
                datasets: datasets
            },
            options: trendChartOptions('area'),
            plugins: [valueLabelPlugin, crosshairPlugin, definitionBreakDividerPlugin]
        };
    }

    if (style === 'clustered') {
        const groups = comparisonState.groups;
        const ksa = comparisonState.ksa;
        return {
            type: 'bar',
            data: {
                labels: groups.map(g => g.label),
                datasets: [
                    {
                        label: 'Saudi Arabia',
                        // The Saudi value is the constant reference in every cluster
                        data: groups.map(() => ksa),
                        backgroundColor: C.saudiGreen,
                        hoverBackgroundColor: C.saudiGreenDark,
                        borderRadius: 5,
                        borderSkipped: false,
                        barPercentage: 0.72,
                        categoryPercentage: 0.52,
                        maxBarThickness: 46
                    },
                    {
                        label: 'Group average',
                        data: groups.map(g => g.value),
                        backgroundColor: C.slate200,
                        hoverBackgroundColor: '#CBD5E1',
                        borderRadius: 5,
                        borderSkipped: false,
                        barPercentage: 0.72,
                        categoryPercentage: 0.52,
                        maxBarThickness: 46
                    }
                ]
            },
            options: trendChartOptions('clustered'),
            plugins: [valueLabelPlugin]
        };
    }

    // Default: columns
    const isSelectedColumn = (ctx) => {
        if (!ctx || !ctx.dataset || !ctx.dataset.data) return false;
        const idx = ctx.dataIndex;
        const yr = Number(chartState.labels?.[idx]);
        const targetYr = Number(chartState.targetYear || latestYear);
        const baseYr = Number(chartState.baseYear || previousYear);
        const minSel = Math.min(targetYr, baseYr);
        const maxSel = Math.max(targetYr, baseYr);
        return yr >= minSel && yr <= maxSel;
    };
    const colFill = (ctx) => (isSelectedColumn(ctx) ? C.slate900 : C.slate200);
    const colHoverFill = (ctx) => (isSelectedColumn(ctx) ? C.slate700 : '#CBD5E1');

    return {
        type: 'bar',
        data: {
            labels: labels,
            datasets: [{
                label: chartState.label,
                data: values,
                backgroundColor: colFill,
                hoverBackgroundColor: colHoverFill,
                borderRadius: 6,
                borderSkipped: false,
                barPercentage: 0.62,
                categoryPercentage: 0.78,
                maxBarThickness: 64
            }]
        },
        options: trendChartOptions('column'),
        plugins: [valueLabelPlugin, definitionBreakDividerPlugin]
    };
}

function renderPerformanceChart() {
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
    if (!chartState.values.length) return;

    // The clustered view needs peer figures; until they load, show the area trend
    const style = (currentChartStyle === 'clustered' && !comparisonState.groups.length)
        ? 'area'
        : currentChartStyle;

    const config = buildChartConfig(style);
    activeChart = new Chart(ctx, config);
    activeChart.$chartStyle = style;
    activeChart.update();

    setChartSwitchVisible(true);
}

// Loads a series into the chart and draws it in the currently selected style
function setPerformanceSeries(labels, values, seriesLabel, details, metricTitle, targetYear = null, baseYear = null) {
    chartState = {
        labels: Array.isArray(labels) ? labels.slice() : [],
        values: Array.isArray(values) ? values.slice() : [],
        label: seriesLabel || 'Saudi Arabia',
        details: Array.isArray(details) ? details.slice() : [],
        metricTitle: metricTitle || 'Score',
        targetYear: targetYear || latestYear,
        baseYear: baseYear || previousYear
    };
    renderPerformanceChart();
}

// Loads the peer figures behind the clustered view. Values come straight from
// the benchmark payload — nothing is recomputed here beyond the Top 3 mean.
function setPeerComparison(ksaScore, groups) {
    const ksa = Number(ksaScore);
    if (isNaN(ksa)) { comparisonState = { ksa: null, groups: [] }; return; }

    const clean = (groups || []).filter(g => g && !isNaN(Number(g.value)))
        .map(g => ({ label: g.label, value: Number(Number(g.value).toFixed(1)) }));

    comparisonState = { ksa: Number(ksa.toFixed(1)), groups: clean };
    if (currentChartStyle === 'clustered' && clean.length) renderPerformanceChart();
}

function setChartSwitchVisible(visible) {
    const sw = document.getElementById("chart-type-switch");
    if (sw) sw.style.display = visible ? "inline-flex" : "none";
}

function setupChartTypeSwitch() {
    const sw = document.getElementById("chart-type-switch");
    if (!sw) return;

    syncChartSwitchState();

    sw.addEventListener("click", (e) => {
        const btn = e.target.closest(".chart-type-btn");
        if (!btn) return;
        const style = btn.getAttribute("data-chart-type");
        if (!CHART_STYLES.includes(style) || style === currentChartStyle) return;

        currentChartStyle = style;
        try { window.localStorage.setItem('index-chart-style', style); } catch (err) { /* non-fatal */ }
        syncChartSwitchState();
        renderPerformanceChart();
    });
}

function syncChartSwitchState() {
    document.querySelectorAll(".chart-type-btn").forEach(btn => {
        btn.classList.toggle("is-active", btn.getAttribute("data-chart-type") === currentChartStyle);
    });
}

// App State
let currentModalBenchmarkData = null;
let activeChart = null;

const TREND_START_YEAR = 2021;
function trendEndYear() {
    return typeof latestYear !== 'undefined' ? latestYear : 2026;
}

let subpillarsChartInstance = null;

function buildFullYearSeries(years, values) {
    return { labels: years || [], values: values || [] };
}
let lastOverview = null;
