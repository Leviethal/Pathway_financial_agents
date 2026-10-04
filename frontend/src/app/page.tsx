'use client';

import { useEffect, useState } from 'react';
import Link from 'next/link';
import { ArrowRight, Activity, Cpu, ShieldAlert, Zap } from 'lucide-react';
import { api, ServiceStatus } from '@/lib/api';
import { LiveDot, C, PAGE_BG, MONO, DISPLAY, BODY } from '@/lib/ui';

const PRODUCTS = [
  {
    href: '/streaming-intelligence',
    icon: Activity,
    accent: C.info,
    label: 'Trading signals',
    title: 'Streaming Intelligence',
    desc: 'Know what the market is doing before you act. Live signals across assets, with a confidence score on every call.',
    statusKey: 'p1' as const,
  },
  {
    href: '/fraud-engine-mvp',
    icon: Cpu,
    accent: C.warn,
    label: 'Fraud detection',
    title: 'Fraud Engine',
    desc: 'Every transaction scored in real time. Suspicious activity flagged, cases opened, and reports drafted — automatically.',
    statusKey: 'p2' as const,
  },
  {
    href: '/fraud-shield',
    icon: ShieldAlert,
    accent: C.down,
    label: 'AML monitoring',
    title: 'Fraud Shield',
    desc: 'Screen every payment against global sanctions lists. Catch structuring, layering, and network-level risk before it clears.',
    statusKey: 'p3' as const,
  },
];

export default function LandingPage() {
  const [p1, setP1] = useState<ServiceStatus | null>(null);
  const [p2, setP2] = useState<ServiceStatus | null>(null);
  const [p3, setP3] = useState<ServiceStatus | null>(null);

  useEffect(() => {
    const poll = async () => {
      const [a, b, c] = await Promise.all([api.getP1Status(), api.getP2Status(), api.getP3Status()]);
      setP1(a); setP2(b); setP3(c);
    };
    poll();
    const id = setInterval(poll, 8000);
    return () => clearInterval(id);
  }, []);

  const statuses = { p1: !!p1?.running, p2: !!p2?.engine?.running, p3: !!p3?.running };
  const liveCount = Object.values(statuses).filter(Boolean).length;

  return (
    <div className="min-h-screen" style={{ background: PAGE_BG, color: C.text, fontFamily: BODY }}>
      {/* Nav */}
      <nav className="sticky top-0 z-50 backdrop-blur-md" style={{ borderBottom: `1px solid ${C.border}`, background: `${C.bg}f0` }}>
        <div className="max-w-[1180px] mx-auto flex items-center gap-7 px-6 h-[50px]">
          <Link href="/" className="flex items-center gap-2 shrink-0" style={{ fontFamily: DISPLAY }}>
            <div className="w-6 h-6 rounded-[5px] flex items-center justify-center" style={{ background: C.accent }}>
              <Zap className="w-3.5 h-3.5" style={{ color: '#0a1200' }} fill="currentColor" />
            </div>
            <span className="text-[14px] font-bold tracking-tight">Pathway</span>
          </Link>
          <div className="hidden md:flex items-center gap-6 ml-2">
            {PRODUCTS.map((p) => (
              <Link
                key={p.href}
                href={p.href}
                className="text-[13px] transition-colors"
                style={{ color: C.dim }}
                onMouseEnter={(e) => (e.currentTarget.style.color = C.text)}
                onMouseLeave={(e) => (e.currentTarget.style.color = C.dim)}
              >
                {p.title}
              </Link>
            ))}
          </div>
          <div className="ml-auto flex items-center gap-1.5" style={{ fontFamily: MONO, fontSize: 11, color: C.faint }}>
            <LiveDot on={liveCount > 0} />
            {liveCount}/3 live
          </div>
        </div>
      </nav>

      {/* Hero */}
      <section className="max-w-[1180px] mx-auto px-6 pt-14 pb-14">
        <div className="grid grid-cols-1 lg:grid-cols-[1fr_440px] gap-10 items-start">
          {/* Left */}
          <div className="flex flex-col justify-center pt-4">
            <p className="text-[11px] tracking-[0.14em] uppercase mb-5" style={{ fontFamily: MONO, color: C.faint }}>
              Real-time financial intelligence
            </p>
            <h1
              className="font-bold leading-[1.08] tracking-[-0.025em] mb-5"
              style={{ fontFamily: DISPLAY, fontSize: 'clamp(36px, 4.5vw, 54px)' }}
            >
              Stop fraud.<br />
              Trade smarter.<br />
              <span style={{ color: C.accent }}>Stay compliant.</span>
            </h1>
            <p className="text-[15px] leading-[1.65] mb-8" style={{ color: C.dim, maxWidth: 420 }}>
              Three live intelligence engines that watch every transaction, trade, and payment — and act on what they find.
            </p>
            <div className="flex items-center gap-3 flex-wrap">
              <Link
                href="/fraud-shield"
                className="inline-flex items-center gap-2 text-[13px] font-bold px-5 py-2.5 rounded-md transition-opacity hover:opacity-90"
                style={{ background: C.accent, color: '#0a1200', fontFamily: MONO }}
              >
                OPEN DASHBOARDS <ArrowRight className="w-3.5 h-3.5" />
              </Link>
              <Link
                href="/streaming-intelligence"
                className="inline-flex items-center gap-2 text-[13px] px-5 py-2.5 rounded-md transition-colors"
                style={{ border: `1px solid ${C.border}`, color: C.dim, fontFamily: BODY }}
                onMouseEnter={(e) => { e.currentTarget.style.borderColor = C.borderHi; e.currentTarget.style.color = C.text; }}
                onMouseLeave={(e) => { e.currentTarget.style.borderColor = C.border; e.currentTarget.style.color = C.dim; }}
              >
                View live signals
              </Link>
            </div>
          </div>

          {/* Right — product cards */}
          <div className="flex flex-col gap-2.5">
            {PRODUCTS.map((p) => {
              const Icon = p.icon;
              const isLive = statuses[p.statusKey];
              return (
                <Link
                  key={p.href}
                  href={p.href}
                  className="group flex items-start gap-4 rounded-lg p-5 transition-colors"
                  style={{ background: C.panel, border: `1px solid ${C.border}` }}
                  onMouseEnter={(e) => (e.currentTarget.style.borderColor = p.accent)}
                  onMouseLeave={(e) => (e.currentTarget.style.borderColor = C.border)}
                >
                  <div className="w-9 h-9 rounded-md flex items-center justify-center shrink-0 mt-0.5" style={{ background: `${p.accent}1a` }}>
                    <Icon className="w-[18px] h-[18px]" style={{ color: p.accent }} />
                  </div>
                  <div className="flex-1 min-w-0">
                    <div className="flex items-center justify-between mb-1">
                      <p className="text-[10px] tracking-[0.1em] uppercase" style={{ fontFamily: MONO, color: C.faint }}>{p.label}</p>
                      <div className="flex items-center gap-1.5">
                        <LiveDot on={isLive} />
                        <span className="text-[10px]" style={{ fontFamily: MONO, color: isLive ? C.up : C.faint }}>
                          {isLive ? 'Live' : 'Offline'}
                        </span>
                      </div>
                    </div>
                    <h3 className="text-[15px] font-bold mb-1.5 leading-tight" style={{ fontFamily: DISPLAY }}>{p.title}</h3>
                    <p className="text-[12px] leading-[1.55]" style={{ color: C.faint }}>{p.desc}</p>
                  </div>
                  <ArrowRight className="w-3.5 h-3.5 shrink-0 mt-1 opacity-0 group-hover:opacity-100 transition-opacity" style={{ color: p.accent }} />
                </Link>
              );
            })}
          </div>
        </div>
      </section>

      <footer style={{ borderTop: `1px solid ${C.border}` }}>
        <div className="max-w-[1180px] mx-auto px-6 py-4 flex items-center justify-between">
          <span className="text-[11px]" style={{ fontFamily: MONO, color: C.faint }}>© 2026 Pathway Intelligence</span>
          <span className="text-[11px]" style={{ fontFamily: MONO, color: C.faint }}>Powered by Pathway</span>
        </div>
      </footer>
    </div>
  );
}
