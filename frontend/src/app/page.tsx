'use client';

import React, { useEffect, useState } from 'react';
import Link from 'next/link';
import { ShieldAlert, Activity, Cpu, ArrowRight, Server, CheckCircle2, AlertCircle } from 'lucide-react';
import { api, ServiceStatus } from '@/lib/api';

export default function PortalPage() {
  const [p1Status, setP1Status] = useState<ServiceStatus | null>(null);
  const [p2Status, setP2Status] = useState<ServiceStatus | null>(null);
  const [p3Status, setP3Status] = useState<ServiceStatus | null>(null);

  useEffect(() => {
    async function checkStatuses() {
      const [p1, p2, p3] = await Promise.all([
        api.getP1Status(),
        api.getP2Status(),
        api.getP3Status()
      ]);
      setP1Status(p1);
      setP2Status(p2);
      setP3Status(p3);
    }
    checkStatuses();
  }, []);

  return (
    <div className="min-h-screen bg-zinc-950 text-zinc-100 font-sans p-8">
      <div className="max-w-7xl mx-auto space-y-10">
        
        <div className="border-b border-zinc-800 pb-6 flex justify-between items-end">
          <div>
            <div className="flex items-center gap-2 text-xs font-mono text-zinc-400 uppercase tracking-widest mb-2">
              <Server className="w-4 h-4 text-emerald-500" /> Pathway Financial Intelligence Gateway
            </div>
            <h1 className="text-3xl font-bold tracking-tight text-zinc-100">System Control Portal</h1>
            <p className="text-sm text-zinc-400 mt-1">
              Real-time streaming financial intelligence, anomaly detection, and fraud prevention systems.
            </p>
          </div>
          <div className="text-right hidden sm:block font-mono text-xs text-zinc-400">
            Gateway: <span className="text-emerald-400 font-semibold">Online (Port 8000)</span>
          </div>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
          
          <div className="bg-zinc-900 border border-zinc-800 rounded-lg p-6 flex flex-col justify-between hover:border-zinc-750 transition-colors">
            <div className="space-y-4">
              <div className="flex justify-between items-start">
                <div className="p-2 bg-zinc-800 rounded border border-zinc-700">
                  <Activity className="w-6 h-6 text-blue-400" />
                </div>
                <span className={"inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded text-xs font-mono font-medium " + (p1Status?.running ? 'bg-emerald-950 text-emerald-400 border border-emerald-800' : 'bg-zinc-800 text-zinc-400 border border-zinc-700')}>
                  {p1Status?.running ? <CheckCircle2 className="w-3 h-3" /> : <AlertCircle className="w-3 h-3" />}
                  {p1Status?.running ? 'Running' : 'Offline'}
                </span>
              </div>
              <div>
                <h2 className="text-lg font-semibold text-zinc-100">Streaming Intelligence</h2>
                <p className="text-xs font-mono text-zinc-400 mt-0.5">Pathway P1 Backend</p>
                <p className="text-sm text-zinc-300 mt-3 leading-relaxed">
                  Continuous financial signal detection, news sentiment extraction, asynchronous hypotheses, and selective online learning with update gates.
                </p>
              </div>
            </div>
            <div className="pt-6 mt-6 border-t border-zinc-800 flex items-center justify-between">
              <span className="text-xs font-mono text-zinc-400">Port: 8001</span>
              <Link href="/streaming-intelligence" className="inline-flex items-center gap-1.5 text-xs font-medium text-blue-400 hover:text-blue-300">
                Open Dashboard <ArrowRight className="w-3.5 h-3.5" />
              </Link>
            </div>
          </div>

          <div className="bg-zinc-900 border border-zinc-800 rounded-lg p-6 flex flex-col justify-between hover:border-zinc-750 transition-colors">
            <div className="space-y-4">
              <div className="flex justify-between items-start">
                <div className="p-2 bg-zinc-800 rounded border border-zinc-700">
                  <Cpu className="w-6 h-6 text-amber-400" />
                </div>
                <span className={"inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded text-xs font-mono font-medium " + (p2Status?.engine?.running ? 'bg-emerald-950 text-emerald-400 border border-emerald-800' : 'bg-zinc-800 text-zinc-400 border border-zinc-700')}>
                  {p2Status?.engine?.running ? <CheckCircle2 className="w-3 h-3" /> : <AlertCircle className="w-3 h-3" />}
                  {p2Status?.engine?.running ? 'Running' : 'Offline'}
                </span>
              </div>
              <div>
                <h2 className="text-lg font-semibold text-zinc-100">Fraud Engine MVP</h2>
                <p className="text-xs font-mono text-zinc-400 mt-0.5">Pathway P2 Backend</p>
                <p className="text-sm text-zinc-300 mt-3 leading-relaxed">
                  Lightweight end-to-end streaming fraud detection with Half-Space Trees, LightGBM scoring, risk fusion, and LLM case agent investigations.
                </p>
              </div>
            </div>
            <div className="pt-6 mt-6 border-t border-zinc-800 flex items-center justify-between">
              <span className="text-xs font-mono text-zinc-400">JSONL / State</span>
              <Link href="/fraud-engine-mvp" className="inline-flex items-center gap-1.5 text-xs font-medium text-amber-400 hover:text-amber-300">
                Open Dashboard <ArrowRight className="w-3.5 h-3.5" />
              </Link>
            </div>
          </div>

          <div className="bg-zinc-900 border border-zinc-800 rounded-lg p-6 flex flex-col justify-between hover:border-zinc-750 transition-colors">
            <div className="space-y-4">
              <div className="flex justify-between items-start">
                <div className="p-2 bg-zinc-800 rounded border border-zinc-700">
                  <ShieldAlert className="w-6 h-6 text-rose-400" />
                </div>
                <span className={"inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded text-xs font-mono font-medium " + (p3Status?.running ? 'bg-emerald-950 text-emerald-400 border border-emerald-800' : 'bg-zinc-800 text-zinc-400 border border-zinc-700')}>
                  {p3Status?.running ? <CheckCircle2 className="w-3 h-3" /> : <AlertCircle className="w-3 h-3" />}
                  {p3Status?.running ? 'Running' : 'Offline'}
                </span>
              </div>
              <div>
                <h2 className="text-lg font-semibold text-zinc-100">Real-Time Fraud Shield</h2>
                <p className="text-xs font-mono text-zinc-400 mt-0.5">Pathway P3 Production Pipeline</p>
                <p className="text-sm text-zinc-300 mt-3 leading-relaxed">
                  Sub-second fraud monitoring with O(1) watchlist screening, entity resolution, graph fan-in/fan-out network analysis, and action gateways.
                </p>
              </div>
            </div>
            <div className="pt-6 mt-6 border-t border-zinc-800 flex items-center justify-between">
              <span className="text-xs font-mono text-zinc-400">Sub-second Stream</span>
              <Link href="/fraud-shield" className="inline-flex items-center gap-1.5 text-xs font-medium text-rose-400 hover:text-rose-300">
                Open Dashboard <ArrowRight className="w-3.5 h-3.5" />
              </Link>
            </div>
          </div>

        </div>

        <div className="bg-zinc-900/50 border border-zinc-800 rounded-lg p-6">
          <h3 className="text-sm font-semibold text-zinc-200 uppercase tracking-wider font-mono mb-3">Architecture Specification</h3>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-6 text-xs text-zinc-400 leading-relaxed font-mono">
            <div>
              <span className="text-zinc-200 font-bold block mb-1">[1] Pathway Backbone</span>
              Powered by Python Pathway streaming engine for high-throughput, low-latency delta computations across sliding time windows.
            </div>
            <div>
              <span className="text-zinc-200 font-bold block mb-1">[2] FastAPI Unified Gateway</span>
              Centralized API proxy (localhost:8000) coordinating process lifecycles and structured telemetry from all three engines.
            </div>
            <div>
              <span className="text-zinc-200 font-bold block mb-1">[3] Enterprise Web UI</span>
              Clean Next.js 16 and shadcn interface designed for high-density financial monitoring with zero visual clutter.
            </div>
          </div>
        </div>

      </div>
    </div>
  );
}
