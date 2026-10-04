'use client';

import React, { useEffect, useState } from 'react';
import Link from 'next/link';
import { ArrowLeft, Play, Square, Cpu, RefreshCw } from 'lucide-react';
import { api, ServiceStatus, P2Metrics, P2Decision } from '@/lib/api';

export default function P2Dashboard() {
  const [status, setStatus] = useState<ServiceStatus | null>(null);
  const [metrics, setMetrics] = useState<P2Metrics | null>(null);
  const [decisions, setDecisions] = useState<P2Decision[]>([]);
  const [loading, setLoading] = useState<boolean>(false);

  const loadData = async () => {
    const [s, m, dec] = await Promise.all([
      api.getP2Status(),
      api.getP2Metrics(),
      api.getP2Decisions(30)
    ]);
    setStatus(s);
    setMetrics(m);
    setDecisions(dec || []);
  };

  useEffect(() => {
    loadData();
    const interval = setInterval(loadData, 5000);
    return () => clearInterval(interval);
  }, []);

  const handleStart = async () => {
    setLoading(true);
    await api.startP2('pathway');
    await loadData();
    setLoading(false);
  };

  const handleStop = async () => {
    setLoading(true);
    await api.stopP2();
    await loadData();
    setLoading(false);
  };

  const getActionBadge = (action?: string) => {
    switch (action) {
      case 'ALLOW': return 'bg-emerald-950 text-emerald-400 border-emerald-800';
      case 'FLAG': return 'bg-amber-950 text-amber-400 border-amber-800';
      case 'HOLD': return 'bg-orange-950 text-orange-400 border-orange-800';
      case 'DECLINE': return 'bg-rose-950 text-rose-400 border-rose-800';
      default: return 'bg-zinc-800 text-zinc-400 border-zinc-700';
    }
  };

  return (
    <div className="min-h-screen bg-zinc-950 text-zinc-100 font-sans p-8">
      <div className="max-w-7xl mx-auto space-y-8">
        
        <div className="flex justify-between items-center border-b border-zinc-800 pb-6">
          <div className="flex items-center gap-4">
            <Link href="/" className="p-2 bg-zinc-900 border border-zinc-800 rounded hover:bg-zinc-800 text-zinc-400 hover:text-zinc-100 transition-colors">
              <ArrowLeft className="w-4 h-4" />
            </Link>
            <div>
              <h1 className="text-2xl font-bold tracking-tight">Fraud Engine MVP (P2)</h1>
              <p className="text-xs font-mono text-zinc-400 mt-0.5">Half-Space Trees & LightGBM streaming transaction risk scoring</p>
            </div>
          </div>
          <div className="flex items-center gap-3">
            <span className={"text-xs font-mono px-2.5 py-1 rounded border " + (status?.engine?.running ? 'bg-emerald-950 text-emerald-400 border-emerald-800' : 'bg-zinc-900 text-zinc-400 border-zinc-800')}>
              {status?.engine?.running ? 'MVP Engine Online' : 'MVP Engine Offline'}
            </span>
            {status?.engine?.running ? (
              <button onClick={handleStop} disabled={loading} className="inline-flex items-center gap-1.5 px-3 py-1.5 bg-rose-950 hover:bg-rose-900 text-rose-300 border border-rose-800 rounded text-xs font-mono font-medium transition-colors">
                <Square className="w-3.5 h-3.5" /> Stop Engine
              </button>
            ) : (
              <button onClick={handleStart} disabled={loading} className="inline-flex items-center gap-1.5 px-3 py-1.5 bg-emerald-950 hover:bg-emerald-900 text-emerald-300 border border-emerald-800 rounded text-xs font-mono font-medium transition-colors">
                <Play className="w-3.5 h-3.5" /> Start Engine
              </button>
            )}
          </div>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
          <div className="bg-zinc-900 border border-zinc-800 rounded-lg p-5">
            <span className="text-xs font-mono text-zinc-400 uppercase tracking-wider">Decisions Processed</span>
            <p className="text-2xl font-bold font-mono mt-2 text-zinc-100">{metrics?.decisions_this_run || 0}</p>
          </div>
          <div className="bg-zinc-900 border border-zinc-800 rounded-lg p-5">
            <span className="text-xs font-mono text-zinc-400 uppercase tracking-wider">Mean Latency</span>
            <p className="text-2xl font-bold font-mono mt-2 text-amber-400">{metrics?.latency?.mean_ms || 0} ms</p>
          </div>
          <div className="bg-zinc-900 border border-zinc-800 rounded-lg p-5">
            <span className="text-xs font-mono text-zinc-400 uppercase tracking-wider">Labeled Examples</span>
            <p className="text-2xl font-bold font-mono mt-2 text-blue-400">{metrics?.labeled_examples || 0}</p>
          </div>
          <div className="bg-zinc-900 border border-zinc-800 rounded-lg p-5">
            <span className="text-xs font-mono text-zinc-400 uppercase tracking-wider">LightGBM Model</span>
            <p className="text-lg font-bold font-mono mt-2 text-emerald-400">{metrics?.lightgbm_ready ? 'Ready (Trained)' : 'Cold Start'}</p>
          </div>
        </div>

        <div className="bg-zinc-900 border border-zinc-800 rounded-lg p-6">
          <div className="flex justify-between items-center mb-4">
            <h2 className="text-sm font-semibold uppercase tracking-wider font-mono text-zinc-200">Recent Transaction Decisions</h2>
            <button onClick={loadData} className="p-1.5 bg-zinc-800 hover:bg-zinc-700 rounded text-zinc-400 hover:text-zinc-200 transition-colors">
              <RefreshCw className="w-3.5 h-3.5" />
            </button>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left font-mono text-xs">
              <thead>
                <tr className="border-b border-zinc-800 text-zinc-400">
                  <th className="pb-3 font-medium">Transaction ID</th>
                  <th className="pb-3 font-medium">Sender</th>
                  <th className="pb-3 font-medium">Receiver</th>
                  <th className="pb-3 font-medium">Amount</th>
                  <th className="pb-3 font-medium">Risk Score</th>
                  <th className="pb-3 font-medium">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-zinc-800 text-zinc-300">
                {decisions.length === 0 ? (
                  <tr>
                    <td colSpan={6} className="py-6 text-center text-zinc-400">No decisions recorded or engine offline.</td>
                  </tr>
                ) : (
                  decisions.map((dec, idx) => (
                    <tr key={idx} className="hover:bg-zinc-850">
                      <td className="py-3 text-zinc-400">{dec.transaction_id || 'TXN-000'}</td>
                      <td className="py-3 text-zinc-200">{dec.sender_id || 'ACC-1'}</td>
                      <td className="py-3 text-zinc-200">{dec.receiver_id || 'ACC-2'}</td>
                      <td className="py-3">₹{dec.amount ? Number(dec.amount).toLocaleString() : '0'}</td>
                      <td className="py-3 font-bold text-amber-400">{dec.composite_risk ? Number(dec.composite_risk).toFixed(3) : '0.000'}</td>
                      <td className="py-3">
                        <span className={"inline-block px-2 py-0.5 rounded border text-[10px] font-semibold " + getActionBadge(dec.action)}>
                          {dec.action || 'ALLOW'}
                        </span>
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </div>

      </div>
    </div>
  );
}
