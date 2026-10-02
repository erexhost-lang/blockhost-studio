'use client';

import React, { useState, useEffect, useRef } from 'react';
import { RotateCw, ExternalLink, Globe, ServerCrash, Loader2, Play } from 'lucide-react';
import { Project } from '@/lib/api';

interface PreviewPanelProps {
  project: Project | null;
  onRestartSandbox: () => void;
  previewKey: number;
}

export default function PreviewPanel({
  project,
  onRestartSandbox,
  previewKey,
}: PreviewPanelProps) {
  const [previewPath, setPreviewPath] = useState('/');
  const [isLoading, setIsLoading] = useState(true);
  const iframeRef = useRef<HTMLIFrameElement>(null);

  const projectId = project?.id;
  const isOnline = !!project?.sandbox_port;

  // Build the preview URL pointing to our reverse-proxy
  const previewBase = typeof window !== 'undefined' ? `${window.location.origin}/preview/${projectId}` : '';
  const iframeSrc = projectId ? `${previewBase}/` : '';

  // Two-way path synchronization: listen for postMessage from the injected interceptor in preview.py
  useEffect(() => {
    const handleMessage = (e: MessageEvent) => {
      if (e.data?.type === 'trivia-preview-nav' && e.data.projectId === projectId) {
        setPreviewPath(e.data.path || '/');
      }
    };

    window.addEventListener('message', handleMessage);
    return () => window.removeEventListener('message', handleMessage);
  }, [projectId]);

  const handleRefresh = () => {
    if (iframeRef.current) {
      setIsLoading(true);
      iframeRef.current.src = iframeRef.current.src;
    }
  };

  const handleOpenExternal = () => {
    if (previewBase) {
      window.open(`${previewBase}${previewPath === '/' ? '' : previewPath}`, '_blank');
    }
  };

  return (
    <div className="flex flex-col h-full bg-zinc-950 overflow-hidden">
      {/* Mock Browser Bar */}
      <div className="h-11 border-b border-zinc-800/80 px-4 flex items-center justify-between gap-3 bg-zinc-900/60 shrink-0">
        {/* Traffic Light Dots */}
        <div className="flex items-center gap-1.5">
          <div className="w-3 h-3 rounded-full bg-rose-500/80" />
          <div className="w-3 h-3 rounded-full bg-amber-500/80" />
          <div className="w-3 h-3 rounded-full bg-emerald-500/80" />
        </div>

        {/* Address Bar */}
        <div className="flex-1 max-w-xl mx-auto flex items-center gap-2 px-3 py-1 rounded-lg bg-zinc-950 border border-zinc-800 text-xs font-mono text-zinc-400">
          <Globe className="w-3.5 h-3.5 text-zinc-500 shrink-0" />
          <span className="truncate">
            {previewBase ? `${previewBase}${previewPath === '/' ? '' : previewPath}` : 'http://localhost/preview/...'}
          </span>
        </div>

        {/* Action Controls */}
        <div className="flex items-center gap-1.5">
          <button
            onClick={handleRefresh}
            title="Reload Preview"
            className="p-1.5 rounded-lg text-zinc-400 hover:text-white hover:bg-zinc-800 transition-colors"
          >
            <RotateCw className="w-3.5 h-3.5" />
          </button>
          <button
            onClick={handleOpenExternal}
            title="Open preview in new tab"
            className="p-1.5 rounded-lg text-zinc-400 hover:text-white hover:bg-zinc-800 transition-colors"
          >
            <ExternalLink className="w-3.5 h-3.5" />
          </button>
        </div>
      </div>

      {/* Main Preview Viewport */}
      <div className="flex-1 relative bg-zinc-900/20 overflow-hidden flex items-center justify-center">
        {!isOnline ? (
          /* Offline / Starting container state */
          <div className="text-center p-6 space-y-4 max-w-sm">
            <div className="w-12 h-12 rounded-2xl bg-zinc-800 border border-zinc-700/60 flex items-center justify-center text-zinc-400 mx-auto">
              <ServerCrash className="w-6 h-6 text-pink-400" />
            </div>
            <div>
              <h3 className="text-base font-bold text-white">Sandbox Offline</h3>
              <p className="text-xs text-zinc-400 mt-1 leading-relaxed">
                The sandbox container is either starting or has been idled. Start it to view the live preview.
              </p>
            </div>
            <button
              onClick={onRestartSandbox}
              className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-gradient-to-r from-pink-500 to-rose-600 hover:from-pink-400 hover:to-rose-500 text-white font-bold text-xs shadow-md shadow-pink-500/20 transition-all cursor-pointer"
            >
              <Play className="w-3.5 h-3.5 fill-current" />
              <span>Start Sandbox Server</span>
            </button>
          </div>
        ) : (
          /* Active iframe preview */
          <>
            {isLoading && (
              <div className="absolute inset-0 bg-zinc-950/80 backdrop-blur-sm flex flex-col items-center justify-center gap-2.5 z-10">
                <Loader2 className="w-6 h-6 text-pink-500 animate-spin" />
                <span className="text-xs text-zinc-400 font-mono">Loading application preview...</span>
              </div>
            )}
            <iframe
              key={previewKey}
              ref={iframeRef}
              src={iframeSrc}
              title="Trivia Application Preview"
              onLoad={() => setIsLoading(false)}
              className="w-full h-full border-none bg-white"
              sandbox="allow-scripts allow-same-origin allow-forms allow-modals allow-popups"
            />
          </>
        )}
      </div>
    </div>
  );
}
