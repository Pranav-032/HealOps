/* ============================================================
   HEALOPS // CONTROL PORTAL
   Frontend State Engine
   ============================================================ */

"use strict";


/* ============================================================
   CONFIGURATION
   ============================================================ */

const CONFIG = {
    API_BASE: "http://localhost:8000",
    API_PREFIX: "/api/v1",

    POLL_INTERVAL: 2000,
    REQUEST_TIMEOUT: 5000,
    ACTION_TIMEOUT: 30000,

    ENDPOINTS: {
        health: "/health",
        alerts: "/api/v1/alerts/",
        executionHistory: "/api/v1/execution/history",
        approve: "/api/v1/execution/approve",
        execute: "/api/v1/execute"
    }
};


/* ============================================================
   APPLICATION STATE
   ============================================================ */

const state = {
    alerts: [],
    history: [],

    gatewayOnline: false,

    loadingAlerts: true,
    loadingHistory: true,

    lastAlertsSignature: "",
    lastHistorySignature: "",

    lastSync: null,

    polling: false,
    pollTimer: null,

    actionInProgress: new Set(),

    previousGatewayState: null
};


/* ============================================================
   DOM CACHE
   ============================================================ */

const DOM = {};


/* ============================================================
   INITIALIZATION
   ============================================================ */

document.addEventListener("DOMContentLoaded", () => {
    cacheDOM();
    bindEvents();
    startClock();
    startPolling();
});


/* ============================================================
   DOM CACHE
   ============================================================ */

function cacheDOM() {

    DOM.systemClock =
        document.getElementById("system-clock");

    DOM.gatewayStatusDot =
        document.getElementById("gateway-status-dot");

    DOM.gatewayStatusText =
        document.getElementById("gateway-status-text");

    DOM.gatewayMiniDot =
        document.getElementById("gateway-mini-dot");

    DOM.gatewayMiniStatus =
        document.getElementById("gateway-mini-status");

    DOM.metricActiveAlerts =
        document.getElementById("metric-active-alerts");

    DOM.metricPendingApprovals =
        document.getElementById("metric-pending-approvals");

    DOM.metricTotalExecutions =
        document.getElementById("metric-total-executions");

    DOM.metricGateway =
        document.getElementById("metric-gateway");

    DOM.refreshButton =
        document.getElementById("refresh-button");

    DOM.alertsLoading =
        document.getElementById("alerts-loading");

    DOM.alertsEmpty =
        document.getElementById("alerts-empty");

    DOM.incidentsContainer =
        document.getElementById("incidents-container");

    DOM.executionHistoryBody =
        document.getElementById("execution-history-body");

    DOM.toastContainer =
        document.getElementById("toast-container");

    DOM.lastUpdated =
        document.getElementById("last-updated");

    DOM.modalBackdrop =
        document.getElementById("modal-backdrop");

    DOM.modal =
        document.getElementById("modal");

    DOM.modalClose =
        document.getElementById("modal-close");

    DOM.modalBody =
        document.getElementById("modal-body");

    DOM.modalActions =
        document.getElementById("modal-actions");
}


/* ============================================================
   EVENT BINDINGS
   ============================================================ */

function bindEvents() {

    if (DOM.refreshButton) {
        DOM.refreshButton.addEventListener(
            "click",
            () => {
                manualRefresh();
            }
        );
    }

    if (DOM.modalClose) {
        DOM.modalClose.addEventListener(
            "click",
            closeModal
        );
    }

    if (DOM.modalBackdrop) {
        DOM.modalBackdrop.addEventListener(
            "click",
            (event) => {
                if (
                    event.target === DOM.modalBackdrop
                ) {
                    closeModal();
                }
            }
        );
    }

    document.addEventListener(
        "keydown",
        (event) => {

            if (event.key === "Escape") {
                closeModal();
            }

            if (
                event.key === "r" &&
                !event.ctrlKey &&
                !event.metaKey &&
                !isTypingTarget(event.target)
            ) {
                manualRefresh();
            }
        }
    );
}


/* ============================================================
   CLOCK
   ============================================================ */

function startClock() {

    updateClock();

    setInterval(
        updateClock,
        1000
    );
}


function updateClock() {

    if (!DOM.systemClock) {
        return;
    }

    const now = new Date();

    DOM.systemClock.textContent =
        now.toLocaleTimeString(
            "en-IN",
            {
                hour12: false,
                hour: "2-digit",
                minute: "2-digit",
                second: "2-digit"
            }
        );
}


/* ============================================================
   POLLING ENGINE
   ============================================================ */

function startPolling() {

    if (state.pollTimer) {
        clearInterval(state.pollTimer);
    }

    performPoll();

    state.pollTimer = setInterval(
        performPoll,
        CONFIG.POLL_INTERVAL
    );
}


async function performPoll() {

    if (state.polling) {
        return;
    }

    state.polling = true;

    try {

        const results = await Promise.allSettled([
            fetchGatewayHealth(),
            fetchAlerts(),
            fetchExecutionHistory()
        ]);

        state.lastSync = new Date();

        updateLastSync();

        /*
         * Promise rejection is intentionally handled here.
         * Individual API functions already update their own
         * loading / gateway state.
         */

        return results;

    } finally {

        state.polling = false;
    }
}


/* ============================================================
   MANUAL REFRESH
   ============================================================ */

async function manualRefresh() {

    if (!DOM.refreshButton) {
        return;
    }

    const originalHTML =
        DOM.refreshButton.innerHTML;

    DOM.refreshButton.disabled = true;

    DOM.refreshButton.innerHTML =
        `<span class="button-icon">↻</span> SYNCING`;

    try {

        await performPoll();

        showToast(
            "TELEMETRY SYNCHRONIZED",
            "Dashboard data refreshed successfully.",
            "success"
        );

    } finally {

        DOM.refreshButton.disabled = false;

        DOM.refreshButton.innerHTML =
            originalHTML;
    }
}


/* ============================================================
   HEALTH CHECK
   ============================================================ */

async function fetchGatewayHealth() {

    try {

        const response = await fetchWithTimeout(
            `${CONFIG.API_BASE}${CONFIG.ENDPOINTS.health}`,
            {
                method: "GET",
                cache: "no-store"
            },
            CONFIG.REQUEST_TIMEOUT
        );

        const online =
            response.ok;

        updateGatewayStatus(
            online
        );

        return online;

    } catch (error) {

        updateGatewayStatus(false);

        return false;
    }
}


/* ============================================================
   ACTIVE ALERTS
   ============================================================ */

async function fetchAlerts() {

    try {

        const response = await fetchWithTimeout(
            `${CONFIG.API_BASE}${CONFIG.ENDPOINTS.alerts}`,
            {
                method: "GET",
                cache: "no-store"
            },
            CONFIG.REQUEST_TIMEOUT
        );

        if (!response.ok) {
            throw new Error(
                `Alerts request failed: HTTP ${response.status}`
            );
        }

        const data =
            await response.json();

        const normalized =
            normalizeArray(data);

        const signature =
            stableSignature(normalized);

        state.loadingAlerts = false;

        /*
         * Smart DOM diffing:
         * only rebuild incident cards when
         * the actual API payload changes.
         */

        if (
            signature !==
            state.lastAlertsSignature
        ) {

            state.alerts =
                normalized;

            state.lastAlertsSignature =
                signature;

            renderAlerts();
            updateMetrics();
        }

        return normalized;

    } catch (error) {

        state.loadingAlerts = false;

        renderAlertsError(
            error
        );

        return [];
    }
}


/* ============================================================
   EXECUTION HISTORY
   ============================================================ */

async function fetchExecutionHistory() {

    try {

        const response = await fetchWithTimeout(
            `${CONFIG.API_BASE}${CONFIG.ENDPOINTS.executionHistory}`,
            {
                method: "GET",
                cache: "no-store"
            },
            CONFIG.REQUEST_TIMEOUT
        );

        if (!response.ok) {
            throw new Error(
                `Execution history request failed: HTTP ${response.status}`
            );
        }

        const data =
            await response.json();

        const normalized =
            normalizeArray(data);

        const signature =
            stableSignature(normalized);

        state.loadingHistory = false;

        if (
            signature !==
            state.lastHistorySignature
        ) {

            state.history =
                normalized;

            state.lastHistorySignature =
                signature;

            renderExecutionHistory();
            updateMetrics();
        }

        return normalized;

    } catch (error) {

        state.loadingHistory = false;

        renderHistoryError(
            error
        );

        return [];
    }
}


/* ============================================================
   GATEWAY STATUS
   ============================================================ */

function updateGatewayStatus(online) {

    const previous =
        state.gatewayOnline;

    state.gatewayOnline =
        Boolean(online);

    if (
        state.previousGatewayState !== null &&
        previous !== state.gatewayOnline
    ) {

        if (state.gatewayOnline) {

            showToast(
                "GATEWAY ONLINE",
                "API gateway connection restored.",
                "success"
            );

        } else {

            showToast(
                "GATEWAY OFFLINE",
                "Unable to reach FastAPI gateway.",
                "error"
            );
        }
    }

    state.previousGatewayState =
        state.gatewayOnline;

    if (DOM.gatewayStatusDot) {

        DOM.gatewayStatusDot.classList.toggle(
            "status-dot-online",
            state.gatewayOnline
        );

        DOM.gatewayStatusDot.classList.toggle(
            "status-dot-offline",
            !state.gatewayOnline
        );
    }

    if (DOM.gatewayStatusText) {

        DOM.gatewayStatusText.textContent =
            state.gatewayOnline
                ? "SYSTEM ONLINE"
                : "SYSTEM DEGRADED";

        DOM.gatewayStatusText.style.color =
            state.gatewayOnline
                ? "var(--neon-emerald)"
                : "var(--neon-crimson)";
    }

    if (DOM.gatewayMiniDot) {

        DOM.gatewayMiniDot.classList.toggle(
            "status-dot-online",
            state.gatewayOnline
        );

        DOM.gatewayMiniDot.classList.toggle(
            "status-dot-offline",
            !state.gatewayOnline
        );
    }

    if (DOM.gatewayMiniStatus) {

        DOM.gatewayMiniStatus.textContent =
            state.gatewayOnline
                ? "CONNECTED"
                : "OFFLINE";

        DOM.gatewayMiniStatus.classList.toggle(
            "emerald",
            state.gatewayOnline
        );

        DOM.gatewayMiniStatus.classList.toggle(
            "danger",
            !state.gatewayOnline
        );
    }

    if (DOM.metricGateway) {

        DOM.metricGateway.textContent =
            state.gatewayOnline
                ? "ONLINE"
                : "OFFLINE";

        DOM.metricGateway.classList.toggle(
            "metric-online",
            state.gatewayOnline
        );

        DOM.metricGateway.style.color =
            state.gatewayOnline
                ? "var(--neon-emerald)"
                : "var(--neon-crimson)";
    }
}


/* ============================================================
   METRICS
   ============================================================ */

function updateMetrics() {

    const activeAlerts =
        state.alerts.length;

    const pendingApprovals =
        state.alerts.filter(
            item => Boolean(
                getDiagnosis(item)
            )
        ).length;

    const totalExecutions =
        state.history.length;

    if (DOM.metricActiveAlerts) {
        animateMetricValue(
            DOM.metricActiveAlerts,
            activeAlerts
        );
    }

    if (DOM.metricPendingApprovals) {
        animateMetricValue(
            DOM.metricPendingApprovals,
            pendingApprovals
        );
    }

    if (DOM.metricTotalExecutions) {
        animateMetricValue(
            DOM.metricTotalExecutions,
            totalExecutions
        );
    }
}


/* ============================================================
   ALERT RENDERING
   ============================================================ */

function renderAlerts() {

    if (!DOM.alertsLoading ||
        !DOM.alertsEmpty ||
        !DOM.incidentsContainer) {
        return;
    }

    DOM.alertsLoading.classList.add(
        "hidden"
    );

    if (state.alerts.length === 0) {

        DOM.alertsEmpty.classList.remove(
            "hidden"
        );

        DOM.incidentsContainer.innerHTML =
            "";

        return;
    }

    DOM.alertsEmpty.classList.add(
        "hidden"
    );

    const fragment =
        document.createDocumentFragment();

    state.alerts.forEach(
        (item) => {

            const card =
                createIncidentCard(
                    item
                );

            fragment.appendChild(
                card
            );
        }
    );

    DOM.incidentsContainer.innerHTML =
        "";

    DOM.incidentsContainer.appendChild(
        fragment
    );
}


/* ============================================================
   INCIDENT CARD CREATION
   ============================================================ */

function createIncidentCard(item) {

    const alert =
        item?.alert || item || {};

    const diagnosis =
        getDiagnosis(item);

    const service =
        safeText(
            alert.service_name ||
            "unknown-service"
        );

    const alertType =
        safeText(
            alert.alert_type ||
            alert.alert_name ||
            "ALERT"
        );

    const severity =
        safeText(
            alert.severity ||
            "CRITICAL"
        );

    const status =
        safeText(
            alert.status ||
            "FIRING"
        ).toUpperCase();

    const alertId =
        safeText(
            alert.alert_id ??
            "—"
        );

    const isFiring =
        status === "FIRING";

    const card =
        document.createElement("article");

    card.className =
        `incident-card ${
            isFiring
                ? "firing"
                : "resolved"
        }`;

    card.dataset.alertId =
        String(alertId);

    card.innerHTML = `
        ${buildIncidentHeader({
            alertId,
            service,
            alertType,
            severity,
            status,
            isFiring
        })}

        <div class="incident-body">

            <div class="incident-grid">

                ${buildTelemetryPanel(alert)}

                ${buildLogPanel(alert)}

            </div>

            ${
                diagnosis
                    ? buildDiagnosticsPanel(
                        diagnosis,
                        alert
                    )
                    : buildProcessingPanel()
            }

        </div>
    `;

    attachIncidentActions(
        card,
        alert,
        diagnosis
    );

    return card;
}


/* ============================================================
   INCIDENT HEADER
   ============================================================ */

function buildIncidentHeader({
    alertId,
    service,
    alertType,
    severity,
    status,
    isFiring
}) {

    return `
        <div class="incident-header">

            <div class="incident-heading">

                <span
                    class="incident-status-dot ${
                        isFiring
                            ? "firing"
                            : "resolved"
                    }"
                ></span>

                <div class="incident-title">
                    INCIDENT #${escapeHTML(alertId)}
                    —
                    <span class="incident-service">
                        ${escapeHTML(service)}
                    </span>
                    —
                    ${escapeHTML(alertType)}
                </div>

            </div>

            <div class="incident-header-right">

                <span class="severity-badge">
                    ${escapeHTML(severity)}
                </span>

                <span
                    class="status-badge ${
                        isFiring
                            ? ""
                            : "resolved"
                    }"
                >
                    ${escapeHTML(status)}
                </span>

            </div>

        </div>
    `;
}


/* ============================================================
   TELEMETRY PANEL
   ============================================================ */

function buildTelemetryPanel(alert) {

    const metricName =
        alert.metric_name ??
        "N/A";

    const metricValue =
        alert.metric_value ??
        "N/A";

    const thresholdValue =
        alert.threshold_value ??
        "N/A";

    const severity =
        alert.severity ??
        "N/A";

    const timestamp =
        alert.timestamp ??
        "N/A";

    const targetFile =
        alert.target_file ??
        "N/A";

    return `
        <div class="info-panel">

            <div class="info-panel-title">
                // INCIDENT TELEMETRY
            </div>

            <div class="info-grid">

                ${buildInfoItem(
                    "ALERT ID",
                    alert.alert_id ?? "—",
                    "highlight"
                )}

                ${buildInfoItem(
                    "METRIC",
                    metricName,
                    "highlight"
                )}

                ${buildInfoItem(
                    "CURRENT VALUE",
                    metricValue,
                    "danger"
                )}

                ${buildInfoItem(
                    "THRESHOLD",
                    thresholdValue,
                    ""
                )}

                ${buildInfoItem(
                    "SEVERITY",
                    severity,
                    "danger"
                )}

                ${buildInfoItem(
                    "TIMESTAMP",
                    timestamp,
                    ""
                )}

                ${
                    alert.target_file
                        ? buildInfoItem(
                            "TARGET FILE",
                            targetFile,
                            ""
                        )
                        : ""
                }

            </div>

            ${
                buildDetailsContext(
                    alert.details
                )
            }

        </div>
    `;
}


/* ============================================================
   INFO ITEM
   ============================================================ */

function buildInfoItem(
    label,
    value,
    className = ""
) {

    return `
        <div class="info-item">

            <span class="info-label">
                ${escapeHTML(label)}
            </span>

            <span class="info-value ${className}">
                ${escapeHTML(value)}
            </span>

        </div>
    `;
}


/* ============================================================
   EXTRA CONTEXT
   ============================================================ */

function buildDetailsContext(details) {

    if (
        !details ||
        typeof details !== "object" ||
        Array.isArray(details)
    ) {
        return "";
    }

    const entries =
        Object.entries(details);

    if (entries.length === 0) {
        return "";
    }

    const rows =
        entries.map(
            ([key, value]) => `
                <div class="context-row">

                    <span class="context-key">
                        ${escapeHTML(key)}:
                    </span>

                    <span class="context-value">
                        ${escapeHTML(
                            stringifyValue(value)
                        )}
                    </span>

                </div>
            `
        ).join("");

    return `
        <div class="context-list">
            ${rows}
        </div>
    `;
}


/* ============================================================
   LOG PANEL
   ============================================================ */

function buildLogPanel(alert) {

    const logs =
        alert.logs ||
        "No error log stack trace attached.";

    return `
        <div class="log-panel">

            <div class="log-header">

                <span class="log-title">
                    // ERROR LOG STACK TRACE
                </span>

                <span class="log-live">
                    ${alert.status === "FIRING"
                        ? "● LIVE"
                        : "● CAPTURED"}
                </span>

            </div>

            <pre class="log-content">${escapeHTML(
                String(logs)
            )}</pre>

        </div>
    `;
}


/* ============================================================
   PROCESSING PANEL
   ============================================================ */

function buildProcessingPanel() {

    return `
        <div class="diagnostics-panel">

            <div class="processing-panel">

                <div class="processing-title">
                    <span>⚡</span>
                    AI DIAGNOSTIC AGENT ACTIVE
                </div>

                <div class="processing-description">
                    Llama 3 is analyzing telemetry,
                    stack traces and RAG knowledge
                    sources for root-cause diagnosis.
                </div>

                <div class="shimmer-loader"></div>

            </div>

        </div>
    `;
}


/* ============================================================
   DIAGNOSTICS PANEL
   ============================================================ */

function buildDiagnosticsPanel(
    diagnosis,
    alert
) {

    const confidence =
        normalizeConfidence(
            diagnosis.confidence_score
        );

    const rootCause =
        diagnosis.root_cause ||
        "No root-cause analysis provided.";

    const recommendedAction =
        diagnosis.recommended_action ||
        "No recommended action provided.";

    const diagnosisId =
        diagnosis.diagnosis_id ||
        "N/A";

    const reasoning =
        normalizeArray(
            diagnosis.reasoning_chain
        );

    const ragReferences =
        normalizeArray(
            diagnosis.rag_references
        );

    const proposedFix =
        diagnosis.proposed_code_fix;

    return `
        <div class="diagnostics-panel">

            <div class="diagnostics-header">

                <div class="diagnostics-title">

                    <span class="ai-symbol">
                        ◉
                    </span>

                    LLAMA 3 —
                    EXPLAINABLE AI DIAGNOSIS

                </div>

                <div class="ai-engine-label">
                    DIAGNOSIS ID:
                    ${escapeHTML(diagnosisId)}
                </div>

            </div>


            <div class="diagnostics-top-grid">

                <div class="diagnosis-box">

                    <div class="diagnosis-label">
                        ROOT CAUSE ANALYSIS
                    </div>

                    <div class="diagnosis-text">
                        ${escapeHTML(
                            rootCause
                        )}
                    </div>

                </div>


                <div class="confidence-box">

                    <div class="confidence-label">
                        CONFIDENCE
                    </div>

                    <div class="confidence-value">
                        ${confidence.toFixed(1)}%
                    </div>

                    <div class="confidence-bar">

                        <div
                            class="confidence-fill"
                            style="width: ${confidence}%"
                        ></div>

                    </div>

                </div>

            </div>


            <div class="recommended-action">

                <span class="recommended-label">
                    RECOMMENDED ACTION
                </span>

                <span class="recommended-value">
                    ${escapeHTML(
                        recommendedAction
                    )}
                </span>

            </div>


            ${
                reasoning.length ||
                ragReferences.length
                    ? `
                        <div class="diagnostic-details-grid">

                            ${
                                reasoning.length
                                    ? buildReasoningBox(
                                        reasoning
                                    )
                                    : ""
                            }

                            ${
                                ragReferences.length
                                    ? buildRagBox(
                                        ragReferences
                                    )
                                    : ""
                            }

                        </div>
                    `
                    : ""
            }


            ${
                proposedFix &&
                alert.target_file
                    ? buildDiffSection(
                        proposedFix,
                        alert.target_file
                    )
                    : proposedFix
                        ? buildPatchPreview(
                            proposedFix
                        )
                        : ""
            }


            <div class="action-bar">

                <div class="action-info">

                    HUMAN-IN-THE-LOOP GATE
                    <br>

                    <strong>
                        Approval required before
                        remediation execution.
                    </strong>

                </div>

                <div class="action-buttons">

                    <button
                        type="button"
                        class="hud-button secondary dismiss-alert-btn"
                        data-alert-id="${escapeHTML(
                            alert.alert_id ?? ""
                        )}"
                    >
                        DISMISS ALERT
                    </button>

                    <button
                        type="button"
                        class="hud-button primary approve-fix-btn"
                        data-diagnosis-id="${escapeHTML(
                            diagnosisId
                        )}"
                        ${
                            diagnosisId === "N/A"
                                ? "disabled"
                                : ""
                        }
                    >
                        ⚡ APPROVE FIX
                    </button>

                </div>

            </div>

        </div>
    `;
}


/* ============================================================
   REASONING BOX
   ============================================================ */

function buildReasoningBox(
    reasoning
) {

    return `
        <div class="detail-box">

            <div class="detail-title">
                // REASONING CHAIN
            </div>

            <ul class="reasoning-list">

                ${reasoning
                    .map(
                        step => `
                            <li>
                                ${escapeHTML(
                                    step
                                )}
                            </li>
                        `
                    )
                    .join("")}

            </ul>

        </div>
    `;
}


/* ============================================================
   RAG BOX
   ============================================================ */

function buildRagBox(
    references
) {

    return `
        <div class="detail-box">

            <div class="detail-title">
                // RAG KNOWLEDGE REFERENCES
            </div>

            <ul class="rag-list">

                ${references
                    .map(
                        reference => `
                            <li>
                                ${escapeHTML(
                                    truncate(
                                        reference,
                                        300
                                    )
                                )}
                            </li>
                        `
                    )
                    .join("")}

            </ul>

        </div>
    `;
}


/* ============================================================
   CODE DIFF
   ============================================================ */

function buildDiffSection(
    proposedFix,
    targetFile
) {

    /*
     * Browser JavaScript cannot directly read arbitrary
     * server-side filesystem paths such as:
     *
     * module_3_action_engine/.../main.py
     *
     * Therefore we show the proposed code safely here.
     * The actual approval still goes through the backend.
     */

    const lines =
        String(proposedFix)
            .split("\n");

    const diffLines =
        lines.map(
            (line, index) => {

                let className =
                    "";

                if (
                    line.startsWith("+++")
                ) {
                    className =
                        "insertion";
                } else if (
                    line.startsWith("---")
                ) {
                    className =
                        "deletion";
                } else if (
                    line.startsWith("@@")
                ) {
                    className =
                        "hunk";
                } else if (
                    line.startsWith("+")
                ) {
                    className =
                        "insertion";
                } else if (
                    line.startsWith("-")
                ) {
                    className =
                        "deletion";
                }

                return `
                    <div class="diff-line ${className}">

                        <span class="diff-line-number">
                            ${index + 1}
                        </span>

                        <span class="diff-line-content">${escapeHTML(
                            line
                        )}</span>

                    </div>
                `;
            }
        ).join("");

    return `
        <div class="diff-section">

            <div class="diff-container">

                <div class="diff-header">

                    <span class="diff-header-title">
                        ⚡ PROPOSED CODE PATCH
                    </span>

                    <span class="diff-file">
                        ${escapeHTML(
                            targetFile
                        )}
                    </span>

                </div>

                <div class="diff-content">
                    ${diffLines}
                </div>

            </div>

        </div>
    `;
}


/* ============================================================
   PATCH PREVIEW
   ============================================================ */

function buildPatchPreview(
    proposedFix
) {

    const preview =
        truncate(
            String(proposedFix),
            5000
        );

    return `
        <div class="diff-section">

            <div class="diff-container">

                <div class="diff-header">

                    <span class="diff-header-title">
                        ⚡ PROPOSED CODE PATCH
                    </span>

                    <span class="diff-file">
                        TARGET FILE NOT PROVIDED
                    </span>

                </div>

                <div class="diff-content">

                    <div class="diff-line">

                        <span class="diff-line-number">
                            1
                        </span>

                        <span class="diff-line-content">${escapeHTML(
                            preview
                        )}</span>

                    </div>

                </div>

            </div>

        </div>
    `;
}


/* ============================================================
   INCIDENT ACTION EVENTS
   ============================================================ */

function attachIncidentActions(
    card,
    alert,
    diagnosis
) {

    const approveButton =
        card.querySelector(
            ".approve-fix-btn"
        );

    const dismissButton =
        card.querySelector(
            ".dismiss-alert-btn"
        );

    if (approveButton) {

        approveButton.addEventListener(
            "click",
            () => {

                const diagnosisId =
                    approveButton.dataset
                        .diagnosisId;

                confirmApproval(
                    diagnosisId
                );
            }
        );
    }

    if (dismissButton) {

        dismissButton.addEventListener(
            "click",
            () => {

                const alertId =
                    dismissButton.dataset
                        .alertId;

                confirmDismissal(
                    alertId
                );
            }
        );
    }
}


/* ============================================================
   APPROVAL CONFIRMATION
   ============================================================ */

function confirmApproval(
    diagnosisId
) {

    if (
        !diagnosisId ||
        diagnosisId === "N/A"
    ) {
        showToast(
            "APPROVAL BLOCKED",
            "No valid diagnosis ID was supplied.",
            "error"
        );

        return;
    }

    openModal(
        "APPROVE REMEDIATION",
        `
            <p>
                You are about to authorize the
                AI-generated remediation.
            </p>

            <p>
                <strong>Diagnosis ID:</strong>
                <code>${escapeHTML(
                    diagnosisId
                )}</code>
            </p>

            <p>
                This action will send the existing
                human-in-the-loop approval request
                to the HealOps API gateway.
            </p>
        `,
        [
            {
                label: "CANCEL",
                className:
                    "hud-button secondary",
                action: closeModal
            },
            {
                label: "⚡ APPROVE & EXECUTE",
                className:
                    "hud-button primary",
                action: () => {

                    closeModal();

                    approveDiagnosis(
                        diagnosisId
                    );
                }
            }
        ]
    );
}


/* ============================================================
   APPROVE DIAGNOSIS
   ============================================================ */

async function approveDiagnosis(
    diagnosisId
) {

    if (
        state.actionInProgress.has(
            diagnosisId
        )
    ) {
        return;
    }

    state.actionInProgress.add(
        diagnosisId
    );

    const button =
        findApprovalButton(
            diagnosisId
        );

    if (button) {

        button.disabled = true;

        button.innerHTML =
            "⚡ EXECUTING...";
    }

    try {

        const url =
            `${CONFIG.API_BASE}` +
            `${CONFIG.ENDPOINTS.approve}` +
            `?diagnosis_id=` +
            `${encodeURIComponent(
                diagnosisId
            )}`;

        const response =
            await fetchWithTimeout(
                url,
                {
                    method: "POST",
                    headers: {
                        "Accept":
                            "application/json"
                    }
                },
                CONFIG.ACTION_TIMEOUT
            );

        const data =
            await parseResponseBody(
                response
            );

        if (!response.ok) {

            throw new Error(
                extractAPIError(
                    data,
                    response.status
                )
            );
        }

        const executionId =
            data?.execution_id ||
            data?.id ||
            "N/A";

        showToast(
            "REMEDIATION EXECUTED",
            `Execution ID: ${executionId}`,
            "success"
        );

        /*
         * Refresh immediately after execution.
         * This keeps the UI responsive instead of
         * waiting for the next 2-second poll.
         */

        state.lastAlertsSignature =
            "";

        state.lastHistorySignature =
            "";

        await performPoll();

    } catch (error) {

        showToast(
            "EXECUTION FAILED",
            error.message ||
                "Unable to execute remediation.",
            "error"
        );

    } finally {

        state.actionInProgress.delete(
            diagnosisId
        );

        if (button) {

            button.disabled = false;

            button.innerHTML =
                "⚡ APPROVE FIX";
        }
    }
}


/* ============================================================
   DISMISS CONFIRMATION
   ============================================================ */

function confirmDismissal(
    alertId
) {

    if (
        alertId === undefined ||
        alertId === null ||
        alertId === "" ||
        alertId === "—"
    ) {

        showToast(
            "DISMISS BLOCKED",
            "No valid alert ID was supplied.",
            "error"
        );

        return;
    }

    openModal(
        "DISMISS INCIDENT",
        `
            <p>
                Remove this incident from the
                active alert queue?
            </p>

            <p>
                <strong>Alert ID:</strong>
                <code>${escapeHTML(
                    alertId
                )}</code>
            </p>
        `,
        [
            {
                label: "CANCEL",
                className:
                    "hud-button secondary",
                action: closeModal
            },
            {
                label: "DISMISS ALERT",
                className:
                    "hud-button danger",
                action: () => {

                    closeModal();

                    dismissAlert(
                        alertId
                    );
                }
            }
        ]
    );
}


/* ============================================================
   DISMISS ALERT
   ============================================================ */

async function dismissAlert(
    alertId
) {

    const key =
        `dismiss:${alertId}`;

    if (
        state.actionInProgress.has(
            key
        )
    ) {
        return;
    }

    state.actionInProgress.add(
        key
    );

    try {

        const url =
            `${CONFIG.API_BASE}` +
            `${CONFIG.ENDPOINTS.alerts}` +
            `${encodeURIComponent(
                alertId
            )}`;

        const response =
            await fetchWithTimeout(
                url,
                {
                    method: "DELETE",
                    headers: {
                        "Accept":
                            "application/json"
                    }
                },
                CONFIG.REQUEST_TIMEOUT
            );

        const data =
            await parseResponseBody(
                response
            );

        if (!response.ok) {

            throw new Error(
                extractAPIError(
                    data,
                    response.status
                )
            );
        }

        showToast(
            "ALERT DISMISSED",
            `Incident #${alertId} removed from active queue.`,
            "success"
        );

        state.lastAlertsSignature =
            "";

        await fetchAlerts();

        updateMetrics();

    } catch (error) {

        showToast(
            "DISMISS FAILED",
            error.message ||
                "Unable to dismiss alert.",
            "error"
        );

    } finally {

        state.actionInProgress.delete(
            key
        );
    }
}


/* ============================================================
   EXECUTION HISTORY RENDERING
   ============================================================ */

function renderExecutionHistory() {

    if (!DOM.executionHistoryBody) {
        return;
    }

    if (
        !state.history ||
        state.history.length === 0
    ) {

        DOM.executionHistoryBody.innerHTML = `
            <tr class="audit-empty-row">

                <td colspan="5">
                    No execution history available.
                </td>

            </tr>
        `;

        return;
    }

    /*
     * Newest entries first.
     */

    const history =
        [...state.history]
            .reverse();

    DOM.executionHistoryBody.innerHTML =
        history
            .map(
                item =>
                    buildHistoryRow(
                        item
                    )
            )
            .join("");
}


/* ============================================================
   HISTORY ROW
   ============================================================ */

function buildHistoryRow(
    item
) {

    /*
     * Different backend versions can return
     * slightly different field names.
     * These fallbacks keep the frontend tolerant.
     */

    const executionId =
        item.execution_id ??
        item.id ??
        item.executionId ??
        "N/A";

    const diagnosisId =
        item.diagnosis_id ??
        item.diagnosisId ??
        "N/A";

    const status =
        String(
            item.status ??
            item.execution_status ??
            item.result ??
            "UNKNOWN"
        ).toUpperCase();

    const action =
        item.action ??
        item.recommended_action ??
        item.command ??
        "—";

    const timestamp =
        item.timestamp ??
        item.created_at ??
        item.executed_at ??
        item.updated_at ??
        "—";

    const failed =
        [
            "FAILED",
            "ERROR",
            "FAILURE"
        ].includes(status);

    return `
        <tr>

            <td>
                <span class="audit-id">
                    ${escapeHTML(
                        executionId
                    )}
                </span>
            </td>

            <td>
                ${escapeHTML(
                    diagnosisId
                )}
            </td>

            <td>
                <span
                    class="audit-status ${
                        failed
                            ? "failed"
                            : ""
                    }"
                >
                    ${escapeHTML(
                        status
                    )}
                </span>
            </td>

            <td>
                ${escapeHTML(
                    stringifyValue(
                        action
                    )
                )}
            </td>

            <td>
                ${escapeHTML(
                    timestamp
                )}
            </td>

        </tr>
    `;
}


/* ============================================================
   ERROR STATES
   ============================================================ */

function renderAlertsError(
    error
) {

    if (!DOM.alertsLoading) {
        return;
    }

    DOM.alertsLoading.classList.add(
        "hidden"
    );

    /*
     * Keep previously rendered incidents
     * visible if polling temporarily fails.
     */

    if (
        state.alerts.length === 0 &&
        DOM.incidentsContainer
    ) {

        DOM.incidentsContainer.innerHTML = `
            <div class="empty-state">

                <div class="empty-state-icon">
                    !
                </div>

                <div class="empty-state-title">
                    TELEMETRY UNAVAILABLE
                </div>

                <div class="empty-state-description">
                    Unable to retrieve active incidents
                    from the API gateway.
                    Automatic retry remains active.
                </div>

                <div class="empty-state-status">
                    RETRYING EVERY ${CONFIG.POLL_INTERVAL}MS
                </div>

            </div>
        `;
    }
}


function renderHistoryError(
    error
) {

    if (
        !DOM.executionHistoryBody ||
        state.history.length > 0
    ) {
        return;
    }

    DOM.executionHistoryBody.innerHTML = `
        <tr class="audit-empty-row">

            <td colspan="5">
                EXECUTION HISTORY UNAVAILABLE —
                RETRYING AUTOMATICALLY
            </td>

        </tr>
    `;
}


/* ============================================================
   TOAST SYSTEM
   ============================================================ */

function showToast(
    title,
    message,
    type = "info",
    duration = 4500
) {

    if (!DOM.toastContainer) {
        return;
    }

    const toast =
        document.createElement("div");

    toast.className =
        `toast ${type}`;

    toast.innerHTML = `
        <div class="toast-title">
            ${escapeHTML(title)}
        </div>

        <div class="toast-message">
            ${escapeHTML(message)}
        </div>
    `;

    DOM.toastContainer.appendChild(
        toast
    );

    setTimeout(
        () => {

            toast.style.animation =
                "toastOut 220ms ease forwards";

            setTimeout(
                () => {
                    toast.remove();
                },
                220
            );

        },
        duration
    );
}


/* ============================================================
   MODAL SYSTEM
   ============================================================ */

function openModal(
    title,
    body,
    actions = []
) {

    if (
        !DOM.modalBackdrop ||
        !DOM.modalBody ||
        !DOM.modalActions
    ) {
        return;
    }

    const titleElement =
        DOM.modal.querySelector(
            ".modal-title"
        );

    if (titleElement) {
        titleElement.textContent =
            title;
    }

    DOM.modalBody.innerHTML =
        body;

    DOM.modalActions.innerHTML =
        "";

    actions.forEach(
        actionConfig => {

            const button =
                document.createElement(
                    "button"
                );

            button.type =
                "button";

            button.className =
                actionConfig.className ||
                "hud-button secondary";

            button.textContent =
                actionConfig.label;

            button.addEventListener(
                "click",
                actionConfig.action
            );

            DOM.modalActions.appendChild(
                button
            );
        }
    );

    DOM.modalBackdrop.classList.remove(
        "hidden"
    );
}


function closeModal() {

    if (!DOM.modalBackdrop) {
        return;
    }

    DOM.modalBackdrop.classList.add(
        "hidden"
    );

    if (DOM.modalBody) {
        DOM.modalBody.innerHTML =
            "";
    }

    if (DOM.modalActions) {
        DOM.modalActions.innerHTML =
            "";
    }
}


/* ============================================================
   NETWORK HELPERS
   ============================================================ */

async function fetchWithTimeout(
    url,
    options = {},
    timeout = 5000
) {

    const controller =
        new AbortController();

    const timer =
        setTimeout(
            () => {
                controller.abort();
            },
            timeout
        );

    try {

        return await fetch(
            url,
            {
                ...options,
                signal:
                    controller.signal
            }
        );

    } catch (error) {

        if (
            error.name ===
            "AbortError"
        ) {

            throw new Error(
                `Request timed out after ${timeout}ms`
            );
        }

        throw error;

    } finally {

        clearTimeout(
            timer
        );
    }
}


async function parseResponseBody(
    response
) {

    const contentType =
        response.headers.get(
            "content-type"
        ) || "";

    if (
        contentType.includes(
            "application/json"
        )
    ) {

        try {
            return await response.json();
        } catch {
            return {};
        }
    }

    try {
        return await response.text();
    } catch {
        return "";
    }
}


function extractAPIError(
    data,
    status
) {

    if (
        typeof data ===
        "string" &&
        data.trim()
    ) {
        return data;
    }

    if (
        data?.detail
    ) {

        if (
            typeof data.detail ===
            "string"
        ) {
            return data.detail;
        }

        return JSON.stringify(
            data.detail
        );
    }

    if (
        data?.message
    ) {
        return data.message;
    }

    if (
        data?.error
    ) {
        return data.error;
    }

    return `API request failed with HTTP ${status}.`;
}


/* ============================================================
   HELPERS
   ============================================================ */

function normalizeArray(
    value
) {

    if (Array.isArray(value)) {
        return value;
    }

    /*
     * Some APIs wrap arrays:
     *
     * { "data": [...] }
     * { "alerts": [...] }
     * { "history": [...] }
     */

    if (
        value &&
        typeof value === "object"
    ) {

        const candidates = [
            value.data,
            value.alerts,
            value.results,
            value.history,
            value.items
        ];

        for (
            const candidate
            of candidates
        ) {

            if (
                Array.isArray(
                    candidate
                )
            ) {
                return candidate;
            }
        }
    }

    return [];
}


function getDiagnosis(
    item
) {

    if (
        item &&
        item.diagnosis
    ) {
        return item.diagnosis;
    }

    if (
        item &&
        item.diagnostic
    ) {
        return item.diagnostic;
    }

    return null;
}


function normalizeConfidence(
    value
) {

    let number =
        Number(value);

    if (
        Number.isNaN(number)
    ) {
        return 0;
    }

    /*
     * Supports both:
     *
     * 0.92
     * 92
     */

    if (
        number >= 0 &&
        number <= 1
    ) {
        number *= 100;
    }

    return Math.min(
        100,
        Math.max(
            0,
            number
        )
    );
}


function stableSignature(
    value
) {

    try {

        return JSON.stringify(
            value
        );

    } catch {

        return String(
            value
        );
    }
}


function stringifyValue(
    value
) {

    if (
        value === null ||
        value === undefined
    ) {
        return "N/A";
    }

    if (
        typeof value === "object"
    ) {

        try {

            return JSON.stringify(
                value
            );

        } catch {

            return String(
                value
            );
        }
    }

    return String(
        value
    );
}


function truncate(
    value,
    maxLength
) {

    const text =
        String(value);

    if (
        text.length <=
        maxLength
    ) {
        return text;
    }

    return (
        text.slice(
            0,
            maxLength
        ) +
        "\n... [TRUNCATED]"
    );
}


function safeText(
    value
) {

    if (
        value === null ||
        value === undefined
    ) {
        return "";
    }

    return String(
        value
    );
}


/* ============================================================
   HTML SECURITY
   ============================================================ */

function escapeHTML(
    value
) {

    if (
        value === null ||
        value === undefined
    ) {
        return "";
    }

    return String(value)
        .replace(
            /&/g,
            "&amp;"
        )
        .replace(
            /</g,
            "&lt;"
        )
        .replace(
            />/g,
            "&gt;"
        )
        .replace(
            /"/g,
            "&quot;"
        )
        .replace(
            /'/g,
            "&#039;"
        );
}


/* ============================================================
   METRIC ANIMATION
   ============================================================ */

function animateMetricValue(
    element,
    target
) {

    const current =
        Number(
            element.textContent
        );

    if (
        Number.isNaN(current)
    ) {

        element.textContent =
            target;

        return;
    }

    if (
        current === target
    ) {
        return;
    }

    const start =
        current;

    const difference =
        target - start;

    const duration =
        280;

    const startTime =
        performance.now();

    function tick(
        currentTime
    ) {

        const elapsed =
            currentTime -
            startTime;

        const progress =
            Math.min(
                elapsed /
                duration,
                1
            );

        const eased =
            1 -
            Math.pow(
                1 - progress,
                3
            );

        const value =
            Math.round(
                start +
                difference *
                eased
            );

        element.textContent =
            value;

        if (
            progress < 1
        ) {

            requestAnimationFrame(
                tick
            );
        }
    }

    requestAnimationFrame(
        tick
    );
}


/* ============================================================
   FIND APPROVAL BUTTON
   ============================================================ */

function findApprovalButton(
    diagnosisId
) {

    const buttons =
        document.querySelectorAll(
            ".approve-fix-btn"
        );

    for (
        const button
        of buttons
    ) {

        if (
            button.dataset
                .diagnosisId ===
            String(
                diagnosisId
            )
        ) {

            return button;
        }
    }

    return null;
}


/* ============================================================
   LAST SYNC
   ============================================================ */

function updateLastSync() {

    if (
        !DOM.lastUpdated ||
        !state.lastSync
    ) {
        return;
    }

    DOM.lastUpdated.textContent =
        `LAST SYNC: ${
            state.lastSync.toLocaleTimeString(
                "en-IN",
                {
                    hour12: false,
                    hour: "2-digit",
                    minute: "2-digit",
                    second: "2-digit"
                }
            )
        }`;
}


/* ============================================================
   INPUT DETECTION
   ============================================================ */

function isTypingTarget(
    element
) {

    if (!element) {
        return false;
    }

    const tag =
        element.tagName;

    return (
        tag === "INPUT" ||
        tag === "TEXTAREA" ||
        tag === "SELECT" ||
        element.isContentEditable
    );
}


/* ============================================================
   DEVELOPMENT DIAGNOSTICS
   ============================================================ */

window.HealOps =
    {
        state,
        config: CONFIG,

        refresh:
            manualRefresh,

        poll:
            performPoll,

        approve:
            approveDiagnosis,

        dismiss:
            dismissAlert
    };

console.info(
    "%cHEALOPS // CONTROL PORTAL",
    "color:#00E5FF;font-weight:bold;font-size:16px"
);

console.info(
    "%cTelemetry polling initialized at 2000ms.",
    "color:#8B949E"
);