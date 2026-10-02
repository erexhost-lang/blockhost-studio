'use client';

import React from 'react';
import Link from 'next/link';
import { 
  Zap, 
  Play, 
  RotateCw, 
  Rocket, 
  GitBranch, 
  Settings, 
  History, 
  Save, 
  Eye, 
  Code, 
  Terminal, 
  Database,
  ArrowLeft,
  ChevronDown
} from 'lucide-react';
import { Project } from '@/lib/api';

interface TopBarProps {
  project: Project | null;
  activeTab: 'preview' | 'code' | 'logs' | 'database';
  setActiveTab: (tab: 'preview' | 'code' | 'logs' | 'database') => void;
  onRestartSandbox: () => void;
  onSaveCurrentFile?: () => void;
  onOpenSettings: () => void;
  onOpenCheckpoints: () => void;
  onOpenDeploy: () => void;
  onOpenGitHub: () => void;
  isRestarting?: boolean;
}

export default function EditorTopBar({
  project,
  activeTab,
  setActiveTab,
  onRestartSandbox,
  onSaveCurrentFile,
  onOpenSettings,
  onOpenCheckpoints,
  onOpenDeploy,
  onOpenGitHub,
  isRestarting,
}: TopBarProps) {
  const isOnline = !!project?.sandbox_port;

  return (
    <header className="h-14 bg-zinc-950 border-b border-zinc-800/80 px-4 flex items-center justify-between gap-4 select-none shrink-0 z-20">
      {/* Left: Brand & Project Name */}
      <div className="flex items-center gap-3">
        <Link
          href="/dashboard"
          title="Back to Dashboard"
          className="p-1.5 rounded-lg text-zinc-400 hover:text-white hover:bg-zinc-800 transition-colors"
        >
          <ArrowLeft className="w-4 h-4" />
        </Link>

        <div className="flex items-center gap-2">
          <div className="w-7 h-7 rounded-lg bg-gradient-to-br from-pink-500 to-rose-600 flex items-center justify-center text-white shadow-sm">
            <Zap className="w-3.5 h-3.5 fill-current" />
          </div>
          <span className="font-extrabold text-sm tracking-tight text-white hidden sm:inline">
            Blockhost Studio
          </span>
        </div>

        <div className="h-4 w-[1px] bg-zinc-800 hidden sm:block" />

        <div className="flex items-center gap-2">
          <span className="text-sm font-semibold text-zinc-200 max-w-[160px] sm:max-w-[220px] truncate">
            {project?.name || 'Loading project...'}
          </span>
          <span
            className={`inline-flex items-center gap-1.5 px-2 py-0.5 rounded-full text-[10px] font-mono font-medium border ${
              isOnline
                ? 'bg-emerald-500/10 text-emerald-400 border-emerald-500/30'
                : 'bg-zinc-800 text-zinc-400 border-zinc-700'
            }`}
          >
            <span
              className={`w-1.5 h-1.5 rounded-full ${
                isOnline ? 'bg-emerald-400 animate-pulse' : 'bg-zinc-500'
              }`}
            />
            <span>{isOnline ? `:${project?.sandbox_port}` : 'Offline'}</span>
          </span>
        </div>
      </div>

      {/* Center: Workspace Tabs */}
      <div className="flex items-center p-1 rounded-xl bg-zinc-900 border border-zinc-800/80">
        <button
          onClick={() => setActiveTab('preview')}
          className={`flex items-center gap-1.5 px-3 py-1 rounded-lg text-xs font-medium transition-all ${
            activeTab === 'preview'
              ? 'bg-zinc-800 text-white shadow-sm'
              : 'text-zinc-400 hover:text-zinc-200 hover:bg-zinc-800/50'
          }`}
        >
          <Eye className="w-3.5 h-3.5" />
          <span>Preview</span>
        </button>
        <button
          onClick={() => setActiveTab('code')}
          className={`flex items-center gap-1.5 px-3 py-1 rounded-lg text-xs font-medium transition-all ${
            activeTab === 'code'
              ? 'bg-zinc-800 text-white shadow-sm'
              : 'text-zinc-400 hover:text-zinc-200 hover:bg-zinc-800/50'
          }`}
        >
          <Code className="w-3.5 h-3.5" />
          <span>Code</span>
        </button>
        <button
          onClick={() => setActiveTab('logs')}
          className={`flex items-center gap-1.5 px-3 py-1 rounded-lg text-xs font-medium transition-all ${
            activeTab === 'logs'
              ? 'bg-zinc-800 text-white shadow-sm'
              : 'text-zinc-400 hover:text-zinc-200 hover:bg-zinc-800/50'
          }`}
        >
          <Terminal className="w-3.5 h-3.5" />
          <span>Logs</span>
        </button>
        <button
          onClick={() => setActiveTab('database')}
          className={`flex items-center gap-1.5 px-3 py-1 rounded-lg text-xs font-medium transition-all ${
            activeTab === 'database'
              ? 'bg-zinc-800 text-white shadow-sm'
              : 'text-zinc-400 hover:text-zinc-200 hover:bg-zinc-800/50'
          }`}
        >
          <Database className="w-3.5 h-3.5" />
          <span>Data Studio</span>
        </button>
      </div>

      {/* Right: Quick Action Controls */}
      <div className="flex items-center gap-2">
        {/* Restart Sandbox */}
        <button
          onClick={onRestartSandbox}
          disabled={isRestarting}
          title="Restart Sandbox Container"
          className="p-2 rounded-xl bg-zinc-900 hover:bg-zinc-800 text-zinc-300 border border-zinc-800 text-xs transition-colors disabled:opacity-50"
        >
          <RotateCw className={`w-3.5 h-3.5 ${isRestarting ? 'animate-spin text-pink-400' : ''}`} />
        </button>

        {/* Checkpoints History */}
        <button
          onClick={onOpenCheckpoints}
          title="Project Version Checkpoints"
          className="p-2 rounded-xl bg-zinc-900 hover:bg-zinc-800 text-zinc-300 border border-zinc-800 text-xs transition-colors"
        >
          <History className="w-3.5 h-3.5" />
        </button>

        {/* LLM Settings */}
        <button
          onClick={onOpenSettings}
          title="LLM & Provider Settings"
          className="p-2 rounded-xl bg-zinc-900 hover:bg-zinc-800 text-zinc-300 border border-zinc-800 text-xs transition-colors"
        >
          <Settings className="w-3.5 h-3.5" />
        </button>

        {/* GitHub Push */}
        <button
          onClick={onOpenGitHub}
          className="hidden sm:inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-zinc-900 hover:bg-zinc-800 text-zinc-200 border border-zinc-800 text-xs font-semibold transition-colors"
        >
          <GitBranch className="w-3.5 h-3.5" />
          <span>GitHub</span>
        </button>

        {/* Deploy to Blockhost */}
        <button
          onClick={onOpenDeploy}
          className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-xl bg-gradient-to-r from-pink-500 to-rose-600 hover:from-pink-400 hover:to-rose-500 text-white text-xs font-bold shadow-md shadow-pink-500/20 transition-all hover:scale-[1.02] active:scale-95"
        >
          <Rocket className="w-3.5 h-3.5" />
          <span>Deploy</span>
        </button>
      </div>
    </header>
  );
}
