import React from 'react';

export default function TelemetryCard({
  title = '',
  statusLabel = '',
  statusType = 'nominal', // 'nominal' | 'critical' | 'warning' | 'info'
  value = '',
  subValue = '',
  sparklineData = [40, 55, 60, 75, 80, 85, 90, 88, 92, 95, 99],
  sparklineColor = '#6366F1',
  footerLeft = '',
  footerRight = '',
}) {
  const isCritical = statusType === 'critical';
  const isWarning = statusType === 'warning';
  const isNominal = statusType === 'nominal';

  // Compute SVG polyline/path points for sparkline
  const max = Math.max(...sparklineData, 100);
  const min = Math.min(...sparklineData, 0);
  const range = max - min || 1;
  const width = 120;
  const height = 28;

  const points = sparklineData
    .map((d, i) => {
      const x = (i / (sparklineData.length - 1)) * width;
      const y = height - ((d - min) / range) * (height - 6) - 3;
      return `${x},${y}`;
    })
    .join(' ');

  const areaPoints = `0,${height} ${points} ${width},${height}`;

  return (
    <div
      className={`rounded-xl border p-4 transition-all duration-200 relative overflow-hidden flex flex-col justify-between ${
        isCritical
          ? 'bg-slate-900/90 border-rose-500/40 ring-1 ring-rose-500/30 glow-rose'
          : isWarning
          ? 'bg-slate-900/90 border-amber-500/40 ring-1 ring-amber-500/30 glow-amber'
          : 'bg-slate-900/90 border-zinc-800 ring-1 ring-zinc-700/30 hover:border-zinc-700'
      }`}
    >
      {/* Top row */}
      <div className="flex items-center justify-between text-xs text-zinc-400 mb-2 font-mono">
        <span className="uppercase tracking-wider font-semibold">{title}</span>
        <div className="flex items-center gap-1.5">
          <span className="relative flex h-2 w-2">
            <span
              className={`animate-ping absolute inline-flex h-full w-full rounded-full opacity-75 ${
                isCritical
                  ? 'bg-rose-500'
                  : isWarning
                  ? 'bg-amber-400'
                  : 'bg-emerald-400'
              }`}
            />
            <span
              className={`relative inline-flex rounded-full h-2 w-2 ${
                isCritical
                  ? 'bg-rose-500'
                  : isWarning
                  ? 'bg-amber-400'
                  : 'bg-emerald-400'
              }`}
            />
          </span>
          <span
            className={`font-bold ${
              isCritical
                ? 'text-rose-400'
                : isWarning
                ? 'text-amber-400'
                : 'text-emerald-400'
            }`}
          >
            {statusLabel}
          </span>
        </div>
      </div>

      {/* Primary Value + Sparkline */}
      <div className="flex items-baseline justify-between gap-2 my-1">
        <span className="text-3xl font-extrabold text-white font-mono tracking-tight tabular-nums">
          {value}
        </span>
        {subValue && (
          <span
            className={`text-[10px] font-mono px-2 py-0.5 rounded border ${
              isCritical
                ? 'bg-rose-500/15 text-rose-300 border-rose-500/30'
                : isWarning
                ? 'bg-amber-500/15 text-amber-300 border-amber-500/30'
                : 'bg-emerald-500/10 text-emerald-300 border-emerald-500/20'
            }`}
          >
            {subValue}
          </span>
        )}
      </div>

      {/* Sparkline Micro-chart */}
      <div className="mt-2 h-7 w-full overflow-hidden">
        <svg
          viewBox={`0 0 ${width} ${height}`}
          className="w-full h-full overflow-visible"
          preserveAspectRatio="none"
        >
          <defs>
            <linearGradient id={`grad-${title.replace(/\s+/g, '')}`} x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor={sparklineColor} stopOpacity="0.35" />
              <stop offset="100%" stopColor={sparklineColor} stopOpacity="0.0" />
            </linearGradient>
          </defs>
          <polygon
            points={areaPoints}
            fill={`url(#grad-${title.replace(/\s+/g, '')})`}
          />
          <polyline
            fill="none"
            stroke={sparklineColor}
            strokeWidth="2"
            strokeLinecap="round"
            strokeLinejoin="round"
            points={points}
          />
        </svg>
      </div>

      {/* Footer Info */}
      {(footerLeft || footerRight) && (
        <div className="mt-2.5 pt-2 border-t border-zinc-800/80 flex items-center justify-between text-[11px] font-mono text-zinc-400">
          <span>{footerLeft}</span>
          <strong className="text-zinc-200">{footerRight}</strong>
        </div>
      )}
    </div>
  );
}

