import React, { useState } from 'react';
import {
  FileCode, Copy, Check, Zap, Terminal, CheckCircle2,
  Folder, Scissors, AlertTriangle
} from 'lucide-react';

function parseUnifiedDiff(unifiedDiff = '') {
  if (!unifiedDiff || typeof unifiedDiff !== 'string') return null;
  const lines = unifiedDiff.split('\n');
  const deletions = [];
  const insertions = [];
  let parsedStartLine = null;

  for (const line of lines) {
    if (line.startsWith('@@')) {
      const m = line.match(/@@\s+-(\d+)(?:,\d+)?\s+\+(\d+)/);
      if (m && parsedStartLine === null) {
        parsedStartLine = parseInt(m[1], 10);
      }
      continue;
    }
    if (line.startsWith('--- ') || line.startsWith('+++ ')) continue;
    if (line.startsWith('-')) {
      deletions.push(line.slice(1));
    } else if (line.startsWith('+')) {
      insertions.push(line.slice(1));
    } else if (line.startsWith(' ')) {
      deletions.push(line.slice(1));
      insertions.push(line.slice(1));
    }
  }

  if (deletions.length === 0 && insertions.length === 0) return null;
  return { deletions, insertions, parsedStartLine };
}

export default function AstDiffViewer({
  targetFile = 'target_app_3/main.py',
  targetFunction = '',
  startLine = null,
  endLine = null,
  unifiedDiff = '',
  originalSnippet = '',
  patchedSnippet = '',
  proposedFix = '',
  executionTimeMs = null,
  alertType = 'UNKNOWN',
  validationPassed = true,
  canaryReport = null,
}) {
  const [copied, setCopied] = useState(false);

  const normalizedPath = (targetFile || 'target_app_3/main.py').replace(/\\/g, '/');
  const lastSlash = normalizedPath.lastIndexOf('/');
  const targetDirectory = lastSlash >= 0 ? normalizedPath.slice(0, lastSlash + 1) : '';
  const targetFileName = lastSlash >= 0 ? normalizedPath.slice(lastSlash + 1) : normalizedPath;

  const parsedDiff = parseUnifiedDiff(unifiedDiff);

  let originalLines = [];
  let patchLines = [];

  if (parsedDiff) {
    originalLines = parsedDiff.deletions;
    patchLines = parsedDiff.insertions;
  } else {
    if (originalSnippet) {
      originalLines = originalSnippet.split('\n');
    }
    if (patchedSnippet) {
      patchLines = patchedSnippet.split('\n');
    } else if (proposedFix && proposedFix.length < 2500) {
      patchLines = proposedFix.split('\n');
    }
  }

  const startLineNum = startLine || parsedDiff?.parsedStartLine || 1;
  const endLineNum = endLine || (startLineNum + Math.max(originalLines.length, patchLines.length, 1) - 1);
  const exactLinesRange = startLine
    ? `Lines ${startLineNum}–${endLineNum}`
    : parsedDiff?.parsedStartLine
    ? `Line ${startLineNum}+`
    : 'AST Hunk';
  const functionScope = targetFunction ? `${targetFunction}()` : alertType;
  const hasRealDiff = originalLines.length > 0 || patchLines.length > 0;
  const displayLatency =
    executionTimeMs !== null && executionTimeMs !== undefined && Number(executionTimeMs) > 0
      ? `${Number(executionTimeMs).toFixed(1)} ms`
      : '—';

  const handleCopy = () => {
    const diffText = unifiedDiff
      ? unifiedDiff
      : `--- ${normalizedPath} (${exactLinesRange} Before)\n+++ ${normalizedPath} (${exactLinesRange} After)\n\n${originalLines.map(l => `- ${l}`).join('\n')}\n\n${patchLines.map(l => `+ ${l}`).join('\n')}`;
    navigator.clipboard.writeText(diffText);
    setCopied(true);
    setTimeout(() => setCopied(false), 2200);
  };

  return (
    <div className="rounded-xl border border-zinc-800 bg-zinc-950/90 shadow-2xl overflow-hidden font-mono text-xs">
      {/* 1. Location & Exact Replaced Lines Header */}
      <div className="bg-[#0b0f19] border-b border-indigo-500/25 px-4 py-2.5 flex flex-wrap items-center justify-between gap-2.5">
        <div className="flex flex-wrap items-center gap-2">
          {targetDirectory && (
            <div className="flex items-center gap-1.5 px-2.5 py-1 rounded-md bg-indigo-500/15 border border-indigo-500/30 text-indigo-300 font-bold">
              <Folder className="w-3.5 h-3.5 text-indigo-400" />
              <span className="text-slate-400 text-[11px]">Directory:</span>
              <span className="text-white text-xs">{targetDirectory}</span>
            </div>
          )}
          <div className="flex items-center gap-1.5 px-2.5 py-1 rounded-md bg-cyan-500/15 border border-cyan-500/30 text-cyan-300 font-bold">
            <FileCode className="w-3.5 h-3.5 text-cyan-400" />
            <span className="text-slate-400 text-[11px]">Target:</span>
            <span className="text-white text-xs">{targetFileName}</span>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div className="flex items-center gap-1.5 px-2.5 py-1 rounded-md bg-amber-500/15 border border-amber-500/40 text-amber-300 font-bold">
            <Scissors className="w-3.5 h-3.5 text-amber-400" />
            <span className="text-amber-200 text-[11px]">Spliced AST Range:</span>
            <span className="text-amber-300 font-extrabold text-xs underline decoration-amber-400 decoration-2">{exactLinesRange}</span>
          </div>
          <div className="hidden lg:flex items-center gap-1.5 px-2 py-1 rounded-md bg-slate-800/80 border border-slate-700/80 text-slate-300 text-[11px]">
            <span className="text-slate-400">Scope:</span>
            <span className="text-cyan-300 font-bold">{functionScope}</span>
          </div>
        </div>
      </div>

      {/* 2. Terminal Titlebar */}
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
            <span className="text-zinc-200 font-bold">{normalizedPath}</span>
            <span className="text-[10px] px-1.5 py-0.5 rounded bg-zinc-800 text-zinc-400 border border-zinc-700/60 font-bold">
              AST difflib Patch
            </span>
          </div>
        </div>

        <div className="flex items-center gap-2.5">
          <div className="flex items-center gap-1.5 px-2.5 py-1 rounded-md bg-emerald-500/10 border border-emerald-500/30 text-emerald-400 font-bold">
            <Zap className="w-3 h-3 text-emerald-400" />
            <span className="tabular-nums font-mono">{displayLatency}</span>
          </div>

          <button
            onClick={handleCopy}
            disabled={!hasRealDiff}
            className="flex items-center gap-1.5 px-2.5 py-1 rounded bg-zinc-800 hover:bg-zinc-700 disabled:opacity-40 text-zinc-300 hover:text-white border border-zinc-700 transition cursor-pointer"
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

      {/* 3. Dual Pane Real Diff View */}
      {!hasRealDiff ? (
        <div className="p-6 text-center text-slate-400 flex items-center justify-center gap-2">
          <AlertTriangle className="w-4 h-4 text-amber-400" />
          <span>No live difflib diff payload recorded for this execution yet.</span>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 divide-y md:divide-y-0 md:divide-x divide-zinc-800">
          {/* Left Pane: Original */}
          <div className="bg-slate-950/80 flex flex-col">
            <div className="px-3.5 py-2 bg-rose-950/30 border-b border-zinc-800 flex items-center justify-between text-[11px] text-rose-300 font-bold">
              <span className="flex items-center gap-1.5">
                <span className="w-1.5 h-1.5 rounded-full bg-rose-500" />
                Original Pre-Patch Slice
              </span>
              <span className="text-rose-400/90 font-mono text-[10px]">
                {targetFileName} · {exactLinesRange}
              </span>
            </div>
            <div className="p-3 overflow-x-auto space-y-0.5 leading-relaxed flex-1 max-h-80 overflow-y-auto">
              {originalLines.map((line, i) => (
                <div
                  key={i}
                  className="flex items-start gap-2.5 px-2 py-0.5 rounded-sm bg-rose-500/10 text-rose-200"
                >
                  <span className="w-8 text-right tabular-nums text-zinc-500 select-none text-[11px] font-bold">
                    {startLineNum + i}
                  </span>
                  <span className="w-3 text-center text-rose-400 select-none font-bold">-</span>
                  <span className="font-mono flex-1 whitespace-pre">{line}</span>
                </div>
              ))}
            </div>
          </div>

          {/* Right Pane: Patched */}
          <div className="bg-slate-950/80 flex flex-col">
            <div className={`px-3.5 py-2 border-b border-zinc-800 flex items-center justify-between text-[11px] font-bold ${validationPassed ? 'bg-emerald-950/30 text-emerald-300' : 'bg-rose-950/30 text-rose-300'}`}>
              <span className="flex items-center gap-1.5">
                <span className={`w-1.5 h-1.5 rounded-full ${validationPassed ? 'bg-emerald-400' : 'bg-rose-500 animate-pulse'}`} />
                AST Spliced Patch ({validationPassed ? 'Canary: VERIFIED' : 'Validation FAILED'})
              </span>
              <span className={`font-mono text-[10px] ${validationPassed ? 'text-emerald-400 font-bold' : 'text-rose-400 font-bold'}`}>
                {targetFileName} · {exactLinesRange}
              </span>
            </div>
            <div className="p-3 overflow-x-auto space-y-0.5 leading-relaxed flex-1 max-h-80 overflow-y-auto">
              {patchLines.map((line, i) => (
                <div
                  key={i}
                  className="flex items-start gap-2.5 px-2 py-0.5 rounded-sm bg-emerald-500/10 text-emerald-200"
                >
                  <span className="w-8 text-right tabular-nums text-emerald-500/80 select-none text-[11px] font-bold">
                    {startLineNum + i}
                  </span>
                  <span className="w-3 text-center text-emerald-400 select-none font-bold">+</span>
                  <span className="font-mono flex-1 whitespace-pre">{line}</span>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* 4. Footer */}
      <div className="px-4 py-2 bg-zinc-900/60 border-t border-zinc-800 flex flex-wrap items-center justify-between gap-2 text-[11px] text-zinc-400">
        <div className="flex items-center gap-2">
          <CheckCircle2 className={`w-3.5 h-3.5 ${validationPassed ? 'text-emerald-400' : 'text-rose-400'}`} />
          <span>Method: <strong className="text-zinc-200">AST Node Splice + Isolated Canary</strong></span>
          <span className="text-zinc-600">·</span>
          <span>Range: <strong className="text-amber-300">{exactLinesRange}</strong></span>
        </div>
        <div className="flex items-center gap-2">
          <span className="text-zinc-500">Canary Sandbox:</span>
          <span className="text-indigo-400 font-bold">{canaryReport?.status || (validationPassed ? 'SANDBOX_VERIFIED_PASS' : 'REJECTED')}</span>
        </div>
      </div>
    </div>
  );
}
