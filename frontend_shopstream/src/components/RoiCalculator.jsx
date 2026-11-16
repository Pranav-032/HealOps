import React, { useState } from 'react';
import { DollarSign, TrendingUp, Zap, Clock, ShieldCheck, ArrowRight } from 'lucide-react';

export default function RoiCalculator({ onSelectEnterpriseTier }) {
  const [containerCount, setContainerCount] = useState(12);
  const [outagesPerYear, setOutagesPerYear] = useState(8);

  // Financial calculations from concepts
  const humanSreSalaries = 320000; // 2 Senior SREs @ $160k
  const gpuInfraCost = 45000;      // Dedicated A100/H100 cloud cluster
  const totalDiyCost = humanSreSalaries + gpuInfraCost; // $365,000/yr

  const healopsAnnualCost = 899 * 12; // $10,788/yr
  const netSavings = totalDiyCost - healopsAnnualCost; // $354,212/yr
  const roiPercentage = Math.round((netSavings / healopsAnnualCost) * 100); // ~3,283%

  const downtimeSavedMinutes = outagesPerYear * 45; // 45m average human MTTR
  const financialLossAvoided = Math.round(downtimeSavedMinutes * 5600); // $5,600 / minute industry benchmark
  const finopsSavings = Math.round(containerCount * 78.50 * 12); // $78.50/mo per container

  return (
    <div className="rounded-2xl border border-slate-800 bg-gradient-to-b from-slate-900/90 to-slate-950 p-6 lg:p-8 space-y-8 shadow-2xl relative overflow-hidden">
      {/* Background Glow */}
      <div className="absolute top-0 right-0 w-80 h-80 bg-emerald-500/5 rounded-full blur-3xl pointer-events-none" />

      {/* Header */}
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-emerald-500/10 border border-emerald-500/30 text-emerald-400 text-xs font-mono mb-2">
            <DollarSign className="w-3.5 h-3.5" />
            <span>Enterprise Financial Defense & ROI Math</span>
          </div>
          <h2 className="font-display font-bold text-2xl text-white">
            Calculate Company XYZ Cloud Infrastructure Savings
          </h2>
          <p className="text-xs text-slate-400 mt-1 max-w-2xl">
            Compare the massive financial overhead of hiring a 2-person manual SRE team vs deploying HealOps Enterprise in 10 minutes.
          </p>
        </div>

        <div className="text-right">
          <span className="text-[11px] font-mono text-slate-500 block">Day-1 Net ROI</span>
          <span className="font-mono text-3xl font-black text-emerald-400 tabular-nums">
            +{roiPercentage.toLocaleString()}%
          </span>
        </div>
      </div>

      {/* Interactive Sliders */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-6 p-5 rounded-xl bg-slate-950/80 border border-slate-800 font-mono text-xs">
        <div className="space-y-2">
          <div className="flex justify-between text-slate-300">
            <span>Container Microservice Fleet Size:</span>
            <strong className="text-indigo-400 font-bold">{containerCount} Containers</strong>
          </div>
          <input
            type="range"
            min="2"
            max="100"
            value={containerCount}
            onChange={(e) => setContainerCount(Number(e.target.value))}
            className="w-full accent-indigo-500 cursor-pointer"
          />
          <span className="text-[10px] text-slate-500">Includes API gateway, auth, catalog, cart, and payment nodes</span>
        </div>

        <div className="space-y-2">
          <div className="flex justify-between text-slate-300">
            <span>Estimated Annual Anomaly Incidents:</span>
            <strong className="text-rose-400 font-bold">{outagesPerYear} Outages / Year</strong>
          </div>
          <input
            type="range"
            min="1"
            max="30"
            value={outagesPerYear}
            onChange={(e) => setOutagesPerYear(Number(e.target.value))}
            className="w-full accent-rose-500 cursor-pointer"
          />
          <span className="text-[10px] text-slate-500">Based on industry average of 45-minute MTTR for human teams</span>
        </div>
      </div>

      {/* Comparison Grid */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-5">
        {/* DIY In-House Trap */}
        <div className="p-5 rounded-xl bg-rose-950/20 border border-rose-500/30 space-y-3 font-mono text-xs">
          <span className="text-[10px] uppercase font-bold text-rose-400 tracking-wider block">
            The In-House DIY Trap
          </span>
          <div className="text-2xl font-black text-white tabular-nums">${totalDiyCost.toLocaleString()}</div>
          <span className="text-slate-400 text-[11px] block">Per Year Overhead</span>
          <ul className="space-y-1.5 text-slate-400 text-[11px] pt-2 border-t border-rose-500/20">
            <li>• 2 Senior SRE Engineers: $320,000</li>
            <li>• Cloud GPU Clusters (A100): $45,000</li>
            <li>• 9–14 Months Dev Time</li>
            <li>• High Turnover Risk</li>
          </ul>
        </div>

        {/* HealOps Enterprise */}
        <div className="p-5 rounded-xl bg-emerald-950/20 border border-emerald-500/40 space-y-3 font-mono text-xs ring-1 ring-emerald-500/30">
          <span className="text-[10px] uppercase font-bold text-emerald-400 tracking-wider block">
            With HealOps Enterprise
          </span>
          <div className="text-2xl font-black text-white tabular-nums">${healopsAnnualCost.toLocaleString()}</div>
          <span className="text-emerald-400 text-[11px] block font-bold">10-Minute Deployment</span>
          <ul className="space-y-1.5 text-slate-300 text-[11px] pt-2 border-t border-emerald-500/20">
            <li>• Full Autonomous AST Engine</li>
            <li>• 18.4ms MTTR vs 45m Human</li>
            <li>• Zero-Downtime L7 Load Balancer</li>
            <li>• SOC2 Type II & HIPAA Compliance</li>
          </ul>
        </div>

        {/* Total Annual Value Realized */}
        <div className="p-5 rounded-xl bg-gradient-to-br from-indigo-950/60 to-slate-900 border border-indigo-500/40 space-y-3 font-mono text-xs flex flex-col justify-between">
          <div className="space-y-1.5">
            <span className="text-[10px] uppercase font-bold text-indigo-400 tracking-wider block">
              Annual Cash Value Realized
            </span>
            <div className="text-3xl font-black text-white tabular-nums">
              ${(netSavings + finopsSavings).toLocaleString()}
            </div>
            <p className="text-[11px] text-slate-300 font-sans leading-relaxed">
              Includes SRE payroll savings + ${(finopsSavings).toLocaleString()} in FinOps cgroups v2 RAM rightsizing.
            </p>
          </div>

          <button
            onClick={() => onSelectEnterpriseTier('tier-enterprise')}
            className="w-full py-2.5 px-3 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white font-bold text-xs font-sans transition flex items-center justify-center gap-1.5 cursor-pointer shadow-md"
          >
            <span>Adopt Enterprise Tier</span>
            <ArrowRight className="w-3.5 h-3.5" />
          </button>
        </div>
      </div>
    </div>
  );
}

