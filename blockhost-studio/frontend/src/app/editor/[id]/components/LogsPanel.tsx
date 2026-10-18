'use client';

import React, { useState, useEffect, useRef } from 'react';
import { RotateCw, Terminal, Loader2 } from 'lucide-react';
import { apiFetch } from '@/lib/api';

interface LogsPanelProps {
  projectId: string;
}

export default function LogsPanel({ projectId }: LogsPanelProps) {
  const [logs, setLogs] = useState<string>('');
  const [loading, setLoading] = useState(true);
  const scrollRef = useRef<HTMLDivElement>(null);

  const fetchLogs = async () => {
    setLoading(true);
    try {
      const data = await apiFetch<{ logs: string | string[]; lines?: string[] }>(`/api/projects/${projectId}/logs`);
      const resolvedLogs = Array.isArray(data?.logs) ? data.logs.join('\n') : data?.logs;
      setLogs(resolvedLogs || 'No server output yet.');
    } catch (e) {
      setLogs('Failed to fetch server output.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchLogs();
  }, [projectId]);

  useEffect(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
    }
  }, [logs]);

  return (
    <div className="flex flex-col h-full bg-[#0c0e14] font-mono overflow-hidden">
      {/* Top Bar */}
      <div className="h-10 px-4 border-b border-zinc-800/80 flex items-center justify-between bg-zinc-950 shrink-0">
        <div className="flex items-center gap-2">
          <Terminal className="w-4 h-4 text-emerald-400" />
          <span className="text-xs text-zinc-300 font-bold">Server Output (uvicorn)</span>
          <span className="w-1.5 h-1.5 rounded-full bg-emerald-400 animate-pulse ml-1" />
        </div>

        <button
          onClick={fetchLogs}
          disabled={loading}
          className="flex items-center gap-1.5 px-2.5 py-1 rounded-lg bg-zinc-900 hover:bg-zinc-800 text-zinc-300 text-xs border border-zinc-800 transition-colors disabled:opacity-50"
        >
          <RotateCw className={`w-3 h-3 ${loading ? 'animate-spin' : ''}`} />
          <span>Refresh</span>
        </button>
      </div>

      {/* Terminal Viewport */}
      <div
        ref={scrollRef}
        className="flex-1 overflow-y-auto p-4 text-xs text-emerald-400/90 leading-relaxed whitespace-pre-wrap select-text selection:bg-emerald-500/20 selection:text-emerald-200"
      >
        {loading && !logs ? (
          <div className="flex items-center gap-2 text-zinc-500">
            <Loader2 className="w-4 h-4 animate-spin" />
            <span>Connecting to sandbox logs stream...</span>
          </div>
        ) : (
          logs
        )}
      </div>
    </div>
  );
}
