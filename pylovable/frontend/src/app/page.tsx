'use client';

import React, { useEffect, useState } from 'react';
import Link from 'next/link';
import { getToken } from '@/lib/api';
import {
  ArrowRight,
  Bot,
  Check,
  ChevronDown,
  Database,
  FileCode2,
  GitBranch,
  Layers,
  Lock,
  MessageSquareCode,
  MonitorPlay,
  Rocket,
  ShieldCheck,
  SquareTerminal,
  Zap,
} from 'lucide-react';

const FEATURES = [
  {
    icon: Bot,
    title: 'Agentic code generation',
    description:
      'A planning agent that reads your workspace, writes files, runs builds, and verifies its own output — not a single-shot code printer.',
  },
  {
    icon: MessageSquareCode,
    title: 'Live streaming edits',
    description:
      'Watch reasoning, tool calls, and file writes stream in real time while your preview hot-reloads on every change.',
  },
  {
    icon: Database,
    title: 'Built-in Data Studio',
    description:
      'Every project ships with a SQLite database. Browse tables, edit rows, and run SQL directly from the browser.',
  },
  {
    icon: Rocket,
    title: 'One-click deploys',
    description:
      'Push any project to Blockhost PaaS — hardened containers, automatic SSL, custom domains, health checks.',
  },
  {
    icon: SquareTerminal,
    title: 'Terminal pairing',
    description:
      'Pull any project to your machine with the Tiaga CLI, edit locally, and push changes back to the cloud sandbox.',
  },
  {
    icon: Layers,
    title: 'Version checkpoints',
    description:
      'Every meaningful change is snapshotted automatically. Diff, compare, and restore any prior state of your app.',
  },
];

const STEPS = [
  {
    title: 'Describe your app',
    body: 'Type what you want in plain language — a landing page, a CRUD dashboard, a full auth flow. Attach nothing, configure nothing.',
  },
  {
    title: 'Watch it build',
    body: 'The agent plans, writes real files, installs what it needs, and verifies the build. You see every step as it happens.',
  },
  {
    title: 'Refine and ship',
    body: 'Iterate with follow-up prompts until it is right, then deploy to production hosting without touching a config file.',
  },
];

const ENGINEERING = [
  {
    icon: ShieldCheck,
    title: 'Isolated sandboxes',
    body: 'Every project runs in its own Docker container with CPU, memory, and PID limits. Generated code never touches shared infrastructure.',
  },
  {
    icon: FileCode2,
    title: 'Verified changes',
    body: 'Writes pass syntax checks and full Vite production builds before the agent reports success. No broken previews.',
  },
  {
    icon: GitBranch,
    title: 'Checkpoint history',
    body: 'Snapshots are captured per change, so a bad iteration is always one click from a rollback.',
  },
  {
    icon: Lock,
    title: 'Your keys, your data',
    body: 'Bring your own LLM API key per project. Credentials stay in your browser storage, and secrets are scrubbed from streams.',
  },
];

const FAQS = [
  {
    q: 'Do I need to write any code?',
    a: 'No. You describe what you want and the agent builds it. If you are a developer, you can open the built-in code editor and edit anything by hand — the agent works on the same files.',
  },
  {
    q: 'What does it generate?',
    a: 'Full-stack web applications: React + Vite + Tailwind frontends, Python backends, and SQLite databases. Projects are real workspaces you can export, deploy, or continue locally.',
  },
  {
    q: 'Which AI models does it use?',
    a: 'Bring your own key — OpenAI, Anthropic, NVIDIA NIM (GLM), Groq, DeepSeek, OpenRouter, or local Ollama. You can switch models per project from the settings panel.',
  },
  {
    q: 'How much does it cost?',
    a: 'Bring your own API key and build for free. If you use platform-hosted models, you pay per token in credits (1 credit = $0.01). See the pricing page for details.',
  },
  {
    q: 'Is my code safe?',
    a: 'Projects run in isolated Docker sandboxes with resource limits, and API keys are stored client-side and redacted from all chat streams and logs.',
  },
];

function SectionHeading({ eyebrow, title, sub }: { eyebrow: string; title: string; sub?: string }) {
  return (
    <div className="mx-auto max-w-2xl text-center">
      <p className="text-xs font-semibold uppercase tracking-[0.2em] text-pink-400">{eyebrow}</p>
      <h2 className="mt-3 text-3xl font-semibold tracking-tight text-zinc-50 sm:text-4xl">
        {title}
      </h2>
      {sub && <p className="mt-4 text-base leading-relaxed text-zinc-400">{sub}</p>}
    </div>
  );
}

function EditorMockup() {
  return (
    <div className="relative mx-auto mt-16 max-w-5xl">
      {/* glow */}
      <div className="absolute -inset-x-8 -top-10 h-40 bg-pink-500/10 blur-[100px] pointer-events-none" />
      <div className="overflow-hidden rounded-xl border border-zinc-800 bg-zinc-950 shadow-2xl shadow-black/60">
        {/* window chrome */}
        <div className="flex items-center gap-2 border-b border-zinc-800 bg-zinc-900/60 px-4 py-2.5">
          <span className="h-2.5 w-2.5 rounded-full bg-zinc-700" />
          <span className="h-2.5 w-2.5 rounded-full bg-zinc-700" />
          <span className="h-2.5 w-2.5 rounded-full bg-zinc-700" />
          <div className="mx-auto flex items-center gap-2 rounded-md border border-zinc-800 bg-zinc-900 px-3 py-1 text-[11px] text-zinc-500">
            trivia.dev/editor/coaching-site
          </div>
        </div>
        <div className="grid grid-cols-12 text-left">
          {/* chat panel */}
          <div className="col-span-4 border-r border-zinc-800 p-4">
            <div className="mb-3 flex items-center gap-2 text-[11px] font-medium text-zinc-500">
              <Bot className="h-3.5 w-3.5 text-pink-400" />
              AI Assistant
            </div>
            <div className="mb-2 rounded-lg bg-pink-500/10 px-3 py-2 text-[11px] text-pink-200">
              Build a coaching site with services and testimonials
            </div>
            <div className="space-y-1.5 rounded-lg border border-zinc-800 p-3 font-mono text-[10px]">
              <div className="flex items-center gap-1.5 text-emerald-400">
                <Check className="h-3 w-3" /> Saved src/components/Hero.tsx
              </div>
              <div className="flex items-center gap-1.5 text-emerald-400">
                <Check className="h-3 w-3" /> Saved src/components/Services.tsx
              </div>
              <div className="flex items-center gap-1.5 text-emerald-400">
                <Check className="h-3 w-3" /> Build verified (0 errors)
              </div>
            </div>
            <div className="mt-3 rounded-md border border-zinc-800 bg-zinc-900/50 px-3 py-2 text-[10px] text-zinc-500">
              Ask Studio to build, edit, or fix…
            </div>
          </div>
          {/* preview */}
          <div className="col-span-8 p-4">
            <div className="rounded-lg border border-zinc-800 bg-zinc-900/40 p-4">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <span className="flex h-6 w-6 items-center justify-center rounded-md bg-pink-500/20 text-pink-400">
                    <Zap className="h-3 w-3 fill-current" />
                  </span>
                  <span className="text-xs font-semibold text-zinc-200">TrueNorth Coaching</span>
                </div>
                <div className="hidden gap-3 text-[10px] text-zinc-500 sm:flex">
                  <span>Services</span>
                  <span>About</span>
                  <span className="rounded-sm bg-pink-500 px-1.5 py-0.5 text-white">Book a call</span>
                </div>
              </div>
              <div className="mt-4 space-y-2">
                <div className="h-2.5 w-3/5 rounded-sm bg-zinc-700/80" />
                <div className="h-2.5 w-2/5 rounded-sm bg-zinc-800" />
              </div>
              <div className="mt-4 grid grid-cols-3 gap-2">
                <div className="rounded-md border border-zinc-800 bg-zinc-900 p-2.5">
                  <div className="h-1.5 w-4/5 rounded-sm bg-zinc-700" />
                  <div className="mt-1.5 h-1.5 w-3/5 rounded-sm bg-zinc-800" />
                </div>
                <div className="rounded-md border border-zinc-800 bg-zinc-900 p-2.5">
                  <div className="h-1.5 w-3/4 rounded-sm bg-zinc-700" />
                  <div className="mt-1.5 h-1.5 w-1/2 rounded-sm bg-zinc-800" />
                </div>
                <div className="rounded-md border border-zinc-800 bg-zinc-900 p-2.5">
                  <div className="h-1.5 w-4/6 rounded-sm bg-zinc-700" />
                  <div className="mt-1.5 h-1.5 w-2/5 rounded-sm bg-zinc-800" />
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}

export default function HomePage() {
  const [isLoggedIn, setIsLoggedIn] = useState(false);
  const [openFaq, setOpenFaq] = useState<number | null>(0);

  useEffect(() => {
    setIsLoggedIn(!!getToken());
  }, []);

  const primaryHref = isLoggedIn ? '/dashboard' : '/register';

  return (
    <div className="min-h-screen bg-zinc-950 text-zinc-100">
      {/* ================= Hero ================= */}
      <section className="relative overflow-hidden border-b border-zinc-800/60">
        <div
          className="pointer-events-none absolute inset-0 opacity-[0.35]"
          style={{
            backgroundImage:
              'linear-gradient(to right, rgba(63,63,70,0.25) 1px, transparent 1px), linear-gradient(to bottom, rgba(63,63,70,0.25) 1px, transparent 1px)',
            backgroundSize: '56px 56px',
            maskImage: 'radial-gradient(ellipse 80% 60% at 50% 0%, black 40%, transparent 100%)',
            WebkitMaskImage: 'radial-gradient(ellipse 80% 60% at 50% 0%, black 40%, transparent 100%)',
          }}
        />
        <div className="relative mx-auto max-w-6xl px-4 pb-20 pt-20 text-center sm:px-6 sm:pt-28">
          <div className="mx-auto mb-6 inline-flex items-center gap-2 rounded-full border border-zinc-800 bg-zinc-900/60 px-3 py-1 text-xs text-zinc-400">
            <span className="h-1.5 w-1.5 rounded-full bg-emerald-400" />
            Prompt-to-production, in an isolated sandbox
          </div>

          <h1 className="mx-auto max-w-3xl text-4xl font-semibold leading-[1.1] tracking-tight text-zinc-50 sm:text-6xl">
            Describe your app.
            <br />
            <span className="text-zinc-400">Studio builds it, runs it, ships it.</span>
          </h1>

          <p className="mx-auto mt-6 max-w-2xl text-base leading-relaxed text-zinc-400 sm:text-lg">
            Blockhost Studio is an AI app builder for real work: an agent that plans, writes full-stack code,
            verifies its own builds, and deploys to production — all inside an isolated sandbox you
            can inspect, export, and edit.
          </p>

          <div className="mt-8 flex flex-col items-center justify-center gap-3 sm:flex-row">
            <Link
              href={primaryHref}
              className="inline-flex w-full items-center justify-center gap-2 rounded-lg bg-pink-500 px-6 py-3 text-sm font-semibold text-white transition-colors hover:bg-pink-400 sm:w-auto"
            >
              {isLoggedIn ? 'Open dashboard' : 'Start building free'}
              <ArrowRight className="h-4 w-4" />
            </Link>
            <Link
              href="/pricing"
              className="inline-flex w-full items-center justify-center gap-2 rounded-lg border border-zinc-800 bg-zinc-900/60 px-6 py-3 text-sm font-medium text-zinc-200 transition-colors hover:border-zinc-700 hover:bg-zinc-900 sm:w-auto"
            >
              View pricing
            </Link>
          </div>

          <p className="mt-4 text-xs text-zinc-500">
            Free with your own API key · No credit card required
          </p>

          <EditorMockup />
        </div>

        {/* stack strip */}
        <div className="border-t border-zinc-800/60 bg-zinc-950">
          <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-center gap-x-8 gap-y-2 px-4 py-4 text-xs text-zinc-600 sm:px-6">
            <span className="font-medium uppercase tracking-wider">Runs on</span>
            {['React 18', 'Vite', 'Tailwind CSS', 'FastAPI', 'SQLite / Postgres', 'Docker', 'Blockhost PaaS'].map(
              (s) => (
                <span key={s} className="font-mono">
                  {s}
                </span>
              ),
            )}
          </div>
        </div>
      </section>

      {/* ================= Features ================= */}
      <section id="features" className="border-b border-zinc-800/60 py-24">
        <div className="mx-auto max-w-6xl px-4 sm:px-6">
          <SectionHeading
            eyebrow="Product"
            title="Everything a builder needs, in one workspace"
            sub="Not a code toy. A complete environment for going from idea to running, deployable software."
          />
          <div className="mt-14 grid grid-cols-1 gap-px overflow-hidden rounded-xl border border-zinc-800 bg-zinc-800 sm:grid-cols-2 lg:grid-cols-3">
            {FEATURES.map((f) => (
              <div key={f.title} className="bg-zinc-950 p-6 transition-colors hover:bg-zinc-900/60">
                <f.icon className="h-5 w-5 text-pink-400" />
                <h3 className="mt-4 text-[15px] font-semibold text-zinc-100">{f.title}</h3>
                <p className="mt-2 text-sm leading-relaxed text-zinc-400">{f.description}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* ================= How it works ================= */}
      <section id="how-it-works" className="border-b border-zinc-800/60 py-24">
        <div className="mx-auto max-w-6xl px-4 sm:px-6">
          <SectionHeading
            eyebrow="Workflow"
            title="From prompt to production in three moves"
          />
          <div className="mx-auto mt-14 max-w-3xl space-y-0">
            {STEPS.map((s, i) => (
              <div key={s.title} className="relative flex gap-5 pb-10 last:pb-0">
                {i < STEPS.length - 1 && (
                  <span className="absolute left-[15px] top-9 h-full w-px bg-zinc-800" />
                )}
                <span className="z-10 flex h-8 w-8 shrink-0 items-center justify-center rounded-full border border-zinc-800 bg-zinc-950 font-mono text-xs text-pink-400">
                  {i + 1}
                </span>
                <div>
                  <h3 className="text-[15px] font-semibold text-zinc-100">{s.title}</h3>
                  <p className="mt-1.5 text-sm leading-relaxed text-zinc-400">{s.body}</p>
                </div>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* ================= Engineering / trust ================= */}
      <section id="engineering" className="border-b border-zinc-800/60 py-24">
        <div className="mx-auto max-w-6xl px-4 sm:px-6">
          <div className="grid items-start gap-14 lg:grid-cols-2">
            <div>
              <p className="text-xs font-semibold uppercase tracking-[0.2em] text-pink-400">
                Engineering
              </p>
              <h2 className="mt-3 text-3xl font-semibold tracking-tight text-zinc-50 sm:text-4xl">
                Built like infrastructure, not a demo
              </h2>
              <p className="mt-4 text-base leading-relaxed text-zinc-400">
                Generated code runs in sandboxed containers with hard resource limits. Every write is
                syntax-checked and build-verified before it reaches your preview, and every change is
                checkpointed so you can always roll back.
              </p>
              <div className="mt-8 space-y-5">
                {ENGINEERING.map((e) => (
                  <div key={e.title} className="flex gap-4">
                    <span className="mt-0.5 flex h-9 w-9 shrink-0 items-center justify-center rounded-lg border border-zinc-800 bg-zinc-900">
                      <e.icon className="h-4 w-4 text-pink-400" />
                    </span>
                    <div>
                      <h3 className="text-sm font-semibold text-zinc-100">{e.title}</h3>
                      <p className="mt-1 text-sm leading-relaxed text-zinc-400">{e.body}</p>
                    </div>
                  </div>
                ))}
              </div>
            </div>

            {/* deploy panel */}
            <div id="deploy" className="rounded-xl border border-zinc-800 bg-zinc-900/40 p-6 lg:mt-14">
              <div className="flex items-center gap-2 text-xs font-medium text-zinc-400">
                <MonitorPlay className="h-4 w-4 text-pink-400" />
                Deployment preview
              </div>
              <div className="mt-4 space-y-3 font-mono text-xs">
                <div className="rounded-lg border border-zinc-800 bg-zinc-950 p-4">
                  <div className="text-zinc-500">$ trivia deploy --to blockhost</div>
                  <div className="mt-2 text-emerald-400">✓ sandbox build passed (0 errors)</div>
                  <div className="text-emerald-400">✓ container pushed</div>
                  <div className="text-emerald-400">✓ TLS certificate issued</div>
                  <div className="mt-2 text-zinc-300">
                    live → <span className="text-pink-400">coaching-site.blockhost.app</span>
                  </div>
                </div>
                <div className="grid grid-cols-3 gap-2 text-center">
                  {[
                    { k: 'Build', v: '~40s' },
                    { k: 'SSL', v: 'Auto' },
                    { k: 'Rollback', v: '1 click' },
                  ].map((m) => (
                    <div key={m.k} className="rounded-lg border border-zinc-800 bg-zinc-950 p-3">
                      <div className="text-[10px] uppercase tracking-wider text-zinc-600">{m.k}</div>
                      <div className="mt-1 text-sm font-semibold text-zinc-200">{m.v}</div>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* ================= Pricing teaser ================= */}
      <section className="border-b border-zinc-800/60 py-24">
        <div className="mx-auto max-w-6xl px-4 sm:px-6">
          <SectionHeading
            eyebrow="Pricing"
            title="Free with your own key. Simple if you want ours."
            sub="Bring your own LLM API key and every feature is free. Platform-hosted models are metered per token in credits — no surprises."
          />
          <div className="mx-auto mt-12 grid max-w-4xl grid-cols-1 gap-4 sm:grid-cols-3">
            {[
              { name: 'Free', price: '$0', desc: 'Everything, with your own API key.' },
              { name: 'Pro', price: '$20', desc: 'Platform models + 2,000 credits / mo.', featured: true },
              { name: 'Team', price: 'Custom', desc: 'Shared workspaces and central billing.' },
            ].map((t) => (
              <div
                key={t.name}
                className={`rounded-xl border p-6 ${
                  t.featured
                    ? 'border-pink-500/40 bg-pink-500/[0.04]'
                    : 'border-zinc-800 bg-zinc-900/40'
                }`}
              >
                <div className="text-sm font-semibold text-zinc-100">{t.name}</div>
                <div className="mt-2 text-3xl font-semibold tracking-tight text-zinc-50">
                  {t.price}
                  {t.price.startsWith('$') && t.price !== '$0' && (
                    <span className="text-sm font-normal text-zinc-500">/mo</span>
                  )}
                </div>
                <p className="mt-2 text-sm text-zinc-400">{t.desc}</p>
              </div>
            ))}
          </div>
          <div className="mt-8 text-center">
            <Link
              href="/pricing"
              className="inline-flex items-center gap-1.5 text-sm font-medium text-pink-400 hover:text-pink-300"
            >
              See full pricing <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          </div>
        </div>
      </section>

      {/* ================= FAQ ================= */}
      <section id="faq" className="border-b border-zinc-800/60 py-24">
        <div className="mx-auto max-w-3xl px-4 sm:px-6">
          <SectionHeading eyebrow="FAQ" title="Questions, answered" />
          <div className="mt-12 divide-y divide-zinc-800 rounded-xl border border-zinc-800 bg-zinc-900/30">
            {FAQS.map((f, i) => (
              <div key={f.q}>
                <button
                  className="flex w-full items-center justify-between gap-4 px-5 py-4 text-left"
                  onClick={() => setOpenFaq(openFaq === i ? null : i)}
                >
                  <span className="text-sm font-medium text-zinc-100">{f.q}</span>
                  <ChevronDown
                    className={`h-4 w-4 shrink-0 text-zinc-500 transition-transform ${
                      openFaq === i ? 'rotate-180' : ''
                    }`}
                  />
                </button>
                {openFaq === i && (
                  <p className="px-5 pb-5 text-sm leading-relaxed text-zinc-400">{f.a}</p>
                )}
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* ================= Final CTA ================= */}
      <section className="py-24">
        <div className="mx-auto max-w-6xl px-4 sm:px-6">
          <div className="relative overflow-hidden rounded-2xl border border-zinc-800 bg-gradient-to-b from-zinc-900/60 to-zinc-950 px-6 py-16 text-center">
            <div className="pointer-events-none absolute -top-24 left-1/2 h-48 w-[500px] -translate-x-1/2 rounded-full bg-pink-500/10 blur-[90px]" />
            <h2 className="relative text-3xl font-semibold tracking-tight text-zinc-50 sm:text-4xl">
              Your next app is one prompt away
            </h2>
            <p className="relative mx-auto mt-4 max-w-xl text-base text-zinc-400">
              Create an account, describe what you want to build, and watch it run in a live preview
              before your coffee gets cold.
            </p>
            <div className="relative mt-8 flex flex-col items-center justify-center gap-3 sm:flex-row">
              <Link
                href={primaryHref}
                className="inline-flex items-center justify-center gap-2 rounded-lg bg-pink-500 px-6 py-3 text-sm font-semibold text-white transition-colors hover:bg-pink-400"
              >
                {isLoggedIn ? 'Open dashboard' : 'Start building free'}
                <ArrowRight className="h-4 w-4" />
              </Link>
              <a
                href="https://github.com/Seemsyt/Tiaga"
                target="_blank"
                rel="noreferrer"
                className="inline-flex items-center justify-center gap-2 rounded-lg border border-zinc-800 px-6 py-3 text-sm font-medium text-zinc-300 transition-colors hover:border-zinc-700 hover:text-zinc-100"
              >
                Use the Tiaga CLI instead
              </a>
            </div>
          </div>
        </div>
      </section>
    </div>
  );
}
