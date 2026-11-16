import React, { useState } from 'react';
import confetti from 'canvas-confetti';
import {
  X, Trash2, ShieldCheck, ArrowRight, Zap,
  Check, AlertTriangle, CreditCard, Sparkles, Building
} from 'lucide-react';
import { SERVICE_TIERS } from './ServiceTiers';
import { COMPUTE_ADDONS } from './ComputeAddons';

export default function ProcurementDrawer({
  isOpen = false,
  onClose,
  selectedTier = 'tier-team',
  billingCycle = 'annual',
  selectedAddons = {},
  onUpdateAddonQty,
  onRemoveAddon,
  onClearOrder,
  backendUrl = 'http://localhost:8080',
}) {
  const [promoCode, setPromoCode] = useState('');
  const [discountAmount, setDiscountAmount] = useState(0);
  const [promoLoading, setPromoLoading] = useState(false);
  const [promoError, setPromoError] = useState(null);
  const [promoSuccess, setPromoSuccess] = useState(null);
  const [isProvisioning, setIsProvisioning] = useState(false);
  const [provisionComplete, setProvisionComplete] = useState(false);

  if (!isOpen) return null;

  // Selected base tier
  const tierObj = SERVICE_TIERS.find((t) => t.id === selectedTier) || SERVICE_TIERS[1];
  const tierPrice = billingCycle === 'annual' ? tierObj.annualPrice : tierObj.monthlyPrice;

  // Attached add-ons
  const attachedList = Object.entries(selectedAddons).map(([sku, qty]) => {
    const addon = COMPUTE_ADDONS.find((a) => a.sku === sku) || {
      sku,
      name: 'Custom Add-on Service',
      price: 49,
    };
    return { ...addon, qty, itemTotal: addon.price * qty };
  });

  const addonsTotal = attachedList.reduce((acc, it) => acc + it.itemTotal, 0);
  const subtotal = tierPrice + addonsTotal;
  const finopsCredit = subtotal > 100 ? 78.50 : 0; // FinOps memory rightsizing credit
  const taxable = Math.max(0, subtotal - discountAmount - finopsCredit);
  const tax = Math.round(taxable * 0.18);
  const total = Math.round(taxable + tax);

  const handleApplyPromo = async (e) => {
    e.preventDefault();
    const code = promoCode.trim().toUpperCase();
    if (!code) return;

    setPromoLoading(true);
    setPromoError(null);
    setPromoSuccess(null);

    await new Promise((r) => setTimeout(r, 500));

    if (code === 'HEALOPS20' || code === 'SAVE20') {
      const disc = Math.round(subtotal * 0.2);
      setDiscountAmount(disc);
      setPromoSuccess(`Promo ${code} applied: 20% enterprise discount granted!`);
    } else if (code === 'ENTERPRISE_PILOT') {
      const disc = subtotal;
      setDiscountAmount(disc);
      setPromoSuccess('30-Day Zero-Risk Enterprise Sandbox Trial Approved!');
    } else {
      setPromoError('Invalid promo code. Try HEALOPS20 for 20% discount.');
    }
    setPromoLoading(false);
  };

  const handleProvisionCluster = async () => {
    setIsProvisioning(true);
    try {
      // Dispatch event to local backend if online
      await fetch(`${backendUrl}/health`).catch(() => {});
    } catch {}

    setTimeout(() => {
      setIsProvisioning(false);
      setProvisionComplete(true);
      confetti({
        particleCount: 120,
        spread: 90,
        origin: { y: 0.6 },
      });
    }, 1200);
  };

  return (
    <div className="fixed inset-0 z-50 overflow-hidden font-sans">
      <div
        onClick={onClose}
        className="absolute inset-0 bg-black/75 backdrop-blur-md fade-overlay transition-opacity"
      />

      <div className="fixed inset-y-0 right-0 max-w-full flex pl-10">
        <div className="w-screen max-w-md bg-slate-950 border-l border-slate-800 shadow-2xl flex flex-col justify-between slide-drawer">
          {/* Header */}
          <div className="px-6 py-5 bg-slate-900/90 border-b border-slate-800 flex items-center justify-between">
            <div className="flex items-center gap-2.5">
              <div className="w-9 h-9 rounded-xl bg-indigo-600/20 border border-indigo-500/40 flex items-center justify-center text-indigo-400">
                <Building className="w-4 h-4" />
              </div>
              <div>
                <h2 className="font-display font-bold text-base text-white">Cluster Procurement</h2>
                <p className="text-xs text-slate-400 font-mono">
                  {tierObj.name} · {billingCycle === 'annual' ? 'Annual (Save 20%)' : 'Monthly'}
                </p>
              </div>
            </div>

            <button
              onClick={onClose}
              className="p-2 rounded-lg hover:bg-slate-800 text-slate-400 hover:text-white transition"
            >
              <X className="w-5 h-5" />
            </button>
          </div>

          {/* Drawer Body */}
          <div className="flex-1 overflow-y-auto p-6 space-y-6">
            {provisionComplete ? (
              <div className="py-12 text-center space-y-4">
                <div className="w-16 h-16 rounded-2xl bg-emerald-500/10 border border-emerald-500/30 flex items-center justify-center mx-auto text-emerald-400">
                  <ShieldCheck className="w-8 h-8" />
                </div>
                <h3 className="text-xl font-bold text-white font-display">Cluster Provisioned!</h3>
                <p className="text-xs text-slate-400 max-w-xs mx-auto leading-relaxed">
                  Your HealOps autonomous digital immune system has been activated across Company XYZ nodes.
                </p>
                <div className="p-3 rounded-lg bg-slate-900 border border-slate-800 font-mono text-xs text-slate-300">
                  Cluster Status: <strong className="text-emerald-400">HEALTHY · eBPF ARMED</strong>
                </div>
                <button
                  onClick={() => {
                    setProvisionComplete(false);
                    onClose();
                  }}
                  className="px-6 py-2.5 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white font-bold text-xs"
                >
                  Return to Marketplace
                </button>
              </div>
            ) : (
              <div className="space-y-5">
                {/* Selected Base Tier Card */}
                <div className="p-4 rounded-xl bg-indigo-950/20 border border-indigo-500/30 space-y-2">
                  <div className="flex items-center justify-between">
                    <span className="text-[10px] font-mono font-bold uppercase text-indigo-400 tracking-wider">
                      Base Platform License
                    </span>
                    <span className="font-mono text-base font-extrabold text-white">
                      ${tierPrice.toLocaleString()} / mo
                    </span>
                  </div>
                  <h4 className="font-bold text-sm text-white font-display">{tierObj.name}</h4>
                  <p className="text-xs text-slate-400 font-sans">{tierObj.limits}</p>
                </div>

                {/* Attached Services List */}
                <div className="space-y-3">
                  <span className="text-[11px] font-mono uppercase font-bold text-slate-400 block tracking-wider">
                    Attached Compute & Add-ons ({attachedList.length})
                  </span>

                  {attachedList.length === 0 ? (
                    <div className="py-4 text-center text-xs text-slate-500 font-mono border border-dashed border-slate-800 rounded-lg">
                      No standalone compute add-ons attached yet.
                    </div>
                  ) : (
                    attachedList.map((item) => (
                      <div
                        key={item.sku}
                        className="p-3 rounded-lg bg-slate-900/80 border border-slate-800 flex items-center justify-between gap-3 text-xs"
                      >
                        <div className="flex-1 min-w-0">
                          <strong className="text-white block truncate">{item.name}</strong>
                          <span className="text-[11px] font-mono text-slate-400">
                            ${item.price}/mo × {item.qty} = <strong className="text-indigo-400 font-bold">${item.itemTotal}</strong>
                          </span>
                        </div>

                        <div className="flex items-center gap-2">
                          <div className="flex items-center border border-slate-700 rounded-md bg-slate-950 px-1 py-0.5 text-xs font-mono">
                            <button
                              onClick={() => onUpdateAddonQty(item.sku, -1)}
                              className="px-1.5 hover:text-white text-slate-400 font-bold"
                            >
                              -
                            </button>
                            <span className="px-1.5 font-bold text-white tabular-nums">{item.qty}</span>
                            <button
                              onClick={() => onUpdateAddonQty(item.sku, 1)}
                              className="px-1.5 hover:text-white text-slate-400 font-bold"
                            >
                              +
                            </button>
                          </div>
                          <button
                            onClick={() => onRemoveAddon(item.sku)}
                            className="p-1 text-slate-500 hover:text-rose-400 transition"
                          >
                            <Trash2 className="w-3.5 h-3.5" />
                          </button>
                        </div>
                      </div>
                    ))
                  )}
                </div>

                {/* Promo Code Form */}
                <div className="pt-2">
                  <form onSubmit={handleApplyPromo} className="space-y-2">
                    <label className="text-[11px] font-mono text-slate-400 block font-bold">
                      ENTERPRISE VOUCHER / PROMO CODE
                    </label>
                    <div className="flex gap-2">
                      <input
                        type="text"
                        value={promoCode}
                        onChange={(e) => setPromoCode(e.target.value)}
                        placeholder="HEALOPS20 or ENTERPRISE_PILOT"
                        className="flex-1 bg-slate-900 border border-slate-800 rounded-lg px-3 py-2 text-xs font-mono text-white placeholder-slate-600 focus:outline-none focus:border-indigo-500 uppercase"
                      />
                      <button
                        type="submit"
                        disabled={promoLoading || !promoCode.trim()}
                        className="px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 disabled:opacity-50 text-white font-mono text-xs font-bold transition cursor-pointer"
                      >
                        {promoLoading ? 'Checking...' : 'Apply'}
                      </button>
                    </div>
                  </form>

                  {promoSuccess && (
                    <div className="mt-2.5 p-2 rounded-lg bg-emerald-500/10 border border-emerald-500/30 text-emerald-300 font-mono text-xs flex items-center gap-2">
                      <Check className="w-3.5 h-3.5 text-emerald-400 shrink-0" />
                      <span>{promoSuccess}</span>
                    </div>
                  )}

                  {promoError && (
                    <div className="mt-2.5 p-2 rounded-lg bg-rose-500/10 border border-rose-500/30 text-rose-300 font-mono text-xs flex items-center gap-2">
                      <AlertTriangle className="w-3.5 h-3.5 text-rose-400 shrink-0" />
                      <span>{promoError}</span>
                    </div>
                  )}
                </div>
              </div>
            )}
          </div>

          {/* Drawer Footer with Financial Breakdown */}
          {!provisionComplete && (
            <div className="p-6 bg-slate-900/90 border-t border-slate-800 space-y-4 font-mono text-xs">
              <div className="space-y-2 text-slate-400">
                <div className="flex justify-between">
                  <span>Base Platform Tier ({tierObj.name}):</span>
                  <span className="text-white font-bold tabular-nums">${tierPrice.toLocaleString()} / mo</span>
                </div>

                {addonsTotal > 0 && (
                  <div className="flex justify-between">
                    <span>Attached Compute Add-ons:</span>
                    <span className="text-white font-bold tabular-nums">+${addonsTotal.toLocaleString()} / mo</span>
                  </div>
                )}

                {finopsCredit > 0 && (
                  <div className="flex justify-between text-emerald-400">
                    <span>FinOps cgroups v2 Credit:</span>
                    <span className="font-bold tabular-nums">-${finopsCredit.toFixed(2)} / mo</span>
                  </div>
                )}

                {discountAmount > 0 && (
                  <div className="flex justify-between text-emerald-400">
                    <span>Enterprise Promo Discount:</span>
                    <span className="font-bold tabular-nums">-${discountAmount.toLocaleString()}</span>
                  </div>
                )}

                <div className="flex justify-between">
                  <span>Estimated Tax (18%):</span>
                  <span className="text-white tabular-nums">${tax.toLocaleString()}</span>
                </div>

                <div className="pt-2 border-t border-slate-800 flex justify-between items-baseline text-sm">
                  <span className="text-white font-bold font-sans">Monthly Investment Total:</span>
                  <span className="text-2xl font-black text-white tabular-nums">
                    ${total.toLocaleString()}
                  </span>
                </div>
              </div>

              <button
                onClick={handleProvisionCluster}
                disabled={isProvisioning}
                className="w-full py-3.5 px-4 rounded-xl bg-gradient-to-r from-emerald-600 via-teal-600 to-indigo-600 hover:from-emerald-500 hover:to-indigo-500 text-white font-bold text-sm shadow-xl shadow-emerald-600/30 flex items-center justify-center gap-2 transition-all hover:scale-101 active:scale-99 cursor-pointer font-sans"
              >
                <ShieldCheck className="w-4 h-4" />
                <span>{isProvisioning ? 'Provisioning Digital Immune Fabric...' : `Deploy Immune System · $${total.toLocaleString()}/mo`}</span>
                {!isProvisioning && <ArrowRight className="w-4 h-4 ml-1" />}
              </button>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

