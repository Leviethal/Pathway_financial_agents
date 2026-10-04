'use client';

import { useEffect, useState } from 'react';
import Link from 'next/link';
import { ArrowRight, ArrowUpRight, Zap, Gauge, Layers, Radio } from 'lucide-react';
import { api, ServiceStatus } from '@/lib/api';
import { LiveDot, Brand, C, PAGE_BG, MONO, DISPLAY, BODY, PRODUCTS } from '@/lib/ui';

/* Platform-level proof points. Static credibility figures for the suite —
 * the per-product live state comes from the gateway below. */
const METRICS = [
  { k: 'Streaming latency', v: '12ms', s: 'p95 · event → decision', icon: Gauge },
  { k: 'Events processed', v: '1.2M+', s: 'across all engines', icon: Layers },
  { k: 'Pipelines', v: '3', s: 'co-equal, always-on', icon: Radio },
  { k: 'Runtime', v: 'Pathway', s: 'incremental dataflow', icon: Zap },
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
      <nav className="sticky top-0 z-50 backdrop-blur-md" style={{ borderBottom: `1px solid ${C.border}`, background: 'rgba(9,11,15,0.82)' }}>
        <div className="max-w-[1200px] mx-auto flex items-center gap-8 px-6 h-[56px]">
          <Link href="/" className="flex items-center gap-2.5 shrink-0" style={{ fontFamily: DISPLAY }}>
            <Brand size={26} />
            <span className="text-[15px] font-bold tracking-[-0.01em]">Pathway</span>
            <span className="text-[9px] px-1.5 py-0.5 rounded tracking-[0.1em] hidden sm:inline" style={{ fontFamily: MONO, color: C.dim, border: `1px solid ${C.border}` }}>
              PLATFORM
            </span>
          </Link>
          <div className="hidden md:flex items-center gap-7 ml-1">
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
          <div className="ml-auto flex items-center gap-2" style={{ fontFamily: MONO, fontSize: 11, color: C.faint }}>
            <LiveDot on={liveCount > 0} color={C.up} />
            <span>{liveCount}/3 engines live</span>
          </div>
        </div>
      </nav>

      {/* Hero */}
      <section className="max-w-[1200px] mx-auto px-6 pt-16 md:pt-20 pb-10 text-center">
        <p className="text-[11px] tracking-[0.2em] uppercase mb-6" style={{ fontFamily: MONO, color: C.faint }}>
          One platform · three intelligence engines
        </p>
        <h1
          className="font-extrabold leading-[1.04] tracking-[-0.035em] mx-auto"
          style={{ fontFamily: DISPLAY, fontSize: 'clamp(38px, 5.6vw, 66px)', maxWidth: 940 }}
        >
          Real-time intelligence for every<br className="hidden md:block" />{' '}
          <span style={{ color: C.accent }}>transaction, trade, and payment.</span>
        </h1>
        <p className="text-[16px] leading-[1.65] mt-6 mx-auto" style={{ color: C.dim, maxWidth: 580 }}>
          Pathway runs three always-on engines on one streaming runtime — trading signals,
          fraud detection, and AML monitoring — each scoring events the instant they arrive.
        </p>
        <div className="flex items-center justify-center gap-3 flex-wrap mt-8">
          <Link
            href={PRODUCTS[0].href}
            className="inline-flex items-center gap-2 text-[13px] font-bold px-5 py-3 rounded-lg transition-all hover:brightness-110"
            style={{ background: C.accent, color: C.accentInk, fontFamily: MONO, boxShadow: `0 6px 24px ${C.accent}33` }}
          >
            EXPLORE THE ENGINES <ArrowRight className="w-3.5 h-3.5" />
          </Link>
          <a
            href="#products"
            className="inline-flex items-center gap-2 text-[13px] px-5 py-3 rounded-lg transition-colors"
            style={{ border: `1px solid ${C.border}`, color: C.dim }}
            onMouseEnter={(e) => { e.currentTarget.style.borderColor = C.borderHi; e.currentTarget.style.color = C.text; }}
            onMouseLeave={(e) => { e.currentTarget.style.borderColor = C.border; e.currentTarget.style.color = C.dim; }}
          >
            See all three
          </a>
        </div>
      </section>

      {/* Product grid — three co-equal engines */}
      <section id="products" className="max-w-[1200px] mx-auto px-6 pt-6 pb-4 scroll-mt-20">
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          {PRODUCTS.map((p) => {
            const Icon = p.icon;
            const isLive = statuses[p.statusKey];
            return (
              <Link
                key={p.href}
                href={p.href}
                className="group relative flex flex-col rounded-2xl p-6 overflow-hidden transition-all"
                style={{ background: C.panel, border: `1px solid ${C.border}` }}
                onMouseEnter={(e) => { e.currentTarget.style.borderColor = `${p.hue}66`; e.currentTarget.style.transform = 'translateY(-3px)'; }}
                onMouseLeave={(e) => { e.currentTarget.style.borderColor = C.border; e.currentTarget.style.transform = 'translateY(0)'; }}
              >
                {/* identity hairline + wash */}
                <span className="absolute inset-x-0 top-0 h-px" style={{ background: `linear-gradient(90deg, ${p.hue}, transparent 65%)` }} />
                <span className="absolute -top-16 -right-16 w-40 h-40 rounded-full opacity-0 group-hover:opacity-100 transition-opacity" style={{ background: `radial-gradient(circle, ${p.hue}22, transparent 70%)` }} />

                <div className="flex items-center justify-between mb-5 relative">
                  <div className="w-11 h-11 rounded-xl flex items-center justify-center" style={{ background: `${p.hue}18`, border: `1px solid ${p.hue}33` }}>
                    <Icon className="w-5 h-5" style={{ color: p.hue }} />
                  </div>
                  <div className="flex items-center gap-1.5">
                    <LiveDot on={isLive} color={p.hue} size={6} />
                    <span className="text-[10px]" style={{ fontFamily: MONO, color: isLive ? p.hue : C.faint }}>
                      {isLive ? 'Live' : 'Offline'}
                    </span>
                  </div>
                </div>

                <p className="text-[10px] tracking-[0.14em] uppercase mb-2" style={{ fontFamily: MONO, color: p.hue }}>
                  {p.code} · {p.kicker}
                </p>
                <h3 className="text-[20px] font-bold mb-2 tracking-[-0.015em] leading-tight" style={{ fontFamily: DISPLAY }}>{p.title}</h3>
                <p className="text-[13px] leading-[1.55] mb-4" style={{ color: C.dim }}>{p.tagline}</p>
                <p className="text-[12px] leading-[1.55]" style={{ color: C.faint }}>{p.blurb}</p>

                <div className="flex items-center gap-1.5 mt-6 text-[12px] font-semibold" style={{ fontFamily: MONO, color: C.faint }}>
                  <span>Open dashboard</span>
                  <ArrowUpRight className="w-3.5 h-3.5 transition-transform group-hover:translate-x-0.5 group-hover:-translate-y-0.5" style={{ color: p.hue }} />
                </div>
              </Link>
            );
          })}
        </div>
      </section>

      {/* Metric / credibility strip */}
      <section className="max-w-[1200px] mx-auto px-6 py-12">
        <div className="rounded-2xl grid grid-cols-2 lg:grid-cols-4" style={{ background: C.panelAlt, border: `1px solid ${C.border}` }}>
          {METRICS.map((m, i) => {
            const Icon = m.icon;
            return (
              <div
                key={m.k}
                className="px-6 py-7 flex flex-col gap-1.5"
                style={{
                  borderLeft: i % 4 === 0 ? 'none' : `1px solid ${C.line}`,
                  borderTop: i >= 2 ? `1px solid ${C.line}` : 'none',
                }}
              >
                <div className="flex items-center gap-2 mb-1" style={{ color: C.faint }}>
                  <Icon className="w-3.5 h-3.5" />
                  <span className="text-[9px] tracking-[0.14em] uppercase" style={{ fontFamily: MONO }}>{m.k}</span>
                </div>
                <span className="text-[30px] font-extrabold tracking-[-0.045em] leading-none" style={{ fontFamily: DISPLAY, color: C.text }}>{m.v}</span>
                <span className="text-[11px]" style={{ color: C.faint }}>{m.s}</span>
              </div>
            );
          })}
        </div>
      </section>

      <footer style={{ borderTop: `1px solid ${C.border}` }}>
        <div className="max-w-[1200px] mx-auto px-6 py-5 flex items-center justify-between">
          <span className="flex items-center gap-2 text-[11px]" style={{ fontFamily: MONO, color: C.faint }}>
            <Brand size={16} /> © 2026 Pathway Intelligence
          </span>
          <span className="text-[11px]" style={{ fontFamily: MONO, color: C.faint }}>Powered by Pathway · incremental dataflow</span>
        </div>
      </footer>
    </div>
  );
}
