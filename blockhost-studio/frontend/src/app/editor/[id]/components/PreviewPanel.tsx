'use client';

import React, { useState, useEffect, useRef } from 'react';
import {
  RotateCw,
  ExternalLink,
  Globe,
  ServerCrash,
  Loader2,
  Play,
  Monitor,
  Tablet,
  Smartphone,
  Sparkles,
  AlertTriangle,
  Crosshair,
} from 'lucide-react';
import { Project, mintPreviewToken, previewBase, TargetElement } from '@/lib/api';

type ViewportMode = 'desktop' | 'tablet' | 'mobile';

interface PreviewPanelProps {
  project: Project | null;
  onRestartSandbox: () => void;
  previewKey: number;
  onFixWithAi?: (errorContext: string) => void;
  onSelectElement?: (element: TargetElement) => void;
}

export default function PreviewPanel({
  project,
  onRestartSandbox,
  previewKey,
  onFixWithAi,
  onSelectElement,
}: PreviewPanelProps) {
  const [previewPath, setPreviewPath] = useState('/');
  const [isLoading, setIsLoading] = useState(true);
  const [mounted, setMounted] = useState(false);
  const [previewToken, setPreviewToken] = useState<string | null>(null);
  const [viewport, setViewport] = useState<ViewportMode>('desktop');
  const [detectedError, setDetectedError] = useState<string | null>(null);
  const [isInspectMode, setIsInspectMode] = useState(false);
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
  // mounts a project or restarts sandbox. The preview origin exchanges it for an HttpOnly cookie.
  useEffect(() => {
    if (!projectId) return;
    let cancelled = false;
    const fetchToken = (retry = true) => {
      mintPreviewToken(projectId)
        .then((res) => {
          if (!cancelled && res?.token) setPreviewToken(res.token);
        })
        .catch(() => {
          if (!cancelled && retry) {
            setTimeout(() => {
              if (!cancelled) fetchToken(false);
            }, 1000);
          }
        });
    };
    fetchToken(true);
    return () => {
      cancelled = true;
    };
  }, [projectId, previewKey]);

  // Preview origin (NEXT_PUBLIC_PREVIEW_ORIGIN, e.g. http://127.0.0.1:8001 in
  // dev, https://preview.<domain> in prod). Generated apps load from there —
  // never from the dashboard origin — so their JS cannot touch our storage.
  const base = mounted && projectId ? previewBase(projectId) : '';
  const iframeSrc = base ? `${base}/${previewToken ? `?pt=${encodeURIComponent(previewToken)}` : ''}` : '';

  // Two-way path synchronization, error capture, and element inspector from preview interceptor
  useEffect(() => {
    const handleMessage = (e: MessageEvent) => {
      if (!base || e.origin !== new URL(base).origin) return;
      if (e.data?.type === 'trivia-preview-nav' && e.data.projectId === projectId) {
        setPreviewPath(e.data.path || '/');
      }
      if (e.data?.type === 'trivia-preview-error') {
        setDetectedError(e.data.message || 'Application runtime exception detected');
      }
      if (e.data?.type === 'trivia-inspect-select' && e.data.projectId === projectId) {
        setIsInspectMode(false);
        if (e.data.element) {
          onSelectElement?.(e.data.element);
        }
      }
    };

    window.addEventListener('message', handleMessage);
    return () => window.removeEventListener('message', handleMessage);
  }, [projectId, base, onSelectElement]);

  const toggleInspectMode = () => {
    const next = !isInspectMode;
    setIsInspectMode(next);
    if (iframeRef.current?.contentWindow) {
      iframeRef.current.contentWindow.postMessage(
        { type: 'trivia-set-inspect-mode', enabled: next },
        '*'
      );
    }
  };

  const handleRefresh = () => {
    setDetectedError(null);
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

  const viewportContainerClasses: Record<ViewportMode, string> = {
    desktop: 'w-full h-full',
    tablet: 'w-[768px] h-full max-w-full my-auto shadow-2xl rounded-2xl border border-zinc-800 overflow-hidden transition-all duration-300',
    mobile: 'w-[375px] h-full max-w-full my-auto shadow-2xl rounded-3xl border border-zinc-800 overflow-hidden transition-all duration-300',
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

        {/* Responsive Viewport Switcher */}
        <div className="flex items-center gap-1 bg-zinc-950 p-0.5 rounded-lg border border-zinc-800 shrink-0">
          <button
            onClick={() => setViewport('desktop')}
            title="Desktop View (100%)"
            className={`p-1.5 rounded-md transition-colors ${
              viewport === 'desktop' ? 'bg-zinc-800 text-white shadow-sm' : 'text-zinc-500 hover:text-zinc-300'
            }`}
          >
            <Monitor className="w-3.5 h-3.5" />
          </button>
          <button
            onClick={() => setViewport('tablet')}
            title="Tablet View (768px)"
            className={`p-1.5 rounded-md transition-colors ${
              viewport === 'tablet' ? 'bg-zinc-800 text-white shadow-sm' : 'text-zinc-500 hover:text-zinc-300'
            }`}
          >
            <Tablet className="w-3.5 h-3.5" />
          </button>
          <button
            onClick={() => setViewport('mobile')}
            title="Mobile View (375px)"
            className={`p-1.5 rounded-md transition-colors ${
              viewport === 'mobile' ? 'bg-zinc-800 text-white shadow-sm' : 'text-zinc-500 hover:text-zinc-300'
            }`}
          >
            <Smartphone className="w-3.5 h-3.5" />
          </button>
        </div>

        {/* Click-to-Inspect Element Selector */}
        <button
          onClick={toggleInspectMode}
          title={isInspectMode ? 'Inspect Mode Active (click element in preview to select)' : 'Inspect element in live preview'}
          className={`flex items-center gap-1.5 px-2.5 py-1 rounded-lg text-xs font-medium transition-all ${
            isInspectMode
              ? 'bg-pink-500/20 text-pink-300 border border-pink-500/50 shadow-sm animate-pulse'
              : 'text-zinc-400 hover:text-white hover:bg-zinc-800'
          }`}
        >
          <Crosshair className={`w-3.5 h-3.5 ${isInspectMode ? 'text-pink-400' : 'text-zinc-400'}`} />
          <span className="hidden sm:inline">Inspect</span>
        </button>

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
      <div className="flex-1 relative bg-zinc-950/80 p-2 overflow-hidden flex items-center justify-center">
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
          /* Active iframe preview in responsive container */
          <div className={viewportContainerClasses[viewport]}>
            {!base ? (
              /* Fail closed: no dedicated preview origin configured. Rendering
                 the iframe would either no-op or fall back to the dashboard
                 origin, which would be a sandbox escape. */
              <div className="absolute inset-0 bg-zinc-950/80 backdrop-blur-sm flex flex-col items-center justify-center gap-2.5 z-10">
                <ServerCrash className="w-6 h-6 text-zinc-300" />
                <span className="text-xs text-zinc-400 font-mono text-center max-w-md">
                  Preview disabled: NEXT_PUBLIC_PREVIEW_ORIGIN is not configured.
                  <br />
                  Set it to a dedicated preview origin (never this dashboard&apos;s origin).
                </span>
              </div>
            ) : (isLoading || !previewToken) && (
              <div className="absolute inset-0 bg-zinc-950/80 backdrop-blur-sm flex flex-col items-center justify-center gap-2.5 z-10">
                <Loader2 className="w-6 h-6 text-zinc-300 animate-spin" />
                <span className="text-xs text-zinc-400 font-mono">Loading application preview...</span>
              </div>
            )}
            {base && previewToken && (
              <iframe
                key={`${previewKey}-${previewToken}`}
                ref={iframeRef}
                src={iframeSrc}
                title="Application Preview"
                onLoad={() => setIsLoading(false)}
                className="w-full h-full border-none bg-white"
                sandbox="allow-scripts allow-same-origin allow-forms allow-modals allow-popups"
              />
            )}
          </div>
        )}

        {/* "Fix with AI" Error Overlay Banner */}
        {detectedError && (
          <div className="absolute bottom-4 left-4 right-4 z-30 bg-rose-950/95 border border-rose-700/80 backdrop-blur-md rounded-2xl p-4 shadow-2xl flex items-center justify-between gap-4 animate-in fade-in slide-in-from-bottom-2">
            <div className="flex items-center gap-3 min-w-0">
              <div className="p-2 rounded-xl bg-rose-900/80 text-rose-300 shrink-0 border border-rose-700/50">
                <AlertTriangle className="w-5 h-5" />
              </div>
              <div className="min-w-0">
                <h4 className="text-xs font-bold text-rose-100 flex items-center gap-2">
                  <span>Runtime Issue Detected in Preview</span>
                </h4>
                <p className="text-xs text-rose-300/90 truncate font-mono mt-0.5 max-w-xl">{detectedError}</p>
              </div>
            </div>
            <div className="flex items-center gap-2 shrink-0">
              {onFixWithAi && (
                <button
                  onClick={() => {
                    onFixWithAi(
                      `The application encountered an error in the preview runtime:\n\`\`\`\n${detectedError}\n\`\`\`\nPlease inspect the workspace, diagnose the root cause, and apply the necessary code fixes.`
                    );
                    setDetectedError(null);
                  }}
                  className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-xl bg-gradient-to-r from-rose-600 to-pink-600 hover:from-rose-500 hover:to-pink-500 text-white font-bold text-xs shadow-lg transition-all cursor-pointer hover:scale-105 active:scale-95"
                >
                  <Sparkles className="w-3.5 h-3.5 fill-current" />
                  <span>Fix with AI ✨</span>
                </button>
              )}
              <button
                onClick={() => setDetectedError(null)}
                className="text-zinc-400 hover:text-white p-1 text-xs transition-colors"
                title="Dismiss banner"
              >
                ✕
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
