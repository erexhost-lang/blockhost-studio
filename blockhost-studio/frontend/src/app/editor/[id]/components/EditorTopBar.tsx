'use client';

import React, { useState } from 'react';
import Link from 'next/link';
import {
  Check,
  Copy,
  Eye,
  GitBranch,
  Globe,
  History,
  PanelLeftClose,
  PanelLeftOpen,
  RotateCw,
  Settings,
  Terminal,
  Code,
  Database,
  ArrowLeft,
} from 'lucide-react';
import { Project } from '@/lib/api';

interface TopBarProps {
  project: Project | null;
  activeTab: 'preview' | 'code' | 'logs' | 'database';
  setActiveTab: (tab: 'preview' | 'code' | 'logs' | 'database') => void;
  onRestartSandbox: () => void;
  onOpenSettings: () => void;
  onOpenCheckpoints: () => void;
  onOpenDeploy: () => void;
  onOpenGitHub: () => void;
  onInvite: () => void;
  inviteCopied: boolean;
  isRestarting?: boolean;
  sidebarOpen: boolean;
  onToggleSidebar: () => void;
}

export default function EditorTopBar({
  project,
  activeTab,
  setActiveTab,
  onRestartSandbox,
  onOpenSettings,
  onOpenCheckpoints,
  onOpenDeploy,
  onOpenGitHub,
  onInvite,
  inviteCopied,
  isRestarting,
  sidebarOpen,
  onToggleSidebar,
}: TopBarProps) {
  const isOnline = !!project?.sandbox_port;
  const [menuOpen, setMenuOpen] = useState(false);

  return (
    <header className="relative z-30 flex h-14 shrink-0 select-none items-center justify-between gap-3 border-b border-zinc-800/80 bg-zinc-950 px-3">
      {/* Left: sidebar toggle, brand, project */}
      <div className="flex min-w-0 items-center gap-2.5">
        <button
          onClick={onToggleSidebar}
          title={sidebarOpen ? 'Hide sidebar' : 'Show sidebar'}
          className={`rounded-lg border p-2 transition-colors ${
            sidebarOpen
              ? 'border-zinc-800 bg-zinc-900 text-zinc-300 hover:bg-zinc-800 hover:text-white'
              : 'cta-glow border-white bg-white text-black hover:bg-zinc-200'
          }`}
        >
          {sidebarOpen ? (
            <PanelLeftClose className="h-4 w-4" />
          ) : (
            <PanelLeftOpen className="h-4 w-4" />
          )}
        </button>

        <Link
          href="/dashboard"
          title="Back to Dashboard"
          className="hidden rounded-lg p-2 text-zinc-400 transition-colors hover:bg-zinc-800 hover:text-white sm:block"
        >
          <ArrowLeft className="h-4 w-4" />
        </Link>

        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img
          src="/leaf-logo.svg"
          alt=""
          className="hidden h-5 w-5 object-contain brightness-125 sm:block"
          draggable={false}
        />
        <span className="hidden text-sm font-semibold tracking-tight text-white lg:inline">
          Blockhost Studio
        </span>

        <div className="hidden h-4 w-px bg-zinc-800 sm:block" />

        <div className="flex min-w-0 items-center gap-2">
          <span className="max-w-[140px] truncate text-sm font-semibold text-zinc-200 sm:max-w-[220px]">
            {project?.name || 'Loading...'}
          </span>
          <span
            className={`inline-flex items-center gap-1.5 rounded-full border px-2 py-0.5 font-mono text-[10px] ${
              isOnline
                ? 'border-zinc-700 bg-zinc-800/80 text-zinc-300'
                : 'border-zinc-800 bg-zinc-900 text-zinc-500'
            }`}
          >
            <span
              className={`h-1.5 w-1.5 rounded-full ${
                isOnline ? 'animate-pulse bg-white' : 'bg-zinc-600'
              }`}
            />
            <span>{isOnline ? `:${project?.sandbox_port}` : 'Offline'}</span>
          </span>
        </div>
      </div>

      {/* Center: Workspace Tabs */}
      <div className="flex items-center rounded-xl border border-zinc-800/80 bg-zinc-900 p-1">
        <button
          onClick={() => setActiveTab('preview')}
          className={`flex items-center gap-1.5 rounded-lg px-2.5 py-1 text-xs font-medium transition-all sm:px-3 ${
            activeTab === 'preview'
              ? 'bg-zinc-800 text-white'
              : 'text-zinc-400 hover:bg-zinc-800/50 hover:text-zinc-200'
          }`}
        >
          <Eye className="h-3.5 w-3.5" />
          <span className="hidden sm:inline">Preview</span>
        </button>
        <button
          onClick={() => setActiveTab('code')}
          className={`flex items-center gap-1.5 rounded-lg px-2.5 py-1 text-xs font-medium transition-all sm:px-3 ${
            activeTab === 'code'
              ? 'bg-zinc-800 text-white'
              : 'text-zinc-400 hover:bg-zinc-800/50 hover:text-zinc-200'
          }`}
        >
          <Code className="h-3.5 w-3.5" />
          <span className="hidden sm:inline">Code</span>
        </button>
        <button
          onClick={() => setActiveTab('logs')}
          className={`flex items-center gap-1.5 rounded-lg px-2.5 py-1 text-xs font-medium transition-all sm:px-3 ${
            activeTab === 'logs'
              ? 'bg-zinc-800 text-white'
              : 'text-zinc-400 hover:bg-zinc-800/50 hover:text-zinc-200'
          }`}
        >
          <Terminal className="h-3.5 w-3.5" />
          <span className="hidden sm:inline">Logs</span>
        </button>
        <button
          onClick={() => setActiveTab('database')}
          className={`flex items-center gap-1.5 rounded-lg px-2.5 py-1 text-xs font-medium transition-all sm:px-3 ${
            activeTab === 'database'
              ? 'bg-zinc-800 text-white'
              : 'text-zinc-400 hover:bg-zinc-800/50 hover:text-zinc-200'
          }`}
        >
          <Database className="h-3.5 w-3.5" />
          <span className="hidden sm:inline">Data Studio</span>
        </button>
      </div>

      {/* Right: overflow menu, invite, publish */}
      <div className="flex items-center gap-2">
        {/* Overflow menu */}
        <div className="relative">
          <button
            onClick={() => setMenuOpen((v) => !v)}
            title="More actions"
            className="rounded-lg border border-zinc-800 bg-zinc-900 px-2.5 py-2 text-zinc-300 transition-colors hover:bg-zinc-800 hover:text-white"
          >
            <span className="flex gap-0.5">
              <span className="h-1 w-1 rounded-full bg-current" />
              <span className="h-1 w-1 rounded-full bg-current" />
              <span className="h-1 w-1 rounded-full bg-current" />
            </span>
          </button>
          {menuOpen && (
            <>
              <div className="fixed inset-0 z-40" onClick={() => setMenuOpen(false)} />
              <div className="absolute right-0 top-full z-50 mt-1.5 w-52 overflow-hidden rounded-xl border border-zinc-800 bg-zinc-950 py-1 shadow-2xl shadow-black/60">
                <button
                  onClick={() => {
                    setMenuOpen(false);
                    onRestartSandbox();
                  }}
                  disabled={isRestarting}
                  className="flex w-full items-center gap-2.5 px-3.5 py-2.5 text-sm text-zinc-300 transition-colors hover:bg-zinc-900 hover:text-white disabled:opacity-50"
                >
                  <RotateCw className={`h-4 w-4 ${isRestarting ? 'animate-spin' : ''}`} />
                  Restart sandbox
                </button>
                <button
                  onClick={() => {
                    setMenuOpen(false);
                    onOpenCheckpoints();
                  }}
                  className="flex w-full items-center gap-2.5 px-3.5 py-2.5 text-sm text-zinc-300 transition-colors hover:bg-zinc-900 hover:text-white"
                >
                  <History className="h-4 w-4" />
                  Version checkpoints
                </button>
                <button
                  onClick={() => {
                    setMenuOpen(false);
                    onOpenSettings();
                  }}
                  className="flex w-full items-center gap-2.5 px-3.5 py-2.5 text-sm text-zinc-300 transition-colors hover:bg-zinc-900 hover:text-white"
                >
                  <Settings className="h-4 w-4" />
                  LLM settings
                </button>
                <div className="my-1 border-t border-zinc-800/80" />
                <button
                  onClick={() => {
                    setMenuOpen(false);
                    onOpenGitHub();
                  }}
                  className="flex w-full items-center gap-2.5 px-3.5 py-2.5 text-sm text-zinc-300 transition-colors hover:bg-zinc-900 hover:text-white"
                >
                  <GitBranch className="h-4 w-4" />
                  Push to GitHub
                </button>
              </div>
            </>
          )}
        </div>

        {/* Invite / copy link */}
        <button
          onClick={onInvite}
          title="Copy a link to this chat"
          className="hidden items-center gap-1.5 rounded-lg border border-zinc-800 bg-zinc-900 px-3 py-2 text-xs font-semibold text-zinc-200 transition-colors hover:bg-zinc-800 hover:text-white sm:inline-flex"
        >
          {inviteCopied ? <Check className="h-3.5 w-3.5" /> : <Copy className="h-3.5 w-3.5" />}
          {inviteCopied ? 'Copied' : 'Invite'}
        </button>

        {/* Publish */}
        <button
          onClick={onOpenDeploy}
          className="cta-glow inline-flex items-center gap-1.5 rounded-lg bg-white px-3.5 py-2 text-xs font-bold text-black transition-colors hover:bg-zinc-200"
        >
          <Globe className="h-3.5 w-3.5" />
          Publish
        </button>
      </div>
    </header>
  );
}
