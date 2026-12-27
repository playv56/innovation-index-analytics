// The report console: editions, comparison, upload, delete and reset.

/**
 * 3. Single-Source Institutional Analysis Engine
 */
async function initAnalysisConsole() {
    try {
        const res = await fetch(`/api/status?t=${Date.now()}`, { cache: "no-store" });
        if (res.ok) {
            let status = null;
            try {
                status = await res.json();
            } catch (parseErr) {
                console.warn("Status endpoint did not return JSON:", parseErr);
            }

            if (status) {
                renderStatusCard(status);
            }
        }
    } catch (err) {
        console.error("Status check failed:", err);
    }
}

function renderStatusCard(status) {
    if (!status) return;

    const filenameEl = document.getElementById("status-filename");
    if (filenameEl && status.file_name) filenameEl.textContent = status.file_name;

    const basisEl = document.getElementById("status-comparison-basis");
    if (basisEl) basisEl.textContent = status.comparison_basis || "--";

    // Mass mint banner
    const mmBanner = document.getElementById("mass-mint-banner");
    const mmMsg = document.getElementById("mass-mint-message");
    if (mmBanner && mmMsg) {
        if (status.mass_mint_detected) {
            mmMsg.textContent = `تم توليد معرّفات جديدة لأكثر من 20% من مؤشرات إصدار ${status.mass_mint_edition || ''} (${Math.round((status.minted_share || 0) * 100)}%). يرجى فحص جودة المطابقة.`;
            mmBanner.style.display = "flex";
        } else {
            mmBanner.style.display = "none";
        }
    }

    // Render years found chips
    const foundChipsEl = document.getElementById("years-found-chips");
    if (foundChipsEl) {
        if (status.years_found && status.years_found.length) {
            foundChipsEl.innerHTML = status.years_found.map(y => `
                <span class="chip ${y === status.active_year ? 'chip-success' : 'chip-neutral'}" data-year="${y}">
                    <span>GII ${y}</span>
                    <button type="button" class="chip-del-btn" title="Delete edition GII ${y}" aria-label="Delete GII ${y}">×</button>
                </span>
            `).join("");
            foundChipsEl.querySelectorAll(".chip-del-btn").forEach(btn => {
                btn.addEventListener("click", (e) => confirmDeleteEdition(btn.closest(".chip").dataset.year, e));
            });
        } else {
            foundChipsEl.innerHTML = `<span class="chip chip-neutral">None yet</span>`;
        }
    }

    // Render missing years chips
    const missingBox = document.getElementById("meta-missing-box");
    const missingChipsEl = document.getElementById("years-missing-chips");
    if (missingBox && missingChipsEl) {
        if (status.years_missing && status.years_missing.length) {
            missingBox.style.display = "flex";
            missingChipsEl.innerHTML = status.years_missing.map(y => `<span class="chip chip-warning">⚠️ ${y} Absent</span>`).join("");
        } else {
            missingBox.style.display = "none";
        }
    }

    // Populate Dynamic Year Comparison Dropdowns
    const selectorBox = document.getElementById("comparison-selector-box");
    const selectTarget = document.getElementById("select-target-year");
    const selectBase = document.getElementById("select-base-year");
    const btnCompare = document.getElementById("btn-apply-comparison");

    if (selectorBox && selectTarget && selectBase && status.years_found && status.years_found.length) {
        selectorBox.style.display = "block";
        const sortedDesc = [...status.years_found].sort((a, b) => b - a);

        const urlParams = new URLSearchParams(window.location.search);
        const qTarget = urlParams.get("target");
        const qBase = urlParams.get("base");

        const currentTarget = (qTarget && sortedDesc.includes(Number(qTarget))) ? Number(qTarget) : (status.active_year || latestYear || sortedDesc[0]);
        const currentBase = (qBase && sortedDesc.includes(Number(qBase))) ? Number(qBase) : sortedDesc.find(y => y < currentTarget);

        latestYear = currentTarget;
        previousYear = currentBase && currentBase < currentTarget ? currentBase : null;

        // Populate Target Options
        selectTarget.innerHTML = sortedDesc.map(y => `<option value="${y}" ${y === currentTarget ? 'selected' : ''}>GII ${y}</option>`).join("");

        // Function to update Base Options
        function updateBaseOptions(selectedTgt) {
            const tgt = Number(selectedTgt);
            // A baseline is always an earlier edition
            const earlier = sortedDesc.filter(y => y < tgt);
            selectBase.innerHTML = earlier.length
                ? earlier.map(y => `<option value="${y}">GII ${y}</option>`).join("")
                : `<option value="">None</option>`;
        }

        updateBaseOptions(currentTarget);
        if (currentBase && selectBase.querySelector(`option[value="${currentBase}"]`)) {
            selectBase.value = String(currentBase);
        }

        // Target change only updates the baseline options (does not auto-reveal until Compare is clicked)
        selectTarget.onchange = () => {
            updateBaseOptions(selectTarget.value);
        };

        // Execute comparison when clicking Compare button
        if (btnCompare) {
            btnCompare.onclick = async () => {
                const t = Number(selectTarget.value);
                const b = Number(selectBase.value) || null;

                btnCompare.disabled = true;
                const oldText = btnCompare.textContent;
                btnCompare.textContent = "Loading...";

                try {
                    await loadDashboardData(t, b);

                    revealDashboard();
                    document.getElementById("sec-overview")?.scrollIntoView({ behavior: "smooth" });

                    showToast(`Comparison loaded: GII ${t}${b ? ` vs GII ${b}` : ""}`);
                } catch (e) {
                    console.error("Comparison load error:", e);
                    showToast(`Error loading comparison: ${e.message}`);
                } finally {
                    btnCompare.disabled = false;
                    btnCompare.textContent = oldText;
                }
            };
        }
    }
}

function revealDashboard() {
    for (const [id, display] of [["sec-overview", "block"], ["sec-indicators", "block"], ["btn-view-dashboard", "inline-flex"]]) {
        const el = document.getElementById(id);
        if (el) el.style.display = display;
    }
}

// The dashboard stays hidden until a comparison is chosen. A link to one of its sections loads
// the selected editions first.
async function openDashboardSection(id) {
    const section = document.getElementById(id);
    if (section.style.display === "none") {
        revealDashboard();
        section.scrollIntoView({ behavior: "smooth" });
        await loadDashboardData(latestYear, previousYear);
    }
    section.scrollIntoView({ behavior: "smooth" });
}

/**
 * 4. Modal Controls
 */
function setupModalEvents() {
    const modal = document.getElementById("benchmark-modal");
    const closeBtn = document.getElementById("modal-close");
    if (!modal || !closeBtn) return;

    closeBtn.addEventListener("click", () => {
        modal.style.display = "none";
    });

    modal.addEventListener("click", (e) => {
        if (e.target === modal) {
            modal.style.display = "none";
        }
    });

    document.addEventListener("keydown", (e) => {
        const infoOpen = document.getElementById("gii-info-popover-modal")?.classList.contains("is-open");
        if (e.key !== "Escape" || infoOpen) return;
        modal.style.display = "none";
        closeDataQualityModal();
    });
}


function setupReseedButton() {
    const reseedBtn = document.getElementById("btn-reseed-demo");
    if (reseedBtn) {
        reseedBtn.addEventListener("click", async () => {
            if (!confirm("Restore the demo editions? Uploaded editions will be removed.")) return;
            reseedBtn.disabled = true;
            showToast("Resetting platform database...");
            try {
                const res = await fetch("/api/reset", { method: "POST" });
                if (!res.ok) throw new Error((await res.json()).error);
                window.location.assign(window.location.pathname);
            } catch (err) {
                showToast(`Reset failed: ${err.message}`);
                reseedBtn.disabled = false;
            }
        });
    }
}

function showToast(message) {
    const toast = document.getElementById("toast-notification");
    const msg = document.getElementById("toast-message");
    if (!toast || !msg) return;
    msg.textContent = message;
    toast.classList.add("show");

    clearTimeout(showToast.timer);
    showToast.timer = setTimeout(() => {
        toast.classList.remove("show");
    }, 3000);
}

function updateFileName() {
    const fileInput = document.getElementById('workbookInput');
    const fileNameDisplay = document.getElementById('fileNameDisplay');
    const uploadBtn = document.getElementById('uploadBtn');
    document.getElementById('uploadStatus').innerText = "";

    if (fileInput.files.length > 0) {
        fileNameDisplay.innerText = fileInput.files[0].name;
        uploadBtn.disabled = false;
        uploadBtn.style.display = "inline-flex";
    } else {
        fileNameDisplay.innerText = "Choose WIPO File";
        uploadBtn.disabled = true;
        uploadBtn.style.display = "none";
    }
}

function setupUpload() {
    document.getElementById('workbookInput')?.addEventListener('change', updateFileName);
    document.getElementById('uploadBtn')?.addEventListener('click', () => uploadWorkbook());
}

async function uploadWorkbook(replaceAll = false) {
    const fileInput = document.getElementById('workbookInput');
    const statusText = document.getElementById('uploadStatus');
    const uploadBtn = document.getElementById('uploadBtn');
    const spinner = document.getElementById('run-spinner');
    const btnText = document.getElementById('uploadBtnText');

    if (fileInput.files.length === 0) {
        statusText.innerText = "Please select a file first!";
        statusText.style.color = "#F87171"; // Red
        return;
    }

    const formData = new FormData();
    formData.append("file", fileInput.files[0]);
    if (replaceAll) formData.append("replace_all", "yes");

    statusText.innerText = "Parsing GII data and updating database... please wait.";
    statusText.style.color = "#60A5FA"; // Blue
    uploadBtn.disabled = true;
    spinner.style.display = "inline-block";
    btnText.innerText = "Appending...";

    try {
        const response = await fetch(`/api/upload`, {
            method: 'POST',
            body: formData
        });

        const result = await response.json();
        if (response.ok) {
            statusText.innerText = "Success: " + result.message;
            statusText.style.color = "#34D399"; // Green

            // Reload the page to fetch the newly ingested data
            setTimeout(() => {
                window.location.reload();
            }, 1500);
        } else if (result.needs_confirmation && confirm(`${result.error}\n\nReplace all stored editions with this file?`)) {
            await uploadWorkbook(true);
        } else {
            statusText.innerText = "Error: " + result.error;
            statusText.style.color = "#F87171"; // Red
            uploadBtn.disabled = false;
            spinner.style.display = "none";
            btnText.innerText = "Upload & Append";
        }
    } catch (error) {
        console.error("Upload error:", error);
        statusText.innerText = "Network error occurred.";
        statusText.style.color = "#F87171"; // Red
        uploadBtn.disabled = false;
        spinner.style.display = "none";
        btnText.innerText = "Upload & Append";
    }
}

async function confirmDeleteEdition(year, event) {
    if (event) {
        event.stopPropagation();
        event.preventDefault();
    }
    const msg = `Are you sure you want to delete GII ${year}?\n\nThis will remove all observations for ${year} from the database. Reset brings the demo editions back.`;
    if (!confirm(msg)) {
        return;
    }

    showToast(`Deleting GII ${year}...`);
    try {
        const res = await fetch(`/api/editions/${year}`, {
            method: "DELETE"
        });
        const data = await res.json();
        if (!res.ok) {
            throw new Error(data.error || `Failed to delete GII ${year}`);
        }
        showToast(`GII ${year} deleted successfully!`);
        setTimeout(() => {
            window.location.reload();
        }, 800);
    } catch (err) {
        console.error("Error deleting edition:", err);
        alert(`Error deleting edition: ${err.message}`);
    }
}
