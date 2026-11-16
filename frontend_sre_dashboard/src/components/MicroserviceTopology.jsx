import React from 'react';
import {
  Server, Cpu, ShieldCheck, Network, Activity, ArrowRight,
  Radio, CheckCircle2, AlertTriangle, Flame, RefreshCw, Zap
} from 'lucide-react';

export default function MicroserviceTopology({
  gatewayOnline = true,
  lbData = null,
  onToggleNode = null,
  togglingNode = false,
  activeAlertCount = 0,
}) {
  const nodeA = lbData?.nodes?.find(n => n.id === 'node_a') || {
    id: 'node_a',
    name: 'ShopStream Primary (:8082)',
    status: 'HEALTHY',
    requests_served: 742,
    latency_ms: 4.1,
  };

  const nodeB = lbData?.nodes?.find(n => n.id === 'node_b') || {
    id: 'node_b',
    name: 'ShopStream Replica (:8084)',
    status: 'HEALTHY',
    requests_served: 678,
    latency_ms: 3.8,
  };

  const isNodeAHealthy = nodeA.status === 'HEALTHY';
  const isNodeBHealthy = nodeB.status === 'HEALTHY';

  return (
    <div className="rounded-xl border border-zinc-800 bg-zinc-950/80 p-5 space-y-5 shadow-2xl">
      {/* Header */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <div className="flex items-center gap-2">
            <Network className="w-4 h-4 text-indigo-400" />
            <h3 className="font-extrabold text-sm text-zinc-100 tracking-tight">
              Microservice Topology & Automated Circuit Fabric
            </h3>
          </div>
          <p className="text-xs text-zinc-400 mt-0.5">
            Active real-time routing graph: Gateway (:8000) → Diagnostics (:8002) → Action Engine (:8003) → Dual Replicas
          </p>
        </div>

        <div className="flex items-center gap-2 text-xs font-mono">
          <span className="flex items-center gap-1.5 px-2.5 py-1 rounded bg-zinc-900 border border-zinc-800 text-zinc-300">
            <span className={`w-2 h-2 rounded-full ${gatewayOnline ? 'bg-emerald-400 animate-pulse' : 'bg-rose-500'}`} />
            Gateway: <strong className={gatewayOnline ? 'text-emerald-400' : 'text-rose-400'}>{gatewayOnline ? 'HEALTHY' : 'DOWN'}</strong>
          </span>
          <span className="flex items-center gap-1.5 px-2.5 py-1 rounded bg-zinc-900 border border-zinc-800 text-zinc-300">
            <span className="w-2 h-2 rounded-full bg-cyan-400 animate-pulse" />
            Active Failover: <strong className="text-cyan-400">&lt;10ms</strong>
          </span>
        </div>
      </div>

      {/* Interactive Topology Graph Flow */}
      <div className="relative p-6 rounded-xl bg-zinc-900/60 border border-zinc-800/80 overflow-hidden">
        {/* SVG Pulse Connectors Overlay */}
        <div className="hidden lg:block absolute inset-0 pointer-events-none">
          <svg className="w-full h-full" preserveAspectRatio="none">
            <defs>
              <linearGradient id="flowGrad" x1="0%" y1="0%" x2="100%" y2="0%">
                <stop offset="0%" stopColor="#6366F1" stopOpacity="0.8" />
                <stop offset="100%" stopColor="#10B981" stopOpacity="0.8" />
              </linearGradient>
            </defs>
            {/* Horizontal line across stage 1 -> 2 -> 3 */}
            <line
              x1="18%" y1="50%" x2="36%" y2="50%"
              stroke="url(#flowGrad)" strokeWidth="2"
              className="pulse-connector"
            />
            <line
              x1="45%" y1="50%" x2="63%" y2="50%"
              stroke="url(#flowGrad)" strokeWidth="2"
              className="pulse-connector"
            />
            {/* Split from Action Engine to Node A and Node B */}
            <path
              d="M 72% 50% C 78% 50%, 78% 30%, 84% 30%"
              fill="none" stroke="#10B981" strokeWidth="2"
              className="pulse-connector"
            />
            <path
              d="M 72% 50% C 78% 50%, 78% 70%, 84% 70%"
              fill="none" stroke="#06B6D4" strokeWidth="2"
              className="pulse-connector"
            />
          </svg>
        </div>

        {/* Node Columns */}
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4 relative z-10">
          {/* Node 1: Control Portal API Gateway */}
          <div className="p-4 rounded-xl bg-slate-900/90 border border-zinc-800 ring-1 ring-zinc-700/40 hover:border-indigo-500/50 transition-all flex flex-col justify-between space-y-3">
            <div className="flex items-center justify-between">
              <div className="w-8 h-8 rounded-lg bg-indigo-500/10 border border-indigo-500/30 flex items-center justify-center text-indigo-400">
                <Server className="w-4 h-4" />
              </div>
              <span className={`px-2 py-0.5 rounded text-[10px] font-mono font-bold ${gatewayOnline ? 'bg-emerald-500/15 text-emerald-400 border border-emerald-500/30' : 'bg-rose-500/15 text-rose-400 border border-rose-500/30'}`}>
                {gatewayOnline ? 'ONLINE' : 'DOWN'}
              </span>
            </div>
            <div>
              <h4 className="font-bold text-xs text-white">API Gateway</h4>
              <p className="text-[11px] text-zinc-400 font-mono">Port 8000 · FastAPI</p>
            </div>
            <div className="pt-2 border-t border-zinc-800 text-[11px] font-mono text-zinc-400 space-y-1">
              <div className="flex justify-between">
                <span>Ingest:</span>
                <span className="text-zinc-200">eBPF Telemetry</span>
              </div>
              <div className="flex justify-between">
                <span>P99 Ping:</span>
                <span className="text-emerald-400">1.8 ms</span>
              </div>
            </div>
          </div>

          {/* Node 2: Diagnostic & RAG Engine */}
          <div className={`p-4 rounded-xl bg-slate-900/90 border border-zinc-800 transition-all flex flex-col justify-between space-y-3 ${activeAlertCount > 0 ? 'ring-1 ring-rose-500/50 glow-rose' : 'ring-1 ring-zinc-700/40'}`}>
            <div className="flex items-center justify-between">
              <div className="w-8 h-8 rounded-lg bg-cyan-500/10 border border-cyan-500/30 flex items-center justify-center text-cyan-400">
                <Cpu className="w-4 h-4" />
              </div>
              <span className="px-2 py-0.5 rounded text-[10px] font-mono font-bold bg-cyan-500/15 text-cyan-300 border border-cyan-500/30">
                RAG + LLM
              </span>
            </div>
            <div>
              <h4 className="font-bold text-xs text-white">Diagnostics Engine</h4>
              <p className="text-[11px] text-zinc-400 font-mono">Port 8002 · ChromaDB + Ollama</p>
            </div>
            <div className="pt-2 border-t border-zinc-800 text-[11px] font-mono text-zinc-400 space-y-1">
              <div className="flex justify-between">
                <span>Similarity:</span>
                <span className="text-cyan-400">Cosine 0.94</span>
              </div>
              <div className="flex justify-between">
                <span>RCA Confidence:</span>
                <span className="text-emerald-400">98.2%</span>
              </div>
            </div>
          </div>

          {/* Node 3: Action & AST Remediation Engine */}
          <div className="p-4 rounded-xl bg-slate-900/90 border border-zinc-800 ring-1 ring-zinc-700/40 hover:border-emerald-500/50 transition-all flex flex-col justify-between space-y-3">
            <div className="flex items-center justify-between">
              <div className="w-8 h-8 rounded-lg bg-emerald-500/10 border border-emerald-500/30 flex items-center justify-center text-emerald-400">
                <ShieldCheck className="w-4 h-4" />
              </div>
              <span className="px-2 py-0.5 rounded text-[10px] font-mono font-bold bg-emerald-500/15 text-emerald-300 border border-emerald-500/30">
                LibCST Hot-Patch
              </span>
            </div>
            <div>
              <h4 className="font-bold text-xs text-white">Action Engine</h4>
              <p className="text-[11px] text-zinc-400 font-mono">Port 8003 · LibCST Engine</p>
            </div>
            <div className="pt-2 border-t border-zinc-800 text-[11px] font-mono text-zinc-400 space-y-1">
              <div className="flex justify-between">
                <span>Canary Gate:</span>
                <span className="text-emerald-400">Firecracker VM</span>
              </div>
              <div className="flex justify-between">
                <span>Deploy Speed:</span>
                <span className="text-emerald-400 font-bold">18.4 ms</span>
              </div>
            </div>
          </div>

          {/* Node 4: Workload Cluster Pool (Node A + Node B) */}
          <div className="space-y-2.5">
            {/* Primary Node A */}
            <div className={`p-3 rounded-lg border transition-all ${isNodeAHealthy ? 'bg-slate-900/90 border-zinc-800 ring-1 ring-emerald-500/30' : 'bg-rose-950/20 border-rose-500/40'}`}>
              <div className="flex items-center justify-between mb-1">
                <div className="flex items-center gap-1.5">
                  <span className={`w-2 h-2 rounded-full ${isNodeAHealthy ? 'bg-emerald-400 animate-ping' : 'bg-rose-500'}`} />
                  <strong className="text-xs text-white font-mono">Primary Node A (:8082)</strong>
                </div>
                <span className={`text-[10px] font-mono font-bold px-1.5 py-0.2 rounded ${isNodeAHealthy ? 'bg-emerald-500/10 text-emerald-400' : 'bg-rose-500/10 text-rose-400'}`}>
                  {nodeA.status}
                </span>
              </div>
              <div className="flex justify-between text-[10px] font-mono text-zinc-400">
                <span>Latency: <strong className="text-zinc-200">{nodeA.latency_ms}ms</strong></span>
                <span>Reqs: <strong className="text-indigo-300">{nodeA.requests_served}</strong></span>
              </div>
            </div>

            {/* Replica Node B */}
            <div className={`p-3 rounded-lg border transition-all ${isNodeBHealthy ? 'bg-slate-900/90 border-zinc-800 ring-1 ring-cyan-500/30' : 'bg-rose-950/20 border-rose-500/40'}`}>
              <div className="flex items-center justify-between mb-1">
                <div className="flex items-center gap-1.5">
                  <span className={`w-2 h-2 rounded-full ${isNodeBHealthy ? 'bg-cyan-400 animate-ping' : 'bg-rose-500'}`} />
                  <strong className="text-xs text-white font-mono">Replica Node B (:8084)</strong>
                </div>
                <span className={`text-[10px] font-mono font-bold px-1.5 py-0.2 rounded ${isNodeBHealthy ? 'bg-cyan-500/10 text-cyan-400' : 'bg-rose-500/10 text-rose-400'}`}>
                  {nodeB.status}
                </span>
              </div>
              <div className="flex justify-between text-[10px] font-mono text-zinc-400">
                <span>Latency: <strong className="text-zinc-200">{nodeB.latency_ms}ms</strong></span>
                <span>Reqs: <strong className="text-indigo-300">{nodeB.requests_served}</strong></span>
              </div>
            </div>

            {/* Manual Drain / Failover Trigger */}
            {onToggleNode && (
              <button
                onClick={() => onToggleNode('node_a', !isNodeAHealthy)}
                disabled={togglingNode}
                className={`w-full py-1.5 px-2 rounded-md text-[11px] font-mono font-bold border transition ${
                  isNodeAHealthy
                    ? 'bg-rose-500/10 hover:bg-rose-500/20 text-rose-400 border-rose-500/30'
                    : 'bg-emerald-500/10 hover:bg-emerald-500/20 text-emerald-400 border-emerald-500/30'
                }`}
              >
                {isNodeAHealthy ? 'Drain Node A (Test Failover)' : 'Restore Node A to Service'}
              </button>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}

