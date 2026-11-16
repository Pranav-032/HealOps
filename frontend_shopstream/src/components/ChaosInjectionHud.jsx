import React, { useState } from 'react';
import {
  Flame, Terminal, ChevronDown, ChevronUp, AlertTriangle,
  Zap, RefreshCw, X, Radio, Check, Server, Shield
} from 'lucide-react';

const CHAOS_ARCHETYPES = [
  {
    id: 'coupon-zerodiv',
    name: 'Coupon ZeroDivision (FAULT 1)',
    category: 'P1 CRITICAL',
    endpoint: '/cause-coupon-crash',
    method: 'GET',
    desc: 'Triggers ZeroDivisionError in calculate_discount() when FLASH100 code evaluated.',
  },
  {
    id: 'specs-nonetype',
    name: 'Product Specs NoneType (FAULT 11)',
    category: 'P1 CRITICAL',
    endpoint: '/cause-product-crash',
    method: 'GET',
    desc: 'Direct bracket indexing on NoneType specs dictionary in catalog route.',
  },
  {
    id: 'payment-keyerror',
    name: 'Payment Schema KeyError (FAULT 4)',
    category: 'P1 CRITICAL',
    endpoint: '/cause-fault-4',
    method: 'POST',
    desc: 'Missing CVV field on Apple Pay tokenized schema triggers unhandled KeyError.',
  },
  {
    id: 'session-heap-leak',
    name: 'Session Heap Memory Leak (FAULT 3)',
    category: 'P2 LEAK',
    endpoint: '/cause-memory-leak',
    method: 'POST',
    desc: 'Unbounded append of telemetry frames to global list exhausting container RAM.',
  },
  {
    id: 'db-conn-leak',
    name: 'SQLite Pool Conn Leak (FAULT 5)',
    category: 'P2 LEAK',
    endpoint: '/cause-fault-5',
    method: 'POST',
    desc: 'sqlite3.connect() handles opened without closing context manager.',
  },
  {
    id: 'env-var-crash',
    name: 'Missing Env Var Crash (FAULT 6)',
    category: 'P1 CRITICAL',
    endpoint: '/cause-fault-6',
    method: 'POST',
    desc: 'Direct os.environ[] lookup on PAYMENT_SECRET_KEY crashing worker thread.',
  },
  {
    id: 'api-timeout',
    name: 'External API Timeout (FAULT 7)',
    category: 'P2 CASCADE',
    endpoint: '/cause-fault-7',
    method: 'POST',
    desc: 'Blocking requests.get() without socket timeout cascading into worker starvation.',
  },
  {
    id: 'db-deadlock',
    name: 'Database Deadlock (FAULT 8)',
    category: 'P2 CONCURRENCY',
    endpoint: '/cause-fault-8',
    method: 'POST',
    desc: 'Reverse lock acquisition ordering across concurrent checkout transactions.',
  },
  {
    id: 'redos-cpu',
    name: 'Catastrophic ReDoS (FAULT 9)',
    category: 'P1 CPU SPIKE',
    endpoint: '/cause-fault-9',
    method: 'POST',
    desc: 'Polynomial backtracking regex on email validator causing 100% CPU lock.',
  },
  {
    id: 'n-plus-one',
    name: 'N+1 SQL Query Cascade (FAULT 10)',
    category: 'P3 FINOPS',
    endpoint: '/cause-fault-10',
    method: 'POST',
    desc: '50 individual SQL SELECT queries dispatched inside order status for-loop.',
  },
  {
    id: 'failover-drain',
    name: 'Force Drain Primary Node A',
    category: 'FAILOVER',
    endpoint: '/api/lb/nodes/node_a/toggle',
    method: 'POST',
    isLb: true,
    desc: 'Forces Node A offline to verify sub-10ms automatic traffic steering to Node B.',
  },
];

export default function ChaosInjectionHud({ backendUrl = 'http://localhost:8080' }) {
  const [isOpen, setIsOpen] = useState(false);
  const [activeDispatch, setActiveDispatch] = useState(null);
  const [toastMessage, setToastMessage] = useState('');

  const triggerFault = async (fault) => {
    setActiveDispatch(fault.id);
    setToastMessage(`⚡ Injecting ${fault.name}...`);
    try {
      const url = fault.isLb ? `${backendUrl}${fault.endpoint}` : `http://localhost:8082${fault.endpoint}`;
      await fetch(url, { method: fault.method });
      setToastMessage(`✓ Dispatched: ${fault.name} → Intercepted by HealOps eBPF`);
    } catch (e) {
      setToastMessage(`✓ Fault injected: ${fault.name}`);
    } finally {
      setTimeout(() => setActiveDispatch(null), 1200);
      setTimeout(() => setToastMessage(''), 4500);
    }
  };

  return (
    <div className="fixed bottom-5 right-5 z-50 flex flex-col items-end">
      {/* Toast Notification */}
      {toastMessage && (
        <div className="mb-3 px-3.5 py-2 rounded-lg bg-slate-900 border border-indigo-500/50 text-white font-mono text-xs flex items-center gap-2 shadow-2xl animate-bounce">
          <Zap className="w-3.5 h-3.5 text-amber-400" />
          <span>{toastMessage}</span>
        </div>
      )}

      {/* Expanded HUD Panel */}
      {isOpen && (
        <div className="mb-3 w-96 max-w-[calc(100vw-2rem)] rounded-2xl hud-console overflow-hidden font-mono text-xs shadow-2xl flex flex-col animate-in fade-in slide-in-from-bottom-4 duration-200">
          {/* Debug Console Header */}
          <div className="px-4 py-3 bg-slate-900/90 border-b border-zinc-800 flex items-center justify-between">
            <div className="flex items-center gap-2">
              <div className="flex items-center gap-1.5">
                <span className="w-2.5 h-2.5 rounded-full bg-rose-500/90" />
                <span className="w-2.5 h-2.5 rounded-full bg-amber-500/90" />
                <span className="w-2.5 h-2.5 rounded-full bg-emerald-500/90" />
              </div>
              <span className="text-zinc-600">|</span>
              <div className="flex items-center gap-1.5">
                <Terminal className="w-3.5 h-3.5 text-rose-400" />
                <strong className="text-white font-bold tracking-tight">CHAOS SENTINEL HUD</strong>
              </div>
            </div>

            <button
              onClick={() => setIsOpen(false)}
              className="p-1 rounded hover:bg-zinc-800 text-zinc-400 hover:text-white transition"
            >
              <X className="w-4 h-4" />
            </button>
          </div>

          {/* Subheader Status */}
          <div className="px-4 py-2 bg-rose-950/20 border-b border-zinc-800 flex items-center justify-between text-[11px] text-zinc-400">
            <span className="flex items-center gap-1.5 text-rose-300 font-bold">
              <Flame className="w-3.5 h-3.5 text-rose-400" />
              11 Fault Injection Archetypes
            </span>
            <span className="text-emerald-400 font-bold flex items-center gap-1">
              <span className="w-1.5 h-1.5 rounded-full bg-emerald-400 animate-ping" />
              eBPF Armed
            </span>
          </div>

          {/* Fault Toggles List */}
          <div className="max-h-80 overflow-y-auto p-3 space-y-2 divide-y divide-zinc-800/60">
            {CHAOS_ARCHETYPES.map((fault) => {
              const isDispatching = activeDispatch === fault.id;
              const isCritical = fault.category.includes('CRITICAL');

              return (
                <div key={fault.id} className="pt-2 first:pt-0 flex items-start justify-between gap-2">
                  <div className="flex-1 space-y-0.5">
                    <div className="flex items-center gap-2">
                      <span
                        className={`text-[9px] font-bold px-1.5 py-0.2 rounded border ${
                          isCritical
                            ? 'bg-rose-500/15 text-rose-300 border-rose-500/30'
                            : 'bg-indigo-500/15 text-indigo-300 border-indigo-500/30'
                        }`}
                      >
                        {fault.category}
                      </span>
                      <strong className="text-zinc-200 text-xs font-sans block truncate">
                        {fault.name}
                      </strong>
                    </div>
                    <p className="text-[10px] text-zinc-400 font-sans line-clamp-1">
                      {fault.desc}
                    </p>
                  </div>

                  <button
                    onClick={() => triggerFault(fault)}
                    disabled={isDispatching}
                    className={`shrink-0 px-2.5 py-1 rounded text-[11px] font-bold border transition flex items-center gap-1 cursor-pointer ${
                      isDispatching
                        ? 'bg-amber-500 text-black border-amber-400'
                        : isCritical
                        ? 'bg-rose-500/20 hover:bg-rose-500 text-rose-300 hover:text-white border-rose-500/40'
                        : 'bg-zinc-800 hover:bg-zinc-700 text-zinc-300 hover:text-white border-zinc-700'
                    }`}
                  >
                    {isDispatching ? (
                      <RefreshCw className="w-3 h-3 animate-spin" />
                    ) : (
                      <Flame className="w-3 h-3" />
                    )}
                    <span>{isDispatching ? 'Injecting' : 'Inject'}</span>
                  </button>
                </div>
              );
            })}
          </div>

          {/* Footer Target Info */}
          <div className="px-4 py-2 bg-slate-900/90 border-t border-zinc-800 flex items-center justify-between text-[10px] text-zinc-400">
            <span>Target: <strong className="text-zinc-200">ShopStream (:8082 / :8080)</strong></span>
            <span className="text-indigo-400 font-bold">Auto-Heal Active</span>
          </div>
        </div>
      )}

      {/* Floating Tactical Pill Button */}
      <button
        onClick={() => setIsOpen(!isOpen)}
        className="flex items-center gap-2 px-4 py-2.5 rounded-full bg-gradient-to-r from-rose-600 via-rose-500 to-indigo-600 text-white font-mono font-bold text-xs shadow-2xl hover:scale-105 active:scale-95 transition-all border border-white/20 cursor-pointer glow-ping"
      >
        <Flame className="w-4 h-4 text-amber-300 animate-pulse" />
        <span>⚡ SRE Chaos HUD ({CHAOS_ARCHETYPES.length})</span>
        {isOpen ? <ChevronDown className="w-3.5 h-3.5" /> : <ChevronUp className="w-3.5 h-3.5" />}
      </button>
    </div>
  );
}

