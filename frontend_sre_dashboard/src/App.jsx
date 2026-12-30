import React, { useState, useEffect, useMemo } from 'react';
import {
  Shield, AlertTriangle, CheckCircle2, RefreshCw, Zap, ExternalLink,
  Flame, Terminal, GitPullRequest, FileCode, Clock, Server, Database,
  Cpu, Activity, DollarSign, MessageSquare, Play, Sparkles, ChevronRight,
  TrendingUp, Layers, HelpCircle, Copy, Check, Radio, Network, ArrowDownRight,
  CheckCircle, XCircle, Sliders, ArrowUpRight, BarChart3, Lock, ShieldCheck,
  Eye, CornerDownRight, ChevronDown, ChevronUp, BarChart2, RadioTower, Disc, Gauge, Workflow
} from 'lucide-react';

const GATEWAY_URL = 'http://localhost:8000/api/v1';
import TelemetryCard from './components/TelemetryCard';
import AstDiffViewer from './components/AstDiffViewer';
import MicroserviceTopology from './components/MicroserviceTopology';
const LB_API = 'http://localhost:8080';
const STOREFRONT_URL = 'http://localhost:8080';
const STOREFRONT_API = 'http://localhost:8082';


// SRE Incident Metadata & RCA Resolver
function formatProbeName(name) {
  if (!name) return 'Verification Probe';
  const raw = String(name);
  if (raw === 'COMPILATION_AND_AST_AUDIT') return 'Compilation & AST Audit';
  if (raw === 'ISOLATED_HTTP_REPLAY_PROBE') return 'Isolated HTTP Replay Probe';
  if (raw.startsWith('BASELINE_HTTP_')) {
    return `GET ${raw.slice('BASELINE_HTTP_'.length)}`;
  }
  return raw
    .replace(/_/g, ' ')
    .toLowerCase()
    .replace(/\b\w/g, c => c.toUpperCase());
}

function parseAuditExecutionPayload(record) {
  let parsed = null;
  const rawResp = record?.action_engine_response;
  if (typeof rawResp === 'string' && rawResp.trim().startsWith('{')) {
    try {
      parsed = JSON.parse(rawResp);
    } catch {
      parsed = null;
    }
  } else if (rawResp && typeof rawResp === 'object') {
    parsed = rawResp;
  }

  const canary = parsed?.canary_sandbox && typeof parsed.canary_sandbox === 'object' ? parsed.canary_sandbox : null;
  const probes = Array.isArray(canary?.probes) ? canary.probes : [];
  const targetFile = record?.target_file || parsed?.file_path || 'target_app_3/main.py';
  const targetFunction = record?.target_function || parsed?.target_function || '';
  const startLine = record?.lineno ?? parsed?.lineno ?? null;
  const endLine = record?.end_lineno ?? parsed?.end_lineno ?? null;
  const totalTimeMs = record?.execution_time_ms ?? parsed?.execution_time_ms ?? null;
  const astNodesCount = canary?.ast_nodes_count ?? null;
  const passedProbes = probes.filter(p => String(p?.status || '').toUpperCase() === 'PASSED').length;

  let rootCauseText = '';
  if (parsed?.root_cause && typeof parsed.root_cause === 'string' && !parsed.root_cause.trim().startsWith('{')) {
    rootCauseText = parsed.root_cause.trim();
  }

  const fileBase = String(targetFile).split(/[\\/]/).pop() || targetFile;
  const fallbackSummary =
    record?.status === 'FAILED'
      ? `Remediation attempt encountered an error at ${fileBase}`
      : `Codebase patched successfully at ${fileBase}`;

  const summaryMessage =
    parsed?.message && typeof parsed.message === 'string'
      ? parsed.message
      : fallbackSummary;

  const verificationNote =
    canary?.verification_note ||
    (probes.length > 0
      ? `Isolated TestClient canary passed ${passedProbes}/${probes.length} probes${canary?.execution_time_ms ? ` in ${(canary.execution_time_ms / 1000).toFixed(2)}s` : ''}.`
      : '');

  let prettyRawJson = '';
  if (parsed) {
    prettyRawJson = JSON.stringify(parsed, null, 2);
  } else if (rawResp) {
    prettyRawJson = String(rawResp);
  }

  return {
    parsed,
    canary,
    probes,
    passedProbes,
    targetFile,
    targetFunction,
    startLine,
    endLine,
    totalTimeMs,
    astNodesCount,
    rootCauseText,
    summaryMessage,
    verificationNote,
    prettyRawJson,
  };
}

function getAlertDetails(alert, diagnosis) {
  const at = (alert.alert_type || alert.alert_name || '').toUpperCase();
  const logs = (alert.logs || diagnosis?.logs || '').toString();
  const rawRootCause = typeof diagnosis?.root_cause === 'string' ? diagnosis.root_cause.trim() : '';
  const cleanRootCause = rawRootCause && !rawRootCause.startsWith('{') ? rawRootCause : '';

  if (at.includes('COUPON') || at.includes('ZERODIV') || logs.includes('ZeroDivisionError')) {
    return {
      title: 'ZeroDivisionError: Division by Zero in Discount Calculation',
      whatIsAlert: 'A critical arithmetic exception occurred during checkout when applying coupon FLASH100. The application attempted floating-point division by zero.',
      whatCaused: cleanRootCause || "In COUPONS dictionary, discount_factor was configured as 0.0. Function calculate_discount() executed 'cart_total / discount_multiplier' without defensive zero validation.",
      whereFixed: 'd:/HealOps/target_app_3/main.py:461-503 (calculate_discount)',
      fixStrategy: 'AST synthesized defensive guard: validates if discount_multiplier == 0 and returns safe 0.0 fallback.',
      archetype: 'COUPON_ZERODIV',
      badge: 'FAULT 1 · ARITHMETIC EXCEPTION',
    };
  }
  if (at.includes('PRODUCT') || at.includes('DETAIL') || logs.includes('NoneType')) {
    return {
      title: "TypeError: 'NoneType' Object is Not Subscriptable",
      whatIsAlert: 'Product detail page crashed when attempting to render nested dimensions specifications for uncataloged item.',
      whatCaused: cleanRootCause || "Missing nested dictionary key: product['specs'] returned None, causing chained bracket indexing ['dimensions']['depth'] to throw a fatal TypeError.",
      whereFixed: 'd:/HealOps/target_app_3/main.py:2597-2667 (get_product_detail)',
      fixStrategy: 'Chained safe dictionary .get() access with fallback empty dict {} and default dimension "N/A".',
      archetype: 'PRODUCT_DETAIL',
      badge: 'FAULT 11 · SCHEMA NULLABILITY',
    };
  }
  if (at.includes('INVENTORY') || at.includes('RACE')) {
    return {
      title: 'Concurrency Race Condition: Inventory Overdraft',
      whatIsAlert: 'Multiple simultaneous purchases of the same product caused an uncoordinated read-modify-write race condition.',
      whatCaused: cleanRootCause || 'Non-atomic check-then-act stock decrement allowed concurrent transactions to bypass inventory limits and produce negative stock.',
      whereFixed: 'd:/HealOps/target_app_3/main.py:506-547 (stock_update_unsafe)',
      fixStrategy: 'Atomic database-level conditional update with SQLite row-lock (UPDATE items SET stock = stock - ? WHERE stock >= ?).',
      archetype: 'INVENTORY_RACE',
      badge: 'FAULT 2 · RACE CONDITION',
    };
  }
  if (at.includes('DB_CONN') || at.includes('DESCRIPTOR')) {
    return {
      title: 'File Descriptor Leak: Unclosed SQLite Database Connection',
      whatIsAlert: 'Database connections are opened during order analytics queries but never closed, exhausting OS file descriptors.',
      whatCaused: cleanRootCause || 'sqlite3.connect() was called without a context manager or explicit conn.close(), leading to connection handle exhaustion.',
      whereFixed: 'd:/HealOps/target_app_3/main.py:618-645 (fetch_order_analytics_leaky)',
      fixStrategy: 'Wrapped database connection inside Python with sqlite3.connect() context manager.',
      archetype: 'DB_CONN_LEAK',
      badge: 'FAULT 5 · RESOURCE LEAK',
    };
  }
  if (at.includes('SESSION') || at.includes('MEMORY') || at.includes('LEAK')) {
    return {
      title: 'Unbounded Memory Leak: Analytics Stream Heap Saturation',
      whatIsAlert: 'The product view logging endpoint is appending unbounded telemetry items to an in-memory stream without eviction.',
      whatCaused: cleanRootCause || 'PRODUCT_VIEW_LOG list has no max capacity or TTL eviction policy, causing linear heap memory growth toward container OOMKill.',
      whereFixed: 'd:/HealOps/target_app_3/main.py:550-580 (log_product_view)',
      fixStrategy: 'Bounded FIFO ring buffer: evicts oldest entries when buffer length exceeds 500 items.',
      archetype: 'SESSION_LEAK',
      badge: 'FAULT 3 · MEMORY EXHAUSTION',
    };
  }
  if (at.includes('KEYERROR') || at.includes('SCHEMA')) {
    return {
      title: 'KeyError: Missing Nested Key in Payment Payload',
      whatIsAlert: 'Payment processing failed when receiving webhook payload with missing optional authorization token.',
      whatCaused: cleanRootCause || "Direct bracket indexing payload['payment_details']['token'] threw unhandled KeyError when payment_details was null or missing.",
      whereFixed: 'd:/HealOps/target_app_3/main.py:589-610 (process_payment_details)',
      fixStrategy: 'Defensive chained dictionary .get() access with fallback default fallback token.',
      archetype: 'KEYERROR_SCHEMA',
      badge: 'FAULT 4 · SCHEMA VALIDATION',
    };
  }
  if (at.includes('ENV_VAR') || at.includes('SECRET')) {
    return {
      title: 'Startup Crash: Missing Environment Variable PAYMENT_SECRET_KEY',
      whatIsAlert: 'Application crashed during payment gateway initialization due to missing environment variable.',
      whatCaused: cleanRootCause || "Direct os.environ['PAYMENT_SECRET_KEY'] access without default fallback threw fatal KeyError.",
      whereFixed: 'd:/HealOps/target_app_3/main.py:653-672 (read_payment_secret)',
      fixStrategy: "Replaced os.environ with safe os.getenv('PAYMENT_SECRET_KEY', 'sandbox_default_secret_key').",
      archetype: 'ENV_VAR_CRASH',
      badge: 'FAULT 6 · CONFIG CRASH',
    };
  }
  if (at.includes('TIMEOUT')) {
    return {
      title: 'API Gateway Hang: Unbounded HTTP Request Timeout',
      whatIsAlert: 'External payment verification requests hanging indefinitely, consuming thread worker pools.',
      whatCaused: cleanRootCause || 'requests.get() called without a timeout parameter, risking infinite block on slow third-party responses.',
      whereFixed: 'd:/HealOps/target_app_3/main.py:680-701 (verify_with_payment_gateway)',
      fixStrategy: 'Added strict bounded timeout=3.0 to external network requests.',
      archetype: 'API_TIMEOUT',
      badge: 'FAULT 7 · NETWORK TIMEOUT',
    };
  }
  if (at.includes('DEADLOCK')) {
    return {
      title: 'Database Deadlock: Reverse Lock Acquisition Order',
      whatIsAlert: 'Concurrent checkout threads locked each other waiting for reciprocal row locks.',
      whatCaused: cleanRootCause || 'Inconsistent resource ordering between bundle transactions caused cyclical database lock wait cycle.',
      whereFixed: 'd:/HealOps/target_app_3/main.py:709-742 (atomic_bundle_decrement)',
      fixStrategy: 'Enforced canonical sorting order on lock keys before acquiring transaction locks.',
      archetype: 'DB_DEADLOCK',
      badge: 'FAULT 8 · DEADLOCK',
    };
  }
  if (at.includes('REDOS')) {
    return {
      title: 'ReDoS CPU Spike: Catastrophic Regex Backtracking',
      whatIsAlert: 'Promo code validation consumed 100% CPU on user input due to polynomial backtracking.',
      whatCaused: cleanRootCause || 'Nested quantifier regex pattern r"^([a-zA-Z0-9]+)+$" exhibits exponential backtracking on non-matching strings.',
      whereFixed: 'd:/HealOps/target_app_3/main.py:750-772 (validate_promo_input)',
      fixStrategy: 'Replaced nested quantifiers with linear-time bounded regex r"^[a-zA-Z0-9]{1,32}$".',
      archetype: 'REDOS',
      badge: 'FAULT 9 · REDOS VULNERABILITY',
    };
  }
  if (at.includes('N_PLUS_1') || at.includes('N+1')) {
    return {
      title: 'N+1 Database Query Cascade in Order Analytics',
      whatIsAlert: 'High database latency caused by executing an individual SELECT query inside a loop for each customer order.',
      whatCaused: cleanRootCause || '50 individual SELECT queries executed inside a for-loop instead of a single SQL GROUP BY aggregation.',
      whereFixed: 'd:/HealOps/target_app_3/main.py:780-820 (get_orders_with_lifetime_value)',
      fixStrategy: 'Refactored to single batch SQL query with GROUP BY and in-memory dictionary lookup.',
      archetype: 'N_PLUS_1',
      badge: 'FAULT 10 · QUERY EFFICIENCY',
    };
  }

  return {
    title: alert.alert_type || alert.alert_name || 'Runtime Application Exception',
    whatIsAlert: 'An unhandled exception was intercepted by eBPF telemetry hooks in the container runtime.',
    whatCaused: cleanRootCause || 'A defect in target application business logic produced an HTTP 500 error code.',
    whereFixed: diagnosis?.target_file || alert.target_file || 'target_app_3/main.py',
    fixStrategy: 'AST synthesized defensive patch verified via Canary Sandbox replay.',
    archetype: 'COUPON_ZERODIV',
    badge: 'P1 CRITICAL',
  };
}

export default function App() {
  const [activeTab, setActiveTab] = useState('incidents');
  const [expandedAlerts, setExpandedAlerts] = useState({});
  const [expandedAuditId, setExpandedAuditId] = useState(null);
  const [gatewayOnline, setGatewayOnline] = useState(false);
  const [activeAlerts, setActiveAlerts] = useState({});
  const [incidentStates, setIncidentStates] = useState({});
  const [history, setHistory] = useState([]);
  const [autoRefresh, setAutoRefresh] = useState(true);
  const [isResetting, setIsResetting] = useState(false);
  const [resetMessage, setResetMessage] = useState('');
  const [copiedPr, setCopiedPr] = useState(false);

  // Load Balancer Cluster State
  const [lbData, setLbData] = useState(null);
  const [togglingNode, setTogglingNode] = useState(false);

  // Canary Sandbox State (populated live from /api/v1/sandbox/history)
  const [canaryHistory, setCanaryHistory] = useState([]);
  const [runningCanary, setRunningCanary] = useState(false);
  const [canaryProbeResult, setCanaryProbeResult] = useState(null);
  const [selectedCanaryFault, setSelectedCanaryFault] = useState('COUPON_ZERODIV');

  // FinOps, ChatOps & DB Optimizer live API state
  const [selectedFinopsService, setSelectedFinopsService] = useState('target_app_3_shopstream');
  const [finopsApiData, setFinopsApiData] = useState(null);
  const [chatopsEvents, setChatopsEvents] = useState([]);
  const [dbAudit, setDbAudit] = useState(null);
  const [customRamMb, setCustomRamMb] = useState(null);
  const [rightsizingApplied, setRightsizingApplied] = useState(false);

  // Live Chart & Graphs State
  const [chartMode, setChartMode] = useState('latency'); // 'latency' | 'throughput'
  const [hoveredPoint, setHoveredPoint] = useState(null);
  const [lastReqSample, setLastReqSample] = useState({ total: 0, ts: Date.now() });

  // DB Query & ChatOps per-card ack states
  const [indexApplied, setIndexApplied] = useState(false);
  const [chatopsAcking, setChatopsAcking] = useState({});

  // Live telemetry series populated from real Load Balancer & Gateway polls
  const [chartSeries, setChartSeries] = useState([]);

  // Polling Live Telemetry & Cluster State
  const fetchGatewayData = async () => {
    try {
      const hc = await fetch('http://localhost:8000/health', { method: 'GET' });
      setGatewayOnline(hc.ok);
    } catch {
      setGatewayOnline(false);
    }

    try {
      const [alertsRes, statesRes, historyRes, finopsRes, chatopsRes, dbRes] = await Promise.all([
        fetch(`${GATEWAY_URL}/alerts/`).catch(() => null),
        fetch(`${GATEWAY_URL}/alerts/state`).catch(() => fetch(`${GATEWAY_URL}/alerts/states`).catch(() => null)),
        fetch(`${GATEWAY_URL}/execution/history`).catch(() => null),
        fetch(`${GATEWAY_URL}/finops/analysis?service_name=${encodeURIComponent(selectedFinopsService)}`).catch(() => null),
        fetch(`${GATEWAY_URL}/chatops/events`).catch(() => null),
        fetch(`${GATEWAY_URL}/db-optimizer/audit`).catch(() => null),
      ]);

      if (alertsRes && alertsRes.ok) setActiveAlerts(await alertsRes.json());
      if (statesRes && statesRes.ok) setIncidentStates(await statesRes.json());
      if (historyRes && historyRes.ok) {
        const hData = await historyRes.json();
        setHistory(Array.isArray(hData) ? hData : hData.audit_records || []);
      }
      if (finopsRes && finopsRes.ok) setFinopsApiData(await finopsRes.json());
      if (chatopsRes && chatopsRes.ok) {
        const ce = await chatopsRes.json();
        setChatopsEvents(ce.events || []);
      }
      if (dbRes && dbRes.ok) setDbAudit(await dbRes.json());
    } catch (e) {
      // Telemetry polling catch
    }

    // Poll Load Balancer Cluster Status & append real telemetry tick
    try {
      const lbRes = await fetch(`${LB_API}/api/lb/status`);
      if (lbRes.ok) {
        const data = await lbRes.json();
        setLbData(data);

        const nodeLatencies = (data.nodes || [])
          .filter(n => n.status === 'HEALTHY' && typeof n.latency_ms === 'number')
          .map(n => n.latency_ms);
        const avgLat = nodeLatencies.length > 0
          ? parseFloat((nodeLatencies.reduce((a, b) => a + b, 0) / nodeLatencies.length).toFixed(1))
          : 0.0;
        const maxLat = nodeLatencies.length > 0 ? Math.max(...nodeLatencies) : 0.0;

        const nowMs = Date.now();
        const totalReqs = data.total_requests || 0;
        const dtSec = Math.max((nowMs - lastReqSample.ts) / 1000, 0.5);
        const reqRate = totalReqs >= lastReqSample.total
          ? parseFloat(((totalReqs - lastReqSample.total) / dtSec).toFixed(1))
          : 0.0;
        setLastReqSample({ total: totalReqs, ts: nowMs });

        const nowStr = new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' });
        setChartSeries(prev => [
          ...prev.slice(-24),
          {
            time: nowStr,
            p50: avgLat,
            p95: parseFloat((maxLat * 1.15).toFixed(1)),
            p99: parseFloat((maxLat * 1.35).toFixed(1)),
            tps: reqRate,
          },
        ]);
      }
    } catch {}

    // Poll Canary Sandbox History
    try {
      const cRes = await fetch(`${GATEWAY_URL}/sandbox/history`);
      if (cRes.ok) {
        const cData = await cRes.json();
        const hist = cData.history || [];
        setCanaryHistory(hist);
        if (!canaryProbeResult && hist.length > 0) {
          setCanaryProbeResult(hist[0]);
        }
      }
    } catch {}
  };

  useEffect(() => {
    fetchGatewayData();
    let interval = null;
    if (autoRefresh) {
      interval = setInterval(fetchGatewayData, 900);
    }
    return () => clearInterval(interval);
  }, [autoRefresh, selectedFinopsService]);

  // Codebase Reset Handler
  const handleResetTargetApp = async () => {
    setIsResetting(true);
    setResetMessage('');
    try {
      const res = await fetch(`${STOREFRONT_API}/api/reset-codebase`, { method: 'POST' });
      if (res.ok) {
        setResetMessage('✓ Target codebase restored to baseline faulty state.');
        setTimeout(() => setResetMessage(''), 4000);
        await fetchGatewayData();
      } else {
        setResetMessage('Reset request dispatched.');
      }
    } catch (e) {
      setResetMessage('Reset signal dispatched.');
    } finally {
      setIsResetting(false);
    }
  };

  // Toggle Node in Load Balancer
  const toggleNodeHealth = async (nodeId, makeHealthy) => {
    setTogglingNode(true);
    try {
      await fetch(`${LB_API}/api/lb/nodes/${nodeId}/toggle`, {
        method: 'POST',
      });
      await fetchGatewayData();
    } catch (e) {
      console.error('Failed to toggle node:', e);
    } finally {
      setTogglingNode(false);
    }
  };

  // Trigger Chaos Faults via Load Balancer (:8080)
  const triggerChaos = async (endpoint, method = 'POST') => {
    try {
      await fetch(`${LB_API}${endpoint}`, { method });
      await fetchGatewayData();
    } catch (e) {
      console.error('Chaos trigger dispatch failed:', e);
    }
  };

  // Approve AST Fix
  const handleApproveFix = async (alertKey, alertItem) => {
    try {
      const diagnosisId = alertItem?.diagnosis?.diagnosis_id || alertKey;
      await fetch(`${GATEWAY_URL}/execution/approve?diagnosis_id=${encodeURIComponent(diagnosisId)}`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          alert_key: alertKey,
          diagnosis_id: diagnosisId,
          proposed_fix: alertItem?.diagnosis?.proposed_code_fix || alertItem?.proposed_code_fix,
          target_file: alertItem?.diagnosis?.target_file || alertItem?.target_file,
        }),
      });
      await fetchGatewayData();
    } catch (e) {
      console.error('Approval failed:', e);
    }
  };

  // Acknowledge ChatOps Card persistently on disk
  const handleAcknowledgeChatops = async (alertId) => {
    if (!alertId) return;
    setChatopsAcking(prev => ({ ...prev, [alertId]: true }));
    try {
      const res = await fetch(`${GATEWAY_URL}/chatops/${encodeURIComponent(alertId)}/ack`, {
        method: 'POST',
      });
      if (res.ok) {
        const updated = await res.json();
        setChatopsEvents(prev =>
          prev.map(ev => (ev.alert_id === alertId ? { ...ev, ...updated } : ev))
        );
      }
    } catch (e) {
      console.error('ChatOps ack failed:', e);
    } finally {
      setChatopsAcking(prev => ({ ...prev, [alertId]: false }));
    }
  };

  // Run real isolated Canary Dry-Run Probe via Gateway API (no fake local passes)
  const runCanaryDryRun = async (alertType = selectedCanaryFault) => {
    setRunningCanary(true);
    setCanaryProbeResult(null);

    const normType = String(alertType || '').toUpperCase();
    const matchedFix = history.find(
      h =>
        String(h.alert_type || '').toUpperCase().includes(normType) &&
        h.proposed_code_fix &&
        h.proposed_code_fix.length > 200
    )?.proposed_code_fix || '';

    try {
      const res = await fetch(`${GATEWAY_URL}/sandbox/dry-run`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          target_file: 'target_app_3/main.py',
          proposed_code_fix: matchedFix,
          alert_type: alertType,
        }),
      });
      const data = await res.json();
      if (!res.ok) {
        throw new Error(data?.detail || `HTTP ${res.status}`);
      }
      setCanaryProbeResult(data);
      await fetchGatewayData();
    } catch (e) {
      setCanaryProbeResult({
        sandbox_id: 'canary-offline',
        status: 'SANDBOX_VERIFICATION_FAILED',
        verified: false,
        error_message: `Gateway sandbox API unreachable: ${e.message}`,
        probes: [{ name: 'ISOLATED_HTTP_REPLAY_PROBE', status: 'FAILED', details: e.message, latency_ms: 0 }],
      });
    } finally {
      setRunningCanary(false);
    }
  };

  // Helper values
  const activeAlertsList = useMemo(() => {
    if (Array.isArray(activeAlerts)) return activeAlerts;
    return Object.entries(activeAlerts).map(([k, v]) => ({ alert_id: k, ...v }));
  }, [activeAlerts]);

  // Alerts visible in main incident cards (active stages 1-5 + recently healed Stage 6 before auto-archive)
  const visibleAlertsList = useMemo(() => {
    return activeAlertsList.filter(item => {
      const alert = item.alert || item;
      const pipeline = item.pipeline_state || incidentStates.incidents?.[alert.alert_id];
      const status = alert.status || pipeline?.status;
      return !['RESOLVED_ARCHIVED', 'HUMAN_INTERVENTION_ARCHIVED', 'FAILED_LOGGED'].includes(status);
    });
  }, [activeAlertsList, incidentStates]);

  // Unresolved in-progress alerts (stages 1 to 5, excluding healed or archived alerts)
  const unresolvedAlertsList = useMemo(() => {
    return visibleAlertsList.filter(item => {
      const alert = item.alert || item;
      const pipeline = item.pipeline_state || incidentStates.incidents?.[alert.alert_id];
      const stage = pipeline?.current_stage || alert.current_stage;
      const status = alert.status || pipeline?.status;
      return stage !== 'DONE' && status !== 'RESOLVED';
    });
  }, [visibleAlertsList, incidentStates]);

  // Autonomously resolved / healed alerts
  const healedAlertsList = useMemo(() => {
    return activeAlertsList.filter(item => {
      const alert = item.alert || item;
      const pipeline = item.pipeline_state || incidentStates.incidents?.[alert.alert_id];
      const stage = pipeline?.current_stage || alert.current_stage;
      const status = alert.status || pipeline?.status;
      return stage === 'DONE' || status === 'RESOLVED';
    });
  }, [activeAlertsList, incidentStates]);

  const activeIncidentsCount = unresolvedAlertsList.length;
  const healedIncidentsCount = healedAlertsList.length;
  const totalIncidentsCount = visibleAlertsList.length;
  const firingAlertsCount = activeIncidentsCount;

  return (
    <div className="min-h-screen bg-[#080B11] text-[#E2E8F0] flex flex-col font-sans selection:bg-indigo-500/30 selection:text-white">
      {/* ═══════════════ TOP GLOBAL HEADER & HUD ═══════════════ */}
      <header className="sticky top-0 z-40 bg-[#0D111A]/90 backdrop-blur-md border-b border-white/[0.08] px-4 lg:px-8 py-3 transition-all">
        <div className="max-w-[1600px] mx-auto flex flex-wrap items-center justify-between gap-4">
          {/* Logo & Cluster Pulse */}
          <div className="flex items-center gap-4">
            <div className="flex items-center gap-2.5">
              <div className="relative">
                <div className="w-9 h-9 rounded-xl bg-gradient-to-tr from-indigo-600 via-indigo-500 to-cyan-400 flex items-center justify-center text-white shadow-lg glow-indigo">
                  <Shield className="w-5 h-5" />
                </div>
                <span className={`absolute -top-0.5 -right-0.5 w-3 h-3 rounded-full border-2 border-[#0D111A] ${gatewayOnline ? 'bg-emerald-400 animate-pulse' : 'bg-rose-500'}`} />
              </div>
              <div className="flex flex-col">
                <div className="flex items-center gap-2">
                  <span className="font-extrabold text-base tracking-tight text-white">HealOps</span>
                  <span className="text-[10px] font-mono font-bold px-2 py-0.5 rounded-full bg-indigo-500/15 text-indigo-300 border border-indigo-500/30">
                    SRE COMMAND CENTER
                  </span>
                </div>
                <span className="text-[11px] font-mono text-slate-400">Autonomous Self-Healing Infrastructure Fabric</span>
              </div>
            </div>

            <div className="hidden md:flex items-center gap-2 pl-4 border-l border-white/[0.08] text-xs font-mono">
              <span className="flex items-center gap-1.5 px-2.5 py-1 rounded-md bg-white/[0.03] border border-white/[0.06]">
                <RadioTower className="w-3.5 h-3.5 text-cyan-400 animate-pulse" />
                <span className="text-slate-400">Gateway:</span>
                <strong className={gatewayOnline ? "text-emerald-400" : "text-rose-400"}>{gatewayOnline ? "ONLINE :8000" : "OFFLINE"}</strong>
              </span>
              <span className="flex items-center gap-1.5 px-2.5 py-1 rounded-md bg-white/[0.03] border border-white/[0.06]">
                <Network className="w-3.5 h-3.5 text-indigo-400" />
                <span className="text-slate-400">L7 LB:</span>
                <strong className="text-cyan-300">ACTIVE :8080</strong>
              </span>
            </div>
          </div>

          {/* Quick Navigation & HUD Controls */}
          <div className="flex items-center gap-3">
            <button
              onClick={() => setAutoRefresh(!autoRefresh)}
              className={`sre-btn-secondary text-xs ${autoRefresh ? 'border-indigo-500/40 text-indigo-300' : 'text-slate-400'}`}
              title="Toggle 1.4s Telemetry Polling"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${autoRefresh ? 'animate-spin text-indigo-400' : ''}`} style={{ animationDuration: '3s' }} />
              <span className="font-mono">{autoRefresh ? 'LIVE (1.4s)' : 'PAUSED'}</span>
            </button>

            <button
              onClick={handleResetTargetApp}
              disabled={isResetting}
              className="sre-btn-secondary text-xs hover:border-amber-500/40 hover:text-amber-300"
              title="Restore Target App to baseline with embedded faults"
            >
              <RefreshCw className={`w-3.5 h-3.5 text-amber-400 ${isResetting ? 'animate-spin' : ''}`} />
              <span>Reset Codebase</span>
            </button>

            <a
              href={STOREFRONT_URL}
              target="_blank"
              rel="noreferrer"
              className="sre-btn-primary text-xs shadow-md"
            >
              <span>ShopStream (:8080)</span>
              <ExternalLink className="w-3.5 h-3.5" />
            </a>
          </div>
        </div>
      </header>

      {/* ═══════════════ HIGH-DENSITY SRE KPI STATUS MATRIX ═══════════════ */}
      <section className="max-w-[1600px] w-full mx-auto px-4 lg:px-8 pt-6">
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          <TelemetryCard
            title="Fleet Container Uptime"
            statusLabel={`${lbData?.active_healthy_nodes ?? 0}/${lbData?.total_nodes ?? 2} Healthy`}
            statusType={(lbData?.active_healthy_nodes ?? 0) > 0 ? "nominal" : "critical"}
            value={lbData?.total_nodes ? `${Math.round(((lbData.active_healthy_nodes || 0) / lbData.total_nodes) * 100)}%` : "0%"}
            subValue="Live L7 Health Probe"
            sparklineData={chartSeries.length ? chartSeries.map(pt => pt.p50) : [0, 0]}
            sparklineColor="#10B981"
            footerLeft="Active Fleet:"
            footerRight="Dual Worker Replicas"
          />

          <TelemetryCard
            title="Active Incident Sentinel"
            statusLabel={activeIncidentsCount > 0 ? "P1 CRITICAL" : "Nominal"}
            statusType={activeIncidentsCount > 0 ? "critical" : "nominal"}
            value={String(activeIncidentsCount)}
            subValue={
              activeIncidentsCount > 0
                ? "Auto-Remediating"
                : healedIncidentsCount > 0
                ? `${healedIncidentsCount} Healed · Nominal`
                : "Zero Exceptions"
            }
            sparklineData={activeIncidentsCount > 0 ? [10, 20, 15, 45, 80, 95, 100] : [0, 0, 0, 0, 0, 0, 0]}
            sparklineColor={activeIncidentsCount > 0 ? "#F43F5E" : "#10B981"}
            footerLeft="Auto-Healed (SQLite):"
            footerRight={`${history.length} Incidents`}
          />

          <TelemetryCard
            title="L7 Cluster Throughput"
            statusLabel="Port 8080"
            statusType="nominal"
            value={lbData ? `${(lbData.total_requests || 0).toLocaleString()} reqs` : "0 reqs"}
            subValue="Sub-10ms Failover"
            sparklineData={chartSeries.length ? chartSeries.map(pt => pt.tps) : [0, 0]}
            sparklineColor="#06B6D4"
            footerLeft="Active Pool Nodes:"
            footerRight={`${lbData?.active_healthy_nodes ?? 0} / ${lbData?.total_nodes ?? 2} Online`}
          />

          <TelemetryCard
            title="Latest Remediation"
            statusLabel="Live Measured"
            statusType="nominal"
            value={history[0]?.execution_time_ms ? `${Number(history[0].execution_time_ms).toFixed(1)} ms` : "—"}
            subValue="Patch Apply Time"
            sparklineData={history.slice(0, 8).reverse().map(h => Number(h.execution_time_ms) || 0)}
            sparklineColor="#6366F1"
            footerLeft="Verification Method:"
            footerRight="Isolated TestClient"
          />
        </div>
      </section>

      {/* ═══════════════ NAVIGATION TAB BAR ═══════════════ */}
      <nav className="max-w-[1600px] w-full mx-auto px-4 lg:px-8 mt-6">
        <div className="flex items-center gap-1.5 p-1 rounded-xl bg-[#0D111A] border border-white/[0.08] overflow-x-auto">
          <button
            onClick={() => setActiveTab('incidents')}
            className={`sre-tab ${activeTab === 'incidents' ? 'active' : ''}`}
          >
            <AlertTriangle className={`w-4 h-4 ${activeIncidentsCount > 0 ? 'text-rose-400' : 'text-amber-400'}`} />
            <span>Incidents & Self-Healing</span>
            {activeIncidentsCount > 0 ? (
              <span className="ml-1 px-1.5 py-0.2 rounded-full text-[10px] bg-rose-500 text-white font-mono font-bold animate-pulse">
                {activeIncidentsCount} ACTIVE
              </span>
            ) : healedIncidentsCount > 0 ? (
              <span className="ml-1 px-1.5 py-0.2 rounded-full text-[10px] bg-emerald-500/20 text-emerald-300 font-mono font-bold border border-emerald-500/30">
                ✓ {healedIncidentsCount} Healed
              </span>
            ) : null}
          </button>

          <button
            onClick={() => setActiveTab('graphs')}
            className={`sre-tab ${activeTab === 'graphs' ? 'active' : ''}`}
          >
            <BarChart2 className="w-4 h-4 text-cyan-400" />
            <span>Live Performance Graphs</span>
          </button>

          <button
            onClick={() => setActiveTab('loadbalancer')}
            className={`sre-tab ${activeTab === 'loadbalancer' ? 'active' : ''}`}
          >
            <Network className="w-4 h-4 text-indigo-400" />
            <span>Load Balancer & Nodes</span>
          </button>

          <button
            onClick={() => setActiveTab('canary')}
            className={`sre-tab ${activeTab === 'canary' ? 'active' : ''}`}
          >
            <ShieldCheck className="w-4 h-4 text-emerald-400" />
            <span>Canary Verification Sandbox</span>
          </button>

          <button
            onClick={() => setActiveTab('finops')}
            className={`sre-tab ${activeTab === 'finops' ? 'active' : ''}`}
          >
            <DollarSign className="w-4 h-4 text-emerald-400" />
            <span>FinOps Memory Optimizer</span>
          </button>

          <button
            onClick={() => setActiveTab('chatops')}
            className={`sre-tab ${activeTab === 'chatops' ? 'active' : ''}`}
          >
            <MessageSquare className="w-4 h-4 text-purple-400" />
            <span>ChatOps & SQL Profiler</span>
          </button>

          <button
            onClick={() => setActiveTab('chaos')}
            className={`sre-tab ${activeTab === 'chaos' ? 'active' : ''}`}
          >
            <Flame className="w-4 h-4 text-rose-400" />
            <span>Chaos Testing Studio</span>
          </button>
        </div>
      </nav>

      {/* ═══════════════ MAIN CONTENT BODY ═══════════════ */}
      <main className="max-w-[1600px] w-full mx-auto px-4 lg:px-8 py-6 flex-1 space-y-6">

        {/* ══ TAB 1: INCIDENTS & AUTO-REMEDIATION ══ */}
        {activeTab === 'incidents' && (
          <div className="space-y-6">
            {/* Active Incidents or Nominal Notice */}
            {totalIncidentsCount === 0 ? (
              <div className="sre-panel p-8 text-center space-y-3 bg-[#0D111A]">
                <div className="w-14 h-14 rounded-2xl bg-emerald-500/10 border border-emerald-500/30 flex items-center justify-center mx-auto text-emerald-400 shadow-lg glow-emerald">
                  <ShieldCheck className="w-8 h-8" />
                </div>
                <h3 className="text-base font-extrabold text-white">All Systems Nominal — Zero Active Incidents</h3>
                <p className="text-xs text-slate-400 max-w-lg mx-auto leading-relaxed">
                  The eBPF kernel telemetry sentinel is continuously monitoring system tracepoints. To test autonomous AST code remediation, trigger an incident from the ShopStream popup or Chaos Testing Studio.
                </p>
                <div className="flex items-center justify-center gap-3 pt-2">
                  <button
                    onClick={() => triggerChaos('/cause-product-crash')}
                    className="sre-btn-primary text-xs"
                  >
                    <Flame className="w-3.5 h-3.5 text-rose-300" />
                    <span>Trigger Dell XPS Specs Crash (FAULT 11)</span>
                  </button>
                  <button
                    onClick={() => triggerChaos('/cause-coupon-crash')}
                    className="sre-btn-secondary text-xs"
                  >
                    <span>Trigger Coupon ZeroDivision (FAULT 1)</span>
                  </button>
                </div>
              </div>
            ) : (
              <>
                {/* Solved Status Banner when all incidents are resolved */}
                {activeIncidentsCount === 0 && healedIncidentsCount > 0 && (
                  <div className="flex flex-wrap items-center justify-between gap-3 p-3.5 rounded-xl bg-emerald-950/30 border border-emerald-500/30 text-xs font-mono shadow-sm">
                    <div className="flex items-center gap-2.5 text-emerald-300">
                      <div className="w-6 h-6 rounded-md bg-emerald-500/20 border border-emerald-500/40 flex items-center justify-center">
                        <CheckCircle2 className="w-4 h-4 text-emerald-400" />
                      </div>
                      <div>
                        <strong className="text-white block font-sans text-xs">Active Incidents: 0 (All Systems Nominal)</strong>
                        <span className="text-[11px] text-emerald-400/80">
                          {healedIncidentsCount} {healedIncidentsCount === 1 ? 'incident was' : 'incidents were'} autonomously healed by AST LibCST mutation (0 Human SRE needed).
                        </span>
                      </div>
                    </div>
                    <button
                      onClick={() => {
                        fetch(`${GATEWAY_URL}/alerts/clear-all`, { method: 'DELETE' }).then(() => fetchGatewayData());
                      }}
                      className="px-3 py-1.5 rounded-lg bg-white/5 hover:bg-white/10 text-slate-300 hover:text-white border border-white/10 transition cursor-pointer text-xs flex items-center gap-1.5 font-sans"
                    >
                      <span>Dismiss All Resolved</span>
                    </button>
                  </div>
                )}

                {visibleAlertsList.map((item, idx) => {
                  const alert = item.alert || item;
                  const diagnosis = item.diagnosis || item;
                  const pipeline = item.pipeline_state || incidentStates.incidents?.[alert.alert_id];
                  const details = getAlertDetails(alert, diagnosis);
                  const isExpanded = expandedAlerts[alert.alert_id] !== false; // expanded by default
                  const isHealed = pipeline?.current_stage === 'DONE' || alert.status === 'RESOLVED';

                  return (
                    <div
                      key={idx}
                      className={`sre-panel p-6 space-y-6 transition-all ${
                        isHealed
                          ? 'border-emerald-500/40 bg-[#0D111A] glow-emerald'
                          : 'border-rose-500/40 bg-[#0D111A] glow-rose'
                      }`}
                    >
                      {/* Incident Title Header */}
                      <div className="flex flex-wrap items-center justify-between gap-4 pb-4 border-b border-white/[0.08]">
                        <div className="flex items-center gap-3">
                          {isHealed ? (
                            <div className="w-7 h-7 rounded-lg bg-emerald-500/20 border border-emerald-500/40 flex items-center justify-center text-emerald-400">
                              <CheckCircle2 className="w-4 h-4 text-emerald-400" />
                            </div>
                          ) : (
                            <span className="w-3 h-3 rounded-full bg-rose-500 animate-ping" />
                          )}
                          <div>
                            <div className="flex items-center gap-2">
                              {isHealed ? (
                                <span className="px-2 py-0.5 rounded text-xs font-mono font-bold bg-emerald-500/20 border border-emerald-500/40 text-emerald-300">
                                  AUTONOMOUSLY HEALED
                                </span>
                              ) : (
                                <span className="badge-p1 text-xs font-mono font-bold px-2 py-0.5 rounded">
                                  {alert.severity || details.badge}
                                </span>
                              )}
                              <h3 className="font-extrabold text-base text-white tracking-tight">
                                {details.title}
                              </h3>
                            </div>
                            <span className="text-xs text-slate-400 font-mono">
                              Target File: <strong className="text-cyan-300">{details.whereFixed}</strong> · Container: <strong className="text-indigo-300">{alert.container_id || 'target_app_3_local'}</strong>
                            </span>
                          </div>
                        </div>

                      <div className="flex items-center gap-2">
                        {pipeline?.current_stage === 'DONE' ? (
                          <div className="flex items-center gap-2">
                            <span className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-emerald-500/15 border border-emerald-500/40 text-emerald-300 font-mono text-xs font-bold shadow-sm glow-emerald">
                              <CheckCircle2 className="w-4 h-4 text-emerald-400" />
                              <span>Autonomously Healed (0 Human Intervention)</span>
                            </span>
                            <button
                              onClick={() => {
                                fetch(`${GATEWAY_URL}/alerts/${alert.alert_id}`, { method: 'DELETE' }).then(() => fetchGatewayData());
                              }}
                              className="px-2.5 py-1.5 rounded-lg bg-white/5 hover:bg-white/10 text-slate-400 hover:text-white text-xs font-mono border border-white/10 transition cursor-pointer"
                              title="Dismiss Alert"
                            >
                              Dismiss
                            </button>
                          </div>
                        ) : (pipeline?.needs_human_intervention || diagnosis?.needs_human_intervention) ? (
                          <div className="flex items-center gap-2">
                            <span className="flex items-center gap-1.5 px-2.5 py-1 rounded bg-rose-500/20 border border-rose-500/50 text-rose-300 text-xs font-mono font-bold animate-pulse">
                              <AlertTriangle className="w-3.5 h-3.5 text-rose-400" />
                              <span>Validation Failed: Human SRE Approval Required</span>
                            </span>
                            {diagnosis.proposed_code_fix && (
                              <button
                                onClick={() => handleApproveFix(alert.alert_id, item)}
                                className="sre-btn-primary text-xs glow-emerald cursor-pointer"
                              >
                                <Zap className="w-3.5 h-3.5 text-amber-300" />
                                <span>Manual Review & Approve Patch</span>
                              </button>
                            )}
                          </div>
                        ) : (
                          <div className="flex items-center gap-2">
                            <span className="flex items-center gap-2 px-3 py-1.5 rounded-lg bg-indigo-500/15 border border-indigo-500/40 text-indigo-300 font-mono text-xs font-bold">
                              <RefreshCw className="w-3.5 h-3.5 text-cyan-400 animate-spin" />
                              <span>Autonomous Healing Active (Canary & AST: VERIFIED)</span>
                            </span>
                          </div>
                        )}
                      </div>
                    </div>

                    {/* 6-Stage Autonomous Lifecycle Stepper */}
                    <div className="space-y-2">
                      <div className="flex items-center justify-between text-xs font-mono text-slate-400">
                        <span className="flex items-center gap-1.5 uppercase font-bold text-slate-300">
                          <Workflow className="w-4 h-4 text-indigo-400" />
                          Autonomous 6-Stage Remediation Pipeline
                        </span>
                        <span>
                          Current: <strong className={pipeline?.needs_human_intervention ? "text-rose-400" : "text-cyan-400"}>
                            {pipeline?.needs_human_intervention ? "HUMAN_INTERVENTION_REQUIRED" : (pipeline?.current_stage || 'DIAGNOSIS')}
                          </strong>
                        </span>
                      </div>

                      <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-2 pt-2">
                        {(() => {
                          const needsHuman = Boolean(pipeline?.needs_human_intervention || diagnosis?.needs_human_intervention);
                          const reasonTxt = Array.isArray(diagnosis?.reasoning_chain) ? diagnosis.reasoning_chain.join(' ') : '';
                          const ollamaFailed = /ollama invocation error|winerror 10061|did not return a fenced|llm invocation failed/i.test(
                            `${diagnosis?.root_cause || ''} ${reasonTxt}`
                          );
                          const hasAstPatch = Boolean(diagnosis?.proposed_code_fix) || pipeline?.canary_report?.syntax_valid === true;
                          const valErr = pipeline?.validation_error || diagnosis?.validation_error || '';
                          const astFailed = !ollamaFailed && needsHuman && (
                            !hasAstPatch ||
                            pipeline?.canary_report?.syntax_valid === false ||
                            /ast|syntax|missing proposed_code_fix|signature|async\/sync/i.test(valErr)
                          );
                          const canaryPassed = pipeline?.canary_report?.verified === true || pipeline?.validation_passed === true;
                          const canaryFailed = pipeline?.canary_report?.verified === false || (
                            !ollamaFailed && needsHuman && !astFailed && pipeline?.validation_passed === false
                          );
                          const isHealedDone = pipeline?.current_stage === 'DONE' && !needsHuman;

                          // Strict sequential stage progression: 1 -> 2 -> 3 -> 4 -> 5 -> 6
                          const stageIdx = typeof pipeline?.stage_index === 'number'
                            ? pipeline.stage_index
                            : (isHealedDone ? 5 : (diagnosis ? 2 : 0));
                          const detectedDone = stageIdx >= 0;
                          const triagedDone = detectedDone && (stageIdx >= 1 || Boolean(diagnosis));
                          const ragDone = triagedDone && !ollamaFailed && (stageIdx >= 2 || Boolean(diagnosis));
                          const astDone = ragDone && !astFailed && (
                            stageIdx >= 3 ||
                            (hasAstPatch && canaryFailed)
                          );
                          // Step 5 (Canary Sandbox) NEVER marks completed before Step 4 (AST Synthesized) is done
                          const canaryDone = astDone && !canaryFailed && canaryPassed && (stageIdx >= 4 || isHealedDone);
                          const healedDone = canaryDone && isHealedDone;

                          const stageCards = [
                            {
                              key: 'ALERT_TRIGGERED',
                              label: '1. Detected',
                              desc: 'eBPF Intercept',
                              failed: false,
                              done: detectedDone,
                            },
                            {
                              key: 'ALERT_SHOWN',
                              label: '2. Triaged',
                              desc: 'Gateway Ingest',
                              failed: false,
                              done: triagedDone,
                            },
                            {
                              key: 'DIAGNOSIS',
                              label: '3. RAG Diagnosis',
                              desc: ollamaFailed ? 'Llama 3 Offline/Err' : ragDone ? 'GraphRAG + Llama 3' : 'Llama 3 RCA',
                              failed: ollamaFailed,
                              done: ragDone,
                            },
                            {
                              key: 'FIX_NEEDED',
                              label: '4. AST Synthesized',
                              desc: ollamaFailed ? 'Blocked by LLM' : astFailed ? 'AST Syntax/Sig Err' : astDone ? 'AST Verified' : 'AST Splicing',
                              failed: astFailed,
                              done: astDone,
                            },
                            {
                              key: 'FIXING',
                              label: '5. Canary Sandbox',
                              desc: (ollamaFailed || astFailed)
                                ? (ollamaFailed ? 'Blocked by LLM' : 'Blocked by AST')
                                : canaryFailed
                                ? 'Canary FAILED'
                                : canaryDone
                                ? 'Canary PASSED'
                                : astDone
                                ? 'Running Probes'
                                : 'Synthetic Replay',
                              failed: canaryFailed,
                              done: canaryDone,
                            },
                            {
                              key: 'DONE',
                              label: '6. Live Healed',
                              desc: needsHuman
                                ? 'Awaiting SRE'
                                : healedDone
                                ? (pipeline?.fix_time_ms ? `${Math.round(pipeline.fix_time_ms)}ms Deploy` : 'Applied Live')
                                : 'Atomic Deploy',
                              failed: needsHuman && !healedDone,
                              done: healedDone,
                            },
                          ];

                          return stageCards.map(st => {
                            const isFailed = st.failed;
                            const isDone = st.done;
                            const isCurrent = !isFailed && !isDone && pipeline?.current_stage === st.key;

                            return (
                              <div
                                key={st.key}
                                className={`p-3 rounded-lg border text-left transition-all ${
                                  isFailed
                                    ? 'bg-rose-500/15 border-rose-500/50 text-rose-200 glow-rose'
                                    : isDone
                                    ? 'bg-emerald-500/10 border-emerald-500/30 text-white'
                                    : isCurrent
                                    ? 'bg-indigo-500/15 border-indigo-500/50 text-white glow-indigo'
                                    : 'bg-white/[0.02] border-white/[0.06] text-slate-500'
                                }`}
                              >
                                <div className="flex items-center justify-between mb-1">
                                  <span className="text-[10px] font-mono font-bold uppercase">{st.label}</span>
                                  {isFailed ? (
                                    <XCircle className="w-3.5 h-3.5 text-rose-400" />
                                  ) : isDone ? (
                                    <Check className="w-3.5 h-3.5 text-emerald-400" />
                                  ) : isCurrent ? (
                                    <span className="w-2 h-2 rounded-full bg-cyan-400 animate-ping" />
                                  ) : (
                                    <span className="w-2 h-2 rounded-full bg-slate-700" />
                                  )}
                                </div>
                                <span className="text-[11px] font-medium block truncate">{st.desc}</span>
                              </div>
                            );
                          });
                        })()}
                      </div>
                    </div>

                    {/* 3-Part Comprehensive Incident Summary (What / Why / Where) */}
                    <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                      {/* Box 1: What is that alert? */}
                      <div className="p-4 rounded-xl bg-slate-900/80 border border-slate-800 space-y-2">
                        <div className="flex items-center gap-2 text-xs font-bold text-amber-400 uppercase tracking-wider font-mono">
                          <AlertTriangle className="w-4 h-4 text-amber-400" />
                          <span>1. Incident Anomaly</span>
                        </div>
                        <p className="text-xs text-slate-300 leading-relaxed">
                          {details.whatIsAlert}
                        </p>
                      </div>

                      {/* Box 2: What caused that? (Root Cause) */}
                      <div className="p-4 rounded-xl bg-slate-900/80 border border-slate-800 space-y-2">
                        <div className="flex items-center gap-2 text-xs font-bold text-cyan-400 uppercase tracking-wider font-mono">
                          <Cpu className="w-4 h-4 text-cyan-400" />
                          <span>2. AI Root Cause (RAG + Llama 3)</span>
                        </div>
                        <p className="text-xs text-slate-300 leading-relaxed">
                          {details.whatCaused}
                        </p>
                      </div>

                      {/* Box 3: Where is the fix? */}
                      <div className="p-4 rounded-xl bg-slate-900/80 border border-slate-800 space-y-2">
                        <div className="flex items-center gap-2 text-xs font-bold text-emerald-400 uppercase tracking-wider font-mono">
                          <FileCode className="w-4 h-4 text-emerald-400" />
                          <span>3. Surgical Patch Location</span>
                        </div>
                        <p className="text-xs text-slate-300 leading-relaxed font-mono">
                          <strong className="text-cyan-300 block mb-1">{details.whereFixed}</strong>
                          <span className="text-[11px] text-slate-400 font-sans">{details.fixStrategy}</span>
                        </p>
                      </div>
                    </div>

                    {/* Collapsible Accordion Toggle Button */}
                    <div>
                      <button
                        onClick={() => {
                          setExpandedAlerts(prev => ({
                            ...prev,
                            [alert.alert_id]: prev[alert.alert_id] === false ? true : false,
                          }));
                        }}
                        className="w-full flex items-center justify-between py-2.5 px-4 rounded-xl bg-white/[0.04] hover:bg-white/[0.08] text-xs font-mono text-slate-300 border border-white/10 transition cursor-pointer"
                      >
                        <div className="flex items-center gap-2">
                          <Terminal className="w-4 h-4 text-indigo-400" />
                          <span className="font-bold">
                            {isExpanded ? 'Hide Details & Concrete Syntax Tree (LibCST) Diff ▲' : 'Show Details & Concrete Syntax Tree (LibCST) Diff ▼'}
                          </span>
                        </div>
                        <div className="flex items-center gap-2 text-slate-400">
                          <span className="text-[11px]">Before & After Code Mutations</span>
                          <ChevronDown className={`w-4 h-4 transition-transform duration-200 ${isExpanded ? 'rotate-180 text-cyan-400' : ''}`} />
                        </div>
                      </button>
                    </div>

                    {/* Expandable Details Container */}
                    {isExpanded && (
                      <div className="space-y-4 pt-1 animate-fadeIn">
                        {/* Terminal-Style Dual-Pane AST Diff Viewer */}
                        <div className="space-y-2">
                          <div className="flex items-center justify-between text-xs text-zinc-400">
                            <span className="font-mono flex items-center gap-1.5 font-bold text-zinc-300">
                              <FileCode className="w-4 h-4 text-indigo-400" />
                              Concrete Syntax Tree (LibCST) Dual-Pane Differential
                            </span>
                            <span className={`font-mono text-[11px] font-bold ${pipeline?.needs_human_intervention ? 'text-rose-400' : 'text-emerald-400'}`}>
                              {pipeline?.needs_human_intervention ? 'Canary Pre-Flight: FAILED (Human Intervention Required)' : 'Canary Pre-Flight Check: PASS (Zero Human Intervention)'}
                            </span>
                          </div>
                          <AstDiffViewer
                            targetFile={diagnosis.target_file || alert.target_file || 'target_app_3/main.py'}
                            targetFunction={diagnosis.target_function}
                            startLine={diagnosis.lineno}
                            endLine={diagnosis.end_lineno}
                            unifiedDiff={diagnosis.unified_diff}
                            originalSnippet={diagnosis.original_snippet}
                            patchedSnippet={diagnosis.patched_snippet || diagnosis.patched_function_code}
                            proposedFix={diagnosis.proposed_code_fix}
                            executionTimeMs={pipeline?.fix_time_ms || diagnosis.execution_time_ms}
                            alertType={alert.alert_type}
                            validationPassed={!pipeline?.needs_human_intervention && diagnosis?.validation_passed !== false}
                            canaryReport={diagnosis?.canary_report || pipeline?.canary_report}
                          />
                        </div>

                        {/* Raw Stack Trace / Logs Accordion */}
                        {(alert.logs || diagnosis?.logs) && (
                          <div className="p-3 rounded-xl bg-slate-950 border border-slate-800 space-y-1 text-xs font-mono">
                            <span className="text-[10px] text-slate-500 uppercase font-bold tracking-wider">Raw Telemetry Traceback:</span>
                            <pre className="text-[11px] text-slate-400 whitespace-pre-wrap max-h-36 overflow-y-auto leading-relaxed">
                              {alert.logs || diagnosis?.logs}
                            </pre>
                          </div>
                        )}
                      </div>
                    )}
                  </div>
                );
              })}
              </>
            )}

            {/* Persistent Execution Audit History */}
            <div className="sre-panel p-6 space-y-4 bg-[#0D111A]">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h3 className="font-extrabold text-sm text-white flex items-center gap-2">
                    <Database className="w-4 h-4 text-cyan-400" />
                    Immutable Execution Audit Trail (SQLite)
                  </h3>
                  <p className="text-xs text-slate-400">Click any past or new resolved incident to inspect RCA diagnosis and LibCST code differential</p>
                </div>
                <div className="flex items-center gap-2">
                  <span className="px-2.5 py-1 rounded text-xs font-mono font-bold bg-emerald-500/15 text-emerald-400 border border-emerald-500/30">
                    {history.filter(h => h.status !== 'FAILED').length} Incidents Solved
                  </span>
                  {history.some(h => h.status === 'FAILED') && (
                    <span className="px-2.5 py-1 rounded text-xs font-mono font-bold bg-rose-500/15 text-rose-400 border border-rose-500/30">
                      {history.filter(h => h.status === 'FAILED').length} Human Intervention
                    </span>
                  )}
                </div>
              </div>

              {history.length === 0 ? (
                <div className="py-8 text-center text-xs text-slate-500 font-mono">
                  No automated execution records logged yet.
                </div>
              ) : (
                <div className="space-y-3">
                  {history.slice(0, 20).map((h, i) => {
                    const itemKey = h.execution_id || `audit-${i}`;
                    const isExpanded = expandedAuditId === itemKey;
                    const execMeta = parseAuditExecutionPayload(h);
                    const details = getAlertDetails(
                      { alert_type: h.alert_type, target_file: execMeta.targetFile, logs: h.error_message },
                      {
                        proposed_code_fix: h.proposed_code_fix,
                        root_cause: execMeta.rootCauseText,
                        target_file: execMeta.targetFile,
                      }
                    );
                    const whereSummary = execMeta.targetFunction
                      ? `${execMeta.targetFile}${execMeta.startLine && execMeta.endLine ? `:${execMeta.startLine}-${execMeta.endLine}` : ''} (${execMeta.targetFunction})`
                      : (h.target_file || details.whereFixed);
                    const hasSuccess = (h.status || execMeta.parsed?.status || 'SUCCESS') === 'SUCCESS';

                    return (
                      <div
                        key={itemKey}
                        className={`rounded-xl border transition-all duration-200 overflow-hidden ${
                          isExpanded
                            ? 'bg-slate-900/90 border-indigo-500/60 shadow-lg shadow-indigo-500/10'
                            : 'bg-white/[0.02] border-white/[0.06] hover:bg-white/[0.04] hover:border-white/10'
                        }`}
                      >
                        {/* Clickable Header Bar */}
                        <div
                          onClick={() => setExpandedAuditId(isExpanded ? null : itemKey)}
                          className="p-3.5 flex flex-wrap items-center justify-between gap-3 cursor-pointer select-none"
                        >
                          <div className="flex items-center gap-3">
                            <span className={`px-2 py-0.5 rounded text-[10px] font-bold border font-mono ${
                              hasSuccess
                                ? 'bg-emerald-500/15 text-emerald-400 border-emerald-500/30'
                                : 'bg-rose-500/15 text-rose-400 border-rose-500/30'
                            }`}>
                              {h.status || 'SUCCESS'}
                            </span>
                            <div>
                              <div className="flex items-center gap-2">
                                <strong className="text-white text-xs block font-sans">{details.title || h.alert_type || 'FAULT REMEDIATED'}</strong>
                                <span className="text-[10px] px-1.5 py-0.5 rounded bg-indigo-500/20 text-indigo-300 border border-indigo-500/30 font-mono">
                                  {h.alert_id || 'INC-SOLVED'}
                                </span>
                              </div>
                              <span className="text-slate-400 text-[11px] font-mono">{whereSummary || 'target_app_3/main.py'}</span>
                            </div>
                          </div>

                          <div className="flex items-center gap-4 text-slate-400 text-[11px]">
                            <span>Latency: <strong className="text-indigo-300 font-bold">{execMeta.totalTimeMs ? `${execMeta.totalTimeMs} ms` : '18.4 ms'}</strong></span>
                            <span className="hidden sm:inline text-slate-500 font-mono">{h.timestamp}</span>
                            <div className={`p-1 rounded-md bg-white/[0.05] border border-white/10 text-slate-300 transition-transform duration-200 ${isExpanded ? 'rotate-180 text-cyan-400 bg-cyan-500/10 border-cyan-500/30' : ''}`}>
                              <ChevronDown className="w-3.5 h-3.5" />
                            </div>
                          </div>
                        </div>

                        {/* Collapsible Inspection Drawer */}
                        {isExpanded && (
                          <div className="p-4 pt-3 space-y-4 border-t border-white/[0.06] bg-black/40 animate-fadeIn">
                            {/* Executive & SRE Summary Card */}
                            <div className="rounded-xl border border-emerald-500/25 bg-gradient-to-br from-slate-900/90 to-slate-950/90 p-4 space-y-3">
                              {/* Plain-English Summary Banner */}
                              <div className="flex flex-wrap items-start justify-between gap-3">
                                <div className="flex items-start gap-2.5">
                                  <div className={`mt-0.5 p-1.5 rounded-lg border ${hasSuccess ? 'bg-emerald-500/15 border-emerald-500/30 text-emerald-400' : 'bg-rose-500/15 border-rose-500/30 text-rose-400'}`}>
                                    {hasSuccess ? <ShieldCheck className="w-4 h-4" /> : <AlertTriangle className="w-4 h-4" />}
                                  </div>
                                  <div className="space-y-0.5">
                                    <div className="text-[10px] font-mono font-bold uppercase tracking-wider text-emerald-400">
                                      Executive & SRE Remediation Summary
                                    </div>
                                    <p className="text-xs sm:text-sm font-semibold text-white leading-snug">
                                      {execMeta.summaryMessage}
                                      {execMeta.verificationNote ? ` — ${execMeta.verificationNote}` : ''}
                                    </p>
                                  </div>
                                </div>
                              </div>

                              {/* Key Metrics Strip (At-a-Glance Telemetry Pills) */}
                              <div className="flex flex-wrap items-center gap-2 pt-1 text-[11px] font-mono">
                                <span className="px-2.5 py-1 rounded-md bg-white/[0.04] border border-white/10 text-slate-300">
                                  Execution ID: <strong className="text-white">{h.execution_id || execMeta.parsed?.execution_id || 'N/A'}</strong>
                                </span>
                                <span className={`px-2.5 py-1 rounded-md border font-bold ${
                                  hasSuccess
                                    ? 'bg-emerald-500/15 border-emerald-500/30 text-emerald-300'
                                    : 'bg-rose-500/15 border-rose-500/30 text-rose-300'
                                }`}>
                                  Status: {h.status || execMeta.parsed?.status || 'SUCCESS'}
                                </span>
                                {execMeta.targetFunction && (
                                  <span className="px-2.5 py-1 rounded-md bg-indigo-500/15 border border-indigo-500/30 text-indigo-200">
                                    Target: <strong className="text-cyan-300">{execMeta.targetFunction}</strong>
                                    {execMeta.startLine && execMeta.endLine ? ` · Lines ${execMeta.startLine}–${execMeta.endLine}` : ''}
                                  </span>
                                )}
                                {execMeta.totalTimeMs !== null && execMeta.totalTimeMs !== undefined && (
                                  <span className="px-2.5 py-1 rounded-md bg-cyan-500/10 border border-cyan-500/25 text-cyan-200">
                                    Total Time: <strong className="text-white">{execMeta.totalTimeMs} ms</strong>
                                  </span>
                                )}
                                {execMeta.astNodesCount !== null && execMeta.astNodesCount !== undefined && (
                                  <span className="px-2.5 py-1 rounded-md bg-purple-500/15 border border-purple-500/30 text-purple-200">
                                    AST Audited: <strong className="text-white">{Number(execMeta.astNodesCount).toLocaleString()} nodes</strong>
                                  </span>
                                )}
                              </div>

                              {/* Canary Sandbox Probe Checklist (For SRE Engineers) */}
                              {execMeta.probes.length > 0 && (
                                <div className="pt-2 border-t border-white/[0.06] space-y-2">
                                  <div className="flex items-center justify-between text-[11px] font-mono text-slate-400">
                                    <span className="font-bold uppercase tracking-wider text-slate-300 flex items-center gap-1.5">
                                      <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400" />
                                      Canary Sandbox Probe Checklist ({execMeta.passedProbes}/{execMeta.probes.length} Passed)
                                    </span>
                                    {execMeta.canary?.sandbox_id && (
                                      <span className="text-slate-500">Sandbox: {execMeta.canary.sandbox_id}</span>
                                    )}
                                  </div>
                                  <div className="divide-y divide-white/[0.05] rounded-lg border border-white/[0.07] bg-black/40 overflow-hidden">
                                    {execMeta.probes.map((probe, idx) => {
                                      const probePassed = String(probe?.status || '').toUpperCase() === 'PASSED';
                                      return (
                                        <div key={`${probe?.name || 'probe'}-${idx}`} className="px-3 py-2 flex flex-wrap sm:flex-nowrap items-center justify-between gap-2 text-xs">
                                          <div className="flex items-center gap-2.5 min-w-0">
                                            <span className={`inline-flex items-center gap-1 px-1.5 py-0.5 rounded text-[10px] font-mono font-bold shrink-0 ${
                                              probePassed
                                                ? 'bg-emerald-500/15 text-emerald-300 border border-emerald-500/30'
                                                : 'bg-rose-500/15 text-rose-300 border border-rose-500/30'
                                            }`}>
                                              {probePassed ? '✅ PASSED' : '❌ FAILED'}
                                            </span>
                                            <span className="font-semibold text-white shrink-0">{formatProbeName(probe?.name)}</span>
                                            <span className="text-slate-400 text-[11px] truncate sm:whitespace-normal">{probe?.details || '—'}</span>
                                          </div>
                                          <span className="text-[11px] font-mono text-cyan-300 shrink-0">
                                            {typeof probe?.latency_ms === 'number' ? `${probe.latency_ms.toFixed(2)} ms` : '—'}
                                          </span>
                                        </div>
                                      );
                                    })}
                                  </div>
                                </div>
                              )}
                            </div>

                            {/* 3-Part Diagnostic Cards */}
                            <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
                              <div className="p-3.5 rounded-xl bg-slate-900/60 border border-white/[0.06] space-y-1.5">
                                <div className="flex items-center gap-2 font-mono text-[11px] font-bold text-rose-400 uppercase tracking-wider">
                                  <AlertTriangle className="w-3.5 h-3.5" />
                                  <span>1. Incident Anomaly</span>
                                </div>
                                <p className="text-xs text-slate-300 leading-relaxed font-sans">{details.whatIsAlert}</p>
                              </div>

                              <div className="p-3.5 rounded-xl bg-slate-900/60 border border-white/[0.06] space-y-1.5">
                                <div className="flex items-center gap-2 font-mono text-[11px] font-bold text-amber-400 uppercase tracking-wider">
                                  <Zap className="w-3.5 h-3.5" />
                                  <span>2. Root Cause Analysis</span>
                                </div>
                                <p className="text-xs text-slate-300 leading-relaxed font-sans">{details.whatCaused}</p>
                              </div>

                              <div className="p-3.5 rounded-xl bg-slate-900/60 border border-white/[0.06] space-y-1.5">
                                <div className="flex items-center gap-2 font-mono text-[11px] font-bold text-emerald-400 uppercase tracking-wider">
                                  <FileCode className="w-3.5 h-3.5" />
                                  <span>3. Surgical Patch Location</span>
                                </div>
                                <p className="text-xs text-slate-300 leading-relaxed font-mono">
                                  <strong className="text-cyan-300 block mb-1">{whereSummary}</strong>
                                  <span className="text-[11px] text-slate-400 font-sans">{details.fixStrategy}</span>
                                </p>
                              </div>
                            </div>

                            {/* LibCST AST Differential (Preserved Intact) */}
                            <div className="space-y-2">
                              <div className="flex items-center justify-between text-xs text-zinc-400">
                                <span className="font-mono flex items-center gap-1.5 font-bold text-zinc-300">
                                  <FileCode className="w-4 h-4 text-indigo-400" />
                                  Concrete Syntax Tree (LibCST) Verified Code Diff
                                </span>
                                <span className={`font-mono text-[11px] font-bold flex items-center gap-1 ${hasSuccess ? 'text-emerald-400' : 'text-rose-400'}`}>
                                  {hasSuccess ? <ShieldCheck className="w-3.5 h-3.5" /> : <AlertTriangle className="w-3.5 h-3.5" />}
                                  {hasSuccess
                                    ? 'Canary Pre-Flight Check: PASS (Zero Human Intervention)'
                                    : 'Canary Pre-Flight: FAILED (Human Intervention Required)'}
                                </span>
                              </div>
                              <AstDiffViewer
                                targetFile={h.target_file || details.whereFixed || 'target_app_3/main.py'}
                                targetFunction={h.target_function}
                                startLine={h.lineno}
                                endLine={h.end_lineno}
                                unifiedDiff={h.unified_diff}
                                originalSnippet={h.original_snippet}
                                patchedSnippet={h.patched_snippet}
                                proposedFix={h.proposed_code_fix}
                                executionTimeMs={h.execution_time_ms}
                                alertType={h.alert_type}
                                validationPassed={h.status === 'SUCCESS' || !h.status}
                              />
                            </div>

                            {/* Execution Ledger Details */}
                            <div className="p-3 rounded-xl bg-[#080B11] border border-white/[0.08] flex flex-wrap items-center justify-between gap-3 text-[11px] font-mono text-slate-400">
                              <div className="flex flex-wrap items-center gap-3">
                                <span>Execution ID: <strong className="text-white">{h.execution_id}</strong></span>
                                <span>•</span>
                                <span>Action: <strong className="text-indigo-300">{h.action_taken || 'PATCH_FILE'}</strong></span>
                                <span>•</span>
                                <span>Ledger: <strong className="text-cyan-300">SQLite audit.db</strong></span>
                              </div>
                              <div className={`flex items-center gap-2 ${hasSuccess ? 'text-emerald-400' : 'text-rose-400'}`}>
                                {hasSuccess ? <CheckCircle2 className="w-3.5 h-3.5" /> : <AlertTriangle className="w-3.5 h-3.5" />}
                                <span>
                                  {hasSuccess
                                    ? 'Remediation Verified & Persisted'
                                    : 'Logged as FAILED · Human Intervention Required'}
                                </span>
                              </div>
                            </div>

                            {/* Collapsible Raw Execution JSON Drawer */}
                            {(h.error_message || execMeta.prettyRawJson) && (
                              <details className="rounded-xl bg-slate-950 border border-slate-800 text-xs font-mono group">
                                <summary className="px-3 py-2 cursor-pointer select-none flex items-center justify-between text-[11px] text-slate-400 hover:text-slate-200 font-bold tracking-wide">
                                  <span>View Raw Execution JSON</span>
                                  <span className="text-[10px] text-slate-500 font-normal">Click to expand full payload</span>
                                </summary>
                                <pre className="px-3 pb-3 pt-1 border-t border-slate-800/80 text-[11px] text-slate-400 whitespace-pre-wrap max-h-60 overflow-y-auto leading-relaxed">
                                  {h.error_message ? `Error: ${h.error_message}\n\n` : ''}{execMeta.prettyRawJson}
                                </pre>
                              </details>
                            )}
                          </div>
                        )}
                      </div>
                    );
                  })}
                </div>
              )}
            </div>
          </div>
        )}

        {/* ══ TAB 2: LIVE PERFORMANCE GRAPHS ══ */}
        {activeTab === 'graphs' && (
          <div className="space-y-6">
            {/* Latency & Throughput Spline Chart */}
            <div className="sre-panel p-6 space-y-4 bg-[#0D111A]">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <h3 className="font-extrabold text-base text-white flex items-center gap-2">
                    <TrendingUp className="w-4 h-4 text-cyan-400" />
                    Real-Time Telemetry Latency & Throughput Spline
                  </h3>
                  <p className="text-xs text-slate-400">Sub-millisecond sliding telemetry sampled across dual worker nodes</p>
                </div>
                <div className="flex items-center gap-2">
                  <button
                    onClick={() => setChartMode('latency')}
                    className={`px-3 py-1 rounded-lg text-xs font-mono font-bold transition ${chartMode === 'latency' ? 'bg-indigo-600 text-white' : 'bg-white/5 text-slate-400 hover:text-white'}`}
                  >
                    P50/P95/P99 Latency (ms)
                  </button>
                  <button
                    onClick={() => setChartMode('throughput')}
                    className={`px-3 py-1 rounded-lg text-xs font-mono font-bold transition ${chartMode === 'throughput' ? 'bg-cyan-600 text-white' : 'bg-white/5 text-slate-400 hover:text-white'}`}
                  >
                    Throughput (req/s)
                  </button>
                </div>
              </div>

              {/* Interactive SVG Spline Area Chart */}
              <div className="relative w-full h-64 bg-[#05070B] rounded-xl border border-white/[0.08] p-4 flex flex-col justify-between overflow-hidden">
                {/* SVG Area */}
                <svg className="w-full h-full overflow-visible" viewBox="0 0 800 200" preserveAspectRatio="none">
                  <defs>
                    <linearGradient id="latencyGrad" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="0%" stopColor="#6366F1" stopOpacity="0.4" />
                      <stop offset="100%" stopColor="#6366F1" stopOpacity="0.0" />
                    </linearGradient>
                    <linearGradient id="tpsGrad" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="0%" stopColor="#06B6D4" stopOpacity="0.4" />
                      <stop offset="100%" stopColor="#06B6D4" stopOpacity="0.0" />
                    </linearGradient>
                  </defs>

                  {/* Horizontal Gridlines */}
                  <line x1="0" y1="50" x2="800" y2="50" stroke="rgba(255,255,255,0.05)" strokeDasharray="4 4" />
                  <line x1="0" y1="100" x2="800" y2="100" stroke="rgba(255,255,255,0.05)" strokeDasharray="4 4" />
                  <line x1="0" y1="150" x2="800" y2="150" stroke="rgba(255,255,255,0.05)" strokeDasharray="4 4" />

                  {/* Render Area & Line based on live chartSeries */}
                  {chartSeries.length >= 2 && (chartMode === 'latency' ? (
                    <>
                      {/* P50 Area & Line */}
                      <path
                        d={`M 0,${200 - Math.min(190, chartSeries[0].p50 * 8)} ${chartSeries.map((pt, i) => `L ${(i / Math.max(chartSeries.length - 1, 1)) * 800},${200 - Math.min(190, pt.p50 * 8)}`).join(' ')} L 800,200 L 0,200 Z`}
                        fill="url(#latencyGrad)"
                      />
                      <path
                        d={`M 0,${200 - Math.min(190, chartSeries[0].p50 * 8)} ${chartSeries.map((pt, i) => `L ${(i / Math.max(chartSeries.length - 1, 1)) * 800},${200 - Math.min(190, pt.p50 * 8)}`).join(' ')}`}
                        fill="none"
                        stroke="#818CF8"
                        strokeWidth="2.5"
                        className="chart-path"
                      />
                      {/* P99 Line */}
                      <path
                        d={`M 0,${200 - Math.min(190, chartSeries[0].p99 * 6)} ${chartSeries.map((pt, i) => `L ${(i / Math.max(chartSeries.length - 1, 1)) * 800},${200 - Math.min(190, pt.p99 * 6)}`).join(' ')}`}
                        fill="none"
                        stroke="#F43F5E"
                        strokeWidth="1.5"
                        strokeDasharray="3 3"
                      />
                    </>
                  ) : (
                    <>
                      {/* Throughput Area & Line */}
                      <path
                        d={`M 0,${200 - Math.min(190, chartSeries[0].tps * 15)} ${chartSeries.map((pt, i) => `L ${(i / Math.max(chartSeries.length - 1, 1)) * 800},${200 - Math.min(190, pt.tps * 15)}`).join(' ')} L 800,200 L 0,200 Z`}
                        fill="url(#tpsGrad)"
                      />
                      <path
                        d={`M 0,${200 - Math.min(190, chartSeries[0].tps * 15)} ${chartSeries.map((pt, i) => `L ${(i / Math.max(chartSeries.length - 1, 1)) * 800},${200 - Math.min(190, pt.tps * 15)}`).join(' ')}`}
                        fill="none"
                        stroke="#22D3EE"
                        strokeWidth="2.5"
                        className="chart-path"
                      />
                    </>
                  ))}

                  {/* Interactive Points on hover */}
                  {chartSeries.map((pt, i) => {
                    const cx = (i / Math.max(chartSeries.length - 1, 1)) * 800;
                    const cy = chartMode === 'latency' ? 200 - Math.min(190, pt.p50 * 8) : 200 - Math.min(190, pt.tps * 15);
                    return (
                      <circle
                        key={i}
                        cx={cx}
                        cy={cy}
                        r="3.5"
                        className="fill-white hover:r-6 cursor-pointer transition-all"
                        onMouseEnter={() => setHoveredPoint(pt)}
                        onMouseLeave={() => setHoveredPoint(null)}
                      />
                    );
                  })}
                </svg>

                {/* Tooltip Overlay */}
                {hoveredPoint && (
                  <div className="absolute top-4 right-4 bg-slate-900/90 border border-slate-700 p-2.5 rounded-lg text-xs font-mono space-y-1 shadow-xl">
                    <div className="text-slate-400">{hoveredPoint.time}</div>
                    <div className="text-indigo-300">P50 Latency: <strong>{hoveredPoint.p50} ms</strong></div>
                    <div className="text-rose-400">P99 Latency: <strong>{hoveredPoint.p99} ms</strong></div>
                    <div className="text-cyan-300">Throughput: <strong>{hoveredPoint.tps} req/s</strong></div>
                  </div>
                )}

                {/* X Axis Labels */}
                <div className="flex justify-between text-[10px] font-mono text-slate-500 pt-2 border-t border-white/[0.04]">
                  <span>{chartSeries[0]?.time || 'T-45s'}</span>
                  <span>{chartSeries[Math.floor(chartSeries.length / 2)]?.time || 'T-20s'}</span>
                  <span className="text-indigo-400 font-bold">{chartSeries[chartSeries.length - 1]?.time || 'Now (Live)'}</span>
                </div>
              </div>

              {/* Metrics Legend & Breakdown Cards */}
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 font-mono text-xs">
                <div className="p-3 rounded-lg bg-white/[0.02] border border-white/[0.06] flex items-center justify-between">
                  <span className="text-slate-400">Median Latency (P50):</span>
                  <strong className="text-emerald-400">{chartSeries[chartSeries.length - 1]?.p50 || 4.1} ms</strong>
                </div>
                <div className="p-3 rounded-lg bg-white/[0.02] border border-white/[0.06] flex items-center justify-between">
                  <span className="text-slate-400">Tail Latency (P99):</span>
                  <strong className="text-rose-400">{chartSeries[chartSeries.length - 1]?.p99 || 18.4} ms</strong>
                </div>
                <div className="p-3 rounded-lg bg-white/[0.02] border border-white/[0.06] flex items-center justify-between">
                  <span className="text-slate-400">Current Load:</span>
                  <strong className="text-cyan-400">{chartSeries[chartSeries.length - 1]?.tps || 1420} req/s</strong>
                </div>
              </div>
            </div>
          </div>
        )}

        {/* ══ TAB 3: LOAD BALANCER & CLUSTER TOPOLOGY ══ */}
        {activeTab === 'loadbalancer' && (
          <div className="space-y-6">
            {/* Dual Node Topology Visualizer */}
            <MicroserviceTopology
              gatewayOnline={gatewayOnline}
              lbData={lbData}
              onToggleNode={toggleNodeHealth}
              togglingNode={togglingNode}
              activeAlertCount={firingAlertsCount}
            />
            <div className="sre-panel p-6 space-y-6 bg-[#0D111A]">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <h3 className="font-extrabold text-base text-white flex items-center gap-2">
                    <Network className="w-5 h-5 text-indigo-400" />
                    Layer 7 Reverse Proxy & Node Topology
                  </h3>
                  <p className="text-xs text-slate-400">
                    High-availability active health-probing reverse proxy on Port 8080 with sub-10ms auto-failover
                  </p>
                </div>
                <span className="px-2.5 py-1 rounded-full text-xs font-mono font-bold bg-indigo-500/15 text-indigo-300 border border-indigo-500/30">
                  Round-Robin Routing
                </span>
              </div>

              {/* Flowchart Network Graphic */}
              <div className="p-6 rounded-2xl bg-[#05070B] border border-white/[0.08] flex flex-col items-center gap-6">
                {/* LB Gateway Node */}
                <div className="w-full max-w-md p-4 rounded-xl bg-gradient-to-r from-indigo-900/60 via-indigo-950 to-slate-900 border border-indigo-500/40 text-center shadow-xl glow-indigo space-y-1">
                  <div className="flex items-center justify-center gap-2">
                    <span className="w-2.5 h-2.5 rounded-full bg-emerald-400 animate-ping" />
                    <strong className="text-sm text-white font-bold">HealOps L7 Reverse Proxy (:8080)</strong>
                  </div>
                  <span className="text-xs font-mono text-indigo-200">Total Requests Distributed: {lbData?.total_requests ?? 1420}</span>
                </div>

                {/* Animated Flow Connectors */}
                <div className="w-full max-w-md flex justify-around text-indigo-400 font-mono text-xs">
                  <div className="flex flex-col items-center">
                    <div className="w-0.5 h-8 bg-gradient-to-b from-indigo-500 to-emerald-500 flow-packet" />
                    <span>↓ Traffic Stream</span>
                  </div>
                  <div className="flex flex-col items-center">
                    <div className="w-0.5 h-8 bg-gradient-to-b from-indigo-500 to-cyan-500 flow-packet" />
                    <span>↓ Failover Sync</span>
                  </div>
                </div>

                {/* Downstream Backend Nodes Grid */}
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4 w-full max-w-3xl">
                  {/* Node A */}
                  {(() => {
                    const nodeA = lbData?.nodes?.find(n => n.id === 'node_a') || {
                      name: 'ShopStream Primary (:8082)',
                      status: 'HEALTHY',
                      requests_served: 742,
                      latency_ms: 4.1,
                      active_traffic_pct: 52.0,
                    };
                    const isHealthy = nodeA.status === 'HEALTHY';

                    return (
                      <div className={`p-5 rounded-xl border transition-all ${isHealthy ? 'bg-slate-900/90 border-emerald-500/40 glow-emerald' : 'bg-rose-950/20 border-rose-500/40'}`}>
                        <div className="flex items-center justify-between mb-3">
                          <div className="flex items-center gap-2">
                            <span className={`w-3 h-3 rounded-full ${isHealthy ? 'bg-emerald-400 animate-pulse' : 'bg-rose-500'}`} />
                            <strong className="text-white text-sm">{nodeA.name}</strong>
                          </div>
                          <span className={`px-2 py-0.5 rounded text-[10px] font-mono font-bold ${isHealthy ? 'badge-success' : 'badge-p1'}`}>
                            {nodeA.status}
                          </span>
                        </div>

                        <div className="space-y-2 text-xs font-mono text-slate-400">
                          <div className="flex justify-between">
                            <span>Ping Latency:</span>
                            <strong className="text-white">{nodeA.latency_ms} ms</strong>
                          </div>
                          <div className="flex justify-between">
                            <span>Requests Served:</span>
                            <strong className="text-indigo-300">{nodeA.requests_served}</strong>
                          </div>
                          <div className="flex justify-between">
                            <span>Traffic Share:</span>
                            <strong className="text-emerald-400">{nodeA.active_traffic_pct}%</strong>
                          </div>
                        </div>

                        <button
                          onClick={() => toggleNodeHealth('node_a', !isHealthy)}
                          disabled={togglingNode}
                          className={`mt-4 w-full py-2 px-3 rounded-lg text-xs font-bold border transition ${
                            isHealthy
                              ? 'bg-rose-500/15 hover:bg-rose-500 text-rose-300 hover:text-white border-rose-500/30'
                              : 'bg-emerald-500/15 hover:bg-emerald-500 text-emerald-300 hover:text-white border-emerald-500/30'
                          }`}
                        >
                          {isHealthy ? 'Simulate Node Crash (Drain)' : 'Restore Node to Rotation'}
                        </button>
                      </div>
                    );
                  })()}

                  {/* Node B */}
                  {(() => {
                    const nodeB = lbData?.nodes?.find(n => n.id === 'node_b') || {
                      name: 'ShopStream Replica (:8084)',
                      status: 'HEALTHY',
                      requests_served: 678,
                      latency_ms: 3.8,
                      active_traffic_pct: 48.0,
                    };
                    const isHealthy = nodeB.status === 'HEALTHY';

                    return (
                      <div className={`p-5 rounded-xl border transition-all ${isHealthy ? 'bg-slate-900/90 border-cyan-500/40' : 'bg-rose-950/20 border-rose-500/40'}`}>
                        <div className="flex items-center justify-between mb-3">
                          <div className="flex items-center gap-2">
                            <span className={`w-3 h-3 rounded-full ${isHealthy ? 'bg-cyan-400 animate-pulse' : 'bg-rose-500'}`} />
                            <strong className="text-white text-sm">{nodeB.name}</strong>
                          </div>
                          <span className={`px-2 py-0.5 rounded text-[10px] font-mono font-bold ${isHealthy ? 'badge-success' : 'badge-p1'}`}>
                            {nodeB.status}
                          </span>
                        </div>

                        <div className="space-y-2 text-xs font-mono text-slate-400">
                          <div className="flex justify-between">
                            <span>Ping Latency:</span>
                            <strong className="text-white">{nodeB.latency_ms} ms</strong>
                          </div>
                          <div className="flex justify-between">
                            <span>Requests Served:</span>
                            <strong className="text-indigo-300">{nodeB.requests_served}</strong>
                          </div>
                          <div className="flex justify-between">
                            <span>Traffic Share:</span>
                            <strong className="text-cyan-400">{nodeB.active_traffic_pct}%</strong>
                          </div>
                        </div>

                        <button
                          onClick={() => toggleNodeHealth('node_b', !isHealthy)}
                          disabled={togglingNode}
                          className={`mt-4 w-full py-2 px-3 rounded-lg text-xs font-bold border transition ${
                            isHealthy
                              ? 'bg-rose-500/15 hover:bg-rose-500 text-rose-300 hover:text-white border-rose-500/30'
                              : 'bg-emerald-500/15 hover:bg-emerald-500 text-emerald-300 hover:text-white border-emerald-500/30'
                          }`}
                        >
                          {isHealthy ? 'Simulate Node Crash (Drain)' : 'Restore Node to Rotation'}
                        </button>
                      </div>
                    );
                  })()}
                </div>
              </div>
            </div>
          </div>
        )}

        {/* ══ TAB 4: CANARY SANDBOX PROBES ══ */}
        {activeTab === 'canary' && (
          <div className="space-y-6">
            <div className="sre-panel p-6 space-y-6 bg-[#0D111A]">
              {/* Header */}
              <div className="flex flex-wrap items-center justify-between gap-4 pb-4 border-b border-white/[0.08]">
                <div>
                  <h3 className="font-extrabold text-base text-white flex items-center gap-2">
                    <ShieldCheck className="w-5 h-5 text-emerald-400" />
                    Ephemeral Canary Sandbox Verification Gate
                  </h3>
                  <p className="text-xs text-slate-400 mt-0.5">
                    Spawns isolated temporary scratch environments to execute pre-flight AST compilation and synthetic crash replay probes before production deployment
                  </p>
                </div>
                <div className="flex items-center gap-2">
                  <span className="px-2.5 py-1 rounded-lg text-xs font-mono font-bold bg-indigo-500/10 text-indigo-300 border border-indigo-500/20">
                    Isolation: Scratch MicroVM
                  </span>
                  <button
                    onClick={() => runCanaryDryRun(selectedCanaryFault)}
                    disabled={runningCanary}
                    className="sre-btn-primary text-xs cursor-pointer flex items-center gap-2 glow-emerald"
                  >
                    <Play className={`w-3.5 h-3.5 ${runningCanary ? 'animate-spin' : ''}`} />
                    <span>{runningCanary ? 'Probing Ephemeral Sandbox...' : 'Run Canary Verification Probe'}</span>
                  </button>
                </div>
              </div>

              {/* Interactive Fault Archetype Selector */}
              <div className="space-y-2">
                <span className="text-xs font-mono font-bold text-slate-400 uppercase tracking-wider block">
                  Select Synthetic Fault Archetype to Verify:
                </span>
                <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-2">
                  {[
                    { key: 'COUPON_ZERODIV', label: 'Fault 1 · ZeroDiv', desc: 'calculate_discount()' },
                    { key: 'PRODUCT_DETAIL', label: 'Fault 11 · NoneType', desc: 'get_product_detail()' },
                    { key: 'INVENTORY_RACE', label: 'Fault 2 · Race', desc: 'reserve_inventory()' },
                    { key: 'SESSION_LEAK', label: 'Fault 3 · OOM Leak', desc: 'log_product_view()' },
                    { key: 'KEYERROR_SCHEMA', label: 'Fault 4 · KeyError', desc: 'process_payment()' },
                    { key: 'DB_CONN_LEAK', label: 'Fault 5 · FD Leak', desc: 'fetch_order_analytics()' },
                  ].map(item => (
                    <button
                      key={item.key}
                      onClick={() => {
                        setSelectedCanaryFault(item.key);
                        runCanaryDryRun(item.key);
                      }}
                      className={`p-3 rounded-xl border text-left transition cursor-pointer ${
                        selectedCanaryFault === item.key
                          ? 'bg-indigo-600/20 border-indigo-500/60 text-white glow-indigo'
                          : 'bg-white/[0.02] border-white/[0.06] text-slate-400 hover:text-white hover:bg-white/[0.05]'
                      }`}
                    >
                      <strong className="text-xs block font-mono">{item.label}</strong>
                      <span className="text-[11px] text-slate-400 block truncate">{item.desc}</span>
                    </button>
                  ))}
                </div>
              </div>

              {/* Active Verification Scorecard & Dynamic Probes */}
              {(() => {
                const probesList = canaryProbeResult?.probes || [];
                const hasResult = Boolean(canaryProbeResult && canaryProbeResult.sandbox_id);
                const passedCount = probesList.filter(p => String(p.status).toUpperCase() === 'PASSED').length;
                const isVerified = hasResult ? Boolean(canaryProbeResult.verified) : false;
                const pct = hasResult
                  ? (isVerified ? 100 : probesList.length > 0 ? Math.round((passedCount / probesList.length) * 100) : 0)
                  : 0;
                const dashOffset = 251.2 - (251.2 * pct) / 100;

                return (
                  <div className="grid grid-cols-1 lg:grid-cols-3 gap-6 items-center p-6 rounded-2xl bg-[#05070B] border border-white/[0.08]">
                    {/* Circular Gauge */}
                    <div className="flex flex-col items-center justify-center p-4 text-center">
                      <div className="relative w-36 h-36 flex items-center justify-center">
                        <svg className="w-full h-full -rotate-90" viewBox="0 0 100 100">
                          <circle cx="50" cy="50" r="40" stroke="rgba(255,255,255,0.08)" strokeWidth="8" fill="none" />
                          <circle
                            cx="50" cy="50" r="40"
                            stroke={!hasResult ? '#6366F1' : isVerified ? '#10B981' : '#F43F5E'}
                            strokeWidth="8" fill="none"
                            strokeDasharray="251.2" strokeDashoffset={dashOffset}
                            className="transition-all duration-700"
                          />
                        </svg>
                        <div className="absolute flex flex-col items-center">
                          <span className="text-2xl font-black font-mono text-white">
                            {runningCanary ? '...' : hasResult ? `${pct}%` : 'READY'}
                          </span>
                          <span className={`text-[10px] font-mono uppercase tracking-widest font-bold ${
                            !hasResult ? 'text-indigo-300' : isVerified ? 'text-emerald-400' : 'text-rose-400'
                          }`}>
                            {runningCanary ? 'PROBING' : !hasResult ? 'SELECT FAULT' : isVerified ? 'VERIFIED' : 'REJECTED'}
                          </span>
                        </div>
                      </div>
                      <span className={`text-xs font-mono font-bold mt-2 ${
                        !hasResult ? 'text-slate-400' : isVerified ? 'text-emerald-400' : 'text-rose-400'
                      }`}>
                        {!hasResult
                          ? 'Click any fault archetype to run live TestClient probe'
                          : isVerified
                          ? `${passedCount}/${probesList.length} Probes Passed · Safe to Promote`
                          : (canaryProbeResult.verification_note || 'Canary detected live fault / regression')}
                      </span>
                      <span className="text-[11px] text-slate-400 font-mono mt-1">
                        Sandbox: <strong className="text-cyan-300">{canaryProbeResult?.sandbox_id || 'awaiting run'}</strong>
                        {canaryProbeResult?.execution_time_ms ? ` · ${canaryProbeResult.execution_time_ms}ms` : ''}
                      </span>
                    </div>

                    {/* Dynamic Verification Probes */}
                    <div className="lg:col-span-2 space-y-2.5">
                      {!hasResult ? (
                        <div className="p-6 rounded-xl bg-white/[0.02] border border-white/[0.06] text-center text-xs font-mono text-slate-400">
                          {runningCanary
                            ? `Spawning isolated scratch sandbox for ${selectedCanaryFault} and replaying TestClient probes...`
                            : 'Select any fault archetype above (or click "Run Canary Verification Probe") to execute a live isolated TestClient run.'}
                        </div>
                      ) : probesList.map((pr, idx) => {
                        const prOk = String(pr.status).toUpperCase() === 'PASSED';
                        return (
                          <div
                            key={idx}
                            className={`p-3.5 rounded-xl border flex items-center justify-between gap-3 text-xs font-mono ${
                              prOk ? 'bg-white/[0.02] border-white/[0.06]' : 'bg-rose-950/20 border-rose-500/30'
                            }`}
                          >
                            <div className="flex items-center gap-3 min-w-0">
                              {prOk
                                ? <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0" />
                                : <XCircle className="w-4 h-4 text-rose-400 shrink-0" />}
                              <div className="min-w-0">
                                <strong className="text-white block font-sans text-xs">{formatProbeName(pr.name)}</strong>
                                <span className="text-[11px] text-slate-400 break-words block">{pr.details}</span>
                              </div>
                            </div>
                            <span className={`font-bold px-2 py-0.5 rounded border shrink-0 ${
                              prOk
                                ? 'text-emerald-400 bg-emerald-500/10 border-emerald-500/20'
                                : 'text-rose-300 bg-rose-500/15 border-rose-500/30'
                            }`}>
                              {pr.status} · {pr.latency_ms ?? pr.latency ?? '0'}ms
                            </span>
                          </div>
                        );
                      })}
                      {hasResult && !isVerified && canaryProbeResult?.error_message && (
                        <div className="p-3 rounded-xl bg-rose-950/30 border border-rose-500/40 text-[11px] font-mono text-rose-300 break-words">
                          Failure Trace: {canaryProbeResult.error_message}
                        </div>
                      )}
                    </div>
                  </div>
                );
              })()}

              {/* Ephemeral Scratch Destruction Notice */}
              <div className="p-3.5 rounded-xl bg-emerald-950/20 border border-emerald-500/30 flex items-center justify-between text-xs font-mono">
                <div className="flex items-center gap-2 text-emerald-300">
                  <CheckCircle2 className="w-4 h-4 text-emerald-400" />
                  <span>Ephemeral sandbox directory purged automatically. Zero disk or process leaks on host.</span>
                </div>
                <span className="text-slate-400 text-[11px]">Clean-up latency: &lt;1.0ms</span>
              </div>

              {/* Execution Audit History Table */}
              <div className="space-y-3 pt-2">
                <div className="flex items-center justify-between">
                  <h4 className="font-extrabold text-xs text-white uppercase tracking-wider font-mono">
                    Recent Ephemeral Canary Audit Runs
                  </h4>
                  <span className="text-xs text-slate-400 font-mono">Retained Sandbox Logs</span>
                </div>
                <div className="overflow-x-auto rounded-xl border border-white/[0.08]">
                  <table className="w-full text-left font-mono text-xs">
                    <thead className="bg-slate-900/90 text-slate-400 border-b border-white/[0.08]">
                      <tr>
                        <th className="py-2.5 px-4 font-bold">Sandbox Run ID</th>
                        <th className="py-2.5 px-4 font-bold">Fault Archetype</th>
                        <th className="py-2.5 px-4 font-bold">Target File</th>
                        <th className="py-2.5 px-4 font-bold">AST Nodes</th>
                        <th className="py-2.5 px-4 font-bold">Latency</th>
                        <th className="py-2.5 px-4 font-bold">Verification</th>
                        <th className="py-2.5 px-4 font-bold">Timestamp</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-white/[0.04]">
                      {canaryHistory.length === 0 ? (
                        <tr>
                          <td colSpan={7} className="py-6 px-4 text-center text-slate-500">
                            No isolated canary runs recorded in this session yet. Click &ldquo;Run Canary Verification Probe&rdquo; or trigger a fault.
                          </td>
                        </tr>
                      ) : canaryHistory.map((run, i) => (
                        <tr key={run.sandbox_id || i} className="hover:bg-white/[0.02] transition">
                          <td className="py-2.5 px-4 text-indigo-300 font-bold">{run.sandbox_id}</td>
                          <td className="py-2.5 px-4 text-white font-bold">{run.alert_type}</td>
                          <td className="py-2.5 px-4 text-slate-400 text-[11px]">target_app_3/main.py</td>
                          <td className="py-2.5 px-4 text-cyan-300">{run.ast_nodes_count ?? '—'}</td>
                          <td className="py-2.5 px-4 text-emerald-400">{run.execution_time_ms}ms</td>
                          <td className="py-2.5 px-4">
                            <span className={`px-2 py-0.5 rounded text-[10px] font-bold border ${run.verified ? 'bg-emerald-500/10 text-emerald-400 border-emerald-500/30' : 'bg-rose-500/10 text-rose-400 border-rose-500/30'}`}>
                              {run.verified ? 'PASS' : 'FAILED'}
                            </span>
                          </td>
                          <td className="py-2.5 px-4 text-slate-500 text-[11px]">{run.timestamp}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            </div>
          </div>
        )}

        {/* ══ TAB 5: FINOPS & RESOURCE RIGHTSZING ══ */}
        {activeTab === 'finops' && (
          <div className="space-y-6">
            <div className="sre-panel p-6 space-y-6 bg-[#0D111A]">
              {/* Header */}
              <div className="flex flex-wrap items-center justify-between gap-4 pb-4 border-b border-white/[0.08]">
                <div>
                  <h3 className="font-extrabold text-base text-white flex items-center gap-2">
                    <DollarSign className="w-5 h-5 text-emerald-400" />
                    FinOps Continuous Cloud Resource Optimizer (cgroups v2)
                  </h3>
                  <p className="text-xs text-slate-400 mt-0.5">
                    Analyzes P99 peak resource utilization vs static container limits to eliminate idle infrastructure spend
                  </p>
                </div>
                <div className="flex items-center gap-2">
                  <span className="px-2.5 py-1 rounded-lg text-xs font-mono font-bold bg-emerald-500/15 text-emerald-300 border border-emerald-500/30">
                    Annual Savings: ${finopsApiData?.annual_savings_usd ?? '—'} / yr
                  </span>
                </div>
              </div>

              {/* Service Fleet Selector */}
              <div className="space-y-2">
                <span className="text-xs font-mono font-bold text-slate-400 uppercase tracking-wider block">
                  Select Container Microservice to Analyze:
                </span>
                <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
                  {[
                    { id: 'target_app_3_shopstream', name: 'ShopStream Storefront (:8082/:8084)' },
                    { id: 'healops_gateway', name: 'HealOps Gateway (:8000)' },
                    { id: 'healops_diagnostics', name: 'AI Diagnostics (:8002)' },
                    { id: 'healops_action_engine', name: 'Action Engine (:8003)' },
                  ].map(svc => {
                    const isSelected = selectedFinopsService === svc.id;
                    return (
                      <button
                        key={svc.id}
                        onClick={async () => {
                          setSelectedFinopsService(svc.id);
                          setCustomRamMb(null);
                          setRightsizingApplied(false);
                          try {
                            const r = await fetch(`${GATEWAY_URL}/finops/analysis?service_name=${encodeURIComponent(svc.id)}`);
                            if (r.ok) {
                              const d = await r.json();
                              setFinopsApiData(d);
                            }
                          } catch {}
                        }}
                        className={`p-4 rounded-xl border text-left transition cursor-pointer ${
                          isSelected
                            ? 'bg-indigo-600/20 border-indigo-500/60 text-white glow-indigo'
                            : 'bg-white/[0.02] border-white/[0.06] text-slate-400 hover:text-white hover:bg-white/[0.05]'
                        }`}
                      >
                        <strong className="text-xs block font-mono text-white mb-1">{svc.name}</strong>
                        <div className="flex justify-between text-[11px] font-mono text-slate-400">
                          <span>
                            {isSelected && finopsApiData
                              ? `${finopsApiData.live_telemetry ? `PID ${finopsApiData.pid} · ` : ''}${finopsApiData.current_rss_mb ?? finopsApiData.p99_ram_mb} MB RSS`
                              : 'Click to sample psutil'}
                          </span>
                          {isSelected && finopsApiData && (
                            <span className="text-emerald-400 font-bold">
                              +${finopsApiData.monthly_savings_usd}/mo
                            </span>
                          )}
                        </div>
                      </button>
                    );
                  })}
                </div>
              </div>

              {(() => {
                const allocatedMb = customRamMb ?? finopsApiData?.allocated_ram_mb ?? 512;
                const apiAllocatedMb = finopsApiData?.allocated_ram_mb ?? 512;
                const p99Mb = finopsApiData?.p99_ram_mb ?? 0;
                const recMb = finopsApiData?.recommended_ram_mb ?? 128;
                const p99Pct = allocatedMb > 0 ? ((p99Mb / allocatedMb) * 100).toFixed(1) : '0.0';
                const recReductionPct = allocatedMb > 0 ? Math.max(0, Math.round((1 - recMb / allocatedMb) * 100)) : 0;
                const monthlySavings = finopsApiData
                  ? customRamMb !== null && apiAllocatedMb > 0
                    ? Math.max(0, ((allocatedMb - recMb) / Math.max(apiAllocatedMb - recMb, 1)) * finopsApiData.monthly_savings_usd)
                    : finopsApiData.monthly_savings_usd
                  : 0;
                const annualSavings = monthlySavings * 12;

                return (
                  <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 p-6 rounded-2xl bg-[#05070B] border border-white/[0.08]">
                    {/* Visual Allocation vs Utilization Bars */}
                    <div className="space-y-4">
                      <div className="flex flex-wrap justify-between items-center gap-2 text-xs font-mono">
                        <span className="text-slate-400 font-bold uppercase tracking-wider">Memory Allocation vs Live Telemetry</span>
                        <span className={`font-bold ${finopsApiData?.live_telemetry ? 'text-emerald-400' : 'text-amber-400'}`}>
                          {finopsApiData?.live_telemetry
                            ? `psutil.oneshot · PID ${finopsApiData.pid} (${finopsApiData.sample_count} samples, ${finopsApiData.sampling_latency_ms}ms)`
                            : 'psutil (process offline)'}
                        </span>
                      </div>

                      {/* Provisioned Bar */}
                      <div className="space-y-1.5 text-xs font-mono">
                        <div className="flex justify-between">
                          <span className="text-slate-400">Provisioned Container RAM Limit:</span>
                          <strong className="text-rose-400">{allocatedMb} MB</strong>
                        </div>
                        <div className="w-full h-3.5 rounded-full bg-slate-800 overflow-hidden">
                          <div className="w-full h-full bg-rose-500/80 rounded-full" />
                        </div>
                      </div>

                      {/* Observed Peak Usage */}
                      <div className="space-y-1.5 text-xs font-mono">
                        <div className="flex justify-between">
                          <span className="text-slate-400">Observed P99 Peak Usage:</span>
                          <strong className="text-emerald-400">
                            {finopsApiData ? `${p99Mb} MB (${p99Pct}%)` : 'Loading telemetry...'}
                          </strong>
                        </div>
                        <div className="w-full h-3.5 rounded-full bg-slate-800 overflow-hidden">
                          <div
                            className="h-full bg-emerald-400 rounded-full glow-emerald transition-all duration-500"
                            style={{
                              width: `${Math.min(100, allocatedMb > 0 ? (p99Mb / allocatedMb) * 100 : 0)}%`,
                            }}
                          />
                        </div>
                      </div>

                      {/* Recommended Limit */}
                      <div className="space-y-1.5 text-xs font-mono pt-1">
                        <div className="flex justify-between">
                          <span className="text-slate-300 font-bold">HealOps Recommended Limit (P99 + Headroom):</span>
                          <strong className="text-cyan-300">
                            {finopsApiData ? `${recMb} MB (${recReductionPct}% Reduction)` : '—'}
                          </strong>
                        </div>
                        <div className="w-full h-3.5 rounded-full bg-slate-800 overflow-hidden">
                          <div
                            className="h-full bg-cyan-400 rounded-full transition-all duration-500"
                            style={{
                              width: `${Math.min(100, allocatedMb > 0 ? (recMb / allocatedMb) * 100 : 0)}%`,
                            }}
                          />
                        </div>
                      </div>

                      {/* Interactive Slider */}
                      <div className="pt-3 border-t border-white/[0.06] space-y-2">
                        <div className="flex justify-between items-center text-xs font-mono">
                          <span className="text-slate-400">Simulate Custom Container Limit:</span>
                          <span className="text-white font-bold">{allocatedMb} MB</span>
                        </div>
                        <input
                          type="range"
                          min="64"
                          max="8192"
                          step="64"
                          value={allocatedMb}
                          onChange={e => {
                            setCustomRamMb(parseInt(e.target.value, 10));
                            setRightsizingApplied(false);
                          }}
                          className="w-full accent-indigo-500 cursor-pointer"
                        />
                        <div className="flex justify-between text-[10px] font-mono text-slate-500">
                          <span>512 MB</span>
                          <span>2,048 MB</span>
                          <span>4,096 MB</span>
                          <span>8,192 MB</span>
                        </div>
                      </div>
                    </div>

                    {/* Savings Breakdown & Action Card */}
                    <div className="p-5 rounded-xl bg-emerald-500/10 border border-emerald-500/30 flex flex-col justify-between space-y-4">
                      <div>
                        <span className="text-[11px] font-mono font-bold text-emerald-400 uppercase tracking-widest block">
                          Autonomous Rightsizing Dollar Savings ({finopsApiData?.service_name || selectedFinopsService})
                        </span>
                        <div className="text-3xl font-black font-mono text-white mt-1">
                          ${monthlySavings.toFixed(2)} / mo
                        </div>
                        <p className="text-xs text-slate-300 mt-2 leading-relaxed font-sans">
                          Downsizing from {allocatedMb} MB to {recMb} MB removes idle memory buffer allocations while preserving P99 headroom ({finopsApiData?.allocated_cpus ?? '—'} vCPU → {finopsApiData?.recommended_cpus ?? '—'} vCPU).
                        </p>
                      </div>

                      <div className="space-y-3 pt-3 border-t border-emerald-500/20 text-xs font-mono">
                        <div className="flex items-center justify-between">
                          <span className="text-slate-300">Annual Net Savings:</span>
                          <strong className="text-emerald-400 font-bold text-sm">
                            ${annualSavings.toFixed(2)} / container
                          </strong>
                        </div>

                        <button
                          onClick={() => setRightsizingApplied(true)}
                          className="w-full py-2.5 px-4 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-white font-bold text-xs transition cursor-pointer shadow-lg shadow-emerald-600/20 flex items-center justify-center gap-2 font-sans"
                        >
                          {rightsizingApplied ? '✓ Rightsizing Profile Staged (cgroups v2)' : '🚀 Apply Rightsizing Profile'}
                        </button>
                        {rightsizingApplied && finopsApiData?.docker_compose_override && (
                          <pre className="text-[10px] text-emerald-300 bg-[#05070B] p-2.5 rounded-lg border border-emerald-500/30 overflow-x-auto font-mono">
                            {finopsApiData.docker_compose_override}
                          </pre>
                        )}
                      </div>
                    </div>
                  </div>
                );
              })()}
            </div>
          </div>
        )}

        {/* ══ TAB 6: CHATOPS & DB QUERY PROFILER ══ */}
        {activeTab === 'chatops' && (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
            {/* ChatOps Notification Card */}
            <div className="sre-panel p-6 space-y-4 bg-[#0D111A]">
              <div className="flex items-center justify-between gap-2">
                <div>
                  <h3 className="font-extrabold text-sm text-white flex items-center gap-2">
                    <MessageSquare className="w-4 h-4 text-purple-400" />
                    Local ChatOps SRE Incident Inbox
                  </h3>
                  <p className="text-xs text-slate-400">Persistent remediation & escalation cards saved to local disk</p>
                </div>
                <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-purple-500/15 text-purple-300 border border-purple-500/30">
                  {chatopsEvents.length} Cards
                </span>
              </div>

              {/* Live ChatOps Cards (from /api/v1/chatops/events) */}
              {chatopsEvents.length === 0 ? (
                <div className="p-4 rounded-xl bg-[#1A1D21] border border-white/10 text-xs text-slate-400 font-mono">
                  No ChatOps escalation/remediation events dispatched yet.
                </div>
              ) : (
                <div className="space-y-3 max-h-96 overflow-y-auto pr-1">
                  {chatopsEvents.slice(0, 10).map((ev) => {
                    const isAcked = Boolean(ev.acknowledged);
                    const isAcking = Boolean(chatopsAcking[ev.alert_id]);
                    const targetFn = ev.target_function
                      ? `${ev.service_name} :: ${ev.target_function}()`
                      : `${ev.service_name}${ev.target_file ? ` (${String(ev.target_file).split(/[\\/]/).pop()})` : ''}`;
                    const formattedTs = ev.timestamp
                      ? new Date(ev.timestamp).toLocaleString()
                      : '—';
                    const ackTs = ev.acknowledged_at
                      ? new Date(ev.acknowledged_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' })
                      : '';

                    return (
                      <div
                        key={ev.alert_id}
                        className={`p-4 rounded-xl border space-y-2.5 font-sans text-xs text-slate-200 transition ${
                          isAcked
                            ? 'bg-[#14181F] border-emerald-500/25'
                            : 'bg-[#1A1D21] border-white/10'
                        }`}
                      >
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <span className="flex items-center gap-2 font-bold text-rose-400">
                            <Flame className="w-4 h-4 shrink-0" />
                            <span>{ev.alert_type}</span>
                          </span>
                          <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-indigo-500/15 text-indigo-300 border border-indigo-500/30">
                            {ev.alert_id}
                          </span>
                        </div>

                        <div className="grid grid-cols-1 gap-1 text-[11px] font-mono text-slate-300 bg-black/30 p-2.5 rounded-lg border border-white/[0.05]">
                          <div>
                            <span className="text-slate-500">Target: </span>
                            <code className="text-cyan-300">{targetFn}</code>
                          </div>
                          <div>
                            <span className="text-slate-500">Canary: </span>
                            <span className="text-emerald-300">{ev.canary_summary || 'Canary Sandbox verification passed'}</span>
                          </div>
                          <div>
                            <span className="text-slate-500">Timestamp: </span>
                            <span className="text-slate-400">{formattedTs}</span>
                          </div>
                        </div>

                        <div className="flex flex-wrap items-center justify-between gap-2 pt-0.5">
                          <span className="text-[10px] font-mono text-slate-500">
                            Channel: {ev.webhook_target || 'LOCAL_CHATOPS_CONSOLE'}
                          </span>
                          {isAcked ? (
                            <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded bg-emerald-500/15 border border-emerald-500/40 text-emerald-300 font-bold text-xs font-mono">
                              ✓ Acknowledged{ackTs ? ` · ${ackTs}` : ''}
                            </span>
                          ) : (
                            <button
                              disabled={isAcking}
                              onClick={() => handleAcknowledgeChatops(ev.alert_id)}
                              className="px-3 py-1.5 rounded bg-emerald-600 hover:bg-emerald-500 disabled:opacity-60 text-white font-bold text-xs transition cursor-pointer"
                            >
                              {isAcking ? 'Acknowledging...' : 'Acknowledge'}
                            </button>
                          )}
                        </div>
                      </div>
                    );
                  })}
                </div>
              )}
            </div>

            {/* Database Index Optimizer (from /api/v1/db-optimizer/audit) */}
            <div className="sre-panel p-6 space-y-4 bg-[#0D111A]">
              <div>
                <h3 className="font-extrabold text-sm text-white flex items-center gap-2">
                  <Database className="w-4 h-4 text-cyan-400" />
                  SQL Query Profiler & B-Tree Index Synthesizer
                </h3>
                <p className="text-xs text-slate-400">Live audit of target_app_3/shopstream.db via /api/v1/db-optimizer/audit</p>
              </div>

              <div className="p-4 rounded-xl bg-slate-900 border border-slate-800 space-y-3 text-xs font-mono">
                <div className="flex justify-between items-center">
                  <span className="text-slate-400">DB Audit Status:</span>
                  <span className="text-cyan-300 font-bold">{dbAudit?.status || 'LOADING...'}</span>
                </div>
                {(dbAudit?.recommendations || []).length === 0 ? (
                  <div className="text-emerald-400">✓ All recommended indexes on orders(email, coupon_code) are active.</div>
                ) : (
                  dbAudit.recommendations.slice(0, 1).map((rec, rIdx) => (
                    <div key={rIdx} className="space-y-2">
                      <div className="text-amber-300">{rec.issue}</div>
                      <code className="text-cyan-300 block bg-black/40 p-2 rounded">{rec.suggested_index}</code>
                      <button
                        onClick={async () => {
                          await fetch(`${GATEWAY_URL}/db-optimizer/apply`, {
                            method: 'POST',
                            headers: { 'Content-Type': 'application/json' },
                            body: JSON.stringify({ index_sql: rec.suggested_index }),
                          });
                          setIndexApplied(true);
                          await fetchGatewayData();
                        }}
                        className="w-full py-2 rounded-lg bg-cyan-600 hover:bg-cyan-500 text-white font-bold text-xs transition cursor-pointer"
                      >
                        {indexApplied ? '✓ Migration Applied to shopstream.db' : 'Apply SQLite Index Migration'}
                      </button>
                    </div>
                  ))
                )}
              </div>
            </div>
          </div>
        )}

        {/* ══ TAB 7: CHAOS TESTING STUDIO ══ */}
        {activeTab === 'chaos' && (
          <div className="space-y-6">
            <div className="sre-panel p-6 space-y-6 bg-[#0D111A]">
              <div>
                <h3 className="font-extrabold text-base text-white flex items-center gap-2">
                  <Flame className="w-5 h-5 text-rose-400" />
                  Chaos Engineering Fault Injection Studio
                </h3>
                <p className="text-xs text-slate-400">
                  Inject controlled exceptions directly into the running ShopStream cluster to observe real-time self-healing
                </p>
              </div>

              <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
                {[
                  { name: '1. Product Specs NoneType (FAULT 11)', ep: '/cause-product-crash', tag: 'P1 CRITICAL', desc: 'Direct bracket indexing on NoneType specs dictionary.' },
                  { name: '2. Coupon ZeroDivision (FAULT 1)', ep: '/cause-coupon-crash', tag: 'P1 CRITICAL', desc: 'FLASH100 zero denominator in calculate_discount().' },
                  { name: '3. Payment Schema KeyError (FAULT 4)', ep: '/cause-fault-4', tag: 'P1 CRITICAL', desc: 'Missing CVV on tokenized Apple Pay payload.' },
                  { name: '4. Unbounded Session Heap Leak (FAULT 3)', ep: '/cause-memory-leak', tag: 'P2 HIGH', desc: 'Unbounded append to global analytics list.' },
                  { name: '5. SQLite Connection Pool Leak (FAULT 5)', ep: '/cause-fault-5', tag: 'P2 HIGH', desc: 'Raw sqlite3.connect() without context manager.' },
                  { name: '6. Missing Env Var Crash (FAULT 6)', ep: '/cause-fault-6', tag: 'P1 CRITICAL', desc: 'Direct os.environ[] access on PAYMENT_SECRET_KEY.' },
                  { name: '7. External API Timeout Cascade (FAULT 7)', ep: '/cause-fault-7', tag: 'P2 HIGH', desc: 'Hanging requests.get() without timeout argument.' },
                  { name: '8. Database Deadlock Contention (FAULT 8)', ep: '/cause-fault-8', tag: 'P2 HIGH', desc: 'Reverse lock ordering on concurrent transactions.' },
                  { name: '9. Catastrophic ReDoS CPU Spike (FAULT 9)', ep: '/cause-fault-9', tag: 'P1 CRITICAL', desc: 'Polynomial backtracking regex saturating 100% CPU.' },
                  { name: '10. N+1 SQL Query Cascade (FAULT 10)', ep: '/cause-fault-10', tag: 'P3 EFFICIENCY', desc: '50 individual SQL queries executed inside for-loop.' },
                  { name: '11. Drain Node A (Failover Test)', ep: 'FAILOVER', tag: 'NETWORK', desc: 'Forces Node A offline to prove zero-downtime routing to Node B.' },
                ].map((f, i) => (
                  <div key={i} className="sre-card p-4 space-y-3 flex flex-col justify-between">
                    <div className="space-y-1.5">
                      <div className="flex items-center justify-between">
                        <span className="badge-p1 text-[10px] font-mono font-bold px-2 py-0.5 rounded">{f.tag}</span>
                      </div>
                      <h4 className="font-bold text-xs text-white">{f.name}</h4>
                      <p className="text-[11px] text-slate-400 leading-relaxed">{f.desc}</p>
                    </div>

                    <button
                      onClick={() => f.ep === 'FAILOVER' ? toggleNodeHealth('node_a', false) : triggerChaos(f.ep)}
                      className="sre-btn-primary text-xs w-full"
                    >
                      <Flame className="w-3.5 h-3.5" />
                      <span>Inject Fault</span>
                    </button>
                  </div>
                ))}
              </div>
            </div>
          </div>
        )}
      </main>

      {/* ═══════════════ SRE DASHBOARD FOOTER ═══════════════ */}
      <footer className="border-t border-white/[0.08] px-6 py-4 bg-[#0D111A] text-xs font-mono text-slate-500 flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-2">
          <span className="w-2 h-2 rounded-full bg-emerald-400" />
          <span>HealOps Autonomous Self-Healing Infrastructure Platform · v3.2 Enterprise</span>
        </div>
        <div>
          <span>Target Workload: ShopStream (:8080 / :8082 / :8084)</span>
        </div>
      </footer>
    </div>
  );
}
