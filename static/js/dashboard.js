// Global Chart instances
let riskDonutChart = null;
let modelRadarChart = null;
let latencyMemChart = null;
let rocChart = null;
let prChart = null;
let shapChart = null;

document.addEventListener("DOMContentLoaded", function () {
    // Determine which page we are on and initialize accordingly
    const path = window.location.pathname;

    if (path === "/" || path === "") {
        initOverviewDashboard();
    } else if (path === "/real-time") {
        initRealTimeScoring();
    } else if (path === "/explainability") {
        initExplainabilityPage();
    } else if (path === "/model-comparison") {
        initModelComparisonPage();
    } else if (path === "/adaptive") {
        initAdaptivePage();
    } else if (path === "/transactions") {
        initTransactionsPage();
    } else if (path === "/batch-upload") {
        initBatchUploadPage();
    }
});

// ========================================================
// 1. OVERVIEW DASHBOARD
// ========================================================
function initOverviewDashboard() {
    loadDashboardStats();
    loadRecentTransactionsTable();
}

function loadDashboardStats() {
    fetch("/api/stats")
        .then(res => res.json())
        .then(data => {
            document.getElementById("kpiTotalTx").innerText = data.total_transactions.toLocaleString();
            document.getElementById("kpiLegitTx").innerText = data.legitimate_transactions.toLocaleString();
            document.getElementById("kpiFraudTx").innerText = data.fraudulent_transactions.toLocaleString();
            document.getElementById("kpiFraudRate").innerText = `${data.fraud_rate_pct}%`;
            document.getElementById("kpiAvgLatency").innerText = `${data.average_latency_ms} ms`;
            document.getElementById("kpiModelName").innerText = `${data.active_model.name}`;
            document.getElementById("activeModelBadge").innerText = `${data.active_model.name} v${data.active_model.version}`;

            // Render Donut Chart
            renderRiskDonut(data.risk_tiers);

            // Render Recent Alerts
            renderAlertsList(data.recent_alerts);
        })
        .catch(err => console.error("Error loading dashboard stats:", err));
}

function renderRiskDonut(tiers) {
    const ctx = document.getElementById("riskDistributionChart");
    if (!ctx) return;

    if (riskDonutChart) riskDonutChart.destroy();

    riskDonutChart = new Chart(ctx, {
        type: "doughnut",
        data: {
            labels: ["Low Risk", "Medium Risk", "High Risk", "Critical Fraud"],
            datasets: [{
                data: [tiers.LOW || 0, tiers.MEDIUM || 0, tiers.HIGH || 0, tiers.CRITICAL || 0],
                backgroundColor: ["#10b981", "#ffbe0b", "#f97316", "#ff0054"],
                borderColor: "#0f1c30",
                borderWidth: 3,
                hoverOffset: 6
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: {
                    position: "bottom",
                    labels: { color: "#94a3b8", boxWidth: 12, font: { family: "Inter" } }
                }
            },
            cutout: "70%"
        }
    });
}

function renderAlertsList(alerts) {
    const container = document.getElementById("alertsFeedContainer");
    if (!container) return;

    if (!alerts || alerts.length === 0) {
        container.innerHTML = `<div class="text-secondary p-3 text-center">No active high-risk alerts detected.</div>`;
        return;
    }

    let html = "";
    alerts.forEach(a => {
        html += `
            <div class="d-flex align-items-center justify-content-between p-2 mb-2 rounded border border-danger-subtle bg-dark-subtle">
                <div class="d-flex align-items-center gap-2">
                    <span class="badge bg-danger text-white"><i class="fa-solid fa-triangle-exclamation"></i></span>
                    <div>
                        <strong class="font-monospace text-white">${a.transaction_id}</strong>
                        <div class="small text-secondary">${a.type} • $${Number(a.amount).toLocaleString()}</div>
                    </div>
                </div>
                <div class="text-end">
                    <span class="badge badge-tier-${a.risk_tier}">${a.risk_tier} (${(a.risk_score * 100).toFixed(1)}%)</span>
                    <div class="small text-muted font-monospace">${a.timestamp.split(" ")[1] || ""}</div>
                </div>
            </div>
        `;
    });
    container.innerHTML = html;
}

function loadRecentTransactionsTable() {
    fetch("/api/transactions?limit=8")
        .then(res => res.json())
        .then(data => {
            const tbody = document.getElementById("recentTransactionsTbody");
            if (!tbody) return;

            let html = "";
            data.transactions.forEach(t => {
                html += `
                    <tr>
                        <td class="font-monospace text-cyan fw-bold">${t.transaction_id}</td>
                        <td><span class="badge bg-secondary-subtle border border-secondary text-light">${t.type}</span></td>
                        <td class="font-monospace">$${Number(t.amount).toLocaleString(undefined, {minimumFractionDigits: 2})}</td>
                        <td class="font-monospace small text-secondary">${t.name_orig} → ${t.name_dest}</td>
                        <td><span class="badge badge-tier-${t.risk_tier}">${t.risk_tier}</span></td>
                        <td class="font-monospace">${(t.risk_score * 100).toFixed(1)}%</td>
                        <td class="font-monospace text-secondary">${t.latency_ms} ms</td>
                        <td>
                            <button class="btn btn-sm btn-outline-info py-0 px-2" onclick="openAuditModal('${t.transaction_id}')">
                                <i class="fa-solid fa-eye me-1"></i> XAI
                            </button>
                        </td>
                    </tr>
                `;
            });
            tbody.innerHTML = html;
        });
}

// ========================================================
// 2. REAL-TIME FRAUD DETECTION SIMULATOR
// ========================================================
window.SAMPLE_PRESETS = [];

function initRealTimeScoring() {
    // Load presets
    fetch("/api/sample-inputs")
        .then(res => res.json())
        .then(data => {
            const container = document.getElementById("samplePresetsContainer");
            if (!container) return;

            window.SAMPLE_PRESETS = data.samples || [];

            let html = "";
            window.SAMPLE_PRESETS.forEach((s, idx) => {
                html += `
                    <button type="button" class="preset-btn mb-2 w-100" id="presetBtn_${idx}" onclick="applyPresetByIndex(${idx})">
                        <div class="d-flex justify-content-between align-items-center">
                            <div class="fw-semibold text-white"><i class="fa-solid fa-bolt me-1 text-amber"></i> ${s.name}</div>
                            <span class="badge bg-dark border border-secondary">${s.expected}</span>
                        </div>
                        <small class="text-secondary d-block mt-1">${s.description}</small>
                    </button>
                `;
            });
            container.innerHTML = html;

            // Automatically score the first preset on page load for instant presentation!
            if (window.SAMPLE_PRESETS.length > 0) {
                applyPresetByIndex(0);
            }
        });

    const form = document.getElementById("realtimeForm");
    if (form) {
        form.addEventListener("submit", function (e) {
            e.preventDefault();
            submitTransactionForScoring();
        });
    }
}

window.applyPresetByIndex = function (idx) {
    if (!window.SAMPLE_PRESETS || !window.SAMPLE_PRESETS[idx]) return;
    const preset = window.SAMPLE_PRESETS[idx];
    const data = preset.data;

    // Highlight active preset button
    document.querySelectorAll(".preset-btn").forEach(btn => btn.classList.remove("active"));
    const activeBtn = document.getElementById(`presetBtn_${idx}`);
    if (activeBtn) activeBtn.classList.add("active");

    // Populate Form
    document.getElementById("stepInput").value = data.step;
    document.getElementById("typeInput").value = data.type;
    document.getElementById("amountInput").value = data.amount;
    document.getElementById("nameOrigInput").value = data.nameOrig || "C1234567";
    document.getElementById("oldbalanceOrgInput").value = data.oldbalanceOrg;
    document.getElementById("newbalanceOrigInput").value = data.newbalanceOrig;
    document.getElementById("nameDestInput").value = data.nameDest || "C7654321";
    document.getElementById("oldbalanceDestInput").value = data.oldbalanceDest;
    document.getElementById("newbalanceDestInput").value = data.newbalanceDest;

    // Status banner feedback
    const banner = document.getElementById("presetStatusBanner");
    if (banner) {
        banner.classList.remove("d-none");
        banner.innerHTML = `<i class="fa-solid fa-circle-check text-cyan me-1"></i> Loaded Preset: <strong>${preset.name}</strong> — Auto-analyzing transaction...`;
    }

    // Automatically execute the scoring immediately
    submitTransactionForScoring();
};

function submitTransactionForScoring() {
    const payload = {
        step: parseInt(document.getElementById("stepInput").value),
        type: document.getElementById("typeInput").value,
        amount: parseFloat(document.getElementById("amountInput").value),
        nameOrig: document.getElementById("nameOrigInput").value || "C1234567",
        oldbalanceOrg: parseFloat(document.getElementById("oldbalanceOrgInput").value),
        newbalanceOrig: parseFloat(document.getElementById("newbalanceOrigInput").value),
        nameDest: document.getElementById("nameDestInput").value || "C7654321",
        oldbalanceDest: parseFloat(document.getElementById("oldbalanceDestInput").value),
        newbalanceDest: parseFloat(document.getElementById("newbalanceDestInput").value)
    };

    const submitBtn = document.getElementById("submitTxBtn");
    submitBtn.disabled = true;
    submitBtn.innerHTML = `<span class="spinner-border spinner-border-sm me-2"></span> Analyzing via ML & SHAP...`;

    fetch("/api/predict", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload)
    })
    .then(res => res.json())
    .then(res => {
        submitBtn.disabled = false;
        submitBtn.innerHTML = `<i class="fa-solid fa-microchip me-2"></i> Execute Real-Time Fraud Analysis`;

        if (!res.success) {
            alert("Error: " + res.error);
            return;
        }

        displayScoringResults(res);
    })
    .catch(err => {
        submitBtn.disabled = false;
        submitBtn.innerHTML = `<i class="fa-solid fa-microchip me-2"></i> Execute Real-Time Fraud Analysis`;
        console.error("Scoring error:", err);
    });
}

function displayScoringResults(res) {
    document.getElementById("resultsCard").classList.remove("d-none");

    // Dial gauge score
    const scoreVal = document.getElementById("scoreValueDisplay");
    scoreVal.innerText = `${res.risk_percentage}%`;

    const scoreColors = {
        "LOW": "#10b981",
        "MEDIUM": "#ffbe0b",
        "HIGH": "#f97316",
        "CRITICAL": "#ff0054"
    };

    scoreVal.style.color = scoreColors[res.risk_tier] || "#ffffff";
    document.getElementById("riskTierBadge").className = `badge badge-tier-${res.risk_tier} px-3 py-2 fs-6`;
    document.getElementById("riskTierBadge").innerText = `${res.risk_tier} RISK - ${res.prediction_label}`;

    // Latency & Memory
    document.getElementById("resLatency").innerText = `${res.performance.latency_ms} ms`;
    document.getElementById("resMemory").innerText = `${res.performance.memory_mb} MB`;
    document.getElementById("resTxId").innerText = res.transaction_id;

    // Action recommendation
    document.getElementById("resAction").innerText = res.recommended_action;

    // Human-readable narrative explanation
    if (res.explanation && res.explanation.human_readable_explanation) {
        const narrative = res.explanation.human_readable_explanation;
        document.getElementById("explanationSummaryText").innerText = narrative.summary;
        document.getElementById("explanationRecommendationText").innerText = narrative.recommendation;

        const riskList = document.getElementById("keyRiskList");
        riskList.innerHTML = narrative.key_risk_points.map(p => `<li class="mb-1 text-danger-subtle"><i class="fa-solid fa-triangle-exclamation text-crimson me-1"></i> ${p}</li>`).join("");

        const trustList = document.getElementById("keyTrustList");
        trustList.innerHTML = narrative.key_trust_points.map(p => `<li class="mb-1 text-success-subtle"><i class="fa-solid fa-circle-check text-emerald me-1"></i> ${p}</li>`).join("");
    }

    // Render SHAP Feature Contributions Chart
    if (res.explanation && res.explanation.all_attributions) {
        renderShapInlineChart(res.explanation.all_attributions.slice(0, 8));
    }
}

function renderShapInlineChart(attributions) {
    const ctx = document.getElementById("shapInlineChart");
    if (!ctx) return;

    if (shapChart) shapChart.destroy();

    const labels = attributions.map(a => a.display_name);
    const dataVals = attributions.map(a => a.shap_value);
    const colors = dataVals.map(v => v > 0 ? "rgba(255, 0, 84, 0.75)" : "rgba(16, 185, 129, 0.75)");
    const borderColors = dataVals.map(v => v > 0 ? "#ff0054" : "#10b981");

    shapChart = new Chart(ctx, {
        type: "bar",
        data: {
            labels: labels,
            datasets: [{
                label: "SHAP Impact on Fraud Risk",
                data: dataVals,
                backgroundColor: colors,
                borderColor: borderColors,
                borderWidth: 1,
                borderRadius: 4
            }]
        },
        options: {
            indexAxis: "y",
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: { display: false },
                tooltip: {
                    callbacks: {
                        label: function (context) {
                            const val = context.raw;
                            return val > 0 ? `+${val.toFixed(4)} (Increases Fraud Risk)` : `${val.toFixed(4)} (Mitigates / Normal)`;
                        }
                    }
                }
            },
            scales: {
                x: {
                    grid: { color: "rgba(255, 255, 255, 0.05)" },
                    ticks: { color: "#94a3b8" }
                },
                y: {
                    grid: { display: false },
                    ticks: { color: "#f8fafc", font: { size: 11 } }
                }
            }
        }
    });
}

// ========================================================
// 3. EXPLAINABLE AI (SHAP) PAGE
// ========================================================
function initExplainabilityPage() {
    loadTransactionsForExplainDropdown();

    document.getElementById("loadTxExplainBtn").addEventListener("click", function () {
        const select = document.getElementById("explainTxSelect");
        const txId = select.value;
        if (txId) {
            loadDeepSHAPExplanation(txId);
        }
    });
}

function loadTransactionsForExplainDropdown() {
    fetch("/api/transactions?limit=25")
        .then(res => res.json())
        .then(data => {
            const select = document.getElementById("explainTxSelect");
            select.innerHTML = `<option value="">Select a transaction to inspect SHAP values...</option>` +
                data.transactions.map(t => `<option value="${t.transaction_id}">${t.transaction_id} - ${t.type} ($${Number(t.amount).toLocaleString()}) - ${t.risk_tier}</option>`).join("");
            
            // Auto-load first
            if (data.transactions.length > 0) {
                select.value = data.transactions[0].transaction_id;
                loadDeepSHAPExplanation(data.transactions[0].transaction_id);
            }
        });
}

function loadDeepSHAPExplanation(txId) {
    fetch(`/api/transaction/${txId}`)
        .then(res => res.json())
        .then(data => {
            if (!data.success) return;
            const t = data.transaction;
            const exp = t.explanation;

            document.getElementById("shapTxHeader").innerText = `${t.transaction_id} Audit Report`;
            document.getElementById("shapTxAmount").innerText = `$${Number(t.amount).toLocaleString(undefined, {minimumFractionDigits: 2})}`;
            document.getElementById("shapTxType").innerText = t.type;
            document.getElementById("shapTxTier").className = `badge badge-tier-${t.risk_tier}`;
            document.getElementById("shapTxTier").innerText = `${t.risk_tier} (${(t.risk_score * 100).toFixed(1)}%)`;

            if (exp && exp.human_readable_explanation) {
                const narrative = exp.human_readable_explanation;
                document.getElementById("xaiSummaryBox").innerText = narrative.summary;
                document.getElementById("xaiRecommendationBox").innerText = narrative.recommendation;
            }

            if (exp && exp.base_value !== undefined) {
                document.getElementById("xaiBaseVal").innerText = exp.base_value.toFixed(4);
                document.getElementById("xaiProbVal").innerText = `${(t.risk_score * 100).toFixed(2)}%`;
            }

            // Render table of all features
            if (exp && exp.all_attributions) {
                const tbody = document.getElementById("shapTableTbody");
                let html = "";
                exp.all_attributions.forEach(a => {
                    const isPos = a.shap_value > 0;
                    const badgeClass = isPos ? "text-crimson" : "text-emerald";
                    const dirText = isPos ? "+ Risk Increasing" : "- Mitigating";
                    const barWidth = Math.min(100, Math.round(a.abs_magnitude * 250));

                    html += `
                        <tr>
                            <td class="fw-semibold text-white">${a.display_name}</td>
                            <td class="font-monospace text-secondary">${a.raw_value}</td>
                            <td class="font-monospace ${badgeClass} fw-bold">${a.shap_value > 0 ? "+" : ""}${a.shap_value}</td>
                            <td><span class="badge ${isPos ? 'bg-danger-subtle text-danger' : 'bg-success-subtle text-success'}">${dirText}</span></td>
                            <td style="width: 200px;">
                                <div class="progress bg-dark" style="height: 8px;">
                                    <div class="progress-bar ${isPos ? 'bg-danger' : 'bg-success'}" style="width: ${barWidth}%"></div>
                                </div>
                            </td>
                        </tr>
                    `;
                });
                tbody.innerHTML = html;

                // Render Chart
                renderShapInlineChart(exp.all_attributions.slice(0, 10));
            }
        });
}

// ========================================================
// 4. MODEL COMPARISON PAGE
// ========================================================
function initModelComparisonPage() {
    fetch("/api/model-comparison")
        .then(res => res.json())
        .then(data => {
            if (!data.success) return;
            const models = data.models;

            // Render comparison cards & table
            renderComparisonMetricsTable(models);
            renderModelRadarChart(models);
            renderLatencyMemoryChart(models);
            renderROCandPRCurves(models);
        });
}

function renderComparisonMetricsTable(models) {
    const tbody = document.getElementById("comparisonTbody");
    if (!tbody) return;

    let html = "";
    for (const [name, m] of Object.entries(models)) {
        const isXgb = name === "XGBoost";
        html += `
            <tr ${isXgb ? 'class="table-active border-cyan"' : ''}>
                <td class="fw-bold text-white">
                    ${name} ${isXgb ? '<span class="badge bg-cyan text-dark ms-1">Active Champion</span>' : ''}
                </td>
                <td class="font-monospace">${(m.accuracy * 100).toFixed(2)}%</td>
                <td class="font-monospace">${(m.precision * 100).toFixed(2)}%</td>
                <td class="font-monospace">${(m.recall * 100).toFixed(2)}%</td>
                <td class="font-monospace fw-bold text-cyan">${m.f1_score.toFixed(4)}</td>
                <td class="font-monospace">${m.roc_auc.toFixed(4)}</td>
                <td class="font-monospace">${m.pr_auc.toFixed(4)}</td>
                <td class="font-monospace text-danger">${(m.false_positive_rate * 100).toFixed(2)}%</td>
                <td class="font-monospace text-warning">${m.latency_ms} ms</td>
                <td class="font-monospace text-secondary">${m.memory_mb} MB</td>
            </tr>
        `;
    }
    tbody.innerHTML = html;

    // Render confusion matrices
    const cmContainer = document.getElementById("confusionMatrixContainer");
    if (cmContainer) {
        let cmHtml = "";
        for (const [name, m] of Object.entries(models)) {
            const cm = m.confusion_matrix;
            cmHtml += `
                <div class="col-md-3 col-sm-6 mb-3">
                    <div class="p-3 cyber-card">
                        <h6 class="text-white mb-2 text-center">${name}</h6>
                        <table class="table table-bordered text-center cyber-table small mb-0">
                            <tr>
                                <th class="bg-dark text-secondary"></th>
                                <th class="text-cyan">Pred 0</th>
                                <th class="text-crimson">Pred 1</th>
                            </tr>
                            <tr>
                                <th class="text-cyan">True 0</th>
                                <td class="bg-success-subtle text-success fw-bold font-monospace">${cm.tn} (TN)</td>
                                <td class="bg-danger-subtle text-danger fw-bold font-monospace">${cm.fp} (FP)</td>
                            </tr>
                            <tr>
                                <th class="text-crimson">True 1</th>
                                <td class="bg-danger-subtle text-danger fw-bold font-monospace">${cm.fn} (FN)</td>
                                <td class="bg-success-subtle text-success fw-bold font-monospace">${cm.tp} (TP)</td>
                            </tr>
                        </table>
                    </div>
                </div>
            `;
        }
        cmContainer.innerHTML = cmHtml;
    }
}

function renderModelRadarChart(models) {
    const ctx = document.getElementById("modelRadarChart");
    if (!ctx) return;

    const labels = ["Accuracy", "Precision", "Recall", "F1-Score", "ROC-AUC", "PR-AUC"];
    const datasets = [];
    const colors = {
        "Logistic Regression": { border: "#3a86ff", bg: "rgba(58, 134, 255, 0.15)" },
        "Random Forest": { border: "#10b981", bg: "rgba(16, 185, 129, 0.15)" },
        "XGBoost": { border: "#00f5d4", bg: "rgba(0, 245, 212, 0.25)" },
        "Isolation Forest": { border: "#ffbe0b", bg: "rgba(255, 190, 11, 0.15)" }
    };

    for (const [name, m] of Object.entries(models)) {
        datasets.push({
            label: name,
            data: [m.accuracy, m.precision, m.recall, m.f1_score, m.roc_auc, m.pr_auc],
            borderColor: colors[name]?.border || "#ffffff",
            backgroundColor: colors[name]?.bg || "rgba(255,255,255,0.1)",
            borderWidth: name === "XGBoost" ? 3 : 1.5,
            pointBackgroundColor: colors[name]?.border || "#ffffff"
        });
    }

    if (modelRadarChart) modelRadarChart.destroy();

    modelRadarChart = new Chart(ctx, {
        type: "radar",
        data: { labels: labels, datasets: datasets },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            scales: {
                r: {
                    angleLines: { color: "rgba(255, 255, 255, 0.1)" },
                    grid: { color: "rgba(255, 255, 255, 0.08)" },
                    pointLabels: { color: "#f8fafc", font: { family: "Inter", size: 12 } },
                    ticks: { backdropColor: "transparent", color: "#94a3b8" },
                    min: 0.5,
                    max: 1.0
                }
            },
            plugins: {
                legend: { labels: { color: "#94a3b8" } }
            }
        }
    });
}

function renderLatencyMemoryChart(models) {
    const ctx = document.getElementById("latencyMemoryChart");
    if (!ctx) return;

    const names = Object.keys(models);
    const latencies = names.map(n => models[n].latency_ms);
    const memories = names.map(n => models[n].memory_mb * 10); // scaled for visual comparison

    if (latencyMemChart) latencyMemChart.destroy();

    latencyMemChart = new Chart(ctx, {
        type: "bar",
        data: {
            labels: names,
            datasets: [
                {
                    label: "Inference Latency (ms)",
                    data: latencies,
                    backgroundColor: "rgba(0, 245, 212, 0.7)",
                    borderColor: "#00f5d4",
                    borderWidth: 1
                },
                {
                    label: "Memory Footprint (MB x10)",
                    data: memories,
                    backgroundColor: "rgba(157, 78, 221, 0.7)",
                    borderColor: "#9d4edd",
                    borderWidth: 1
                }
            ]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            scales: {
                x: { ticks: { color: "#f8fafc" }, grid: { display: false } },
                y: { ticks: { color: "#94a3b8" }, grid: { color: "rgba(255, 255, 255, 0.05)" } }
            },
            plugins: {
                legend: { labels: { color: "#94a3b8" } }
            }
        }
    });
}

function renderROCandPRCurves(models) {
    const rocCtx = document.getElementById("rocCurveChart");
    const prCtx = document.getElementById("prCurveChart");
    if (!rocCtx || !prCtx) return;

    const colors = {
        "Logistic Regression": "#3a86ff",
        "Random Forest": "#10b981",
        "XGBoost": "#00f5d4",
        "Isolation Forest": "#ffbe0b"
    };

    const rocDatasets = [];
    const prDatasets = [];

    for (const [name, m] of Object.entries(models)) {
        if (m.roc_curve) {
            rocDatasets.push({
                label: `${name} (AUC=${m.roc_auc.toFixed(3)})`,
                data: m.roc_curve.map(pt => ({ x: pt.fpr, y: pt.tpr })),
                borderColor: colors[name] || "#ffffff",
                borderWidth: name === "XGBoost" ? 2.5 : 1.5,
                fill: false,
                tension: 0.1
            });
        }
        if (m.pr_curve) {
            prDatasets.push({
                label: `${name} (PR-AUC=${m.pr_auc.toFixed(3)})`,
                data: m.pr_curve.map(pt => ({ x: pt.recall, y: pt.precision })),
                borderColor: colors[name] || "#ffffff",
                borderWidth: name === "XGBoost" ? 2.5 : 1.5,
                fill: false,
                tension: 0.1
            });
        }
    }

    if (rocChart) rocChart.destroy();
    rocChart = new Chart(rocCtx, {
        type: "line",
        data: { datasets: rocDatasets },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            scales: {
                x: { type: "linear", min: 0, max: 1, title: { display: true, text: "False Positive Rate (FPR)", color: "#94a3b8" }, ticks: { color: "#94a3b8" } },
                y: { min: 0, max: 1, title: { display: true, text: "True Positive Rate (Recall)", color: "#94a3b8" }, ticks: { color: "#94a3b8" } }
            },
            plugins: { legend: { labels: { color: "#94a3b8", font: { size: 10 } } } }
        }
    });

    if (prChart) prChart.destroy();
    prChart = new Chart(prCtx, {
        type: "line",
        data: { datasets: prDatasets },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            scales: {
                x: { type: "linear", min: 0, max: 1, title: { display: true, text: "Recall", color: "#94a3b8" }, ticks: { color: "#94a3b8" } },
                y: { min: 0, max: 1, title: { display: true, text: "Precision", color: "#94a3b8" }, ticks: { color: "#94a3b8" } }
            },
            plugins: { legend: { labels: { color: "#94a3b8", font: { size: 10 } } } }
        }
    });
}

// ========================================================
// 5. ADAPTIVE LEARNING & CONCEPT DRIFT PAGE
// ========================================================
function initAdaptivePage() {
    loadDriftStatus();

    document.getElementById("triggerRetrainBtn").addEventListener("click", function () {
        triggerAdaptiveRetraining();
    });
}

function loadDriftStatus() {
    fetch("/api/drift-status")
        .then(res => res.json())
        .then(data => {
            if (!data.success) return;
            const rep = data.report;

            const driftBadge = document.getElementById("overallDriftStatusBadge");
            if (rep.drift_detected_overall) {
                driftBadge.className = "badge bg-danger-subtle border border-danger text-danger fs-6 py-2 px-3";
                driftBadge.innerHTML = `<i class="fa-solid fa-triangle-exclamation me-1"></i> Concept Drift Detected!`;
            } else {
                driftBadge.className = "badge bg-success-subtle border border-success text-success fs-6 py-2 px-3";
                driftBadge.innerHTML = `<i class="fa-solid fa-circle-check me-1"></i> Data Distribution Stable`;
            }

            // Render features table
            const tbody = document.getElementById("driftFeaturesTbody");
            if (tbody && rep.features) {
                let html = "";
                for (const [feat, info] of Object.entries(rep.features)) {
                    const badge = info.drift_level === "SIGNIFICANT" ? "bg-danger" : (info.drift_level === "MODERATE" ? "bg-warning text-dark" : "bg-success");
                    html += `
                        <tr>
                            <td class="fw-bold text-white">${feat}</td>
                            <td class="font-monospace">${info.psi_score.toFixed(4)}</td>
                            <td class="font-monospace">${info.ks_statistic.toFixed(4)}</td>
                            <td class="font-monospace">${info.ks_pvalue.toExponential(2)}</td>
                            <td class="font-monospace text-secondary">$${info.baseline_mean.toLocaleString()}</td>
                            <td class="font-monospace text-cyan">$${info.current_mean.toLocaleString()}</td>
                            <td><span class="badge ${badge}">${info.drift_level}</span></td>
                        </tr>
                    `;
                }
                tbody.innerHTML = html;
            }

            // Load feedback pool count
            fetch("/api/stats")
                .then(r => r.json())
                .then(stats => {
                    document.getElementById("verifiedFeedbackCountDisplay").innerText = stats.verified_feedback_count;
                });
        });
}

function triggerAdaptiveRetraining() {
    const btn = document.getElementById("triggerRetrainBtn");
    const logBox = document.getElementById("retrainLogConsole");
    logBox.classList.remove("d-none");
    logBox.innerHTML = `<div class="terminal-line">Initiating Controlled Model Retraining...</div>`;

    btn.disabled = true;
    btn.innerHTML = `<span class="spinner-border spinner-border-sm me-2"></span> Retraining Pipeline Running...`;

    setTimeout(() => {
        logBox.innerHTML += `<div class="terminal-line">Aggregating Verified Human Feedback labels...</div>`;
    }, 500);

    setTimeout(() => {
        logBox.innerHTML += `<div class="terminal-line">Executing SMOTE balancing and XGBoost training...</div>`;
    }, 1200);

    fetch("/api/adaptive-retrain", { method: "POST" })
        .then(res => res.json())
        .then(res => {
            btn.disabled = false;
            btn.innerHTML = `<i class="fa-solid fa-arrows-rotate me-2"></i> Trigger Adaptive Model Retraining`;

            if (!res.success) {
                logBox.innerHTML += `<div class="terminal-line text-danger">Retraining Halt: ${res.error || res.reason}</div>`;
                return;
            }

            logBox.innerHTML += `
                <div class="terminal-line text-success">Retraining Successful!</div>
                <div class="terminal-line">Model version promoted: v${res.version_from} → v${res.version_to}</div>
                <div class="terminal-line">New Samples Incorporated: ${res.new_samples_added}</div>
                <div class="terminal-line">F1-Score: ${res.f1_before.toFixed(4)} → ${res.f1_after.toFixed(4)}</div>
                <div class="terminal-line text-cyan">SHAP TreeExplainer updated and persisted to disk.</div>
            `;

            // Reload drift status
            loadDriftStatus();
        })
        .catch(err => {
            btn.disabled = false;
            btn.innerHTML = `<i class="fa-solid fa-arrows-rotate me-2"></i> Trigger Adaptive Model Retraining`;
            logBox.innerHTML += `<div class="terminal-line text-danger">Error: ${err.message}</div>`;
        });
}

// ========================================================
// 6. TRANSACTIONS AUDIT TRAIL PAGE
// ========================================================
let currentPage = 1;

function initTransactionsPage() {
    loadTransactionsPage(1);

    document.getElementById("filterTierSelect").addEventListener("change", () => loadTransactionsPage(1));
    document.getElementById("filterTypeSelect").addEventListener("change", () => loadTransactionsPage(1));
    document.getElementById("searchInput").addEventListener("input", debounce(() => loadTransactionsPage(1), 400));
}

function loadTransactionsPage(page) {
    currentPage = page;
    const tier = document.getElementById("filterTierSelect")?.value || "";
    const type = document.getElementById("filterTypeSelect")?.value || "";
    const search = document.getElementById("searchInput")?.value || "";

    const url = `/api/transactions?page=${page}&limit=15&tier=${tier}&type=${type}&search=${encodeURIComponent(search)}`;

    fetch(url)
        .then(res => res.json())
        .then(data => {
            const tbody = document.getElementById("auditTableTbody");
            if (!tbody) return;

            let html = "";
            data.transactions.forEach(t => {
                const verifiedBadge = t.is_verified_fraud === 1 
                    ? `<span class="badge bg-danger"><i class="fa-solid fa-check"></i> Confirmed Fraud</span>`
                    : (t.is_verified_fraud === 0 
                        ? `<span class="badge bg-success"><i class="fa-solid fa-check"></i> Confirmed Legit</span>`
                        : `<span class="badge bg-secondary-subtle text-secondary">Pending Audit</span>`);

                html += `
                    <tr>
                        <td class="font-monospace text-cyan fw-bold">${t.transaction_id}</td>
                        <td class="font-monospace small text-secondary">${t.timestamp}</td>
                        <td><span class="badge bg-dark border border-secondary text-light">${t.type}</span></td>
                        <td class="font-monospace fw-bold">$${Number(t.amount).toLocaleString(undefined, {minimumFractionDigits: 2})}</td>
                        <td class="font-monospace small text-secondary">${t.name_orig} → ${t.name_dest}</td>
                        <td><span class="badge badge-tier-${t.risk_tier}">${t.risk_tier} (${(t.risk_score * 100).toFixed(1)}%)</span></td>
                        <td>${verifiedBadge}</td>
                        <td>
                            <div class="btn-group btn-group-sm">
                                <button class="btn btn-outline-info py-0 px-2" onclick="openAuditModal('${t.transaction_id}')">
                                    <i class="fa-solid fa-brain me-1"></i> XAI
                                </button>
                                <button class="btn btn-outline-danger py-0 px-2" title="Verify as Fraud" onclick="submitFeedback('${t.transaction_id}', 1)">
                                    <i class="fa-solid fa-shield-virus"></i>
                                </button>
                                <button class="btn btn-outline-success py-0 px-2" title="Verify as Legitimate" onclick="submitFeedback('${t.transaction_id}', 0)">
                                    <i class="fa-solid fa-shield-heart"></i>
                                </button>
                            </div>
                        </td>
                    </tr>
                `;
            });
            tbody.innerHTML = html;

            // Pagination info
            const pagInfo = document.getElementById("paginationInfo");
            if (pagInfo) {
                pagInfo.innerText = `Page ${data.page} of ${data.total_pages} (${data.total_records} total transactions)`;
            }
            renderPaginationButtons(data.page, data.total_pages);
        });
}

function renderPaginationButtons(curr, total) {
    const container = document.getElementById("paginationButtonsContainer");
    if (!container) return;

    let html = "";
    if (curr > 1) {
        html += `<button class="btn btn-sm btn-outline-secondary me-1" onclick="loadTransactionsPage(${curr - 1})">Prev</button>`;
    }
    html += `<span class="badge bg-dark-subtle text-cyan px-3 py-2 font-monospace me-1">${curr} / ${total || 1}</span>`;
    if (curr < total) {
        html += `<button class="btn btn-sm btn-outline-secondary" onclick="loadTransactionsPage(${curr + 1})">Next</button>`;
    }
    container.innerHTML = html;
}

function submitFeedback(txId, isFraud) {
    const label = isFraud ? "FRAUD" : "LEGITIMATE";
    const notes = prompt(`Investigator audit label for ${txId}:\nVerify as ${label}? Add optional case notes:`, `Investigator verified ${label}`);
    if (notes === null) return;

    fetch("/api/feedback", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ transaction_id: txId, is_verified_fraud: isFraud, notes: notes })
    })
    .then(res => res.json())
    .then(res => {
        if (res.success) {
            alert(`Transaction ${txId} successfully verified as ${label}. Added to adaptive retraining pool.`);
            loadTransactionsPage(currentPage);
        }
    });
}

// Modal inspection
function openAuditModal(txId) {
    fetch(`/api/transaction/${txId}`)
        .then(res => res.json())
        .then(data => {
            if (!data.success) return;
            const t = data.transaction;
            const exp = t.explanation;

            let modalHtml = `
                <div class="modal fade" id="auditDetailModal" tabindex="-1">
                    <div class="modal-dialog modal-lg modal-dialog-centered">
                        <div class="modal-content cyber-card">
                            <div class="modal-header cyber-card-header">
                                <h5 class="modal-title text-white">
                                    <i class="fa-solid fa-shield-halved text-cyan me-2"></i> Transaction Audit: <span class="font-monospace text-cyan">${t.transaction_id}</span>
                                </h5>
                                <button type="button" class="btn-close btn-close-white" data-bs-dismiss="modal"></button>
                            </div>
                            <div class="modal-body p-4">
                                <div class="row mb-3">
                                    <div class="col-md-4">
                                        <div class="small text-secondary">Channel Type</div>
                                        <div class="fw-bold text-white">${t.type}</div>
                                    </div>
                                    <div class="col-md-4">
                                        <div class="small text-secondary">Transaction Amount</div>
                                        <div class="fw-bold text-cyan font-monospace fs-5">$${Number(t.amount).toLocaleString(undefined, {minimumFractionDigits: 2})}</div>
                                    </div>
                                    <div class="col-md-4">
                                        <div class="small text-secondary">Risk Classification</div>
                                        <div><span class="badge badge-tier-${t.risk_tier} fs-6">${t.risk_tier} (${(t.risk_score * 100).toFixed(1)}%)</span></div>
                                    </div>
                                </div>
                                <hr class="border-secondary">
                                <h6 class="text-white mb-2"><i class="fa-solid fa-brain text-purple me-1"></i> SHAP Explainability Verdict:</h6>
                                <p class="text-light bg-dark p-3 rounded border border-secondary-subtle small">${exp?.human_readable_explanation?.summary || 'Standard behavior.'}</p>
                                <div class="alert alert-info py-2 small mb-3">
                                    <strong>Recommendation:</strong> ${exp?.human_readable_explanation?.recommendation || 'Standard processing.'}
                                </div>
                                <h6 class="text-white mb-2">Key Factor Breakdown:</h6>
                                <div class="row">
                                    <div class="col-6">
                                        <span class="small text-danger fw-bold"><i class="fa-solid fa-plus-circle me-1"></i> Risk Escalation Drivers:</span>
                                        <ul class="small text-secondary ps-3 mt-1">
                                            ${exp?.human_readable_explanation?.key_risk_points ? exp.human_readable_explanation.key_risk_points.map(p => `<li>${p}</li>`).join('') : 'None'}
                                        </ul>
                                    </div>
                                    <div class="col-6">
                                        <span class="small text-success fw-bold"><i class="fa-solid fa-minus-circle me-1"></i> Mitigating Trust Drivers:</span>
                                        <ul class="small text-secondary ps-3 mt-1">
                                            ${exp?.human_readable_explanation?.key_trust_points ? exp.human_readable_explanation.key_trust_points.map(p => `<li>${p}</li>`).join('') : 'None'}
                                        </ul>
                                    </div>
                                </div>
                            </div>
                            <div class="modal-footer border-secondary">
                                <button type="button" class="btn btn-secondary btn-sm" data-bs-dismiss="modal">Close</button>
                            </div>
                        </div>
                    </div>
                </div>
            `;

            const existing = document.getElementById("auditDetailModal");
            if (existing) existing.remove();

            document.body.insertAdjacentHTML("beforeend", modalHtml);
            const modal = new bootstrap.Modal(document.getElementById("auditDetailModal"));
            modal.show();
        });
}

// ========================================================
// 7. BATCH CSV DATASET UPLOAD PAGE
// ========================================================
function initBatchUploadPage() {
    const uploadForm = document.getElementById("batchUploadForm");
    if (!uploadForm) return;

    uploadForm.addEventListener("submit", function (e) {
        e.preventDefault();
        const fileInput = document.getElementById("csvFileInput");
        if (!fileInput.files || fileInput.files.length === 0) {
            alert("Please select a CSV file.");
            return;
        }

        const formData = new FormData();
        formData.append("file", fileInput.files[0]);

        const uploadBtn = document.getElementById("uploadSubmitBtn");
        const progressBox = document.getElementById("batchProgressBox");
        progressBox.classList.remove("d-none");
        uploadBtn.disabled = true;

        fetch("/api/batch-upload", {
            method: "POST",
            body: formData
        })
        .then(res => res.json())
        .then(res => {
            uploadBtn.disabled = false;
            progressBox.classList.add("d-none");

            if (!res.success) {
                alert("Upload failed: " + res.error);
                return;
            }

            // Display results
            document.getElementById("batchResultsCard").classList.remove("d-none");
            document.getElementById("batchTotalRows").innerText = res.total_rows.toLocaleString();
            document.getElementById("batchFraudCount").innerText = res.fraud_detected.toLocaleString();
            document.getElementById("batchFraudPct").innerText = `${res.fraud_rate_pct}%`;
            document.getElementById("batchAvgLatency").innerText = `${res.avg_latency_per_row_ms} ms`;

            // Download link
            document.getElementById("downloadScoredLink").href = `/api/download-scored/${res.saved_file}`;

            // Render Preview Table
            const tbody = document.getElementById("batchPreviewTbody");
            tbody.innerHTML = res.preview.map(row => `
                <tr>
                    <td>${row.step}</td>
                    <td><span class="badge bg-secondary">${row.type}</span></td>
                    <td class="font-monospace">$${Number(row.amount).toLocaleString()}</td>
                    <td class="font-monospace">${row.oldbalanceOrg}</td>
                    <td class="font-monospace">${row.newbalanceOrig}</td>
                    <td class="font-monospace fw-bold text-cyan">${(row.fraud_risk_score * 100).toFixed(1)}%</td>
                    <td><span class="badge badge-tier-${row.risk_tier}">${row.risk_tier}</span></td>
                </tr>
            `).join("");
        })
        .catch(err => {
            uploadBtn.disabled = false;
            progressBox.classList.add("d-none");
            console.error("Batch upload error:", err);
        });
    });
}

function debounce(func, wait) {
    let timeout;
    return function (...args) {
        clearTimeout(timeout);
        timeout = setTimeout(() => func.apply(this, args), wait);
    };
}
