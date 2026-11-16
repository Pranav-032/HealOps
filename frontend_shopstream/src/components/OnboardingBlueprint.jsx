import React, { useState } from 'react';
import { Terminal, Copy, Check, Shield, CheckCircle2, Sliders, Cpu, GitPullRequest } from 'lucide-react';

export default function OnboardingBlueprint() {
  const [copied, setCopied] = useState(false);
  const [autonomyLevel, setAutonomyLevel] = useState(1); // 1 = Audited, 2 = Full Autonomous
  const [installMethod, setInstallMethod] = useState('k8s'); // 'k8s' | 'docker' | 'linux'

  const installCommands = {
    k8s: 'helm install healops-agent oci://charts.healops.io/healops --namespace healops --create-namespace',
    docker: 'docker run -d --privileged --net=host -v /sys/kernel/debug:/sys/kernel/debug healops/agent:latest',
    linux: 'curl -sSL https://get.healops.io | bash -s -- --api-key=hl_live_8f0923ce4',
  };

  const handleCopy = () => {
    navigator.clipboard.writeText(installCommands[installMethod]);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  return (
    <div className="rounded-2xl border border-slate-800 bg-slate-900/60 p-6 lg:p-8 space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-indigo-500/10 border border-indigo-500/30 text-indigo-400 text-xs font-mono mb-2">
            <Cpu className="w-3.5 h-3.5" />
            <span>Company XYZ Onboarding Blueprint</span>
          </div>
          <h2 className="font-display font-bold text-2xl text-white">
            4-Minute Zero-Code Architecture Integration
          </h2>
          <p className="text-xs text-slate-400 mt-1">
            Company XYZ does not need to rewrite code or import language SDKs. Deploy a single DaemonSet and let eBPF map your topology.
          </p>
        </div>

        {/* Autonomy Level Switcher */}
        <div className="flex items-center gap-2 p-1 rounded-xl bg-slate-950 border border-slate-800 font-mono text-xs">
          <button
            onClick={() => setAutonomyLevel(1)}
            className={`px-3 py-1.5 rounded-lg transition ${
              autonomyLevel === 1
                ? 'bg-indigo-600 text-white font-bold'
                : 'text-slate-400 hover:text-white'
            }`}
          >
            Level 1: Audited (PR + Slack)
          </button>
          <button
            onClick={() => setAutonomyLevel(2)}
            className={`px-3 py-1.5 rounded-lg transition ${
              autonomyLevel === 2
                ? 'bg-emerald-600 text-white font-bold'
                : 'text-slate-400 hover:text-white'
            }`}
          >
            Level 2: Full Autonomous
          </button>
        </div>
      </div>

      {/* 4 Steps Timeline */}
      <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
        {[
          {
            step: '01',
            title: '1-Line DaemonSet',
            desc: 'Deploy lightweight eBPF sensor to Linux nodes or Kubernetes clusters.',
          },
          {
            step: '02',
            title: 'eBPF Auto-Discovery',
            desc: 'Kernel probe maps all 10 microservices and baseline p99 latencies in 3 mins.',
          },
          {
            step: '03',
            title: 'Safety Gate Enforced',
            desc: autonomyLevel === 1
              ? 'Creates GitHub PR and Slack 1-click approvals for human review.'
              : 'Applies verified AST code mutations in 18.4ms with zero human intervention.',
          },
          {
            step: '04',
            title: 'Digital Immune System',
            desc: 'Sub-10ms Layer 7 failover active; 99.99% autonomous uptime guaranteed.',
          },
        ].map((st, i) => (
          <div key={i} className="p-4 rounded-xl bg-slate-950/80 border border-slate-800 space-y-2">
            <span className="font-mono text-indigo-400 font-extrabold text-xs">STEP {st.step}</span>
            <h4 className="font-bold text-sm text-white">{st.title}</h4>
            <p className="text-xs text-slate-400 leading-relaxed font-sans">{st.desc}</p>
          </div>
        ))}
      </div>

      {/* Interactive Deployment Command Bar */}
      <div className="rounded-xl border border-slate-800 bg-slate-950 p-4 font-mono text-xs space-y-3">
        <div className="flex items-center justify-between text-slate-400">
          <div className="flex items-center gap-2">
            <Terminal className="w-4 h-4 text-emerald-400" />
            <span className="font-bold text-slate-200">Production Deployment Command</span>
          </div>

          <div className="flex items-center gap-1.5 text-[11px]">
            {['k8s', 'docker', 'linux'].map((m) => (
              <button
                key={m}
                onClick={() => setInstallMethod(m)}
                className={`px-2 py-0.5 rounded uppercase ${
                  installMethod === m
                    ? 'bg-indigo-600 text-white font-bold'
                    : 'text-slate-500 hover:text-white'
                }`}
              >
                {m}
              </button>
            ))}
          </div>
        </div>

        <div className="flex items-center justify-between gap-3 p-3 rounded-lg bg-black/60 border border-slate-800/80 text-emerald-400 overflow-x-auto">
          <code>{installCommands[installMethod]}</code>
          <button
            onClick={handleCopy}
            className="flex items-center gap-1 px-2.5 py-1 rounded bg-slate-800 hover:bg-slate-700 text-slate-300 hover:text-white border border-slate-700 shrink-0 transition"
          >
            {copied ? <Check className="w-3.5 h-3.5 text-emerald-400" /> : <Copy className="w-3.5 h-3.5 text-slate-400" />}
            <span>{copied ? 'Copied' : 'Copy'}</span>
          </button>
        </div>
      </div>
    </div>
  );
}

