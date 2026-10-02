'use client';

import Link from 'next/link';
import { usePathname } from 'next/navigation';
import { Zap } from 'lucide-react';

const COLUMNS: { title: string; links: { label: string; href: string; external?: boolean }[] }[] = [
  {
    title: 'Product',
    links: [
      { label: 'Features', href: '/#features' },
      { label: 'How it works', href: '/#how-it-works' },
      { label: 'Pricing', href: '/pricing' },
      { label: 'FAQ', href: '/#faq' },
    ],
  },
  {
    title: 'Resources',
    links: [
      { label: 'Tiaga CLI (GitHub)', href: 'https://github.com/Seemsyt/Tiaga', external: true },
      { label: 'Blockhost PaaS', href: '/#deploy' },
      { label: 'Sign in', href: '/login' },
      { label: 'Create account', href: '/register' },
    ],
  },
  {
    title: 'Platform',
    links: [
      { label: 'Sandbox isolation', href: '/#engineering' },
      { label: 'Data Studio', href: '/#features' },
      { label: 'Deployments', href: '/#deploy' },
    ],
  },
];

export default function Footer() {
  const pathname = usePathname();
  // Hide on the full-screen IDE editor pages
  if (pathname.startsWith('/editor')) {
    return null;
  }
  return (
    <footer className="border-t border-zinc-800/60 bg-zinc-950">
      <div className="mx-auto max-w-6xl px-4 py-14 sm:px-6">
        <div className="grid grid-cols-2 gap-10 md:grid-cols-5">
          {/* Brand */}
          <div className="col-span-2">
            <Link href="/" className="flex items-center gap-2.5">
              <span className="flex h-7 w-7 items-center justify-center rounded-md bg-pink-500 text-white">
                <Zap className="h-4 w-4 fill-current" />
              </span>
              <span className="text-[15px] font-semibold tracking-tight text-zinc-100">Trivia</span>
            </Link>
            <p className="mt-4 max-w-xs text-sm leading-relaxed text-zinc-500">
              The full-stack AI app builder. Describe what you want, watch it build in an isolated
              sandbox, and ship it to production in one click.
            </p>
          </div>

          {COLUMNS.map((col) => (
            <div key={col.title}>
              <h4 className="text-xs font-semibold uppercase tracking-wider text-zinc-500">
                {col.title}
              </h4>
              <ul className="mt-4 space-y-2.5">
                {col.links.map((link) => (
                  <li key={link.label}>
                    {link.external ? (
                      <a
                        href={link.href}
                        target="_blank"
                        rel="noreferrer"
                        className="text-sm text-zinc-400 transition-colors hover:text-zinc-100"
                      >
                        {link.label}
                      </a>
                    ) : (
                      <Link
                        href={link.href}
                        className="text-sm text-zinc-400 transition-colors hover:text-zinc-100"
                      >
                        {link.label}
                      </Link>
                    )}
                  </li>
                ))}
              </ul>
            </div>
          ))}
        </div>

        <div className="mt-12 flex flex-col items-start justify-between gap-3 border-t border-zinc-800/60 pt-6 sm:flex-row sm:items-center">
          <p className="text-xs text-zinc-600">
            © {new Date().getFullYear()} Trivia Platform. All rights reserved.
          </p>
          <p className="text-xs text-zinc-600">
            Built with Next.js, FastAPI, and Docker sandboxes.
          </p>
        </div>
      </div>
    </footer>
  );
}
