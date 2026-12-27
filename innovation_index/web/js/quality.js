// The data quality dialog.

// ─── Data Quality & Integrity Audit Modal ──────────────────────────────────
async function openDataQualityModal() {
    const modal = document.getElementById("data-quality-modal");
    const body = document.getElementById("data-quality-modal-body");
    if (!modal || !body) return;
    modal.style.display = "flex";
    body.innerHTML = `
        <div class="apple-rag-spinner-card" style="display:flex; justify-content:center; padding:40px 0;">
            <div class="apple-rag-spinner"></div>
            <p class="rag-spinner-text" style="margin-top:14px; font-weight:600;">جاري تدقيق جودة البيانات والمطابقة عبر المعرّفات الموحدة (Canonical ID)...</p>
        </div>
    `;
    try {
        const res = await fetch(`/api/data-quality?t=${Date.now()}`);
        if (!res.ok) throw new Error("Audit request failed");
        const data = await res.json();
        renderDataQualityReport(data, body);
    } catch (err) {
        body.innerHTML = `<div style="color:#EF4444;text-align:center;padding:30px;font-weight:600;">فشل تحميل تقرير جودة البيانات: ${escapeHtml(err.message)}</div>`;
    }
}

function closeDataQualityModal() {
    const modal = document.getElementById("data-quality-modal");
    if (modal) modal.style.display = "none";
}

function renderDataQualityReport(data, container) {
    const sum = data.summary || {};
    let html = "";

    if (data.mass_mint_detected) {
        html += `
            <div class="alert-box alert-error" style="display: flex; background: #FEF2F2; border-right: 4px solid #EF4444; color: #991B1B; padding: 14px 18px; border-radius: 8px; margin-bottom: 20px;">
                <span class="alert-icon" style="font-size: 24px; margin-left: 12px;">🚨</span>
                <div class="alert-content">
                    <b style="font-size: 15px; font-weight: 700;">تحذير جودة الاستيراد (Mass-Mint Detected)</b>
                    <p style="font-size: 13px; margin-top: 4px; color: #7F1D1D;">
                        تم اكتشاف توليد معرّفات مستقلة (Minting) لأكثر من 20% من مؤشرات إصدار ${data.mass_mint_edition || ''} (${Math.round((data.minted_share || 0) * 100)}%). يشير ذلك إلى احتمال وجود خلل في مطابقة الهوية الموحدة للمؤشرات.
                    </p>
                </div>
            </div>
        `;
    }

    html += `
        <div class="dq-summary-grid">
            <div class="dq-stat-card info">
                <div class="dq-stat-title">إجمالي المؤشرات الموحدة (Canonical IDs)</div>
                <div class="dq-stat-val">${sum.total_canonical_ids || 0}</div>
            </div>
            <div class="dq-stat-card warning">
                <div class="dq-stat-title">تدوير الخانات (Slot Reuses)</div>
                <div class="dq-stat-val">${sum.slot_reuses_count || 0}</div>
            </div>
            <div class="dq-stat-card success">
                <div class="dq-stat-title">صفوف غير محسومة (Unresolved)</div>
                <div class="dq-stat-val">${sum.unresolved_rows_count || 0}</div>
            </div>
            <div class="dq-stat-card success">
                <div class="dq-stat-title">ازدواج في نفس الإصدار</div>
                <div class="dq-stat-val">${sum.duplicate_canonical_count || 0}</div>
            </div>
        </div>
    `;

    // Slot reuses table
    if (data.slot_reuses && data.slot_reuses.length) {
        html += `
            <div class="dq-section-title"><span>♻️</span><span>حالات إعادة تدوير الخانات (Slot Reuses Across Editions)</span></div>
            <div class="dq-table-wrap">
                <table class="dq-table">
                    <thead>
                        <tr>
                            <th>الخانة (NUM)</th>
                            <th>الإصدار السابق والشاغل</th>
                            <th>الإصدار اللاحق والشاغل</th>
                            <th>حالة الفصل</th>
                        </tr>
                    </thead>
                    <tbody>
                        ${data.slot_reuses.map(sr => `
                            <tr>
                                <td><strong>${escapeHtml(sr.code)}</strong></td>
                                <td>${sr.previous_year}: <strong>${escapeHtml(sr.previous_name)}</strong><br><small style="color:#64748B;">${escapeHtml(sr.previous_canonical_id)}</small></td>
                                <td>${sr.current_year}: <strong>${escapeHtml(sr.current_name)}</strong><br><small style="color:#64748B;">${escapeHtml(sr.current_canonical_id)}</small></td>
                                <td><span class="dq-badge dq-badge-reuse">فصل كامل (سلسلة مستقلة)</span></td>
                            </tr>
                        `).join('')}
                    </tbody>
                </table>
            </div>
        `;
    }

    // Unresolved Rows
    if (data.unresolved_rows && data.unresolved_rows.length) {
        html += `
            <div class="dq-section-title"><span>⚠️</span><span>صفوف غير محسومة تم توليد معرّف مستقل لها (Fail-Safe Minted)</span></div>
            <div class="dq-table-wrap">
                <table class="dq-table">
                    <thead>
                        <tr>
                            <th>الإصدار</th>
                            <th>الرمز</th>
                            <th>المسمى المنشور</th>
                            <th>المصدر</th>
                            <th>المعرف المولد</th>
                        </tr>
                    </thead>
                    <tbody>
                        ${data.unresolved_rows.map(ur => `
                            <tr>
                                <td>${ur.edition}</td>
                                <td>${escapeHtml(ur.code)}</td>
                                <td>${escapeHtml(ur.name)}</td>
                                <td>${escapeHtml(ur.source || '—')}</td>
                                <td><span class="dq-badge dq-badge-minted">${escapeHtml(ur.minted_id)}</span></td>
                            </tr>
                        `).join('')}
                    </tbody>
                </table>
            </div>
        `;
    }

    // Duplicates
    if (data.duplicate_canonical_in_edition && data.duplicate_canonical_in_edition.length) {
        html += `
            <div class="dq-section-title"><span>⚠️</span><span>تكرار المعرف الموحد في نفس الإصدار</span></div>
            <div class="dq-table-wrap">
                <table class="dq-table">
                    <thead>
                        <tr>
                            <th>الإصدار</th>
                            <th>المعرف الموحد</th>
                            <th>الرموز المتطابقة</th>
                        </tr>
                    </thead>
                    <tbody>
                        ${data.duplicate_canonical_in_edition.map(dup => `
                            <tr>
                                <td>${dup.year}</td>
                                <td>${escapeHtml(dup.canonical_id)}</td>
                                <td>${escapeHtml(dup.codes.join(', '))}</td>
                            </tr>
                        `).join('')}
                    </tbody>
                </table>
            </div>
        `;
    }

    container.innerHTML = html;
}

function setupDataQualityModal() {
    const modal = document.getElementById("data-quality-modal");
    document.getElementById("btn-data-quality")?.addEventListener("click", openDataQualityModal);
    document.getElementById("dq-modal-close")?.addEventListener("click", closeDataQualityModal);
    modal?.addEventListener("click", (e) => {
        if (e.target === modal) closeDataQualityModal();
    });
}
