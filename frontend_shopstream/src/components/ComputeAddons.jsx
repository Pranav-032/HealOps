import React from 'react';
import {
  Server, Sparkles, Cpu, Network, Radio, Database,
  Plus, Minus, Check, Layers, ShieldCheck
} from 'lucide-react';

export const COMPUTE_ADDONS = [
  {
    sku: 'ADDON-CANARY-RUNNER',
    name: 'Dedicated Canary Sandbox Runner Node',
    category: 'Canary Gate',
    price: 49,
    icon: Server,
    iconColor: 'text-indigo-400',
    specs: '4 vCPU · 8 GB RAM · Isolated Firecracker microVM',
    badge: 'Hardware Isolated',
    description: 'Provisions an ephemeral microVM strictly reserved for executing pre-flight synthetic replay test suites before production code mutations.',
    benefit: 'Ensures heavy test suites never consume CPU cycles from live customer traffic.',
  },
  {
    sku: 'ADDON-RAG-TOKENS',
    name: 'RAG AI Diagnostic Context Tokens Pack',
    category: 'AI Diagnostics',
    price: 29,
    icon: Sparkles,
    iconColor: 'text-cyan-400',
    specs: '5,000,000 Semantic Vector Context Tokens',
    badge: 'Vector Knowledge',
    description: 'Expands semantic vector database capacity for deep historical log correlation, indexing up to 5 years of Git commits and post-mortems.',
    benefit: 'Enables multi-hop root cause analysis across complex microservice dependencies.',
  },
  {
    sku: 'ADDON-EBPF-PROBE',
    name: 'eBPF Zero-Overhead Kernel Telemetry Sensor',
    category: 'Telemetry',
    price: 79,
    icon: Cpu,
    iconColor: 'text-emerald-400',
    specs: 'Direct Kernel Socket Filter · <0.5% CPU Overhead',
    badge: 'Zero Code Changes',
    description: 'Hooks into Linux kernel tracepoints (sys_enter_write, tcp_v4_connect) to capture dropped TCP packets and unhandled signals.',
    benefit: 'Captures kernel signals without needing SDK modifications or code imports.',
  },
  {
    sku: 'ADDON-HA-CLUSTER',
    name: 'Multi-Region HA Replica Controller',
    category: 'Traffic Resilience',
    price: 199,
    icon: Network,
    iconColor: 'text-purple-400',
    specs: 'Active-Active Cross-Cloud Cluster Steering',
    badge: 'Sub-3s DNS Failover',
    description: 'Continuously measures international edge latency and provides automated sub-3-second DNS/BGP failover if an entire datacenter goes offline.',
    benefit: 'Prevents catastrophic regional cloud outages with active-active synchronization.',
  },
  {
    sku: 'ADDON-CHATOPS-INTEG',
    name: 'Automated Slack & PagerDuty ChatOps Bridge',
    category: 'DevOps & Collaboration',
    price: 19,
    icon: Radio,
    iconColor: 'text-amber-400',
    specs: 'Bi-directional Webhook · 1-Click Mobile Approvals',
    badge: 'Mobile On-Call',
    description: 'Dispatches interactive incident diff cards directly to team Slack/Discord channels with 1-click Approve AST Fix buttons.',
    benefit: 'Allows on-call engineering leads to review diffs and deploy hotfixes from smartphones.',
  },
  {
    sku: 'ADDON-DB-INDEXER',
    name: 'PostgreSQL / MySQL AI Query Index Synthesizer',
    category: 'FinOps & Database',
    price: 59,
    icon: Database,
    iconColor: 'text-cyan-400',
    specs: 'Continuous EXPLAIN ANALYZE SQL Parser',
    badge: '98% Latency Drop',
    description: 'Autonomously identifies slow sequential table scans and synthesizes non-blocking B-tree index creation migrations (CREATE INDEX CONCURRENTLY).',
    benefit: 'Eliminates database deadlock contention and reduces query latencies by up to 98%.',
  },
];

export default function ComputeAddons({
  selectedAddons = {},
  onToggleAddon,
  onUpdateAddonQty,
}) {
  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="font-display font-bold text-2xl text-white">
            Modular Compute & Infrastructure Add-ons
          </h2>
          <p className="text-xs text-slate-400 mt-1">
            Attach dedicated sandbox runners, eBPF sensors, and AI context packs to any active subscription tier.
          </p>
        </div>
        <div className="text-xs font-mono text-indigo-400 bg-indigo-500/10 border border-indigo-500/30 px-3 py-1.5 rounded-lg">
          {Object.keys(selectedAddons).length} Add-on Services Attached
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
        {COMPUTE_ADDONS.map((addon) => {
          const qty = selectedAddons[addon.sku] || 0;
          const isAttached = qty > 0;
          const Icon = addon.icon;

          return (
            <div
              key={addon.sku}
              className={`rounded-2xl p-5 flex flex-col justify-between transition-all duration-300 border ${
                isAttached
                  ? 'bg-slate-900/90 border-indigo-500/50 shadow-lg shadow-indigo-500/10 ring-1 ring-indigo-500/30'
                  : 'bg-slate-900/50 border-slate-800 hover:border-slate-700'
              }`}
            >
              {/* Header */}
              <div className="space-y-3">
                <div className="flex items-center justify-between">
                  <div className="w-10 h-10 rounded-xl bg-slate-800 border border-slate-700 flex items-center justify-center">
                    <Icon className={`w-5 h-5 ${addon.iconColor}`} />
                  </div>
                  <span className="text-[10px] font-mono font-bold px-2.5 py-0.5 rounded-full bg-slate-800 text-slate-300 border border-slate-700">
                    {addon.badge}
                  </span>
                </div>

                <div>
                  <span className="text-[10px] font-mono uppercase font-bold text-indigo-400 tracking-wider">
                    {addon.category}
                  </span>
                  <h3 className="font-display font-bold text-sm text-white mt-0.5">{addon.name}</h3>
                  <p className="text-[11px] text-slate-400 font-mono mt-1">{addon.specs}</p>
                </div>

                <p className="text-xs text-slate-300 leading-relaxed font-sans">{addon.description}</p>
                
                <div className="p-2.5 rounded-lg bg-slate-950/80 border border-slate-800/80 text-[11px] font-sans text-slate-400">
                  <strong className="text-emerald-400 block mb-0.5">Architectural Benefit:</strong>
                  {addon.benefit}
                </div>
              </div>

              {/* Price & Action Footer */}
              <div className="mt-5 pt-3 border-t border-slate-800 flex items-center justify-between gap-3">
                <div className="flex items-baseline gap-1 font-mono">
                  <span className="text-xl font-extrabold text-white tabular-nums">${addon.price}</span>
                  <span className="text-[11px] text-slate-500">/ mo</span>
                </div>

                {isAttached ? (
                  <div className="flex items-center gap-2">
                    <div className="flex items-center border border-slate-700 rounded-lg bg-slate-950 px-1 py-0.5 text-xs font-mono">
                      <button
                        onClick={() => onUpdateAddonQty(addon.sku, -1)}
                        className="p-1 hover:text-white text-slate-400 font-bold"
                        title="Decrease"
                      >
                        <Minus className="w-3.5 h-3.5" />
                      </button>
                      <span className="px-2 font-bold text-white tabular-nums">{qty}</span>
                      <button
                        onClick={() => onUpdateAddonQty(addon.sku, 1)}
                        className="p-1 hover:text-white text-slate-400 font-bold"
                        title="Increase"
                      >
                        <Plus className="w-3.5 h-3.5" />
                      </button>
                    </div>
                    <button
                      onClick={() => onToggleAddon(addon.sku)}
                      className="px-2.5 py-1.5 rounded-lg bg-rose-500/10 hover:bg-rose-500/20 text-rose-400 text-xs font-mono font-bold border border-rose-500/30 transition cursor-pointer"
                    >
                      Remove
                    </button>
                  </div>
                ) : (
                  <button
                    onClick={() => onToggleAddon(addon.sku)}
                    className="px-3.5 py-1.5 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white text-xs font-bold font-sans transition flex items-center gap-1.5 cursor-pointer shadow-sm"
                  >
                    <Plus className="w-3.5 h-3.5" />
                    <span>Attach Service</span>
                  </button>
                )}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}

