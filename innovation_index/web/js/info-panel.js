// The panel that explains an indicator and answers questions about it.

// Indicator Info State & Caching
let indicatorInfoCache = {};
let currentInfoYear = null;
let lastFocusedElementBeforePopover = null;

async function fetchIndicatorInfo(targetYear = latestYear) {
    const yr = Number(targetYear) || latestYear;
    if (indicatorInfoCache[yr] && Object.keys(indicatorInfoCache[yr]).length > 0) {
        currentInfoYear = yr;
        return indicatorInfoCache[yr];
    }
    try {
        const url = `/api/indicator-info?target=${yr}&t=${Date.now()}`;
        const res = await fetch(url, { cache: "no-store" });
        if (res.ok) {
            const data = await res.json();
            indicatorInfoCache[yr] = data.indicators || {};
            currentInfoYear = yr;
            return indicatorInfoCache[yr];
        }
    } catch (e) {
        console.warn("Failed to fetch indicator info for year", yr, e);
    }
    indicatorInfoCache[yr] = indicatorInfoCache[yr] || {};
    currentInfoYear = yr;
    return indicatorInfoCache[yr];
}

function escapeHtml(str) {
    if (str === null || str === undefined) return "";
    return String(str)
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;")
        .replace(/'/g, "&#039;");
}

function sanitizeIndicatorName(name) {
    if (!name) return "";
    return String(name).replace(/[\*†]/g, "").trim();
}

function getIndicatorMarker(name) {
    if (!name) return null;
    const s = String(name);
    if (s.includes("*")) return "star";
    if (s.includes("†")) return "dagger";
    return null;
}

function getLevelArabicLabel(level, code) {
    const l = String(level || "").toLowerCase();
    if (l === "index" || code === "GII") return "المؤشر العام";
    if (l === "subindex" || code === "IN" || code === "OUT") return "مؤشر فرعي رئيسي";
    if (l === "pillar") return "ركيزة";
    if (l === "subpillar" || l === "sub_pillar") return "ركيزة فرعية";
    if (l === "indicator") return "مؤشر";
    const parts = String(code || "").split(".");
    if (parts.length === 1) return (code === "GII" || code === "IN" || code === "OUT") ? "المؤشر العام" : "ركيزة";
    if (parts.length === 2) return "ركيزة فرعية";
    return "مؤشر";
}

function renderMarkdownItalics(text) {
    if (!text) return "";
    const escaped = escapeHtml(text);
    return escaped.replace(/\*([^*]+)\*/g, "<em>$1</em>");
}

function formatSaudiValue(val) {
    if (val === null || val === undefined || String(val).trim() === "") return "غير متوفرة";
    const num = Number(val);
    if (isNaN(num)) return escapeHtml(String(val));
    if (Number.isInteger(num)) return String(num);
    const abs = Math.abs(num);
    if (abs >= 100) return num.toFixed(1);
    if (abs >= 10) return num.toFixed(2);
    return num.toFixed(3);
}

function renderInfoButtonHtml(code, name = "") {
    if (!code) return "";
    const activeMap = indicatorInfoCache[currentInfoYear || latestYear] || {};
    const info = activeMap[code];
    const rawName = name || (info ? info.name : "") || code;
    const cleanName = sanitizeIndicatorName(rawName);
    return `<button type="button" class="gii-info-btn" data-info-code="${escapeHtml(code)}" aria-label="عن ${escapeHtml(cleanName)}" title="عن ${escapeHtml(cleanName)}"><svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="10"></circle><line x1="12" y1="16" x2="12" y2="12"></line><line x1="12" y1="8" x2="12.01" y2="8"></line></svg></button>`;
}

function toggleDescExpand(btn) {
    if (!btn) return;
    const descEl = btn.previousElementSibling;
    if (!descEl) return;
    const isExpanded = descEl.classList.contains("expanded");
    if (isExpanded) {
        descEl.classList.remove("expanded");
        descEl.classList.add("clamp-3");
        btn.textContent = "عرض المزيد";
    } else {
        descEl.classList.remove("clamp-3");
        descEl.classList.add("expanded");
        btn.textContent = "عرض أقل";
    }
}

function cleanAdvisorMarkdown(text) {
    if (!text) return "";
    return text
        .replace(/\\frac\{([^}]+)\}\{([^}]+)\}/g, '($1 / $2)')
        .replace(/\\text\{([^}]+)\}/g, '$1')
        .replace(/\$\$([^$]+)\$\$/g, '$1')
        .replace(/\$([^$]+)\$/g, '$1')
        .replace(/\\cdot/g, '×')
        .replace(/\\times/g, '×')
        .replace(/\\approx/g, '≈')
        .replace(/\\le/g, '≤')
        .replace(/\\ge/g, '≥');
}

async function openIndicatorInfoPopover(code, triggerEl = null) {
    let activeMap = indicatorInfoCache[currentInfoYear || latestYear] || {};
    let info = activeMap[code];
    if (!info) {
        try {
            const yr = currentInfoYear || latestYear;
            const res = await fetch(`/api/indicator-info/${encodeURIComponent(code)}?target=${yr}`);
            if (res.ok) {
                info = await res.json();
                if (!indicatorInfoCache[yr]) indicatorInfoCache[yr] = {};
                indicatorInfoCache[yr][code] = info;
            }
        } catch (e) {
            console.warn("Failed to fetch info for", code, e);
        }
    }
    if (!info) return; // Silent hide if not found

    lastFocusedElementBeforePopover = triggerEl || document.activeElement;

    const modal = document.getElementById("gii-info-popover-modal");
    const titleEl = document.getElementById("gii-popover-code-name");
    const badgesEl = document.getElementById("gii-popover-badges");
    const contentEl = document.getElementById("gii-popover-content");
    if (!modal || !titleEl || !badgesEl || !contentEl) return;

    const cleanName = sanitizeIndicatorName(info.name || code);
    const levelLabel = getLevelArabicLabel(info.level, info.code);

    // 1. Badges: Level badge + Code tag
    badgesEl.innerHTML = `
        <span class="gii-info-badge-level">${escapeHtml(levelLabel)}</span>
        <span class="gii-info-code-tag">${escapeHtml(info.code)}</span>
    `;

    // Header Title: Clean Name
    titleEl.innerHTML = `<span>${escapeHtml(cleanName)}</span>`;

    // 2. "وش يقيس" -> description_ar, falling back to description if empty
    let html = "";
    const hasDescAr = !!(info.description_ar && info.description_ar.trim());
    if (hasDescAr) {
        html += `
            <div class="gii-info-section">
                <div class="gii-info-section-header">
                    <span class="gii-info-dot dot-blue"></span>
                    <h5 class="gii-info-section-title">وش يقيس</h5>
                </div>
                <div class="gii-info-card-box">
                    <p class="gii-info-text-ar">${escapeHtml(info.description_ar)}</p>
                </div>
            </div>
        `;
    } else if (info.description && info.description.trim()) {
        const enWords = info.description.trim().split(/\s+/).length;
        const needsClamp = enWords > 35;
        html += `
            <div class="gii-info-section">
                <div class="gii-info-section-header">
                    <span class="gii-info-dot dot-blue"></span>
                    <h5 class="gii-info-section-title">وش يقيس</h5>
                </div>
                <div class="gii-info-card-box">
                    <div class="info-desc-en ${needsClamp ? 'clamp-3' : ''}">${renderMarkdownItalics(info.description)}</div>
                    ${needsClamp ? `<button type="button" class="info-toggle-expand">عرض المزيد</button>` : ''}
                </div>
            </div>
        `;
    }

    // 3. "كيف يُحسب" -> how_calculated_ar
    const howCalc = info.how_calculated_ar || info.how_calculated_en;
    if (howCalc && howCalc.trim()) {
        const formattedCalc = escapeHtml(howCalc).replace(/«([^»]+)»/g, '<span class="inline-token-term" dir="ltr">«$1»</span>');
        html += `
            <div class="gii-info-section">
                <div class="gii-info-section-header">
                    <span class="gii-info-dot dot-purple"></span>
                    <h5 class="gii-info-section-title">كيف يُحسب</h5>
                </div>
                <div class="gii-info-card-box">
                    <p class="gii-info-text-ar">${formattedCalc}</p>
                </div>
            </div>
        `;
    }

    // 4. "المصدر" -> source as PLAIN TEXT
    const srcText = info.source || "Source not recorded";
    const editionText = info.gii_edition || "";
    html += `
        <div class="gii-info-section">
            <div class="gii-info-section-header">
                <span class="gii-info-dot dot-slate"></span>
                <h5 class="gii-info-section-title">المصدر</h5>
            </div>
            <div class="info-source-wrap" dir="ltr">
                <div class="info-source-icon">
                    <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20"></path><path d="M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z"></path></svg>
                </div>
                <div class="info-source-text-block">
                    <div class="info-source-primary">${escapeHtml(srcText)}</div>
                    ${editionText ? `<div class="info-source-edition">${escapeHtml(editionText)}</div>` : ''}
                </div>
            </div>
        </div>
    `;

    // 5. Weight note only (when weight_in_parent is 0.5)
    const isHalfWeight = Number(info.weight_in_parent) === 0.5;
    if (isHalfWeight) {
        html += `
            <div class="gii-info-section gii-info-section-weight">
                <div class="info-weight-note">
                    <span class="info-weight-badge">نصف وزن</span>
                    <span>يحمل هذا المؤشر نصف وزن داخل ركيزته الفرعية (الوزن: 0.5)</span>
                </div>
            </div>
        `;
    }

    // 6. Normalization note
    html += `
        <div class="gii-info-footer-note">
            <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" style="vertical-align: -2px; margin-left: 5px;"><circle cx="12" cy="12" r="10"></circle><line x1="12" y1="16" x2="12" y2="12"></line><line x1="12" y1="8" x2="12.01" y2="8"></line></svg>
            كل مؤشر يتحوّل إلى درجة من 100 بمقارنة الدولة بأعلى وأدنى دولة في نسخة تلك السنة.
        </div>
    `;

    // 7. Advisor Chat Assistant Section (المستشار)
    html += `
        <div class="advisor-chat-section gii-advisor-section">
            <div class="gii-advisor-header">
                <div class="gii-advisor-title-box">
                    <span class="gii-advisor-sparkle">✦</span>
                    <span class="gii-advisor-title-text">المستشار</span>
                </div>
                <span class="gii-advisor-tag">مساعد تحليلي</span>
            </div>
            <div id="advisor-chat-output" class="advisor-chat-output">
                <div class="advisor-placeholder">اطرح أي سؤال حول المؤشر ليقوم المستشار بتحليل أبعاده ومنهجيته بدقة.</div>
            </div>
            <div class="advisor-chat-input-wrap">
                <input type="text" id="advisor-chat-input" placeholder="اسأل المستشار عن تفاصيل أو منهجية هذا المؤشر...">
                <button type="button" class="advisor-chat-send" aria-label="إرسال">
                    <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                        <line x1="22" y1="2" x2="11" y2="13"></line>
                        <polygon points="22 2 15 22 11 13 2 9 22 2"></polygon>
                    </svg>
                </button>
            </div>
        </div>
    `;

    contentEl.innerHTML = html;
    contentEl.querySelector(".info-toggle-expand")?.addEventListener("click", (e) => toggleDescExpand(e.currentTarget));
    contentEl.querySelector(".advisor-chat-send").addEventListener("click", () => sendAdvisorChatMessage(info.code));
    contentEl.querySelector("#advisor-chat-input").addEventListener("keydown", (e) => {
        if (e.key === "Enter") {
            e.preventDefault();
            sendAdvisorChatMessage(info.code);
        }
    });
    modal.style.display = "flex";
    requestAnimationFrame(() => {
        modal.classList.add("is-open");
        const closeBtn = document.getElementById("gii-info-close-btn");
        if (closeBtn) closeBtn.focus();
    });

    setupPopoverFocusTrap(modal);
}

function closeIndicatorInfoPopover() {
    const modal = document.getElementById("gii-info-popover-modal");
    if (!modal) return;
    modal.classList.remove("is-open");
    setTimeout(() => {
        modal.style.display = "none";
        if (lastFocusedElementBeforePopover && typeof lastFocusedElementBeforePopover.focus === "function") {
            lastFocusedElementBeforePopover.focus();
        }
    }, 220);
}

function setupPopoverFocusTrap(modal) {
    const focusableSelectors = 'button, [href], input, select, textarea, [tabindex]:not([tabindex="-1"])';
    modal.onkeydown = (e) => {
        if (e.key === "Escape") {
            e.preventDefault();
            closeIndicatorInfoPopover();
            return;
        }
        if (e.key === "Tab") {
            const focusables = Array.from(modal.querySelectorAll(focusableSelectors)).filter(el => !el.disabled && el.offsetParent !== null);
            if (focusables.length === 0) return;
            const firstEl = focusables[0];
            const lastEl = focusables[focusables.length - 1];
            if (e.shiftKey) {
                if (document.activeElement === firstEl) {
                    e.preventDefault();
                    lastEl.focus();
                }
            } else {
                if (document.activeElement === lastEl) {
                    e.preventDefault();
                    firstEl.focus();
                }
            }
        }
    };
}

async function sendAdvisorChatMessage(code) {
    const input = document.getElementById("advisor-chat-input");
    const output = document.getElementById("advisor-chat-output");
    if (!input || !output) return;

    const question = input.value.trim();
    if (!question) return;

    // Show user message
    input.value = "";
    output.innerHTML = `
        <div class="advisor-msg user-msg">
            <div class="msg-bubble">${escapeHtml(question)}</div>
        </div>
        <div class="advisor-msg reply-msg loading-msg">
            <div class="msg-bubble">
                <span class="typing-dot"></span><span class="typing-dot"></span><span class="typing-dot"></span>
            </div>
        </div>
    `;
    output.scrollTop = output.scrollHeight;

    try {
        const res = await fetch(`/api/indicator/explain`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                indicator_code: code,
                year: currentInfoYear || latestYear,
                question: question
            })
        });

        const data = await res.json().catch(() => ({}));

        // Remove loading
        const loadingEl = output.querySelector('.loading-msg');
        if (loadingEl) loadingEl.remove();

        if (!res.ok || !data.answer) {
            throw new Error(data.error || 'تعذّر جلب الشرح، حاول مرة أخرى.');
        }

        const cleanedAnswer = cleanAdvisorMarkdown(data.answer);
        const mdHtml = marked.parse(cleanedAnswer);
        const sourceLabel = `<div class="gii-advisor-source-indicator is-db">
                 <span class="source-icon">🗄️</span> إجابة مباشرة من قاعدة بيانات المنصة (قواعد ثابتة على بيانات توضيحية)
               </div>`;

        output.innerHTML += `
            <div class="advisor-msg reply-msg">
                <div class="msg-bubble markdown-body" dir="rtl">
                    ${mdHtml}
                    ${sourceLabel}
                </div>
            </div>
        `;
    } catch (err) {
        const loadingEl = output.querySelector('.loading-msg');
        if (loadingEl) loadingEl.remove();
        output.innerHTML += `
            <div class="advisor-msg error-msg">
                <div class="msg-bubble">${escapeHtml(err.message || 'تعذّر جلب الشرح، حاول مرة أخرى.')}</div>
            </div>
        `;
    }
    output.scrollTop = output.scrollHeight;
}

function setupIndicatorInfoPopoverEvents() {
    const modal = document.getElementById("gii-info-popover-modal");
    const closeBtn = document.getElementById("gii-info-close-btn");
    if (closeBtn) {
        closeBtn.onclick = (e) => {
            e.stopPropagation();
            closeIndicatorInfoPopover();
        };
    }
    if (modal) {
        modal.onclick = (e) => {
            if (e.target === modal) {
                closeIndicatorInfoPopover();
            }
        };
    }

    document.addEventListener("click", (e) => {
        const btn = e.target.closest(".gii-info-btn");
        if (btn) {
            e.stopPropagation();
            e.preventDefault();
            const code = btn.getAttribute("data-info-code");
            if (code) {
                openIndicatorInfoPopover(code, btn);
            }
        }
    });

    document.addEventListener("keydown", (e) => {
        if (e.key === "Escape") {
            const m = document.getElementById("gii-info-popover-modal");
            if (m && m.classList.contains("is-open")) {
                closeIndicatorInfoPopover();
            }
        }
    });
}
