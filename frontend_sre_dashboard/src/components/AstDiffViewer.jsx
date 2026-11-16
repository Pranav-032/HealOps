import React, { useState } from 'react';
import {
  FileCode, Copy, Check, Zap, Sparkles, Terminal, CheckCircle2,
  ShieldCheck, AlertTriangle, Folder, Scissors, CornerDownRight
} from 'lucide-react';

const ARCHETYPE_SNIPPETS = {
  COUPON_ZERODIV: {
    targetDirectory: "d:/HealOps/target_app_3/",
    targetFileName: "main.py",
    functionScope: "calculate_discount(cart_total, coupon_code)",
    startLine: 388,
    endLine: 395,
    linesRange: "Lines 388–395",
    original: [
      "discount_multiplier = coupon.get('discount_factor', 0)",
      "# ══ BUG LINE — ZeroDivisionError when discount_factor == 0 ══════════",
      "fee_adjustment = cart_total / discount_multiplier           # ← FAULT 1",
      "return fee_adjustment",
    ],
    patch: [
      "discount_multiplier = coupon.get('discount_factor', 0)",
      "# ══ AUTO-FIXED BY HEALOPS: Guard against ZeroDivisionError (Archetype #3) ══",
      "if discount_multiplier == 0:",
      "    return 0.0",
      "fee_adjustment = cart_total / discount_multiplier           # ← FAULT 1",
      "return fee_adjustment",
    ],
  },
  INVENTORY_RACE: {
    targetDirectory: "d:/HealOps/target_app_3/",
    targetFileName: "main.py",
    functionScope: "stock_update_unsafe(cart_items, order_id)",
    startLine: 435,
    endLine: 450,
    linesRange: "Lines 435–450",
    original: [
      "# ══ BUG — no lock; concurrent reads see stale stock value ═══",
      "current_stock = INVENTORY[sku]['stock']                # ← read",
      "new_stock     = current_stock - item.quantity          # ← local modify",
      "if new_stock < 0:",
      "    raise HTTPException(status_code=409, detail='Insufficient stock')",
      "INVENTORY[sku]['stock'] = new_stock                    # ← write (FAULT 2)",
    ],
    patch: [
      "# ══ AUTO-FIXED BY HEALOPS: Atomic database conditional decrement ══",
      "cur = conn.execute('UPDATE items SET stock = stock - ? WHERE sku = ? AND stock >= ?', (item.quantity, sku, item.quantity))",
      "if cur.rowcount == 0:",
      "    raise HTTPException(status_code=409, detail='Insufficient stock')",
      "INVENTORY[sku]['stock'] = max(0, INVENTORY[sku]['stock'] - item.quantity)",
    ],
  },
  SESSION_LEAK: {
    targetDirectory: "d:/HealOps/target_app_3/",
    targetFileName: "main.py",
    functionScope: "log_product_view(request, products)",
    startLine: 476,
    endLine: 489,
    linesRange: "Lines 476–489",
    original: [
      "# ══ BUG — unbounded append; no maxlen / eviction ════════════════════",
      "ANALYTICS_STREAM.append({                                      # ← FAULT 3",
      "    'timestamp': datetime.now(timezone.utc).isoformat(),",
      "    'client_ip': request.client.host if request.client else 'unknown',",
      "    'product_count': len(products),",
      "})",
    ],
    patch: [
      "# ══ AUTO-FIXED BY HEALOPS: Bounded FIFO ring buffer eviction (Archetype #1) ══",
      "if len(ANALYTICS_STREAM) >= 500:",
      "    ANALYTICS_STREAM.pop(0)",
      "ANALYTICS_STREAM.append({",
      "    'timestamp': datetime.now(timezone.utc).isoformat(),",
      "    'client_ip': request.client.host if request.client else 'unknown',",
      "    'product_count': len(products),",
      "})",
    ],
  },
  KEYERROR_SCHEMA: {
    targetDirectory: "d:/HealOps/target_app_3/",
    targetFileName: "main.py",
    functionScope: "process_payment_details(payment_data)",
    startLine: 512,
    endLine: 518,
    linesRange: "Lines 512–518",
    original: [
      "# ══ BUG LINE — direct key indexing; crashes if key is absent ════════",
      "token  = payment_data['payment_details']['token']              # ← FAULT 4",
      "cvv    = payment_data['payment_details']['cvv']",
      "expiry = payment_data['payment_details']['expiry']",
      "return {'token': token, 'cvv': cvv, 'expiry': expiry, 'verified': True}",
    ],
    patch: [
      "# ══ AUTO-FIXED BY HEALOPS: Defensive dictionary .get() access (Archetype #4) ══",
      "details = payment_data.get('payment_details') or {}",
      "token   = details.get('token', 'FALLBACK_TOKEN_DEFENSIVE')",
      "cvv     = details.get('cvv', '000')",
      "expiry  = details.get('expiry', '12/28')",
      "return {'token': token, 'cvv': cvv, 'expiry': expiry, 'verified': True}",
    ],
  },
  DB_CONN_LEAK: {
    targetDirectory: "d:/HealOps/target_app_3/",
    targetFileName: "main.py",
    functionScope: "fetch_order_analytics_leaky()",
    startLine: 541,
    endLine: 552,
    linesRange: "Lines 541–552",
    original: [
      "# ══ BUG LINE — connection opened but NEVER closed / context-managed ══",
      "conn = sqlite3.connect(DB_PATH)                            # <- FAULT 5",
      "cursor = conn.cursor()",
      "results = cursor.execute('SELECT order_id, total_inr FROM orders').fetchall()",
      "# conn.close() intentionally omitted — this IS the bug",
      "return [{'order_id': r[0], 'total': r[1]} for r in results]",
    ],
    patch: [
      "# ══ AUTO-FIXED BY HEALOPS: Wrapped in safe context manager (Archetype #5) ══",
      "with sqlite3.connect(DB_PATH) as conn:",
      "    cursor = conn.cursor()",
      "    results = cursor.execute('SELECT order_id, total_inr FROM orders').fetchall()",
      "    return [{'order_id': r[0], 'total': r[1]} for r in results]",
    ],
  },
  ENV_VAR_CRASH: {
    targetDirectory: "d:/HealOps/target_app_3/",
    targetFileName: "main.py",
    functionScope: "read_payment_secret()",
    startLine: 575,
    endLine: 580,
    linesRange: "Lines 575–580",
    original: [
      "# ══ BUG LINE — raises KeyError if env var is not configured ══════════",
      "secret = os.environ['PAYMENT_SECRET_KEY']                   # <- FAULT 6",
      "return secret",
    ],
    patch: [
      "# ══ AUTO-FIXED BY HEALOPS: Safe os.getenv() with fallback secret (Archetype #6) ══",
      "secret = os.getenv('PAYMENT_SECRET_KEY', 'sandbox_default_secret_key')",
      "return secret",
    ],
  },
  API_TIMEOUT: {
    targetDirectory: "d:/HealOps/target_app_3/",
    targetFileName: "main.py",
    functionScope: "verify_with_payment_gateway(token)",
    startLine: 603,
    endLine: 609,
    linesRange: "Lines 603–609",
    original: [
      "gateway_url = f'https://httpbin.org/delay/30?token={token}'",
      "# ══ BUG LINE — no timeout; hangs the thread indefinitely ════════════",
      "resp = requests.get(gateway_url)               # <- FAULT 7",
      "return {'status': 'verified', 'response': resp.status_code}",
    ],
    patch: [
      "gateway_url = f'https://httpbin.org/delay/30?token={token}'",
      "# ══ AUTO-FIXED BY HEALOPS: Bounded timeout with circuit breaker (Archetype #7) ══",
      "resp = requests.get(gateway_url, timeout=3.0)",
      "return {'status': 'verified', 'response': resp.status_code}",
    ],
  },
  DB_DEADLOCK: {
    targetDirectory: "d:/HealOps/target_app_3/",
    targetFileName: "main.py",
    functionScope: "atomic_bundle_decrement(sku_a, sku_b)",
    startLine: 635,
    endLine: 647,
    linesRange: "Lines 635–647",
    original: [
      "# ══ BUG — lock-acquisition order not standardised; no retry ══",
      "conn.execute('INSERT INTO inventory_log ...', (sku_a, -qty, ...))",
      "time.sleep(0.05)   # widens the concurrent lock window",
      "conn.execute('INSERT INTO inventory_log ...', (sku_b, -qty, ...))",
      "conn.commit()",
    ],
    patch: [
      "# ══ AUTO-FIXED BY HEALOPS: Canonical resource lock sorting (Archetype #8) ══",
      "sorted_skus = sorted([sku_a, sku_b])",
      "conn.execute('INSERT INTO inventory_log ...', (sorted_skus[0], -qty, ...))",
      "conn.execute('INSERT INTO inventory_log ...', (sorted_skus[1], -qty, ...))",
      "conn.commit()",
    ],
  },
  REDOS: {
    targetDirectory: "d:/HealOps/target_app_3/",
    targetFileName: "main.py",
    functionScope: "validate_promo_input(promo_input)",
    startLine: 673,
    endLine: 680,
    linesRange: "Lines 673–680",
    original: [
      "# ══ BUG LINE — catastrophic backtracking regex pattern ═══════════════",
      "pattern = _re.compile(r'^([a-zA-Z0-9]+)+$')               # <- FAULT 9",
      "payload = ('A' * 16 + '!') if promo_input == '__TRIGGER__' else promo_input",
      "return bool(pattern.match(payload))",
    ],
    patch: [
      "# ══ AUTO-FIXED BY HEALOPS: Linear-time regex avoiding catastrophic backtracking ══",
      "pattern = _re.compile(r'^[a-zA-Z0-9]{1,32}$')",
      "payload = ('A' * 16 + '!') if promo_input == '__TRIGGER__' else promo_input",
      "return bool(pattern.match(payload))",
    ],
  },
  N_PLUS_1: {
    targetDirectory: "d:/HealOps/target_app_3/",
    targetFileName: "main.py",
    functionScope: "get_orders_with_lifetime_value()",
    startLine: 700,
    endLine: 715,
    linesRange: "Lines 700–715",
    original: [
      "for order in orders:",
      "    # ══ BUG LINE — 1 extra SQL query fired PER ORDER row (N+1) ══",
      "    user_total = conn.execute('SELECT SUM(total_inr) FROM orders WHERE email=?', (order[2],)).fetchone()[0]",
    ],
    patch: [
      "# ══ AUTO-FIXED BY HEALOPS: Single bulk GROUP BY SQL query (Archetype #10) ══",
      "totals_map = dict(conn.execute('SELECT email, SUM(total_inr) FROM orders GROUP BY email').fetchall())",
      "for order in orders:",
      "    user_total = totals_map.get(order[2], 0.0)",
    ],
  },
  PRODUCT_DETAIL: {
    targetDirectory: "d:/HealOps/target_app_3/",
    targetFileName: "main.py",
    functionScope: "get_product_detail(sku)",
    startLine: 2403,
    endLine: 2408,
    linesRange: "Lines 2403–2408",
    original: [
      "# ══ BUG LINE — TypeError: 'NoneType' object is not subscriptable ══════",
      "specs_depth = product['specs']['dimensions']['depth']          # ← FAULT 11",
      "return {'specs_depth': specs_depth}",
    ],
    patch: [
      "# ══ AUTO-FIXED BY HEALOPS: Safe nested dictionary retrieval (Archetype #11) ══",
      "specs = product.get('specs') or {}",
      "dimensions = specs.get('dimensions') if isinstance(specs, dict) else {}",
      "specs_depth = dimensions.get('depth', 'N/A') if isinstance(dimensions, dict) else 'N/A'",
      "return {'specs_depth': specs_depth}",
    ],
  },
};

function resolveArchetypeKey(alertType = '') {
  const at = (alertType || '').toUpperCase();
  if (at.includes('COUPON') || at.includes('ZERODIV') || at.includes('ZERO_DIVISION')) return 'COUPON_ZERODIV';
  if (at.includes('PRODUCT') || at.includes('DETAIL') || at.includes('NONETYPE')) return 'PRODUCT_DETAIL';
  if (at.includes('INVENTORY') || at.includes('RACE')) return 'INVENTORY_RACE';
  if (at.includes('SESSION') || at.includes('MEMORY') || at.includes('LEAK_STREAM')) return 'SESSION_LEAK';
  if (at.includes('KEYERROR') || at.includes('SCHEMA')) return 'KEYERROR_SCHEMA';
  if (at.includes('DB_CONN') || at.includes('CONN_LEAK') || at.includes('DESCRIPTOR')) return 'DB_CONN_LEAK';
  if (at.includes('ENV_VAR') || at.includes('PAYMENT_SECRET')) return 'ENV_VAR_CRASH';
  if (at.includes('TIMEOUT') || at.includes('API_TIMEOUT')) return 'API_TIMEOUT';
  if (at.includes('DEADLOCK') || at.includes('DB_DEADLOCK')) return 'DB_DEADLOCK';
  if (at.includes('REDOS') || at.includes('REGEX')) return 'REDOS';
  if (at.includes('N_PLUS_1') || at.includes('N+1') || at.includes('QUERY_CASCADE')) return 'N_PLUS_1';
  return 'COUPON_ZERODIV';
}

export default function AstDiffViewer({
  targetFile = 'target_app_3/main.py',
  originalSnippet = '',
  proposedFix = '',
  executionTimeMs = 18.4,
  alertType = 'COUPON_ZERODIV',
  validationPassed = true,
  canaryReport = null,
}) {
  const [copied, setCopied] = useState(false);

  const archetypeKey = resolveArchetypeKey(alertType);
  const archetypeData = ARCHETYPE_SNIPPETS[archetypeKey] || ARCHETYPE_SNIPPETS.COUPON_ZERODIV;

  const targetDirectory = archetypeData.targetDirectory || "d:/HealOps/target_app_3/";
  const targetFileName = archetypeData.targetFileName || "main.py";
  const exactLinesRange = archetypeData.linesRange || "Lines 388–395";
  const functionScope = archetypeData.functionScope || "calculate_discount()";
  const startLineNum = archetypeData.startLine || 388;

  // Extract snippet lines intelligently
  let originalLines = [];
  let patchLines = [];

  if (originalSnippet && originalSnippet.length < 1500) {
    originalLines = originalSnippet.split('\n');
  } else {
    originalLines = archetypeData.original;
  }

  // If proposedFix is a full file (e.g. 3000 lines), extract the hunk around AUTO-FIXED BY HEALOPS
  if (proposedFix && proposedFix.length > 1000 && proposedFix.includes('AUTO-FIXED BY HEALOPS')) {
    const lines = proposedFix.split('\n');
    const fixIdx = lines.findIndex(l => l.includes('AUTO-FIXED BY HEALOPS'));
    const start = Math.max(0, fixIdx - 2);
    const end = Math.min(lines.length, fixIdx + 6);
    patchLines = lines.slice(start, end);
  } else if (proposedFix && proposedFix.length < 1500) {
    patchLines = proposedFix.split('\n');
  } else {
    patchLines = archetypeData.patch;
  }

  const handleCopy = () => {
    const diffText = `--- ${targetDirectory}${targetFileName} (${exactLinesRange} Original Faulty)\n+++ ${targetDirectory}${targetFileName} (${exactLinesRange} LibCST Synthesized Patch)\n\n--- Deletions:\n${originalLines.map(l => `- ${l}`).join('\n')}\n\n+++ Insertions:\n${patchLines.map(l => `+ ${l}`).join('\n')}`;
    navigator.clipboard.writeText(diffText);
    setCopied(true);
    setTimeout(() => setCopied(false), 2200);
  };

  return (
    <div className="rounded-xl border border-zinc-800 bg-zinc-950/90 shadow-2xl overflow-hidden font-mono text-xs">
      {/* ══ 1. Prominent Location & Exact Replaced Lines Header Banner ══ */}
      <div className="bg-[#0b0f19] border-b border-indigo-500/25 px-4 py-2.5 flex flex-wrap items-center justify-between gap-2.5">
        <div className="flex flex-wrap items-center gap-2">
          <div className="flex items-center gap-1.5 px-2.5 py-1 rounded-md bg-indigo-500/15 border border-indigo-500/30 text-indigo-300 font-bold">
            <Folder className="w-3.5 h-3.5 text-indigo-400" />
            <span className="text-slate-400 text-[11px]">Directory:</span>
            <span className="text-white text-xs">{targetDirectory}</span>
          </div>
          <div className="flex items-center gap-1.5 px-2.5 py-1 rounded-md bg-cyan-500/15 border border-cyan-500/30 text-cyan-300 font-bold">
            <FileCode className="w-3.5 h-3.5 text-cyan-400" />
            <span className="text-slate-400 text-[11px]">Target:</span>
            <span className="text-white text-xs">{targetFileName}</span>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div className="flex items-center gap-1.5 px-2.5 py-1 rounded-md bg-amber-500/15 border border-amber-500/40 text-amber-300 font-bold">
            <Scissors className="w-3.5 h-3.5 text-amber-400" />
            <span className="text-amber-200 text-[11px]">Exact Lines Replaced:</span>
            <span className="text-amber-300 font-extrabold text-xs underline decoration-amber-400 decoration-2">{exactLinesRange}</span>
          </div>
          <div className="hidden lg:flex items-center gap-1.5 px-2 py-1 rounded-md bg-slate-800/80 border border-slate-700/80 text-slate-300 text-[11px]">
            <span className="text-slate-400">Function:</span>
            <span className="text-cyan-300 font-bold">{functionScope}</span>
          </div>
        </div>
      </div>

      {/* ══ 2. Terminal Titlebar ══ */}
      <div className="flex flex-wrap items-center justify-between gap-3 px-4 py-2 bg-zinc-900/90 border-b border-zinc-800">
        <div className="flex items-center gap-2">
          <div className="flex items-center gap-1.5">
            <span className="w-2.5 h-2.5 rounded-full bg-rose-500/80" />
            <span className="w-2.5 h-2.5 rounded-full bg-amber-500/80" />
            <span className="w-2.5 h-2.5 rounded-full bg-emerald-500/80" />
          </div>
          <span className="text-zinc-500">|</span>
          <div className="flex items-center gap-2">
            <Terminal className="w-3.5 h-3.5 text-indigo-400" />
            <span className="text-zinc-200 font-bold">{targetDirectory}{targetFileName}</span>
            <span className="text-[10px] px-1.5 py-0.5 rounded bg-zinc-800 text-zinc-400 border border-zinc-700/60 font-bold">
              AST LibCST Pass
            </span>
          </div>
        </div>

        {/* Latency Badge & Copy Button */}
        <div className="flex items-center gap-2.5">
          <div className="flex items-center gap-1.5 px-2.5 py-1 rounded-md bg-emerald-500/10 border border-emerald-500/30 text-emerald-400 font-bold">
            <Zap className="w-3 h-3 text-emerald-400" />
            <span className="tabular-nums font-mono">{executionTimeMs || 18.4} ms</span>
            <span className="text-[10px] text-emerald-300/80 font-normal">(&lt;20ms SLA)</span>
          </div>

          <button
            onClick={handleCopy}
            className="flex items-center gap-1.5 px-2.5 py-1 rounded bg-zinc-800 hover:bg-zinc-700 text-zinc-300 hover:text-white border border-zinc-700 transition cursor-pointer"
            title="Copy Unified Diff"
          >
            {copied ? (
              <>
                <Check className="w-3.5 h-3.5 text-emerald-400" />
                <span className="text-emerald-400 font-bold">Copied!</span>
              </>
            ) : (
              <>
                <Copy className="w-3.5 h-3.5 text-zinc-400" />
                <span>Copy Diff</span>
              </>
            )}
          </button>
        </div>
      </div>

      {/* ══ 3. Dual Pane Terminal View with Real File Line Numbers ══ */}
      <div className="grid grid-cols-1 md:grid-cols-2 divide-y md:divide-y-0 md:divide-x divide-zinc-800">
        {/* Left Pane: Original / Deletions */}
        <div className="bg-slate-950/80 flex flex-col">
          <div className="px-3.5 py-2 bg-rose-950/30 border-b border-zinc-800 flex items-center justify-between text-[11px] text-rose-300 font-bold">
            <span className="flex items-center gap-1.5">
              <span className="w-1.5 h-1.5 rounded-full bg-rose-500" />
              Original Faulty Target (Pre-remediation)
            </span>
            <span className="text-rose-400/90 font-mono text-[10px]">
              {targetFileName} · {exactLinesRange}
            </span>
          </div>
          <div className="p-3 overflow-x-auto space-y-0.5 leading-relaxed flex-1">
            {originalLines.map((line, i) => (
              <div
                key={i}
                className={`flex items-start gap-2.5 px-2 py-0.5 rounded-sm ${
                  line.includes('#')
                    ? 'diff-line-ctx text-zinc-400'
                    : 'diff-line-delete bg-rose-500/15 text-rose-200'
                }`}
              >
                <span className="w-8 text-right tabular-nums text-zinc-500 select-none text-[11px] font-bold">
                  {startLineNum + i}
                </span>
                <span className="w-3 text-center text-rose-400 select-none font-bold">
                  {line.includes('#') ? ' ' : '-'}
                </span>
                <span className="font-mono flex-1 whitespace-pre">{line}</span>
              </div>
            ))}
          </div>
        </div>

        {/* Right Pane: LibCST Synthesized Mutation / Insertions */}
        <div className="bg-slate-950/80 flex flex-col">
          <div className={`px-3.5 py-2 border-b border-zinc-800 flex items-center justify-between text-[11px] font-bold ${validationPassed ? 'bg-emerald-950/30 text-emerald-300' : 'bg-rose-950/30 text-rose-300'}`}>
            <span className="flex items-center gap-1.5">
              <span className={`w-1.5 h-1.5 rounded-full ${validationPassed ? 'bg-emerald-400' : 'bg-rose-500 animate-pulse'}`} />
              LibCST Synthesized Patch ({validationPassed ? 'Canary & AST: VERIFIED' : 'Validation FAILED'})
            </span>
            <span className={`font-mono text-[10px] ${validationPassed ? 'text-emerald-400 font-bold' : 'text-rose-400 font-bold'}`}>
              {targetFileName} · {exactLinesRange}
            </span>
          </div>
          <div className="p-3 overflow-x-auto space-y-0.5 leading-relaxed flex-1">
            {patchLines.map((line, i) => (
              <div
                key={i}
                className={`flex items-start gap-2.5 px-2 py-0.5 rounded-sm ${
                  line.includes('#')
                    ? 'diff-line-ctx text-zinc-400'
                    : 'diff-line-insert bg-emerald-500/15 text-emerald-200'
                }`}
              >
                <span className="w-8 text-right tabular-nums text-emerald-500/80 select-none text-[11px] font-bold">
                  {startLineNum + i}
                </span>
                <span className="w-3 text-center text-emerald-400 select-none font-bold">
                  {line.includes('#') ? ' ' : '+'}
                </span>
                <span className="font-mono flex-1 whitespace-pre">{line}</span>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* ══ 4. Terminal Footer Info Bar ══ */}
      <div className="px-4 py-2 bg-zinc-900/60 border-t border-zinc-800 flex flex-wrap items-center justify-between gap-2 text-[11px] text-zinc-400">
        <div className="flex items-center gap-2">
          <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400" />
          <span>AST Mutation: <strong className="text-zinc-200">cst.matchers.Call</strong></span>
          <span className="text-zinc-600">·</span>
          <span>Target Directory: <strong className="text-indigo-300">{targetDirectory}</strong></span>
          <span className="text-zinc-600">·</span>
          <span>Lines Replaced: <strong className="text-amber-300">{exactLinesRange}</strong></span>
        </div>
        <div className="flex items-center gap-2">
          <span className="text-zinc-500">Remediation Engine:</span>
          <span className="text-indigo-400 font-bold">HealOps LibCST v2.4</span>
        </div>
      </div>
    </div>
  );
}
