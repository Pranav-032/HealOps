import React, { useState, useEffect } from 'react';
import {
  Shield, Zap, Sparkles, ExternalLink, RefreshCw,
  CheckCircle2, AlertTriangle, ArrowRight, Flame, CreditCard,
  Gift, Database, Star, Clock, Check, ChevronRight, Server, Cpu,
  Layers, HardDrive, Network, Radio, HelpCircle, ArrowUpRight,
  DollarSign, Building, Workflow, ShieldCheck, ShoppingCart
} from 'lucide-react';
import ServiceTiers, { SERVICE_TIERS } from './components/ServiceTiers';
import ComputeAddons, { COMPUTE_ADDONS } from './components/ComputeAddons';
import RoiCalculator from './components/RoiCalculator';
import OnboardingBlueprint from './components/OnboardingBlueprint';
import ProcurementDrawer from './components/ProcurementDrawer';

const SRE_DASHBOARD_URL = 'http://localhost:3000';
const BACKEND_API = 'http://localhost:8080';

export default function App() {
  const [activeTab, setActiveTab] = useState('tiers'); // 'tiers' | 'addons' | 'roi' | 'onboarding'
  const [billingCycle, setBillingCycle] = useState('annual'); // 'annual' | 'monthly'
  const [selectedTier, setSelectedTier] = useState('tier-team');
  const [selectedAddons, setSelectedAddons] = useState({
    'ADDON-CANARY-RUNNER': 1,
    'ADDON-RAG-TOKENS': 1,
  });
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [lbStatus, setLbStatus] = useState(null);

  // Poll Load Balancer Health
  useEffect(() => {
    const pollLb = async () => {
      try {
        const res = await fetch(`${BACKEND_API}/api/lb/status`);
        if (res.ok) setLbStatus(await res.json());
      } catch {}
    };
    pollLb();
    const iv = setInterval(pollLb, 2000);
    return () => clearInterval(iv);
  }, []);

  const handleToggleAddon = (sku) => {
    setSelectedAddons((prev) => {
      const copy = { ...prev };
      if (copy[sku]) {
        delete copy[sku];
      } else {
        copy[sku] = 1;
      }
      return copy;
    });
  };

  const handleUpdateAddonQty = (sku, delta) => {
    setSelectedAddons((prev) => {
      const current = prev[sku] || 0;
      const next = current + delta;
      if (next <= 0) {
        const copy = { ...prev };
        delete copy[sku];
        return copy;
      }
      return { ...prev, [sku]: next };
    });
  };

  const handleRemoveAddon = (sku) => {
    setSelectedAddons((prev) => {
      const copy = { ...prev };
      delete copy[sku];
      return copy;
    });
  };

  const totalServicesCount = 1 + Object.keys(selectedAddons).length;

  return (
    <div className="min-h-screen flex flex-col bg-[#030712] text-slate-100 antialiased selection:bg-indigo-500/30 selection:text-white font-sans">
      {/* ─── GLASSMORHIC NAVIGATION BAR ─── */}
      <nav className="sticky top-0 z-40 glass-nav px-6 py-3.5 transition-all">
        <div className="max-w-7xl mx-auto flex flex-wrap items-center justify-between gap-4">
          {/* Logo & Node Pulse */}
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl bg-gradient-to-tr from-indigo-600 via-indigo-500 to-cyan-400 flex items-center justify-center text-white shadow-lg shadow-indigo-500/25">
              <Shield className="w-5 h-5" />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <span className="font-display font-extrabold text-lg tracking-tight text-white">
                  HealOps
                </span>
                <span className="text-[10px] font-mono font-bold px-2 py-0.5 rounded-full bg-indigo-500/15 text-indigo-300 border border-indigo-500/30">
                  CLOUD MARKETPLACE (:3001)
                </span>
              </div>
              <span className="text-[11px] font-mono text-slate-400">
                Autonomous Self-Healing Services Suite for Enterprises
              </span>
            </div>
          </div>

          {/* Quick HUD Metrics & Controls */}
          <div className="flex items-center gap-3">
            {/* L7 Load Balancer Route Badge */}
            <div className="hidden lg:flex items-center gap-2 px-3 py-1.5 rounded-lg bg-slate-900/90 border border-slate-800 text-xs font-mono">
              <span className="flex h-2 w-2 relative">
                <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-emerald-400 opacity-75" />
                <span className="relative inline-flex rounded-full h-2 w-2 bg-emerald-400" />
              </span>
              <span className="text-slate-400">Immune Fabric:</span>
              <strong className="text-emerald-400">
                {lbStatus?.active_healthy_nodes ?? 2}/2 Nodes Armed
              </strong>
            </div>

            {/* Billing Cycle Switcher */}
            <div className="flex items-center p-1 rounded-lg bg-slate-900 border border-slate-800 text-xs font-mono">
              <button
                onClick={() => setBillingCycle('annual')}
                className={`px-2.5 py-1 rounded font-bold transition cursor-pointer ${
                  billingCycle === 'annual' ? 'bg-indigo-600 text-white shadow-sm' : 'text-slate-400 hover:text-white'
                }`}
              >
                Annual (Save 20%)
              </button>
              <button
                onClick={() => setBillingCycle('monthly')}
                className={`px-2.5 py-1 rounded font-bold transition cursor-pointer ${
                  billingCycle === 'monthly' ? 'bg-indigo-600 text-white shadow-sm' : 'text-slate-400 hover:text-white'
                }`}
              >
                Monthly
              </button>
            </div>

            {/* SRE Portal Link */}
            <a
              href={SRE_DASHBOARD_URL}
              target="_blank"
              rel="noopener noreferrer"
              className="hidden sm:flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-slate-900 hover:bg-slate-800 text-slate-300 hover:text-white border border-slate-800 text-xs font-mono transition"
            >
              <span>SRE Portal (:3000)</span>
              <ArrowUpRight className="w-3.5 h-3.5 text-indigo-400" />
            </a>

            {/* Target App Storefront Link */}
            <a
              href="http://localhost:8080"
              target="_blank"
              rel="noopener noreferrer"
              className="hidden md:flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-slate-900 hover:bg-slate-800 text-slate-300 hover:text-white border border-slate-800 text-xs font-mono transition"
            >
              <span>Target App (:8080)</span>
              <ExternalLink className="w-3.5 h-3.5 text-cyan-400" />
            </a>

            {/* Review Order Button */}
            <button
              onClick={() => setDrawerOpen(true)}
              className="relative flex items-center gap-2 px-4 py-2 rounded-xl bg-gradient-to-r from-emerald-600 to-indigo-600 hover:from-emerald-500 hover:to-indigo-500 text-white text-xs font-bold shadow-lg shadow-emerald-600/20 transition-all hover:scale-102 active:scale-98 cursor-pointer"
            >
              <ShoppingCart className="w-4 h-4" />
              <span>Review Plan ({totalServicesCount})</span>
            </button>
          </div>
        </div>
      </nav>

      {/* ─── HERO BANNER ─── */}
      <section className="relative overflow-hidden pt-12 pb-8 px-6 text-center">
        <div className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-[600px] h-[300px] bg-indigo-500/10 rounded-full blur-3xl pointer-events-none" />

        <div className="max-w-4xl mx-auto space-y-4 relative z-10">
          <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-indigo-500/10 border border-indigo-500/30 text-indigo-400 text-xs font-mono">
            <Sparkles className="w-3.5 h-3.5" />
            <span>Autonomous Self-Healing Infrastructure & B2B Service Suite</span>
          </div>

          <h1 className="text-4xl sm:text-5xl font-display font-extrabold tracking-tight text-white leading-tight">
            Give Your Cloud Platforms an Immune System.
          </h1>

          <p className="text-slate-400 text-base max-w-2xl mx-auto leading-relaxed">
            Eliminate 3 AM pager alarms. HealOps detects kernel anomalies via eBPF, synthesizes verified AST code patches, validates them in Firecracker microVMs, and recovers services in under 20 milliseconds.
          </p>
        </div>
      </section>

      {/* ─── MARKETPLACE NAVIGATION TABS ─── */}
      <div className="max-w-7xl w-full mx-auto px-6 mb-8">
        <div className="flex items-center gap-1.5 p-1 rounded-xl bg-slate-900/90 border border-slate-800 overflow-x-auto">
          {[
            { id: 'tiers', label: '1. Platform Subscription Tiers', icon: Shield },
            { id: 'addons', label: '2. Compute & Infrastructure Add-ons', icon: Cpu },
            { id: 'roi', label: '3. Financial ROI & Cost Calculator', icon: DollarSign },
            { id: 'onboarding', label: '4. Company XYZ Onboarding', icon: Workflow },
          ].map((tab) => {
            const Icon = tab.icon;
            const isActive = activeTab === tab.id;

            return (
              <button
                key={tab.id}
                onClick={() => setActiveTab(tab.id)}
                className={`flex items-center gap-2 px-4 py-2 rounded-lg text-xs font-medium font-sans transition-all whitespace-nowrap cursor-pointer ${
                  isActive
                    ? 'bg-indigo-600 text-white font-bold shadow-md shadow-indigo-600/30'
                    : 'text-slate-400 hover:text-white hover:bg-slate-800'
                }`}
              >
                <Icon className={`w-4 h-4 ${isActive ? 'text-white' : 'text-slate-400'}`} />
                <span>{tab.label}</span>
              </button>
            );
          })}
        </div>
      </div>

      {/* ─── TAB CONTENT ─── */}
      <main className="max-w-7xl w-full mx-auto px-6 pb-16 flex-1 space-y-12">
        {activeTab === 'tiers' && (
          <ServiceTiers
            selectedTier={selectedTier}
            onSelectTier={setSelectedTier}
            billingCycle={billingCycle}
          />
        )}

        {activeTab === 'addons' && (
          <ComputeAddons
            selectedAddons={selectedAddons}
            onToggleAddon={handleToggleAddon}
            onUpdateAddonQty={handleUpdateAddonQty}
          />
        )}

        {activeTab === 'roi' && (
          <RoiCalculator
            onSelectEnterpriseTier={(tierId) => {
              setSelectedTier(tierId);
              setDrawerOpen(true);
            }}
          />
        )}

        {activeTab === 'onboarding' && (
          <OnboardingBlueprint />
        )}
      </main>

      {/* ─── PROCUREMENT SLIDE-OVER DRAWER ─── */}
      <ProcurementDrawer
        isOpen={drawerOpen}
        onClose={() => setDrawerOpen(false)}
        selectedTier={selectedTier}
        billingCycle={billingCycle}
        selectedAddons={selectedAddons}
        onUpdateAddonQty={handleUpdateAddonQty}
        onRemoveAddon={handleRemoveAddon}
        onClearOrder={() => setSelectedAddons({})}
        backendUrl={BACKEND_API}
      />

      {/* ─── GLOBAL FOOTER ─── */}
      <footer className="border-t border-slate-800/80 px-6 py-8 bg-slate-950 text-xs font-mono text-slate-500">
        <div className="max-w-7xl mx-auto flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-2">
            <span className="w-2 h-2 rounded-full bg-emerald-400" />
            <span>HealOps Autonomous Self-Healing Infrastructure Platform · Enterprise Marketplace (:3001)</span>
          </div>
          <div className="flex items-center gap-3">
            <span>SRE Observability (:3000)</span>
            <span>·</span>
            <span>Target Workload (:8080)</span>
            <span>·</span>
            <span>API Gateway (:8000)</span>
          </div>
        </div>
      </footer>
    </div>
  );
}
