import React, { useState } from 'react';
import confetti from 'canvas-confetti';
import {
  X, Trash2, ShoppingBag, ArrowRight, ShieldCheck,
  Sparkles, Check, AlertTriangle, Flame, CreditCard
} from 'lucide-react';
import { TECH_CATALOG } from './ProductGrid';

export default function CartCheckoutDrawer({
  isOpen = false,
  onClose,
  cartItems = {},
  onUpdateQty,
  onRemoveItem,
  onClearCart,
  backendUrl = 'http://localhost:8080',
}) {
  const [couponCode, setCouponCode] = useState('');
  const [appliedDiscount, setAppliedDiscount] = useState(0);
  const [couponLoading, setCouponLoading] = useState(false);
  const [couponError, setCouponError] = useState(null);
  const [couponSuccess, setCouponSuccess] = useState(null);
  const [isCheckingOut, setIsCheckingOut] = useState(false);
  const [orderComplete, setOrderComplete] = useState(false);

  if (!isOpen) return null;

  // Build items list from SKU map
  const items = Object.entries(cartItems).map(([sku, qty]) => {
    const product = TECH_CATALOG.find((p) => p.sku === sku) || {
      sku,
      name: 'Cloud Addon',
      price_usd: 149,
      image: 'https://images.unsplash.com/photo-1593642632559-0c6d3fc62b89?w=300',
    };
    return { ...product, qty };
  });

  const subtotal = items.reduce((acc, it) => acc + it.price_usd * it.qty, 0);
  const tax = Math.round(subtotal * 0.18);
  const total = Math.max(0, subtotal + tax - appliedDiscount);

  // Apply Coupon with deliberate fault handling
  const handleApplyCoupon = async (e) => {
    e.preventDefault();
    const code = couponCode.trim().toUpperCase();
    if (!code) return;

    setCouponLoading(true);
    setCouponError(null);
    setCouponSuccess(null);

    // Simulate animated skeleton delay
    await new Promise((r) => setTimeout(r, 600));

    if (code === 'FLASH100') {
      // Deliberate FAULT 1: ZeroDivisionError
      try {
        await fetch(`${backendUrl}/cause-coupon-crash`, { method: 'POST' });
      } catch (err) {}
      setCouponError('500 Internal Error: ZeroDivisionError in calculate_discount(). SRE Alert Dispatched to HealOps!');
      setCouponLoading(false);
      return;
    }

    if (code === 'HEALOPS20' || code === 'SAVE20') {
      const discountVal = Math.round(subtotal * 0.2);
      setAppliedDiscount(discountVal);
      setCouponSuccess(`Coupon ${code} applied: 20% discount granted!`);
    } else {
      setCouponError('Invalid coupon code. Try HEALOPS20 or test FLASH100 for chaos.');
    }
    setCouponLoading(false);
  };

  const handleCheckout = () => {
    setIsCheckingOut(true);
    setTimeout(() => {
      setIsCheckingOut(false);
      setOrderComplete(true);
      confetti({
        particleCount: 100,
        spread: 80,
        origin: { y: 0.6 },
      });
    }, 1200);
  };

  return (
    <div className="fixed inset-0 z-50 overflow-hidden">
      {/* Backdrop */}
      <div
        onClick={onClose}
        className="absolute inset-0 bg-black/75 backdrop-blur-md fade-overlay transition-opacity"
      />

      {/* Slide-Over Drawer Container */}
      <div className="fixed inset-y-0 right-0 max-w-full flex pl-10">
        <div className="w-screen max-w-md bg-slate-950 border-l border-slate-800 shadow-2xl flex flex-col justify-between slide-drawer font-sans">
          {/* Drawer Header */}
          <div className="px-6 py-5 bg-slate-900/90 border-b border-slate-800 flex items-center justify-between">
            <div className="flex items-center gap-2.5">
              <div className="w-9 h-9 rounded-xl bg-indigo-600/20 border border-indigo-500/40 flex items-center justify-center text-indigo-400">
                <ShoppingBag className="w-4 h-4" />
              </div>
              <div>
                <h2 className="font-display font-bold text-base text-white">Your Cart</h2>
                <p className="text-xs text-slate-400 font-mono">
                  {items.length} {items.length === 1 ? 'item' : 'items'} in basket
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

          {/* Drawer Body / Scrollable Content */}
          <div className="flex-1 overflow-y-auto p-6 space-y-6">
            {orderComplete ? (
              <div className="py-12 text-center space-y-4">
                <div className="w-16 h-16 rounded-2xl bg-emerald-500/10 border border-emerald-500/30 flex items-center justify-center mx-auto text-emerald-400">
                  <ShieldCheck className="w-8 h-8" />
                </div>
                <h3 className="text-xl font-bold text-white font-display">Order Confirmed!</h3>
                <p className="text-xs text-slate-400 max-w-xs mx-auto leading-relaxed">
                  Thank you for shopping at ShopStream. Protected by HealOps 99.999% autonomous self-healing uptime fabric.
                </p>
                <button
                  onClick={() => {
                    setOrderComplete(false);
                    onClearCart();
                    onClose();
                  }}
                  className="px-6 py-2.5 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white font-bold text-xs"
                >
                  Continue Shopping
                </button>
              </div>
            ) : items.length === 0 ? (
              <div className="py-16 text-center space-y-3">
                <div className="w-14 h-14 rounded-2xl bg-slate-900 border border-slate-800 flex items-center justify-center mx-auto text-slate-500">
                  <ShoppingBag className="w-6 h-6" />
                </div>
                <h3 className="text-sm font-bold text-white">Your cart is empty</h3>
                <p className="text-xs text-slate-400">
                  Select premium tech products or developer licenses from the storefront.
                </p>
              </div>
            ) : (
              <div className="space-y-4">
                {items.map((item) => (
                  <div
                    key={item.sku}
                    className="p-3.5 rounded-xl bg-slate-900/80 border border-slate-800/80 flex items-center gap-3.5 hover:border-slate-700 transition"
                  >
                    <img
                      src={item.image}
                      alt={item.name}
                      className="w-16 h-16 rounded-lg object-cover bg-slate-950 shrink-0"
                    />
                    <div className="flex-1 min-w-0 space-y-1">
                      <h4 className="font-bold text-xs text-white truncate">{item.name}</h4>
                      <p className="font-mono text-xs text-indigo-400 font-extrabold tabular-nums">
                        ${item.price_usd.toLocaleString()}
                      </p>
                      <div className="flex items-center gap-2 pt-0.5">
                        <div className="flex items-center border border-slate-700 rounded-md bg-slate-950 px-1 py-0.5 text-xs font-mono">
                          <button
                            onClick={() => onUpdateQty(item.sku, -1)}
                            className="px-1.5 hover:text-white text-slate-400 font-bold"
                          >
                            -
                          </button>
                          <span className="px-2 font-bold text-white tabular-nums">{item.qty}</span>
                          <button
                            onClick={() => onUpdateQty(item.sku, 1)}
                            className="px-1.5 hover:text-white text-slate-400 font-bold"
                          >
                            +
                          </button>
                        </div>
                        <button
                          onClick={() => onRemoveItem(item.sku)}
                          className="text-slate-500 hover:text-rose-400 p-1 transition"
                          title="Remove item"
                        >
                          <Trash2 className="w-3.5 h-3.5" />
                        </button>
                      </div>
                    </div>
                  </div>
                ))}

                {/* Coupon Code Input with Feedback */}
                <div className="pt-2">
                  <form onSubmit={handleApplyCoupon} className="space-y-2">
                    <label className="text-[11px] font-mono text-slate-400 block font-bold">
                      PROMO CODE OR CHAOS TRIGGER
                    </label>
                    <div className="flex gap-2">
                      <input
                        type="text"
                        value={couponCode}
                        onChange={(e) => setCouponCode(e.target.value)}
                        placeholder="HEALOPS20 or FLASH100"
                        className="flex-1 bg-slate-900 border border-slate-800 rounded-lg px-3 py-2 text-xs font-mono text-white placeholder-slate-600 focus:outline-none focus:border-indigo-500 uppercase"
                      />
                      <button
                        type="submit"
                        disabled={couponLoading || !couponCode.trim()}
                        className="px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 disabled:opacity-50 text-white font-mono text-xs font-bold transition cursor-pointer"
                      >
                        {couponLoading ? 'Checking...' : 'Apply'}
                      </button>
                    </div>
                  </form>

                  {/* Animated Skeleton Loading State */}
                  {couponLoading && (
                    <div className="mt-3 space-y-2">
                      <div className="h-4 skeleton-shimmer w-3/4" />
                      <div className="h-4 skeleton-shimmer w-1/2" />
                    </div>
                  )}

                  {/* Instant Feedback Notices */}
                  {couponSuccess && (
                    <div className="mt-2.5 p-2.5 rounded-lg bg-emerald-500/10 border border-emerald-500/30 text-emerald-300 font-mono text-xs flex items-center gap-2">
                      <Check className="w-4 h-4 text-emerald-400 shrink-0" />
                      <span>{couponSuccess}</span>
                    </div>
                  )}

                  {couponError && (
                    <div className="mt-2.5 p-2.5 rounded-lg bg-rose-500/10 border border-rose-500/30 text-rose-300 font-mono text-xs flex items-center gap-2">
                      <AlertTriangle className="w-4 h-4 text-rose-400 shrink-0" />
                      <span>{couponError}</span>
                    </div>
                  )}
                </div>
              </div>
            )}
          </div>

          {/* Drawer Footer with Financial Breakdown Lines */}
          {!orderComplete && items.length > 0 && (
            <div className="p-6 bg-slate-900/90 border-t border-slate-800 space-y-4">
              <div className="space-y-2 text-xs font-mono text-slate-400">
                <div className="flex justify-between">
                  <span>Subtotal:</span>
                  <span className="text-white font-bold tabular-nums">${subtotal.toLocaleString()}</span>
                </div>

                {appliedDiscount > 0 && (
                  <div className="flex justify-between text-emerald-400">
                    <span>Flash Promo Discount:</span>
                    <span className="font-bold tabular-nums">-${appliedDiscount.toLocaleString()}</span>
                  </div>
                )}

                <div className="flex justify-between">
                  <span className="flex items-center gap-1">
                    <ShieldCheck className="w-3.5 h-3.5 text-indigo-400" />
                    Autonomous SRE Guarantee:
                  </span>
                  <span className="text-emerald-400 font-bold">$0.00 (Free)</span>
                </div>

                <div className="flex justify-between">
                  <span>Estimated Tax & Duty (18%):</span>
                  <span className="text-white tabular-nums">${tax.toLocaleString()}</span>
                </div>

                <div className="pt-2 border-t border-slate-800 flex justify-between items-baseline text-sm">
                  <span className="text-white font-bold font-sans">Final Order Total:</span>
                  <span className="text-2xl font-black font-mono text-white tabular-nums">
                    ${total.toLocaleString()}
                  </span>
                </div>
              </div>

              <button
                onClick={handleCheckout}
                disabled={isCheckingOut}
                className="w-full py-3.5 px-4 rounded-xl bg-gradient-to-r from-indigo-600 via-indigo-500 to-cyan-500 hover:from-indigo-500 hover:to-cyan-400 text-white font-bold text-sm shadow-xl shadow-indigo-600/30 flex items-center justify-center gap-2 transition-all hover:scale-101 active:scale-99 cursor-pointer"
              >
                <CreditCard className="w-4 h-4" />
                <span>{isCheckingOut ? 'Securing Transaction...' : `Complete Checkout · $${total.toLocaleString()}`}</span>
                {!isCheckingOut && <ArrowRight className="w-4 h-4 ml-1" />}
              </button>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

