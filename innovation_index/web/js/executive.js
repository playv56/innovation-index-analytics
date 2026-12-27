// Strategic Analytics: efficiency, quick wins, drags and the advisor.

async function openExecutiveReport(isBackgroundReload = false, targetYear = latestYear, baseYear = previousYear) {
    const execSec = document.getElementById("sec-executive-report");
    if (!execSec) return;

    if (!isBackgroundReload) {
        execSec.style.display = "block";
        document.querySelectorAll(".navitem").forEach(l => {
            l.classList.toggle("is-active", l.getAttribute("data-nav") === "sec-executive-report");
        });
        execSec.scrollIntoView({ behavior: "smooth" });
    }

    try {
        const url = `/api/analytics/executive-report?target=${targetYear}${baseParam(baseYear)}&t=${Date.now()}`;
        const res = await fetch(url, { cache: "no-store" });
        if (res.ok) {
            const data = await res.json();
            if (data) {
                if (data.efficiency_ratio) {
                    renderInnovationEfficiency(data.efficiency_ratio);
                }
                if (data.quick_wins) {
                    renderQuickWinsMatrix(data.quick_wins);
                }
                if (data.high_impact_drags) {
                    renderHighImpactDrags(data.high_impact_drags);
                }
                initAdvisorPanel(data);
            }
        }
    } catch (err) {
        console.warn("Strategic intervention report fetch error:", err);
    }
}

function renderInnovationEfficiency(eff) {
    if (!eff) return;

    const inRankEl = document.getElementById("eff-input-rank");
    const inScoreEl = document.getElementById("eff-input-score");
    const outRankEl = document.getElementById("eff-output-rank");
    const outScoreEl = document.getElementById("eff-output-score");
    const ratioValEl = document.getElementById("eff-ratio-val");
    const rankGapEl = document.getElementById("eff-rank-gap");
    const badgeEl = document.getElementById("exec-eff-badge");
    const barFillEl = document.getElementById("eff-bar-fill");
    const chipInEl = document.getElementById("eff-chip-input-text");
    const chipOutEl = document.getElementById("eff-chip-output-text");

    const legendEl = document.getElementById("eff-ratio-legend");

    if (inRankEl) inRankEl.textContent = `#${eff.input_rank}`;
    if (inScoreEl) inScoreEl.textContent = `${eff.input_score.toFixed(1)} نقطة`;
    if (outRankEl) outRankEl.textContent = `#${eff.output_rank}`;
    if (outScoreEl) outScoreEl.textContent = `${eff.output_score.toFixed(1)} نقطة`;
    if (ratioValEl) ratioValEl.textContent = eff.efficiency_ratio.toFixed(2);
    if (legendEl) legendEl.textContent = `معدل المملكة الحالي (${eff.efficiency_ratio.toFixed(2)})`;
    if (rankGapEl) rankGapEl.textContent = `فجوة: ${Math.abs(eff.rank_gap)} مرتبة`;
    if (badgeEl) badgeEl.textContent = eff.efficiency_level;

    if (barFillEl) {
        const pct = Math.min(100, Math.max(5, eff.efficiency_ratio * 100));
        barFillEl.style.width = `${pct}%`;
    }

    if (chipInEl && eff.input_chip) {
        chipInEl.textContent = eff.input_chip;
    }
    if (chipOutEl && eff.output_chip) {
        chipOutEl.textContent = eff.output_chip;
    }
}

function renderQuickWinsMatrix(quickWins) {
    const list = document.getElementById("exec-quick-wins-list");
    if (!list) return;
    if (!quickWins || !quickWins.length) {
        list.innerHTML = `<div class="diag-empty-state">لا توجد مكاسب سريعة مسجلة في هذا الإصدار.</div>`;
        return;
    }

    list.innerHTML = quickWins.map(item => {
        const ptsTarget = typeof item.pts_to_top_30 === 'number'
            ? `متبقي ${item.pts_to_top_30} نقطة لـ Top 30`
            : String(item.pts_to_top_30 || "محقق");
        return `
            <div class="intervention-row-item">
                <div class="intervention-row-header">
                    <span class="intervention-code-badge">${item.code}</span>
                    <span class="intervention-name-text"><span dir="ltr">${escapeHtml(item.name)}</span></span>
                    <span class="intervention-entity-microtag" title="مجال تدخل مقترح">${escapeHtml(item.lever)}</span>
                </div>
                <div class="intervention-row-meta">
                    <span>الترتيب: <strong>#${item.current_rank}</strong></span>
                    <span>الدرجة: <strong>${item.current_score.toFixed(1)}</strong></span>
                    <span class="micro-chip emerald">${ptsTarget}</span>
                    <span class="micro-chip slate">${escapeHtml(item.lever_ar)}</span>
                </div>
            </div>
        `;
    }).join("");
}

function renderHighImpactDrags(drags) {
    const list = document.getElementById("exec-high-drags-list");
    if (!list) return;
    if (!drags || !drags.length) {
        list.innerHTML = `<div class="diag-empty-state">لا توجد معوقات حرجة مسجلة في هذا الإصدار.</div>`;
        return;
    }

    list.innerHTML = drags.map(item => {
        return `
            <div class="intervention-row-item">
                <div class="intervention-row-header">
                    <span class="intervention-code-badge drag">${item.code}</span>
                    <span class="intervention-name-text"><span dir="ltr">${escapeHtml(item.name)}</span></span>
                    <span class="intervention-entity-microtag" title="مجال تدخل مقترح">${escapeHtml(item.lever)}</span>
                </div>
                <div class="intervention-row-meta">
                    <span>الترتيب: <strong style="color:#E11D48;">#${item.rank}</strong></span>
                    <span>الدرجة: <strong>${item.score.toFixed(1)}</strong></span>
                    <span class="micro-chip rose">الوزن: ${Number(item.weight).toFixed(1)}</span>
                    <span class="micro-chip rose">سحب الركيزة: -${item.pillar_drag_impact} نقطة</span>
                </div>
            </div>
        `;
    }).join("");
}

function initAdvisorPanel(reportData) {
    const form = document.getElementById("diag-advisor-form");
    const input = document.getElementById("diag-advisor-input");
    const answerBox = document.getElementById("diag-advisor-answer-box");
    const answerText = document.getElementById("diag-advisor-answer-text");
    const submitBtn = document.getElementById("diag-advisor-submit");

    if (!form || form.dataset.bound) return;
    form.dataset.bound = "true";

    document.querySelectorAll(".btn-advisor-preset").forEach(btn => {
        btn.addEventListener("click", () => {
            const query = btn.getAttribute("data-query");
            if (query && input) {
                input.value = query;
                form.dispatchEvent(new Event("submit"));
            }
        });
    });

    form.addEventListener("submit", async (e) => {
        e.preventDefault();
        const question = input.value.trim();
        if (!question) return;

        if (answerBox) answerBox.style.display = "block";
        if (answerText) answerText.innerHTML = `
            <div class="diag-advisor-loading-wrap">
                <span class="diag-advisor-spinner"></span>
                <span class="diag-advisor-loading-msg">جارٍ استخراج التوصية التنفيذية لصانع القرار...</span>
            </div>
        `;
        if (submitBtn) submitBtn.disabled = true;

        try {
            const res = await fetch(`/api/analytics/advisor-chat`, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    question,
                    target_year: latestYear
                })
            });
            const data = await res.json();
            if (res.ok && data.answer) {
                if (answerText) {
                    answerText.innerHTML = marked.parse(data.answer);
                }
            } else {
                if (answerText) answerText.textContent = data.error || "تعذّر جلب الإجابة، يرجى المحاولة لاحقاً.";
            }
        } catch (err) {
            console.error("Advisor chat error:", err);
            if (answerText) answerText.textContent = "حدث خطأ أثناء الاتصال بالخادم.";
        } finally {
            if (submitBtn) submitBtn.disabled = false;
        }
    });
}

function exportExecutiveReportPDF() {
    const reportEl = document.getElementById("sec-executive-report");
    if (!reportEl) return;

    // Ensure executive report is fully visible
    reportEl.style.display = "block";

    showToast("Preparing PDF report...");

    setTimeout(() => {
        window.print();
    }, 200);
}

function setupExecutiveReportEvents() {
    const launchBtn = document.getElementById("btn-launch-executive-report");
    if (launchBtn) {
        launchBtn.addEventListener("click", () => {
            openExecutiveReport();
        });
    }

    const backBtn = document.getElementById("btn-back-to-dashboard");
    if (backBtn) {
        backBtn.addEventListener("click", () => {
            document.querySelectorAll(".navitem").forEach(l => {
                l.classList.toggle("is-active", l.getAttribute("data-nav") === "sec-indicators");
            });
            openDashboardSection("sec-indicators");
        });
    }

    const exportBtn = document.getElementById("btn-export-pdf");
    if (exportBtn) {
        exportBtn.addEventListener("click", () => {
            exportExecutiveReportPDF();
        });
    }
}
