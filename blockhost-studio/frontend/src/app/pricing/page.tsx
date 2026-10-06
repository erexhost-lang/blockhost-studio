'use client';

import React, { useEffect, useState } from 'react';
import Link from 'next/link';
import { checkSession } from '@/lib/api';
import { Check } from 'lucide-react';
import Footer from '@/components/Footer';

const TIERS = [
  {
    name: 'Free',
    price: '$0',
    period: '/month',
    includes: 'Includes',
    features: [
      'Unlimited prompts with your own API keys',
      'All Studio features — sandbox, Data Studio, checkpoints',
      'Deploy to Blockhost PaaS',
      'Community support',
    ],
    cta: 'Start Building',
    ctaHref: '/register',
    popular: false,
  },
  {
    name: 'Pro',
    price: '$20',
    period: '/month',
    oldPrice: '$30',
    includes: 'Everything from Free, plus:',
    features: [
      '2,000 Blockcoins every month (≈400 prompts)',
      'Platform-hosted models — no key setup',
      'Priority sandbox provisioning',
      'Longer agent runs for bigger builds',
    ],
    cta: 'Select Plan',
    ctaHref: '/register',
    popular: true,
  },
  {
    name: 'Business',
    price: '$50',
    period: '/month',
    includes: 'Everything from Pro, plus:',
    features: [
      '6,000 Blockcoins every month',
      'Team workspaces',
      'Centralized billing on Blockhost',
      'Priority support',
    ],
    cta: 'Select Plan',
    ctaHref: '/register',
    popular: false,
  },
  {
    name: 'Enterprise',
    price: 'Custom',
    period: '',
    includes: 'Everything from Business, plus:',
    features: [
      'Dedicated nodes and hard isolation',
      'Unified identity controls (SSO)',
      'Guaranteed support SLAs',
      'Invoicing and procurement friendly',
    ],
    cta: 'Contact Us',
    ctaHref: 'mailto:hello@trivia.dev?subject=Blockhost%20Studio%20Enterprise',
    popular: false,
  },
];

export default function PricingPage() {
  const [isLoggedIn, setIsLoggedIn] = useState(false);

  useEffect(() => {
    checkSession().then(setIsLoggedIn);
  }, []);

  return (
    <div className="min-h-screen bg-zinc-950 text-zinc-100">

      <section className="mx-auto max-w-6xl px-4 pb-20 pt-16 sm:px-6 sm:pt-24">
        <h1 className="text-5xl font-semibold tracking-tight text-zinc-50 sm:text-6xl">
          Plans and Pricing
        </h1>
        <p className="mt-4 max-w-2xl text-base text-zinc-400">
          Free forever with your own API keys. Upgrade only when you want platform-hosted models —
          billed in Blockcoins, shared across the whole ecosystem.
        </p>

        {/* Joined pricing table (v0 style) */}
        <div className="mt-14 grid grid-cols-1 overflow-hidden rounded-xl border border-zinc-800 md:grid-cols-2 xl:grid-cols-4">
          {TIERS.map((t, i) => (
            <div
              key={t.name}
              className={`flex flex-col p-6 md:border-l md:first:border-l-0 ${
                t.popular ? 'bg-zinc-900/60' : 'bg-zinc-950'
              } ${i > 0 ? 'border-t border-zinc-800 md:border-t-0' : ''}`}
            >
              <div className="flex items-center gap-2">
                <span className="text-sm font-medium text-zinc-200">{t.name}</span>
                {t.popular && (
                  <span className="rounded-full bg-white px-2 py-0.5 text-[10px] font-semibold text-black">
                    Popular
                  </span>
                )}
              </div>

              <div className="mt-5 flex items-baseline gap-1.5">
                <span className="text-5xl font-semibold tracking-tight text-white">{t.price}</span>
                {t.period && <span className="text-sm text-zinc-500">{t.period}</span>}
                {t.oldPrice && (
                  <span className="text-sm text-zinc-600 line-through">{t.oldPrice}</span>
                )}
              </div>

              <div className="mt-6 border-t border-zinc-800/80 pt-5">
                <p className="text-xs text-zinc-500">{t.includes}</p>
                <ul className="mt-4 space-y-3">
                  {t.features.map((f) => (
                    <li key={f} className="flex gap-2.5 text-sm text-zinc-300">
                      <Check className="mt-0.5 h-4 w-4 shrink-0 text-zinc-400" />
                      <span className="leading-relaxed">{f}</span>
                    </li>
                  ))}
                </ul>
              </div>

              <div className="mt-auto pt-7">
                {t.ctaHref.startsWith('mailto') ? (
                  <a
                    href={t.ctaHref}
                    className="block w-full rounded-lg border border-zinc-800 bg-zinc-900 px-4 py-2.5 text-center text-sm font-medium text-zinc-100 transition-colors hover:border-zinc-600"
                  >
                    {t.cta}
                  </a>
                ) : (
                  <Link
                    href={t.ctaHref}
                    className={`block w-full rounded-lg px-4 py-2.5 text-center text-sm font-medium transition-colors ${
                      t.popular
                        ? 'cta-glow bg-white text-black hover:bg-zinc-200'
                        : 'border border-zinc-800 bg-zinc-900 text-zinc-100 hover:border-zinc-600'
                    }`}
                  >
                    {t.cta}
                  </Link>
                )}
              </div>
            </div>
          ))}
        </div>

        <p className="mt-8 text-center text-xs leading-relaxed text-zinc-600">
          All prices in USD, excluding taxes where applicable. One Blockhost account works across
          Blockhost Studio, Blockhost PaaS, and the Tiaga CLI — your Blockcoin balance follows you
          everywhere. Bringing your own API key never costs Blockcoins.
        </p>

        {/* FAQ mini */}
        <div className="mx-auto mt-20 max-w-3xl">
          <h2 className="text-2xl font-semibold tracking-tight text-zinc-50">
            Questions about plans
          </h2>
          <div className="mt-8 space-y-3">
            {[
              {
                q: 'What exactly are Blockcoins?',
                a: 'Platform credits. A prompt on platform-hosted models costs 5 Blockcoins. They are shared across Blockhost PaaS, Blockhost Studio, and Tiaga CLI through your single account.',
              },
              {
                q: 'Do I need a paid plan to build?',
                a: 'No. The Free plan is the full product with your own API key — OpenAI, Anthropic, NVIDIA NIM (GLM), Groq, DeepSeek, OpenRouter, or local Ollama. Paid plans add hosted models so you skip key management.',
              },
              {
                q: 'Can I switch between my key and Blockcoins?',
                a: 'Yes, per prompt. Your own key is used first when configured; without one, platform models spend Blockcoins automatically.',
              },
              {
                q: 'What happens if I run out of Blockcoins?',
                a: 'Nothing breaks — add your own API key and keep building free, or upgrade for a larger monthly allowance.',
              },
            ].map((f) => (
              <div key={f.q} className="rounded-xl border border-zinc-800 bg-zinc-900/30 p-5">
                <h3 className="text-sm font-semibold text-zinc-100">{f.q}</h3>
                <p className="mt-2 text-sm leading-relaxed text-zinc-400">{f.a}</p>
              </div>
            ))}
          </div>

          <div className="mt-14 text-center">
            <Link
              href={isLoggedIn ? '/' : '/register'}
              className="cta-glow inline-flex items-center gap-2 rounded-lg bg-white px-6 py-3 text-sm font-semibold text-black transition-colors hover:bg-zinc-200"
            >
              {isLoggedIn ? 'Back to Studio' : 'Start Building'}
            </Link>
          </div>
        </div>
      </section>

      <Footer />
    </div>
  );
}
