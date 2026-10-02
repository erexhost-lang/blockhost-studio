'use client';

import React, { useEffect, useState } from 'react';
import Link from 'next/link';
import { getToken, apiFetch } from '@/lib/api';
import { ArrowRight, Check, Coins, Minus, Zap } from 'lucide-react';

const TIERS = [
  {
    name: 'Free',
    price: '$0',
    period: 'forever',
    tagline: 'Everything in Studio, powered by your own keys.',
    cta: 'Start building',
    ctaHref: '/register',
    featured: false,
    features: [
      'Unlimited projects and prompts',
      'Bring your own LLM key (OpenAI, Anthropic, NVIDIA, Groq, DeepSeek, Ollama…)',
      'Isolated Docker sandbox per project',
      'Live preview with hot reload',
      'Data Studio (SQLite) + SQL console',
      'Version checkpoints and rollback',
      'One-click deploy to Blockhost PaaS',
    ],
  },
  {
    name: 'Pro',
    price: '$20',
    period: '/month',
    tagline: 'Skip the keys — use platform-hosted models.',
    cta: 'Get Pro',
    ctaHref: '/register',
    featured: true,
    features: [
      '2,000 credits every month (≈$20 of platform model usage)',
      'Access to hosted frontier models, no API key setup',
      'Bring-your-own-key still unlimited',
      'Priority sandbox provisioning',
      'Longer agent runs and larger builds',
      'Email support',
    ],
  },
  {
    name: 'Team',
    price: 'Custom',
    period: '',
    tagline: 'For studios and teams shipping client work.',
    cta: 'Contact us',
    ctaHref: 'mailto:hello@blockhost.io?subject=Blockhost%20Studio%20Team%20plan',
    featured: false,
    features: [
      'Everything in Pro',
      'Centralized billing and pooled credits',
      'Shared identity across Blockhost Studio, Blockhost Cloud, and Blockhost CLI',
      'Higher sandbox limits',
      'Priority support and onboarding',
    ],
  },
];

const CREDIT_PACKS = [
  { id: 'starter', credits: 1000, usd: 10 },
  { id: 'growth', credits: 5500, usd: 50, bonus: '+10% bonus credits' },
  { id: 'scale', credits: 12000, usd: 100, bonus: '+20% bonus credits' },
];

const COMPARISON: { feature: string; free: boolean | string; pro: boolean | string; team: boolean | string }[] = [
  { feature: 'Projects', free: 'Unlimited', pro: 'Unlimited', team: 'Unlimited' },
  { feature: 'Agent prompts with your own API key', free: true, pro: true, team: true },
  { feature: 'Platform-hosted models', free: false, pro: '2,000 credits / mo', team: 'Pooled' },
  { feature: 'Isolated Docker sandbox', free: true, pro: true, team: true },
  { feature: 'Data Studio + SQL console', free: true, pro: true, team: true },
  { feature: 'Version checkpoints', free: true, pro: true, team: true },
  { feature: 'Deploy to Blockhost PaaS', free: true, pro: true, team: true },
  { feature: 'Priority sandbox provisioning', free: false, pro: true, team: true },
  { feature: 'Centralized billing', free: false, pro: false, team: true },
];

const FAQS = [
  {
    q: 'What are credits?',
    a: 'Credits are Blockhost Studio\'s platform currency for AI usage: 1 credit = $0.01 USD. When a prompt runs on platform-hosted models, we meter the exact input and output tokens the model consumed and deduct the matching cost from your balance — a typo fix costs a fraction of a cent, a full app build costs what it actually used.',
  },
  {
    q: 'Why bring your own key?',
    a: 'It keeps Studio free and your costs transparent — you pay your model provider directly at their rates, with no markup. Your key is stored in your browser, sent only with your own requests, and scrubbed from all logs and chat streams.',
  },
  {
    q: 'Which models can I use on the Free plan?',
    a: 'Any model reachable through an OpenAI-compatible endpoint: OpenAI, Anthropic, NVIDIA NIM (including GLM), Groq, DeepSeek, OpenRouter, or a local Ollama instance. Switch models per project at any time.',
  },
  {
    q: 'Can I use credits with my own key?',
    a: 'You never need to. If you configure your own API key, those prompts are free and consume no credits — credits only apply to platform-hosted models.',
  },
  {
    q: 'What happens when I run out of credits?',
    a: 'Top up with a credit pack below, or keep building for free with your own API key — projects, sandboxes, and deploys are never restricted.',
  },
];

export default function PricingPage() {
  const [isLoggedIn, setIsLoggedIn] = useState(false);
  const [buying, setBuying] = useState<string | null>(null);
  const [buyError, setBuyError] = useState<string | null>(null);

  useEffect(() => {
    setIsLoggedIn(!!getToken());
  }, []);

  const primaryHref = isLoggedIn ? '/dashboard' : '/register';

  const buyPack = async (pack: string) => {
    if (!isLoggedIn) {
      window.location.href = '/register';
      return;
    }
    setBuying(pack);
    setBuyError(null);
    try {
      const data = await apiFetch<{ checkout_url: string }>(`/api/credits/checkout/${pack}`, {
        method: 'POST',
      });
      if (data?.checkout_url) {
        window.location.href = data.checkout_url;
      }
    } catch (e: unknown) {
      const message = e instanceof Error ? e.message : 'Checkout failed';
      setBuyError(message);
    } finally {
      setBuying(null);
    }
  };

  return (
    <div className="bg-zinc-950 text-zinc-100">
      {/* Header */}
      <section className="relative border-b border-zinc-800/60 py-20">
        <div
          className="pointer-events-none absolute inset-0 opacity-[0.3]"
          style={{
            backgroundImage:
              'linear-gradient(to right, rgba(63,63,70,0.25) 1px, transparent 1px), linear-gradient(to bottom, rgba(63,63,70,0.25) 1px, transparent 1px)',
            backgroundSize: '56px 56px',
            maskImage: 'radial-gradient(ellipse 80% 60% at 50% 0%, black 40%, transparent 100%)',
            WebkitMaskImage: 'radial-gradient(ellipse 80% 60% at 50% 0%, black 40%, transparent 100%)',
          }}
        />
        <div className="relative mx-auto max-w-6xl px-4 text-center sm:px-6">
          <p className="text-xs font-semibold uppercase tracking-[0.2em] text-pink-400">Pricing</p>
          <h1 className="mx-auto mt-3 max-w-2xl text-4xl font-semibold tracking-tight text-zinc-50 sm:text-5xl">
            Free to build. Priced to be obvious.
          </h1>
          <p className="mx-auto mt-5 max-w-2xl text-base leading-relaxed text-zinc-400">
            Use your own model keys and pay nothing. Use platform-hosted models and pay only for
            the tokens you actually use — metered per request, 1 credit = $0.01.
          </p>
        </div>
      </section>

      {/* Tiers */}
      <section className="border-b border-zinc-800/60 py-16">
        <div className="mx-auto grid max-w-5xl grid-cols-1 gap-5 px-4 sm:px-6 lg:grid-cols-3">
          {TIERS.map((t) => (
            <div
              key={t.name}
              className={`relative flex flex-col rounded-2xl border p-7 ${
                t.featured
                  ? 'border-pink-500/50 bg-pink-500/[0.04] shadow-[0_0_60px_-15px_rgba(236,72,153,0.25)]'
                  : 'border-zinc-800 bg-zinc-900/40'
              }`}
            >
              {t.featured && (
                <span className="absolute -top-3 left-7 rounded-full bg-pink-500 px-3 py-0.5 text-[11px] font-semibold text-white">
                  Most popular
                </span>
              )}
              <div className="text-sm font-semibold text-zinc-100">{t.name}</div>
              <div className="mt-3 flex items-baseline gap-1">
                <span className="text-4xl font-semibold tracking-tight text-zinc-50">{t.price}</span>
                {t.period && <span className="text-sm text-zinc-500">{t.period}</span>}
              </div>
              <p className="mt-3 text-sm leading-relaxed text-zinc-400">{t.tagline}</p>
              <Link
                href={t.ctaHref}
                className={`mt-6 inline-flex items-center justify-center gap-2 rounded-lg px-4 py-2.5 text-sm font-semibold transition-colors ${
                  t.featured
                    ? 'bg-pink-500 text-white hover:bg-pink-400'
                    : 'border border-zinc-700 bg-zinc-900 text-zinc-100 hover:border-zinc-600 hover:bg-zinc-800'
                }`}
              >
                {t.cta}
                <ArrowRight className="h-3.5 w-3.5" />
              </Link>
              <ul className="mt-7 space-y-3">
                {t.features.map((f) => (
                  <li key={f} className="flex gap-2.5 text-sm text-zinc-300">
                    <Check className="mt-0.5 h-4 w-4 shrink-0 text-pink-400" />
                    <span className="leading-relaxed">{f}</span>
                  </li>
                ))}
              </ul>
            </div>
          ))}
        </div>
      </section>

      {/* Credit packs */}
      <section className="border-b border-zinc-800/60 py-16">
        <div className="mx-auto max-w-5xl px-4 sm:px-6">
          <h2 className="text-center text-2xl font-semibold tracking-tight text-zinc-50">
            Top up with credit packs
          </h2>
          <p className="mx-auto mt-3 max-w-xl text-center text-sm text-zinc-400">
            Prepaid packs never expire and work across Blockhost Studio, Blockhost Cloud, and Blockhost CLI. If a
            pack shows as unavailable, we haven&apos;t switched on payments yet.
          </p>
          {buyError && (
            <p className="mx-auto mt-4 max-w-xl rounded-lg border border-red-500/30 bg-red-500/10 px-4 py-2 text-center text-sm text-red-300">
              {buyError}
            </p>
          )}
          <div className="mt-10 grid grid-cols-1 gap-5 sm:grid-cols-3">
            {CREDIT_PACKS.map((p) => (
              <div
                key={p.id}
                className="flex flex-col rounded-2xl border border-zinc-800 bg-zinc-900/40 p-7"
              >
                <div className="flex items-center gap-2">
                  <Zap className="h-4 w-4 text-pink-400" />
                  <span className="text-sm font-semibold text-zinc-100">{p.credits.toLocaleString()} credits</span>
                </div>
                <div className="mt-3 flex items-baseline gap-1">
                  <span className="text-3xl font-semibold tracking-tight text-zinc-50">${p.usd}</span>
                  <span className="text-sm text-zinc-500">one-time</span>
                </div>
                {p.bonus ? (
                  <p className="mt-2 text-xs font-semibold uppercase tracking-wide text-pink-400">{p.bonus}</p>
                ) : (
                  <p className="mt-2 text-xs text-zinc-600">Pay-as-you-go</p>
                )}
                <button
                  type="button"
                  onClick={() => buyPack(p.id)}
                  disabled={buying === p.id}
                  className="mt-6 inline-flex items-center justify-center gap-2 rounded-lg border border-zinc-700 bg-zinc-900 px-4 py-2.5 text-sm font-semibold text-zinc-100 transition-colors hover:border-zinc-600 hover:bg-zinc-800 disabled:opacity-50"
                >
                  {buying === p.id ? 'Redirecting…' : 'Buy pack'}
                  <ArrowRight className="h-3.5 w-3.5" />
                </button>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Comparison */}
      <section className="border-b border-zinc-800/60 py-16">
        <div className="mx-auto max-w-4xl px-4 sm:px-6">
          <h2 className="text-center text-2xl font-semibold tracking-tight text-zinc-50">
            Compare plans
          </h2>
          <div className="mt-10 overflow-hidden rounded-xl border border-zinc-800">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-zinc-800 bg-zinc-900/60 text-left">
                  <th className="px-5 py-3 font-medium text-zinc-400">Feature</th>
                  <th className="px-5 py-3 text-center font-medium text-zinc-300">Free</th>
                  <th className="px-5 py-3 text-center font-medium text-zinc-300">Pro</th>
                  <th className="px-5 py-3 text-center font-medium text-zinc-300">Team</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-zinc-800/80">
                {COMPARISON.map((row) => (
                  <tr key={row.feature} className="bg-zinc-950">
                    <td className="px-5 py-3 text-zinc-300">{row.feature}</td>
                    {[row.free, row.pro, row.team].map((cell, i) => (
                      <td key={i} className="px-5 py-3 text-center">
                        {cell === true ? (
                          <Check className="mx-auto h-4 w-4 text-pink-400" />
                        ) : cell === false ? (
                          <Minus className="mx-auto h-4 w-4 text-zinc-700" />
                        ) : (
                          <span className="text-zinc-300">{cell}</span>
                        )}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </section>

      {/* Credits explainer */}
      <section className="border-b border-zinc-800/60 py-16">
        <div className="mx-auto max-w-3xl px-4 sm:px-6">
          <div className="rounded-2xl border border-zinc-800 bg-zinc-900/40 p-8">
            <div className="flex items-center gap-3">
              <span className="flex h-10 w-10 items-center justify-center rounded-xl border border-pink-500/30 bg-pink-500/10">
                <Coins className="h-5 w-5 text-pink-400" />
              </span>
              <h2 className="text-lg font-semibold text-zinc-100">How credits work</h2>
            </div>
            <div className="mt-5 grid gap-4 text-sm leading-relaxed text-zinc-400 sm:grid-cols-3">
              <div>
                <div className="font-semibold text-zinc-200">Pay per token, not per prompt</div>
                <p className="mt-1">
                  Every prompt is metered exactly — input and output tokens at the model&apos;s real
                  rate. 1 credit = $0.01. Your own key costs nothing.
                </p>
              </div>
              <div>
                <div className="font-semibold text-zinc-200">One balance, three products</div>
                <p className="mt-1">
                  Credits are shared across Blockhost Studio, Blockhost Cloud, and Blockhost CLI through the
                  unified identity system.
                </p>
              </div>
              <div>
                <div className="font-semibold text-zinc-200">Never a hard stop</div>
                <p className="mt-1">
                  Out of credits? Keep building with your own key — projects and deploys stay free.
                </p>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* FAQ */}
      <section className="py-16">
        <div className="mx-auto max-w-3xl px-4 sm:px-6">
          <h2 className="text-center text-2xl font-semibold tracking-tight text-zinc-50">
            Pricing questions
          </h2>
          <div className="mt-10 space-y-3">
            {FAQS.map((f) => (
              <div key={f.q} className="rounded-xl border border-zinc-800 bg-zinc-900/30 p-5">
                <h3 className="text-sm font-semibold text-zinc-100">{f.q}</h3>
                <p className="mt-2 text-sm leading-relaxed text-zinc-400">{f.a}</p>
              </div>
            ))}
          </div>
          <div className="mt-12 text-center">
            <Link
              href={primaryHref}
              className="inline-flex items-center justify-center gap-2 rounded-lg bg-pink-500 px-6 py-3 text-sm font-semibold text-white transition-colors hover:bg-pink-400"
            >
              {isLoggedIn ? 'Open dashboard' : 'Start building free'}
              <ArrowRight className="h-4 w-4" />
            </Link>
          </div>
        </div>
      </section>
    </div>
  );
}
