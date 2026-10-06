'use client';

import React, { useEffect, useRef, useState } from 'react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { motion } from 'framer-motion';
import {
  ArrowRight,
  ArrowUp,
  BarChart3,
  Bot,
  ChevronDown,
  Globe,
  LayoutGrid,
  MessageSquare,
  Mic,
  Rocket,
  Terminal,
  User,
  ListTodo,
} from 'lucide-react';
import { apiFetch, checkSession, Project } from '@/lib/api';
import Footer from '@/components/Footer';

const MODELS = [
  { label: 'GLM-5.3 Flash', id: 'z-ai/glm-5.3-flash' },
  { label: 'GPT-4o', id: 'gpt-4o' },
  { label: 'Claude 3.5', id: 'claude-3-5-sonnet-20241022' },
  { label: 'Llama 3.3 70B', id: 'meta-llama/Llama-3.3-70B-Instruct' },
];

const SUGGESTIONS = [
  'A todo app with due dates and progress tracking',
  'A SaaS landing page with pricing and FAQ',
  'An analytics dashboard with charts and KPIs',
  'A developer portfolio with a contact form',
];

type TemplateCategory = 'All' | 'Apps' | 'Dashboards' | 'Landing Pages';

const TEMPLATES: {
  title: string;
  category: Exclude<TemplateCategory, 'All'>;
  prompt: string;
  preview: 'todo' | 'dashboard' | 'landing' | 'chat' | 'portfolio' | 'terminal';
}[] = [
  {
    title: 'Task & Todo App',
    category: 'Apps',
    prompt: 'Build a todo app with tasks, due dates, categories, and a progress tracker',
    preview: 'todo',
  },
  {
    title: 'Analytics Dashboard',
    category: 'Dashboards',
    prompt: 'Build an analytics dashboard with KPI cards, line charts, and a data table',
    preview: 'dashboard',
  },
  {
    title: 'SaaS Landing Page',
    category: 'Landing Pages',
    prompt: 'Build a SaaS landing page with a hero, feature grid, pricing, and FAQ',
    preview: 'landing',
  },
  {
    title: 'Realtime Chat UI',
    category: 'Apps',
    prompt: 'Build a realtime chat interface with channels, threads, and typing indicators',
    preview: 'chat',
  },
  {
    title: 'Developer Portfolio',
    category: 'Landing Pages',
    prompt: 'Build a developer portfolio with projects, skills, and a contact form',
    preview: 'portfolio',
  },
  {
    title: 'Deployment Console',
    category: 'Dashboards',
    prompt: 'Build a deployment console with a build log stream, status badges, and rollback buttons',
    preview: 'terminal',
  },
];

function TemplatePreview({ kind }: { kind: (typeof TEMPLATES)[number]['preview'] }) {
  return (
    <div className="h-36 overflow-hidden rounded-lg border border-zinc-800/80 bg-zinc-950 p-3">
      {kind === 'todo' && (
        <div className="space-y-2">
          <div className="h-2.5 w-24 rounded bg-zinc-700" />
          {[0, 1, 2].map((i) => (
            <div key={i} className="flex items-center gap-2 rounded-md border border-zinc-800 bg-zinc-900/70 px-2.5 py-1.5">
              <span className="h-2.5 w-2.5 rounded-full border border-zinc-600" />
              <span className="h-1.5 flex-1 rounded bg-zinc-800" />
            </div>
          ))}
        </div>
      )}
      {kind === 'dashboard' && (
        <div className="grid h-full grid-cols-3 gap-2">
          <div className="col-span-2 space-y-2">
            <div className="h-10 rounded-md border border-zinc-800 bg-zinc-900/70 p-2">
              <svg viewBox="0 0 100 24" className="h-full w-full" preserveAspectRatio="none">
                <polyline points="0,20 15,14 30,17 45,8 60,11 75,4 100,7" fill="none" stroke="#d4d4d8" strokeWidth="1.5" />
              </svg>
            </div>
            <div className="grid grid-cols-3 gap-2">
              {[0, 1, 2].map((i) => (
                <div key={i} className="h-8 rounded-md border border-zinc-800 bg-zinc-900/70" />
              ))}
            </div>
          </div>
          <div className="space-y-2">
            {[0, 1, 2, 3].map((i) => (
              <div key={i} className="h-6 rounded-md border border-zinc-800 bg-zinc-900/70" />
            ))}
          </div>
        </div>
      )}
      {kind === 'landing' && (
        <div className="flex h-full flex-col items-center justify-center gap-2 text-center">
          <div className="h-3 w-32 rounded bg-zinc-600" />
          <div className="h-2 w-24 rounded bg-zinc-800" />
          <div className="mt-1 h-5 w-16 rounded bg-white" />
        </div>
      )}
      {kind === 'chat' && (
        <div className="flex h-full flex-col justify-end gap-1.5">
          <div className="h-5 w-3/5 rounded-full rounded-bl-sm bg-zinc-800" />
          <div className="ml-auto h-5 w-2/5 rounded-full rounded-br-sm bg-zinc-600" />
          <div className="h-5 w-1/2 rounded-full rounded-bl-sm bg-zinc-800" />
          <div className="mt-1 h-6 rounded-md border border-zinc-800 bg-zinc-900/70" />
        </div>
      )}
      {kind === 'portfolio' && (
        <div className="flex h-full items-center justify-center gap-3">
          <div className="h-12 w-12 rounded-full border border-zinc-700 bg-zinc-800" />
          <div className="space-y-1.5">
            <div className="h-2.5 w-24 rounded bg-zinc-600" />
            <div className="h-1.5 w-32 rounded bg-zinc-800" />
            <div className="h-1.5 w-28 rounded bg-zinc-800" />
          </div>
        </div>
      )}
      {kind === 'terminal' && (
        <div className="space-y-1.5 font-mono text-[10px] leading-relaxed text-zinc-500">
          <p><span className="text-white">$</span> blockhost deploy</p>
          <p className="text-zinc-400">✓ build passed</p>
          <p className="text-zinc-400">✓ container pushed</p>
          <p className="text-white">live → my-app.blockhost.io</p>
        </div>
      )}
    </div>
  );
}

const CATEGORY_ICONS: Record<string, React.ReactNode> = {
  All: <LayoutGrid className="h-3.5 w-3.5" />,
  Apps: <ListTodo className="h-3.5 w-3.5" />,
  Dashboards: <BarChart3 className="h-3.5 w-3.5" />,
  'Landing Pages': <Globe className="h-3.5 w-3.5" />,
};

export default function StudioLanding() {
  const router = useRouter();
  const [prompt, setPrompt] = useState('');
  const [isLoggedIn, setIsLoggedIn] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [modelIdx, setModelIdx] = useState(0);
  const [category, setCategory] = useState<TemplateCategory>('All');
  const textareaRef = useRef<HTMLTextAreaElement>(null);
  const userInit = useRef(false);

  useEffect(() => {
    checkSession().then(setIsLoggedIn);
    if (!userInit.current) {
      userInit.current = true;
      // Reflect the user's saved model in the chip, if any
      const saved = localStorage.getItem('llm_model');
      const idx = MODELS.findIndex((m) => m.id === saved);
      if (idx >= 0) setModelIdx(idx);
    }
  }, []);

  const autosize = () => {
    const el = textareaRef.current;
    if (!el) return;
    el.style.height = 'auto';
    el.style.height = `${Math.min(el.scrollHeight, 180)}px`;
  };

  const cycleModel = () => {
    const next = (modelIdx + 1) % MODELS.length;
    setModelIdx(next);
    localStorage.setItem('llm_model', MODELS[next].id);
  };

  const submitPrompt = async () => {
    const text = prompt.trim();
    if (!text || submitting) return;
    sessionStorage.setItem('studio_draft_prompt', text);
    if (!isLoggedIn) {
      router.push('/login');
      return;
    }
    setSubmitting(true);
    try {
      const name = text.split(/[.!?\n]/)[0].slice(0, 60) || 'New project';
      const proj = await apiFetch<Project>('/api/projects/', {
        method: 'POST',
        body: JSON.stringify({ name, description: text.slice(0, 300) }),
      });
      if (proj?.id) {
        router.push(`/editor/${proj.id}`);
        return;
      }
      router.push('/dashboard');
    } catch {
      router.push('/dashboard');
    } finally {
      setSubmitting(false);
    }
  };

  const fillFromTemplate = (t: (typeof TEMPLATES)[number]) => {
    setPrompt(t.prompt);
    requestAnimationFrame(() => {
      textareaRef.current?.focus();
      autosize();
      window.scrollTo({ top: 0, behavior: 'smooth' });
    });
  };

  const visibleTemplates = category === 'All' ? TEMPLATES : TEMPLATES.filter((t) => t.category === category);

  return (
    <div className="min-h-screen bg-zinc-950 text-zinc-100">
      {/* ============ Prompt-first hero ============ */}
      <section className="relative mx-auto max-w-3xl px-4 pb-8 pt-16 text-center sm:pt-24">
        <motion.div
          initial={{ opacity: 0, y: 14 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.5 }}
        >
          <Link
            href="/pricing"
            className="group inline-flex items-center gap-2 rounded-full border border-zinc-800 bg-zinc-900/60 px-3.5 py-1.5 text-xs text-zinc-300 transition-colors hover:border-zinc-600"
          >
            One account for the whole platform
            <ArrowRight className="h-3 w-3 text-zinc-500 transition-transform group-hover:translate-x-0.5" />
          </Link>

          <h1 className="mt-7 text-4xl font-semibold tracking-tight text-zinc-50 sm:text-5xl">
            What do you want to create?
          </h1>
        </motion.div>

        {/* Prompt box */}
        <motion.div
          initial={{ opacity: 0, y: 14 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.5, delay: 0.1 }}
          className="mt-9"
        >
          <div className="rounded-2xl border border-zinc-800 bg-zinc-900/60 shadow-2xl shadow-black/40 transition-colors focus-within:border-zinc-600">
            <textarea
              ref={textareaRef}
              value={prompt}
              onChange={(e) => {
                setPrompt(e.target.value);
                autosize();
              }}
              onKeyDown={(e) => {
                if (e.key === 'Enter' && !e.shiftKey) {
                  e.preventDefault();
                  submitPrompt();
                }
              }}
              rows={2}
              placeholder="Ask Blockhost Studio to build..."
              className="max-h-44 w-full resize-none bg-transparent px-4 pt-4 text-[15px] text-zinc-100 placeholder-zinc-600 outline-none"
            />
            <div className="flex items-center justify-between px-3 pb-3 pt-1">
              <button
                onClick={cycleModel}
                className="flex items-center gap-1.5 rounded-lg px-2.5 py-1.5 text-xs text-zinc-400 transition-colors hover:bg-zinc-800 hover:text-zinc-200"
                title="Cycle model"
              >
                <Bot className="h-3.5 w-3.5" />
                {MODELS[modelIdx].label}
                <ChevronDown className="h-3 w-3" />
              </button>
              <div className="flex items-center gap-1.5">
                <button
                  className="rounded-lg p-2 text-zinc-500 transition-colors hover:bg-zinc-800 hover:text-zinc-300"
                  title="Voice input (coming soon)"
                >
                  <Mic className="h-4 w-4" />
                </button>
                <button
                  onClick={submitPrompt}
                  disabled={!prompt.trim() || submitting}
                  className="rounded-lg bg-white p-2 text-black transition-all hover:bg-zinc-200 disabled:cursor-not-allowed disabled:bg-zinc-800 disabled:text-zinc-600"
                  title="Build it"
                >
                  <ArrowUp className={`h-4 w-4 ${submitting ? 'animate-pulse' : ''}`} />
                </button>
              </div>
            </div>
          </div>

          {/* Suggestion chips */}
          <div className="mt-4 flex flex-wrap items-center justify-center gap-2">
            {SUGGESTIONS.map((s) => (
              <button
                key={s}
                onClick={() => {
                  setPrompt(s);
                  requestAnimationFrame(() => {
                    textareaRef.current?.focus();
                    autosize();
                  });
                }}
                className="rounded-full border border-zinc-800 bg-zinc-900/50 px-3.5 py-1.5 text-xs text-zinc-400 transition-colors hover:border-zinc-600 hover:text-zinc-200"
              >
                {s.length > 34 ? `${s.slice(0, 34)}…` : s}
              </button>
            ))}
          </div>

          {submitting && (
            <p className="mt-4 font-mono text-xs text-zinc-500">Provisioning sandbox…</p>
          )}
        </motion.div>
      </section>

      {/* ============ Templates ============ */}
      <section id="templates" className="mx-auto max-w-6xl px-4 pb-20 pt-10 sm:px-6">
        <div className="mb-6 flex flex-wrap items-center justify-between gap-3">
          <h2 className="text-lg font-semibold tracking-tight text-zinc-100">
            Start with a template
          </h2>
          <div className="flex flex-wrap items-center gap-2">
            {(['All', 'Apps', 'Dashboards', 'Landing Pages'] as TemplateCategory[]).map((c) => (
              <button
                key={c}
                onClick={() => setCategory(c)}
                className={`flex items-center gap-1.5 rounded-lg border px-3 py-1.5 text-xs transition-colors ${
                  category === c
                    ? 'border-zinc-600 bg-zinc-800 text-zinc-100'
                    : 'border-zinc-800 bg-zinc-900/40 text-zinc-400 hover:border-zinc-700 hover:text-zinc-200'
                }`}
              >
                {CATEGORY_ICONS[c]}
                {c}
              </button>
            ))}
          </div>
        </div>

        <div className="grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-3">
          {visibleTemplates.map((t) => (
            <motion.button
              key={t.title}
              onClick={() => fillFromTemplate(t)}
              whileHover={{ y: -3 }}
              transition={{ type: 'spring', stiffness: 320, damping: 24 }}
              className="group rounded-xl border border-zinc-800 bg-zinc-900/30 p-3 text-left transition-colors hover:border-zinc-600"
            >
              <TemplatePreview kind={t.preview} />
              <div className="flex items-center justify-between px-1 pb-1 pt-3">
                <span className="text-sm font-medium text-zinc-200 group-hover:text-white">
                  {t.title}
                </span>
                <span className="rounded-full border border-zinc-800 px-2 py-0.5 text-[10px] text-zinc-500">
                  {t.category}
                </span>
              </div>
            </motion.button>
          ))}
        </div>
      </section>

      {/* ============ How it works (compact) ============ */}
      <section className="dot-rule mx-auto max-w-6xl px-4 py-16 sm:px-6">
        <div className="grid grid-cols-1 gap-8 sm:grid-cols-3">
          {[
            { icon: MessageSquare, title: 'Describe it', body: 'Type what you want — a full app, a page, or a fix. Plain English.' },
            { icon: Rocket, title: 'Watch it build', body: 'The agent writes real files, verifies the build, and streams every step.' },
            { icon: Globe, title: 'Publish it', body: 'One click ships your project to Blockhost with SSL and a custom domain.' },
          ].map((s) => (
            <div key={s.title} className="flex gap-4">
              <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg border border-zinc-800 bg-zinc-900 text-zinc-200">
                <s.icon className="h-4 w-4" />
              </span>
              <div>
                <h3 className="text-sm font-semibold text-zinc-100">{s.title}</h3>
                <p className="mt-1 text-sm leading-relaxed text-zinc-500">{s.body}</p>
              </div>
            </div>
          ))}
        </div>
      </section>

      {/* ============ CTA strip ============ */}
      <section className="mx-auto max-w-6xl px-4 pb-24 sm:px-6">
        <div className="relative overflow-hidden rounded-2xl border border-zinc-800 bg-gradient-to-b from-zinc-900/60 to-zinc-950 px-6 py-12 text-center">
          <div className="pointer-events-none absolute -top-20 left-1/2 h-40 w-[480px] -translate-x-1/2 rounded-full bg-white/[0.06] blur-[100px]" />
          <div className="relative">
            <User className="mx-auto h-5 w-5 text-zinc-400" />
            <h2 className="mt-4 text-2xl font-semibold tracking-tight text-zinc-50">
              {isLoggedIn ? 'Your next build is one prompt away' : 'Create an account to start building'}
            </h2>
            <p className="mx-auto mt-2 max-w-md text-sm text-zinc-400">
              Free with your own API key. Blockcoins included on paid plans — shared across the platform.
            </p>
            <div className="mt-6 flex flex-col items-center justify-center gap-3 sm:flex-row">
              <button
                onClick={() => (isLoggedIn ? textareaRef.current?.focus() : router.push('/register'))}
                className="cta-glow inline-flex items-center gap-2 rounded-lg bg-white px-5 py-2.5 text-sm font-semibold text-black transition-colors hover:bg-zinc-200"
              >
                <Terminal className="h-4 w-4" />
                {isLoggedIn ? 'Jump back to the prompt' : 'Create free account'}
              </button>
              <button
                onClick={() => router.push('/pricing')}
                className="inline-flex items-center gap-2 rounded-lg border border-zinc-800 px-5 py-2.5 text-sm font-medium text-zinc-200 transition-colors hover:border-zinc-600"
              >
                View pricing
                <ArrowRight className="h-3.5 w-3.5" />
              </button>
            </div>
          </div>
        </div>
      </section>

      <Footer />
    </div>
  );
}
