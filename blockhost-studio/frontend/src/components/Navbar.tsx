'use client';

import React, { useEffect, useState } from 'react';
import Link from 'next/link';
import { usePathname, useRouter } from 'next/navigation';
import { checkSession, logout } from '@/lib/api';
import { LayoutDashboard, LogOut, Menu, X } from 'lucide-react';

const NAV_LINKS: { href: string; label: string; external?: boolean }[] = [
  { href: '#templates', label: 'Templates' },
  { href: '/pricing', label: 'Pricing' },
  { href: 'https://github.com/Seemsyt/Tiaga', label: 'CLI', external: true },
];

export default function Navbar() {
  const pathname = usePathname();
  const router = useRouter();
  const [isLoggedIn, setIsLoggedIn] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);

  useEffect(() => {
    checkSession().then(setIsLoggedIn);
    setMobileOpen(false);
  }, [pathname]);

  // Hide Navbar completely when on the full-screen IDE editor pages
  if (pathname.startsWith('/editor')) {
    return null;
  }

  const handleSignOut = async () => {
    await logout();
    setIsLoggedIn(false);
    router.push('/login');
  };

  return (
    <nav className="sticky top-0 z-50 border-b border-zinc-800/60 bg-zinc-950/85 backdrop-blur-xl">
      <div className="mx-auto flex h-14 max-w-6xl items-center justify-between px-4 sm:px-6">
        {/* Logo */}
        <Link href="/" className="flex items-center gap-2.5">
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img
            src="/leaf-logo.svg"
            alt=""
            className="h-6 w-6 object-contain brightness-125"
            draggable={false}
          />
          <span className="text-[15px] font-semibold tracking-tight text-zinc-100">
            Blockhost Studio
          </span>
        </Link>

        {/* Desktop links */}
        <div className="hidden items-center gap-1 md:flex">
          {NAV_LINKS.map((link) =>
            link.external ? (
              <a
                key={link.href}
                href={link.href}
                target="_blank"
                rel="noreferrer"
                className="rounded-md px-3 py-1.5 text-sm text-zinc-400 transition-colors hover:text-zinc-100"
              >
                {link.label}
              </a>
            ) : (
              <Link
                key={link.href}
                href={link.href}
                className="rounded-md px-3 py-1.5 text-sm text-zinc-400 transition-colors hover:text-zinc-100"
              >
                {link.label}
              </Link>
            )
          )}
        </div>

        {/* Auth actions */}
        <div className="hidden items-center gap-2 md:flex">
          {isLoggedIn ? (
            <>
              <Link
                href="/dashboard"
                className="flex items-center gap-1.5 rounded-md px-3 py-1.5 text-sm text-zinc-300 transition-colors hover:bg-zinc-900 hover:text-zinc-100"
              >
                <LayoutDashboard className="h-4 w-4" />
                Dashboard
              </Link>
              <button
                onClick={handleSignOut}
                title="Sign out"
                className="flex items-center gap-1.5 rounded-md px-2.5 py-1.5 text-sm text-zinc-500 transition-colors hover:bg-zinc-900 hover:text-zinc-300"
              >
                <LogOut className="h-4 w-4" />
              </button>
            </>
          ) : (
            <>
              <Link
                href="/login"
                className="rounded-md px-3 py-1.5 text-sm text-zinc-300 transition-colors hover:text-zinc-100"
              >
                Log In
              </Link>
              <Link
                href="/register"
                className="cta-glow rounded-md bg-white px-3.5 py-1.5 text-sm font-medium text-black transition-colors hover:bg-zinc-200"
              >
                Sign Up
              </Link>
            </>
          )}
        </div>

        {/* Mobile toggle */}
        <button
          className="rounded-md p-1.5 text-zinc-400 hover:text-zinc-100 md:hidden"
          onClick={() => setMobileOpen((v) => !v)}
          aria-label="Toggle menu"
        >
          {mobileOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
        </button>
      </div>

      {/* Mobile menu */}
      {mobileOpen && (
        <div className="border-t border-zinc-800/60 bg-zinc-950 px-4 py-3 md:hidden">
          <div className="flex flex-col gap-1">
            {NAV_LINKS.map((link) =>
              link.external ? (
                <a
                  key={link.href}
                  href={link.href}
                  target="_blank"
                  rel="noreferrer"
                  className="rounded-md px-3 py-2 text-sm text-zinc-300 hover:bg-zinc-900"
                >
                  {link.label}
                </a>
              ) : (
                <Link
                  key={link.href}
                  href={link.href}
                  className="rounded-md px-3 py-2 text-sm text-zinc-300 hover:bg-zinc-900"
                >
                  {link.label}
                </Link>
              )
            )}
            {isLoggedIn ? (
              <Link href="/dashboard" className="rounded-md px-3 py-2 text-sm text-zinc-300 hover:bg-zinc-900">
                Dashboard
              </Link>
            ) : (
              <>
                <Link href="/login" className="rounded-md px-3 py-2 text-sm text-zinc-300 hover:bg-zinc-900">
                  Log In
                </Link>
                <Link href="/register" className="rounded-md px-3 py-2 text-sm font-medium text-white hover:bg-zinc-900">
                  Sign Up
                </Link>
              </>
            )}
          </div>
        </div>
      )}
    </nav>
  );
}
