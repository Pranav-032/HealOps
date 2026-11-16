import React from 'react';
import { Shield, Check, Zap, Sparkles, Building, ArrowRight, ShieldCheck, Lock } from 'lucide-react';

export const SERVICE_TIERS = [
  {
    id: 'tier-starter',
    name: 'Developer Starter',
    badge: 'Open-Source Tier',
    monthlyPrice: 0,
    annualPrice: 0,
    popular: false,
    tagline: 'Ideal for local development, single-node containers, and self-healing testing.',
    limits: '1 Healing Loop at a time · Up to 2 Nodes · Shared Canary Gate',
    features: [
      'Local 1-Node Telemetry Monitoring (5s interval)',
      'Deterministic AST Compiler for Core Code Bugs',
      'Local SQLite Immutable Audit Log for executions',
      'Basic HTTP Healthcheck Probing (/health)',
      'Local SRE Observability Dashboard (:3000)',
      'Community Discord & GitHub Support',
    ],
  },
  {
    id: 'tier-team',
    name: 'Autonomous Team',
    badge: 'Most Popular',
    monthlyPrice: 149,
    annualPrice: 119,
    popular: true,
    tagline: 'Production-ready self-healing for growing Kubernetes & Docker container fleets.',
    limits: '5 Parallel Remediation Loops · Up to 20 Nodes · 99.9% Autonomous SLA',
    features: [
      '5 Parallel Remediation Loops (Simultaneous healing)',
      'High-Res eBPF Kernel Telemetry (1s resolution)',
      'Semantic RAG Diagnostic Knowledge Base (ChromaDB)',
      'Zero-Downtime Layer 7 Load Balancer (sub-10ms failover)',
      'Automated GitHub / GitLab Pull Request Generator',
      'Interactive Slack & PagerDuty ChatOps Bridge',
      'Dedicated Ephemeral Canary Sandbox Runner',
      '99.9% Autonomous Uptime SLA Guarantee',
    ],
  },
  {
    id: 'tier-enterprise',
    name: 'Enterprise Cluster',
    badge: 'Mission-Critical',
    monthlyPrice: 899,
    annualPrice: 719,
    popular: false,
    tagline: 'Zero-tolerance resilience for high-traffic multi-region enterprise platforms.',
    limits: 'Unlimited Concurrency · Unlimited Nodes · 99.99% MTTR SLA',
    features: [
      'Unlimited Concurrent Remediation Loops (Zero queue delays)',
      'Unlimited Cluster Nodes & Microservice Fleets',
      'Nanosecond Kernel eBPF Telemetry (100ms real-time)',
      'Air-Gapped Ephemeral MicroVM Pods (Firecracker isolation)',
      'Multi-Region Active-Active HA Cluster Controller',
      'FinOps Continuous Resource Rightsizer (cgroups v2)',
      'Database AI Query Index Synthesizer (SQL B-tree)',
      'Autonomous TLS/mTLS Certificate Auto-Rotation (T-14d)',
      'Dedicated SRE Architect Support (24/7 Phone + 15m SLA)',
      'Enterprise Compliance Bundle (SOC2 Type II, HIPAA)',
    ],
  },
  {
    id: 'tier-vpc',
    name: 'Private Air-Gapped VPC',
    badge: 'Custom Contract',
    monthlyPrice: 2500,
    annualPrice: 2000,
    popular: false,
    tagline: '100% on-premise air-gapped deployment for defense, banking, and healthcare.',
    limits: 'Air-Gapped VPC · Dedicated GPU Cluster · 99.999% Five Nines SLA',
    features: [
      '100% On-Premise Air-Gapped VPC (Zero data leaves perimeter)',
      'Dedicated Fine-Tuned Llama 3 GPU Cluster on private hardware',
      'Custom Enterprise Knowledge Base Ingestion (Jira, Wiki)',
      'Custom Legacy Adapters (Mainframe, SAP, Oracle ERP)',
      'Dedicated On-Site Technical Account Manager',
      '99.999% ("Five Nines") Guaranteed Cloud Reliability SLA',
    ],
  },
];

export default function ServiceTiers({
  selectedTier = 'tier-team',
  onSelectTier,
  billingCycle = 'annual',
}) {
  return (
    <div className="space-y-6">
      <div className="text-center max-w-2xl mx-auto space-y-2">
        <h2 className="font-display font-bold text-2xl text-white">
          Enterprise Self-Healing Subscription Tiers
        </h2>
        <p className="text-xs text-slate-400">
          Feature-additive progression: each tier strictly inherits all previous capabilities while unlocking higher concurrency, kernel eBPF resolution, and compliance guarantees.
        </p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-5">
        {SERVICE_TIERS.map((tier) => {
          const isSelected = selectedTier === tier.id;
          const price = billingCycle === 'annual' ? tier.annualPrice : tier.monthlyPrice;

          return (
            <div
              key={tier.id}
              className={`rounded-2xl p-6 flex flex-col justify-between transition-all duration-300 relative border ${
                tier.popular
                  ? 'bg-gradient-to-b from-indigo-950/40 via-slate-900 to-slate-950 border-indigo-500/50 shadow-xl shadow-indigo-500/10 ring-1 ring-indigo-500/40'
                  : isSelected
                  ? 'bg-slate-900/90 border-emerald-500/50 ring-1 ring-emerald-500/30'
                  : 'bg-slate-900/50 border-slate-800 hover:border-slate-700'
              }`}
            >
              {/* Badge */}
              <div className="flex items-center justify-between mb-3">
                <span
                  className={`text-[10px] font-mono font-bold px-2.5 py-0.5 rounded-full border ${
                    tier.popular
                      ? 'bg-indigo-500/20 text-indigo-300 border-indigo-500/40'
                      : 'bg-slate-800 text-slate-400 border-slate-700'
                  }`}
                >
                  {tier.badge}
                </span>
                {isSelected && (
                  <span className="text-[10px] font-mono font-bold text-emerald-400 flex items-center gap-1">
                    <Check className="w-3 h-3" /> Selected
                  </span>
                )}
              </div>

              {/* Title & Tagline */}
              <div className="space-y-1.5 mb-4">
                <h3 className="font-display font-bold text-lg text-white">{tier.name}</h3>
                <p className="text-xs text-slate-400 leading-relaxed font-sans">{tier.tagline}</p>
              </div>

              {/* Price */}
              <div className="my-3 pb-4 border-b border-slate-800 space-y-1">
                <div className="flex items-baseline gap-1 font-mono">
                  <span className="text-3xl font-extrabold text-white tracking-tight tabular-nums">
                    ${price.toLocaleString()}
                  </span>
                  <span className="text-xs text-slate-400">/ month</span>
                </div>
                <span className="text-[11px] font-mono text-indigo-400 block">
                  {billingCycle === 'annual' && tier.annualPrice > 0
                    ? `Billed annually ($${(tier.annualPrice * 12).toLocaleString()}/yr) · Save 20%`
                    : 'Billed monthly'}
                </span>
                <span className="text-[10px] font-mono text-slate-500 block pt-1">{tier.limits}</span>
              </div>

              {/* Feature List */}
              <ul className="space-y-2.5 mb-6 text-xs text-slate-300 font-sans flex-1">
                {tier.features.map((feat, idx) => (
                  <li key={idx} className="flex items-start gap-2">
                    <Check className="w-3.5 h-3.5 text-emerald-400 shrink-0 mt-0.5" />
                    <span className="leading-tight">{feat}</span>
                  </li>
                ))}
              </ul>

              {/* Select Tier Button */}
              <button
                onClick={() => onSelectTier(tier.id)}
                className={`w-full py-2.5 px-4 rounded-xl text-xs font-bold transition-all flex items-center justify-center gap-2 cursor-pointer ${
                  isSelected
                    ? 'bg-emerald-600 hover:bg-emerald-500 text-white shadow-md shadow-emerald-600/30'
                    : tier.popular
                    ? 'bg-indigo-600 hover:bg-indigo-500 text-white shadow-md shadow-indigo-600/30'
                    : 'bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-700'
                }`}
              >
                <span>{isSelected ? 'Current Selection' : `Select ${tier.name}`}</span>
                {!isSelected && <ArrowRight className="w-3.5 h-3.5" />}
              </button>
            </div>
          );
        })}
      </div>
    </div>
  );
}

