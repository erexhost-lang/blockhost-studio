'use client';

import React, { useState, useEffect, useRef } from 'react';
import { RotateCw, ExternalLink, Globe, ServerCrash, Loader2, Play } from 'lucide-react';
import { Project, mintPreviewToken, previewBase } from '@/lib/api';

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
  const [mounted, setMounted] = useState(false);
  const [previewToken, setPreviewToken] = useState<string | null>(null);
  const iframeRef = useRef<HTMLIFrameElement>(null);

  const projectId = project?.id;
  const isOnline = !!project?.sandbox_port;

  // The preview URL depends on window.location, which only exists on the
  // client. Gate it behind a mount flag so SSR and the hydration render stay
  // identical (otherwise React throws a text-content mismatch).
  useEffect(() => {
    setMounted(true);
  }, []);

  // Mint a fresh short-lived preview bootstrap token whenever the editor
  // mounts a project. The preview origin exchanges it for an HttpOnly cookie.
  useEffect(() => {
    setPreviewToken(null);
    if (!projectId) return;
    let cancelled = false;
    mintPreviewToken(projectId)
      .then((res) => {
        if (!cancelled) setPreviewToken(res.token);
      })
      .catch(() => {
        if (!cancelled) setPreviewToken(null);
      });
    return () => {
      cancelled = true;
    };
  }, [projectId]);

  // Preview origin (NEXT_PUBLIC_PREVIEW_ORIGIN, e.g. http://127.0.0.1:8001 in
  // dev, https://preview.<domain> in prod). Generated apps load from there —
  // never from the dashboard origin — so their JS cannot touch our storage.
  const base = mounted && projectId ? previewBase(projectId) : '';
  const iframeSrc = base ? `${base}/${previewToken ? `?pt=${encodeURIComponent(previewToken)}` : ''}` : '';

  // Two-way path synchronization: listen for postMessage from the injected
  // interceptor in preview.py. Only accept messages from the preview origin.
  useEffect(() => {
    const handleMessage = (e: MessageEvent) => {
      if (!base || e.origin !== new URL(base).origin) return;
      if (e.data?.type === 'trivia-preview-nav' && e.data.projectId === projectId) {
        setPreviewPath(e.data.path || '/');
      }
    };

    window.addEventListener('message', handleMessage);
    return () => window.removeEventListener('message', handleMessage);
  }, [projectId, base]);

  const handleRefresh = () => {
    if (iframeRef.current) {
      setIsLoading(true);
      iframeRef.current.src = iframeRef.current.src;
    }
  };

  const handleOpenExternal = () => {
    if (base && previewToken) {
      const suffix = previewPath === '/' ? '' : previewPath;
      const joiner = suffix.includes('?') ? '&' : '?';
      window.open(`${base}${suffix}${joiner}pt=${encodeURIComponent(previewToken)}`, '_blank');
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
            {base ? `${base}${previewPath === '/' ? '' : previewPath}` : 'http://localhost/preview/...'}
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
        {!mounted ? (
          /* Pre-hydration: keep markup identical between server and client */
          <div className="absolute inset-0 bg-zinc-950/80 backdrop-blur-sm flex flex-col items-center justify-center gap-2.5 z-10">
            <Loader2 className="w-6 h-6 text-zinc-400 animate-spin" />
            <span className="text-xs text-zinc-400 font-mono">Loading application preview...</span>
          </div>
        ) : !isOnline ? (
          /* Offline / Starting container state */
          <div className="text-center p-6 space-y-4 max-w-sm">
            <div className="w-12 h-12 rounded-2xl bg-zinc-800 border border-zinc-700/60 flex items-center justify-center text-zinc-400 mx-auto">
              <ServerCrash className="w-6 h-6 text-zinc-300" />
            </div>
            <div>
              <h3 className="text-base font-bold text-white">Sandbox Offline</h3>
              <p className="text-xs text-zinc-400 mt-1 leading-relaxed">
                The sandbox container is either starting or has been idled. Start it to view the live preview.
              </p>
            </div>
            <button
              onClick={onRestartSandbox}
              className="cta-glow inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-white hover:bg-zinc-200 text-black font-bold text-xs transition-all cursor-pointer"
            >
              <Play className="w-3.5 h-3.5 fill-current" />
              <span>Start Sandbox Server</span>
            </button>
          </div>
        ) : (
          /* Active iframe preview — allow-same-origin is safe here because the
             iframe origin is the dedicated preview origin, not the dashboard's. */
          <>
            {isLoading && (
              <div className="absolute inset-0 bg-zinc-950/80 backdrop-blur-sm flex flex-col items-center justify-center gap-2.5 z-10">
                <Loader2 className="w-6 h-6 text-zinc-300 animate-spin" />
                <span className="text-xs text-zinc-400 font-mono">Loading application preview...</span>
              </div>
            )}
            <iframe
              key={previewKey}
              ref={iframeRef}
              src={iframeSrc}
              title="Application Preview"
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
