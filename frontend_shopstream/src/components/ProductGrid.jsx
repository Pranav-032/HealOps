import React from 'react';
import { ShoppingBag, Star, Zap, Shield, Sparkles, Check, Flame } from 'lucide-react';

export const TECH_CATALOG = [
  {
    sku: 'LT-DELL-XPS15',
    name: 'Dell XPS 15 (2024) OLED Touch',
    category: 'Laptops',
    price_usd: 2299,
    price_inr: 189999,
    stock: 3, // Low stock limit!
    rating: 4.7,
    reviews: 2341,
    brand: 'Dell',
    specs: 'Intel Core i9-13900H · 32 GB DDR5 · 1 TB NVMe · RTX 4060',
    badge: '⚡ FLASH DEAL 20% OFF',
    badgeType: 'deal',
    hasFault: true, // Triggers FAULT 11 Specs NoneType crash on click if simulated
    image: 'https://images.unsplash.com/photo-1593642632559-0c6d3fc62b89?w=600&auto=format&fit=crop',
  },
  {
    sku: 'LT-APPLE-MBP14',
    name: 'Apple MacBook Pro 14" M3 Max',
    category: 'Laptops',
    price_usd: 2999,
    price_inr: 249900,
    stock: 14,
    rating: 4.9,
    reviews: 5821,
    brand: 'Apple',
    specs: 'M3 Max 16-Core · 36 GB Unified RAM · 1 TB SSD · Liquid Retina XDR',
    badge: '★ Top Rated',
    badgeType: 'popular',
    image: 'https://images.unsplash.com/photo-1517336714731-489689fd1ca8?w=600&auto=format&fit=crop',
  },
  {
    sku: 'LT-ASUS-ROG',
    name: 'ASUS ROG Zephyrus G16 Gaming',
    category: 'Laptops',
    price_usd: 2699,
    price_inr: 224999,
    stock: 2, // Low stock!
    rating: 4.8,
    reviews: 1432,
    brand: 'ASUS',
    specs: 'Intel Core Ultra 9 · RTX 4080 12GB · 32 GB LPDDR5X · 240Hz OLED',
    badge: 'Limited Stock',
    badgeType: 'stock',
    image: 'https://images.unsplash.com/photo-1603302576837-37561b2e2302?w=600&auto=format&fit=crop',
  },
  {
    sku: 'AU-SONY-XM5',
    name: 'Sony WH-1000XM5 Noise Canceling',
    category: 'Audio',
    price_usd: 399,
    price_inr: 32990,
    stock: 28,
    rating: 4.8,
    reviews: 9140,
    brand: 'Sony',
    specs: 'Dual V1 Processor · 8 Mics · 30-Hr Battery · Hi-Res LDAC',
    badge: 'Best Seller',
    badgeType: 'popular',
    image: 'https://images.unsplash.com/photo-1505740420928-5e560c06d30e?w=600&auto=format&fit=crop',
  },
  {
    sku: 'KB-KEYCHRON-Q1',
    name: 'Keychron Q1 Pro Wireless Mechanical',
    category: 'Accessories',
    price_usd: 199,
    price_inr: 16499,
    stock: 4, // Low stock limit!
    rating: 4.9,
    reviews: 3120,
    brand: 'Keychron',
    specs: 'CNC Aluminum · Gateron Jupiter Red · QMK/VIA · Hot-Swap',
    badge: 'Pro Choice',
    badgeType: 'deal',
    image: 'https://images.unsplash.com/photo-1587829741301-dc798b83add3?w=600&auto=format&fit=crop',
  },
  {
    sku: 'DP-STUDIO-5K',
    name: 'Apple Studio Display 27" 5K Retina',
    category: 'Monitors',
    price_usd: 1599,
    price_inr: 159900,
    stock: 9,
    rating: 4.6,
    reviews: 924,
    brand: 'Apple',
    specs: '5K 5120x2880 · 600 nits · 12MP Ultra Wide with Center Stage',
    badge: '5K Retina',
    badgeType: 'popular',
    image: 'https://images.unsplash.com/photo-1527443224154-c4a3942d3acf?w=600&auto=format&fit=crop',
  },
];

export default function ProductGrid({
  onAddToCart,
  cartItems = {},
  currency = 'USD',
  onInspectFault,
}) {
  return (
    <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
      {TECH_CATALOG.map((product) => {
        const inCartCount = cartItems[product.sku] || 0;
        const isLowStock = product.stock <= 4;
        const isDeal = product.badgeType === 'deal';

        const displayPrice = currency === 'USD'
          ? `$${product.price_usd.toLocaleString()}`
          : `₹${product.price_inr.toLocaleString()}`;

        return (
          <div
            key={product.sku}
            className="group glass-card overflow-hidden flex flex-col justify-between transition-all duration-300 hover:-translate-y-1.5 hover:shadow-2xl hover:shadow-indigo-500/10 border border-slate-800 hover:border-indigo-500/50 bg-slate-900/60"
          >
            {/* Image Container with Subtle Zoom Effect */}
            <div className="relative h-56 w-full overflow-hidden bg-slate-950 flex items-center justify-center">
              <img
                src={product.image}
                alt={product.name}
                loading="lazy"
                className="w-full h-full object-cover object-center group-hover:scale-105 transition-transform duration-500"
              />
              <div className="absolute inset-0 bg-gradient-to-t from-slate-950 via-transparent to-transparent opacity-60" />

              {/* Floating Badges */}
              <div className="absolute top-3 left-3 flex flex-col gap-1.5 items-start">
                {product.badge && (
                  <span
                    className={`px-2.5 py-1 rounded-md text-[11px] font-bold tracking-tight shadow-md backdrop-blur-md ${
                      isDeal
                        ? 'bg-gradient-to-r from-emerald-500 to-teal-500 text-white'
                        : isLowStock
                        ? 'bg-amber-500/90 text-amber-950 font-extrabold'
                        : 'bg-indigo-600/90 text-white'
                    }`}
                  >
                    {product.badge}
                  </span>
                )}
                {isLowStock && (
                  <span className="px-2 py-0.5 rounded text-[10px] font-mono font-bold bg-rose-500/80 text-white backdrop-blur-sm">
                    Only {product.stock} left in stock!
                  </span>
                )}
              </div>

              {/* Brand Watermark */}
              <span className="absolute top-3 right-3 text-[11px] font-mono font-bold text-slate-400 bg-slate-900/80 px-2 py-0.5 rounded border border-white/10 backdrop-blur-md">
                {product.brand}
              </span>
            </div>

            {/* Product Metadata & Content */}
            <div className="p-5 flex-1 flex flex-col justify-between space-y-4">
              <div className="space-y-2">
                <div className="flex items-center justify-between text-xs text-slate-400">
                  <span className="font-mono text-indigo-400 font-bold uppercase tracking-wider text-[10px]">
                    {product.category}
                  </span>
                  <div className="flex items-center gap-1 font-mono text-amber-400">
                    <Star className="w-3.5 h-3.5 fill-amber-400 text-amber-400" />
                    <span>{product.rating}</span>
                    <span className="text-slate-500 text-[10px]">({product.reviews})</span>
                  </div>
                </div>

                <h3 className="font-display font-bold text-base text-white group-hover:text-indigo-300 transition-colors">
                  {product.name}
                </h3>

                <p className="text-xs text-slate-400 line-clamp-2 leading-relaxed font-sans">
                  {product.specs}
                </p>
              </div>

              {/* Price & CTA Action */}
              <div className="pt-3 border-t border-slate-800/80 flex items-center justify-between gap-3">
                <div className="flex flex-col">
                  <span className="text-[10px] font-mono uppercase text-slate-500">Retail Price</span>
                  <span className="font-mono font-extrabold text-xl text-white tracking-tight tabular-nums">
                    {displayPrice}
                  </span>
                </div>

                <div className="flex items-center gap-2">
                  <button
                    onClick={() => onAddToCart(product)}
                    className="flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white text-xs font-bold shadow-md shadow-indigo-600/30 transition-all hover:scale-102 active:scale-98 cursor-pointer"
                  >
                    <ShoppingBag className="w-3.5 h-3.5" />
                    <span>{inCartCount > 0 ? `In Cart (${inCartCount})` : 'Add to Cart'}</span>
                  </button>
                </div>
              </div>
            </div>
          </div>
        );
      })}
    </div>
  );
}

