// Start-up.

document.addEventListener("DOMContentLoaded", () => {
    initApp();
});

function initApp() {
    // Read target and base from URL query parameters if present
    const urlParams = new URLSearchParams(window.location.search);
    const qTarget = urlParams.get("target");
    const qBase = urlParams.get("base");
    if (qTarget && !isNaN(Number(qTarget))) latestYear = Number(qTarget);
    if (qBase && !isNaN(Number(qBase))) previousYear = Number(qBase);

    initAnalysisConsole();
    setupPillarsEventDelegation();
    setupModalEvents();
    setupChartTypeSwitch();
    setupSectionNav();
    setupHeroActions();
    setupSearch();
    setupExecutiveReportEvents();
    setupReseedButton();
    setupUpload();
    document.querySelector(".scroll-top-btn")?.addEventListener("click", () => window.scrollTo({ top: 0, behavior: "smooth" }));
    setupDataQualityModal();
    setupIndicatorInfoPopoverEvents();
}
