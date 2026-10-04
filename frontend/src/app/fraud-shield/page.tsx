'use client';

import React, { useEffect, useState } from 'react';
import Link from 'next/link';
import { ArrowLeft, Play, Square, RefreshCw } from 'lucide-react';
import { api, ServiceStatus, P3DecisionRecord, P3ScreenedRecord } from '@/lib/api';

export default function P3Dashboard() {
  const [status, setStatus] = useState<ServiceStatus | null>(null);
  const [decisions, setDecisions] = useState<P3DecisionRecord[]>([]);
  const [screened, setScreened] = useState<P3ScreenedRecord[]>([]);
  const [loading, setLoading] = useState<boolean>(false);
  const [activeTab, setActiveTab] = useState<'decisions' | 'screened'>('decisions');

  const loadData = async () => {
    const [s, dec, scr] = await Promise.all([
      api.getP3Status(),
      api.getP3Decisions(30),
      api.getP3Screened(30)
    ]);
    setStatus(s);
    setDecisions(dec || []);
    setScreened(scr || []);
  };

  useEffect(() => {
    loadData();
    const interval = setInterval(loadData, 5000);
    return () => clearInterval(interval);
  }, []);

  const handleStart = async () => {
    setLoading(true);
    await api.startP3();
    await loadData();
    setLoading(false);
  };

  const handleStop = async () => {
    setLoading(true);
    await api.stopP3();
    await loadData();
    setLoading(false);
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
              <h1 className="text-2xl font-bold tracking-tight">Real-Time Fraud Shield (P3)</h1>
              <p className="text-xs font-mono text-zinc-400 mt-0.5">Production-grade sub-second streaming fraud detection & AML</p>
            </div>
          </div>
          <div className="flex items-center gap-3">
            <span className={"text-xs font-mono px-2.5 py-1 rounded border " + (status?.running ? 'bg-emerald-950 text-emerald-400 border-emerald-800' : 'bg-zinc-900 text-zinc-400 border-zinc-800')}>
              {status?.running ? 'Pipeline Online' : 'Pipeline Offline'}
            </span>
            {status?.running ? (
              <button onClick={handleStop} disabled={loading} className="inline-flex items-center gap-1.5 px-3 py-1.5 bg-rose-950 hover:bg-rose-900 text-rose-300 border border-rose-800 rounded text-xs font-mono font-medium transition-colors">
                <Square className="w-3.5 h-3.5" /> Stop Pipeline
              </button>
            ) : (
              <button onClick={handleStart} disabled={loading} className="inline-flex items-center gap-1.5 px-3 py-1.5 bg-emerald-950 hover:bg-emerald-900 text-emerald-300 border border-emerald-800 rounded text-xs font-mono font-medium transition-colors">
                <Play className="w-3.5 h-3.5" /> Start Pipeline
              </button>
            )}
          </div>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          <div className="bg-zinc-900 border border-zinc-800 rounded-lg p-5">
            <span className="text-xs font-mono text-zinc-400 uppercase tracking-wider">Processed Decisions</span>
            <p className="text-2xl font-bold font-mono mt-2 text-zinc-100">{decisions.length}</p>
          </div>
          <div className="bg-zinc-900 border border-zinc-800 rounded-lg p-5">
            <span className="text-xs font-mono text-zinc-400 uppercase tracking-wider">Screening Hits</span>
            <p className="text-2xl font-bold font-mono mt-2 text-rose-400">{screened.length}</p>
          </div>
          <div className="bg-zinc-900 border border-zinc-800 rounded-lg p-5">
            <span className="text-xs font-mono text-zinc-400 uppercase tracking-wider">Execution Speed</span>
            <p className="text-2xl font-bold font-mono mt-2 text-emerald-400">&lt; 1 sec (Sub-second)</p>
          </div>
        </div>

        <div className="bg-zinc-900 border border-zinc-800 rounded-lg p-6">
          <div className="flex justify-between items-center mb-6 border-b border-zinc-800 pb-4">
            <div className="flex gap-4">
              <button onClick={() => setActiveTab('decisions')} className={"text-xs font-mono font-semibold pb-1 border-b-2 transition-colors " + (activeTab === 'decisions' ? 'border-rose-500 text-zinc-100' : 'border-transparent text-zinc-400 hover:text-zinc-200')}>
                Fraud Decisions ({decisions.length})
              </button>
              <button onClick={() => setActiveTab('screened')} className={"text-xs font-mono font-semibold pb-1 border-b-2 transition-colors " + (activeTab === 'screened' ? 'border-rose-500 text-zinc-100' : 'border-transparent text-zinc-400 hover:text-zinc-200')}>
                Watchlist Screening ({screened.length})
              </button>
            </div>
            <button onClick={loadData} className="p-1.5 bg-zinc-800 hover:bg-zinc-700 rounded text-zinc-400 hover:text-zinc-200 transition-colors">
              <RefreshCw className="w-3.5 h-3.5" />
            </button>
          </div>

          <div className="overflow-x-auto">
            {activeTab === 'decisions' ? (
              <table className="w-full text-left font-mono text-xs">
                <thead>
                  <tr className="border-b border-zinc-800 text-zinc-400">
                    <th className="pb-3 font-medium">Transaction ID</th>
                    <th className="pb-3 font-medium">Sender</th>
                    <th className="pb-3 font-medium">Receiver</th>
                    <th className="pb-3 font-medium">Amount</th>
                    <th className="pb-3 font-medium">Decision</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-zinc-800 text-zinc-300">
                  {decisions.length === 0 ? (
                    <tr>
                      <td colSpan={5} className="py-6 text-center text-zinc-400">No output decisions CSV records found or pipeline offline.</td>
                    </tr>
                  ) : (
                    decisions.map((row, idx) => (
                      <tr key={idx} className="hover:bg-zinc-850">
                        <td className="py-3 text-zinc-400">{row.transaction_id || 'TXN'}</td>
                        <td className="py-3 text-zinc-200">{row.sender_id || 'SENDER'}</td>
                        <td className="py-3 text-zinc-200">{row.receiver_id || 'RECEIVER'}</td>
                        <td className="py-3">{row.amount || '0'}</td>
                        <td className="py-3 font-bold text-rose-400">{row.decision || row.action || 'ALLOW'}</td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            ) : (
              <table className="w-full text-left font-mono text-xs">
                <thead>
                  <tr className="border-b border-zinc-800 text-zinc-400">
                    <th className="pb-3 font-medium">Transaction ID</th>
                    <th className="pb-3 font-medium">Account ID</th>
                    <th className="pb-3 font-medium">Sanctioned</th>
                    <th className="pb-3 font-medium">Blacklisted</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-zinc-800 text-zinc-300">
                  {screened.length === 0 ? (
                    <tr>
                      <td colSpan={4} className="py-6 text-center text-zinc-400">No screened records found.</td>
                    </tr>
                  ) : (
                    screened.map((row, idx) => (
                      <tr key={idx} className="hover:bg-zinc-850">
                        <td className="py-3 text-zinc-400">{row.transaction_id || 'TXN'}</td>
                        <td className="py-3 text-zinc-200">{row.account_id || 'ACC'}</td>
                        <td className="py-3 text-rose-400">{row.sanctioned || 'False'}</td>
                        <td className="py-3 text-amber-400">{row.blacklisted || 'False'}</td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            )}
          </div>
        </div>

      </div>
    </div>
  );
}
