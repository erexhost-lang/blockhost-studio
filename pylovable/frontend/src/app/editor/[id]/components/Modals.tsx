'use client';

import React, { useState, useEffect } from 'react';
import { 
  X, 
  RotateCcw, 
  Settings, 
  Rocket, 
  GitBranch, 
  Check, 
  AlertCircle, 
  Loader2, 
  ExternalLink,
  Copy,
  Terminal,
  Key
} from 'lucide-react';
import { apiFetch, VersionItem } from '@/lib/api';

// -------------------------------------------------------------
// Checkpoints / History Modal
// -------------------------------------------------------------
export function CheckpointsModal({
  projectId,
  isOpen,
  onClose,
  onRollbackComplete,
}: {
  projectId: string;
  isOpen: boolean;
  onClose: () => void;
  onRollbackComplete: () => void;
}) {
  const [versions, setVersions] = useState<VersionItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [revertingId, setRevertingId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (isOpen) {
      fetchVersions();
    }
  }, [isOpen]);

  const fetchVersions = async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await apiFetch<VersionItem[]>(`/api/projects/${projectId}/versions`);
      setVersions(data || []);
    } catch (e: any) {
      setError(e.message || 'Failed to load checkpoints');
    } finally {
      setLoading(false);
    }
  };

  const handleRollback = async (versionId: string) => {
    if (revertingId) return;
    setRevertingId(versionId);
    setError(null);
    try {
      await apiFetch(`/api/projects/${projectId}/versions/${versionId}/rollback`, {
        method: 'POST',
      });
      onRollbackComplete();
      onClose();
    } catch (e: any) {
      setError(e.message || 'Failed to rollback version');
    } finally {
      setRevertingId(null);
    }
  };

  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/80 backdrop-blur-sm animate-in fade-in duration-200">
      <div className="w-full max-w-lg bg-zinc-900 border border-zinc-800 rounded-2xl p-6 shadow-2xl relative flex flex-col max-h-[80vh]">
        <div className="flex items-center justify-between pb-4 border-b border-zinc-800 shrink-0">
          <div className="flex items-center gap-2">
            <RotateCcw className="w-4 h-4 text-pink-400" />
            <h3 className="text-base font-bold text-white">Version Checkpoints</h3>
          </div>
          <button onClick={onClose} className="p-1 rounded-lg text-zinc-500 hover:text-white">
            <X className="w-4 h-4" />
          </button>
        </div>

        {error && (
          <div className="mt-4 p-3 rounded-xl bg-rose-950/60 border border-rose-500/30 text-rose-300 text-xs flex items-center gap-2">
            <AlertCircle className="w-4 h-4 shrink-0" />
            <span>{error}</span>
          </div>
        )}

        <div className="flex-1 overflow-y-auto py-4 space-y-2.5">
          {loading ? (
            <div className="flex items-center justify-center py-10 text-xs text-zinc-500">
              <Loader2 className="w-4 h-4 animate-spin mr-2" />
              <span>Loading checkpoints...</span>
            </div>
          ) : versions.length === 0 ? (
            <div className="text-center py-10 text-xs text-zinc-500">
              No checkpoints recorded yet. Prompting Studio automatically creates snapshots.
            </div>
          ) : (
            versions.map((ver) => (
              <div
                key={ver.id}
                className="p-3.5 rounded-xl bg-zinc-950 border border-zinc-800 flex items-center justify-between gap-3"
              >
                <div className="min-w-0">
                  <p className="text-xs font-semibold text-zinc-200 truncate">{ver.message}</p>
                  <p className="text-[10px] text-zinc-500 font-mono mt-0.5">
                    {new Date(ver.created_at).toLocaleString()}
                  </p>
                </div>
                <button
                  onClick={() => handleRollback(ver.id)}
                  disabled={!!revertingId}
                  className="px-3 py-1.5 rounded-lg bg-zinc-800 hover:bg-zinc-700 text-pink-400 text-xs font-semibold border border-pink-500/20 transition-all shrink-0 disabled:opacity-40"
                >
                  {revertingId === ver.id ? (
                    <Loader2 className="w-3.5 h-3.5 animate-spin" />
                  ) : (
                    'Revert'
                  )}
                </button>
              </div>
            ))
          )}
        </div>
      </div>
    </div>
  );
}

// -------------------------------------------------------------
// LLM Settings Modal
// -------------------------------------------------------------
export function LLMSettingsModal({
  isOpen,
  onClose,
}: {
  isOpen: boolean;
  onClose: () => void;
}) {
  const [apiKey, setApiKey] = useState('');
  const [model, setModel] = useState('gpt-4o');
  const [baseUrl, setBaseUrl] = useState('');
  const [saved, setSaved] = useState(false);

  useEffect(() => {
    if (typeof window !== 'undefined') {
      setApiKey(localStorage.getItem('llm_api_key') || '');
      setModel(localStorage.getItem('llm_model') || 'gpt-4o');
      setBaseUrl(localStorage.getItem('llm_base_url') || '');
    }
  }, [isOpen]);

  const handleSave = (e: React.FormEvent) => {
    e.preventDefault();
    if (typeof window !== 'undefined') {
      localStorage.setItem('llm_api_key', apiKey.trim());
      localStorage.setItem('llm_model', model.trim());
      localStorage.setItem('llm_base_url', baseUrl.trim());
    }
    setSaved(true);
    setTimeout(() => {
      setSaved(false);
      onClose();
    }, 1000);
  };

  const applyPreset = (presetModel: string, presetBase: string) => {
    setModel(presetModel);
    setBaseUrl(presetBase);
  };

  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/80 backdrop-blur-sm animate-in fade-in duration-200">
      <div className="w-full max-w-md bg-zinc-900 border border-zinc-800 rounded-2xl p-6 shadow-2xl relative">
        <div className="flex items-center justify-between pb-4 border-b border-zinc-800">
          <div className="flex items-center gap-2">
            <Settings className="w-4 h-4 text-pink-400" />
            <h3 className="text-base font-bold text-white">LLM Provider Settings</h3>
          </div>
          <button onClick={onClose} className="p-1 rounded-lg text-zinc-500 hover:text-white">
            <X className="w-4 h-4" />
          </button>
        </div>

        {/* Quick Presets */}
        <div className="pt-4">
          <label className="block text-[11px] font-mono text-zinc-400 uppercase tracking-wider mb-2">
            Quick Provider Presets
          </label>
          <div className="grid grid-cols-2 gap-2 text-xs">
            <button
              type="button"
              onClick={() => applyPreset('z-ai/glm-5.3-flash', 'https://integrate.api.nvidia.com/v1')}
              className="p-2 rounded-xl bg-zinc-950 border border-zinc-800 hover:border-pink-500/40 text-left font-mono text-zinc-300"
            >
              NVIDIA (GLM-5.3 Flash)
            </button>
            <button
              type="button"
              onClick={() => applyPreset('meta/llama-3.3-70b-instruct', 'https://integrate.api.nvidia.com/v1')}
              className="p-2 rounded-xl bg-zinc-950 border border-zinc-800 hover:border-pink-500/40 text-left font-mono text-zinc-300"
            >
              NVIDIA (Llama 3.3 70B)
            </button>
            <button
              type="button"
              onClick={() => applyPreset('gpt-4o', '')}
              className="p-2 rounded-xl bg-zinc-950 border border-zinc-800 hover:border-pink-500/40 text-left font-mono text-zinc-300"
            >
              OpenAI (GPT-4o)
            </button>
            <button
              type="button"
              onClick={() => applyPreset('claude-3-5-sonnet-20241022', '')}
              className="p-2 rounded-xl bg-zinc-950 border border-zinc-800 hover:border-pink-500/40 text-left font-mono text-zinc-300"
            >
              Anthropic (Claude 3.5)
            </button>
            <button
              type="button"
              onClick={() => applyPreset('llama-3.3-70b-versatile', '')}
              className="p-2 rounded-xl bg-zinc-950 border border-zinc-800 hover:border-pink-500/40 text-left font-mono text-zinc-300"
            >
              Groq (Llama 3.3 70B)
            </button>
            <button
              type="button"
              onClick={() => applyPreset('deepseek-chat', 'https://api.deepseek.com/v1')}
              className="p-2 rounded-xl bg-zinc-950 border border-zinc-800 hover:border-pink-500/40 text-left font-mono text-zinc-300"
            >
              DeepSeek (V3 / R1)
            </button>
            <button
              type="button"
              onClick={() => applyPreset('anthropic/claude-3.5-sonnet', 'https://openrouter.ai/api/v1')}
              className="p-2 rounded-xl bg-zinc-950 border border-zinc-800 hover:border-pink-500/40 text-left font-mono text-zinc-300"
            >
              OpenRouter
            </button>
            <button
              type="button"
              onClick={() => applyPreset('qwen2.5-coder', 'http://localhost:11434/v1')}
              className="p-2 rounded-xl bg-zinc-950 border border-zinc-800 hover:border-pink-500/40 text-left font-mono text-zinc-300"
            >
              Ollama Local
            </button>
          </div>
        </div>

        <form onSubmit={handleSave} className="space-y-4 pt-4">
          <div>
            <label className="block text-xs font-medium text-zinc-300 mb-1.5">API Key</label>
            <div className="relative">
              <Key className="w-4 h-4 text-zinc-500 absolute left-3 top-1/2 -translate-y-1/2" />
              <input
                type="password"
                value={apiKey}
                onChange={(e) => setApiKey(e.target.value)}
                placeholder="sk-..."
                className="w-full pl-9 pr-3 py-2 bg-zinc-950 border border-zinc-800 rounded-xl text-white text-xs font-mono placeholder:text-zinc-600 focus:outline-none focus:border-pink-500/80"
              />
            </div>
            <p className="text-[10px] text-zinc-500 mt-1">Stored securely in your local browser storage.</p>
          </div>

          <div>
            <label className="block text-xs font-medium text-zinc-300 mb-1.5">Model Identifier</label>
            <input
              type="text"
              required
              value={model}
              onChange={(e) => setModel(e.target.value)}
              placeholder="gpt-4o"
              className="w-full px-3 py-2 bg-zinc-950 border border-zinc-800 rounded-xl text-white text-xs font-mono placeholder:text-zinc-600 focus:outline-none focus:border-pink-500/80"
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-zinc-300 mb-1.5">Base URL (Optional)</label>
            <input
              type="text"
              value={baseUrl}
              onChange={(e) => setBaseUrl(e.target.value)}
              placeholder="https://api.openai.com/v1"
              className="w-full px-3 py-2 bg-zinc-950 border border-zinc-800 rounded-xl text-white text-xs font-mono placeholder:text-zinc-600 focus:outline-none focus:border-pink-500/80"
            />
          </div>

          <div className="flex items-center justify-end gap-3 pt-3">
            <button
              type="button"
              onClick={onClose}
              className="px-4 py-2 rounded-xl text-xs font-medium text-zinc-400 hover:text-white"
            >
              Cancel
            </button>
            <button
              type="submit"
              className="px-5 py-2 rounded-xl bg-gradient-to-r from-pink-500 to-rose-600 text-white font-bold text-xs shadow-md transition-all cursor-pointer"
            >
              {saved ? 'Saved!' : 'Save Settings'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}

// -------------------------------------------------------------
// Blockhost PaaS Deploy Modal
// -------------------------------------------------------------
export function DeployModal({
  projectId,
  isOpen,
  onClose,
}: {
  projectId: string;
  isOpen: boolean;
  onClose: () => void;
}) {
  const [phase, setPhase] = useState<'idle' | 'deploying' | 'live' | 'error'>('idle');
  const [statusMsg, setStatusMsg] = useState('');
  const [liveUrl, setLiveUrl] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const startDeployment = async () => {
    setPhase('deploying');
    setStatusMsg('Packaging workspace & initiating Blockhost container deployment...');
    setErrorMsg(null);

    try {
      const deployRes = await apiFetch(`/api/projects/${projectId}/deploy`, { method: 'POST' });
      const deploymentId = deployRes?.deployment_id;

      // Poll status
      const pollInterval = setInterval(async () => {
        try {
          const statusRes = await apiFetch(`/api/projects/${projectId}/deployment-status`);
          if (statusRes?.state === 'running' || statusRes?.url) {
            clearInterval(pollInterval);
            setPhase('live');
            setLiveUrl(statusRes.url);
          } else if (statusRes?.state === 'error' || statusRes?.error_message) {
            clearInterval(pollInterval);
            setPhase('error');
            setErrorMsg(statusRes.error_message || 'Container deployment failed');
          } else {
            setStatusMsg(`Building & spinning up container (${statusRes?.state || 'building'})...`);
          }
        } catch {
          // ignore transient poll error
        }
      }, 3000);
    } catch (e: any) {
      setPhase('error');
      setErrorMsg(e.message || 'Failed to start deployment');
    }
  };

  useEffect(() => {
    if (isOpen && phase === 'idle') {
      startDeployment();
    }
  }, [isOpen]);

  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/80 backdrop-blur-sm animate-in fade-in duration-200">
      <div className="w-full max-w-lg bg-zinc-900 border border-zinc-800 rounded-2xl p-6 shadow-2xl relative">
        <div className="flex items-center justify-between pb-4 border-b border-zinc-800">
          <div className="flex items-center gap-2">
            <Rocket className="w-4 h-4 text-emerald-400" />
            <h3 className="text-base font-bold text-white">Deploy to Blockhost PaaS</h3>
          </div>
          <button onClick={onClose} className="p-1 rounded-lg text-zinc-500 hover:text-white">
            <X className="w-4 h-4" />
          </button>
        </div>

        <div className="py-6">
          {phase === 'deploying' && (
            <div className="text-center space-y-4">
              <Loader2 className="w-8 h-8 text-pink-500 animate-spin mx-auto" />
              <div>
                <h4 className="text-sm font-bold text-white">Deploying to Global Edge</h4>
                <p className="text-xs text-zinc-400 font-mono mt-1">{statusMsg}</p>
              </div>
            </div>
          )}

          {phase === 'live' && (
            <div className="space-y-4 text-center">
              <div className="w-12 h-12 rounded-2xl bg-emerald-500/10 border border-emerald-500/20 flex items-center justify-center text-emerald-400 mx-auto">
                <Check className="w-6 h-6" />
              </div>
              <div>
                <h4 className="text-base font-bold text-white">Application is Live!</h4>
                <p className="text-xs text-zinc-400 mt-1">
                  Your application has been deployed to Blockhost PaaS with automated SSL.
                </p>
              </div>

              {liveUrl && (
                <div className="p-3 bg-zinc-950 border border-zinc-800 rounded-xl flex items-center justify-between">
                  <span className="text-xs font-mono text-emerald-400 truncate">{liveUrl}</span>
                  <a
                    href={liveUrl}
                    target="_blank"
                    rel="noreferrer"
                    className="p-1 text-zinc-400 hover:text-white"
                  >
                    <ExternalLink className="w-4 h-4" />
                  </a>
                </div>
              )}

              {/* Tiaga CLI Pull Command */}
              <div className="p-3 bg-zinc-950 border border-zinc-800 rounded-xl text-left">
                <p className="text-[10px] text-zinc-500 font-mono mb-1">Clone with Tiaga CLI:</p>
                <code className="text-xs text-pink-400 font-mono">tiaga pull {projectId}</code>
              </div>
            </div>
          )}

          {phase === 'error' && (
            <div className="text-center space-y-4">
              <div className="w-12 h-12 rounded-2xl bg-rose-500/10 border border-rose-500/20 flex items-center justify-center text-rose-400 mx-auto">
                <AlertCircle className="w-6 h-6" />
              </div>
              <div>
                <h4 className="text-base font-bold text-white">Deployment Failed</h4>
                <p className="text-xs text-rose-300 font-mono mt-1">{errorMsg}</p>
              </div>
              <button
                onClick={startDeployment}
                className="px-4 py-2 rounded-xl bg-zinc-800 hover:bg-zinc-700 text-xs font-bold text-white"
              >
                Retry Deployment
              </button>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

// -------------------------------------------------------------
// Push to GitHub Modal
// -------------------------------------------------------------
export function GitHubModal({
  projectId,
  isOpen,
  onClose,
}: {
  projectId: string;
  isOpen: boolean;
  onClose: () => void;
}) {
  const [token, setToken] = useState('');
  const [repoName, setRepoName] = useState('');
  const [pushing, setPushing] = useState(false);
  const [repoUrl, setRepoUrl] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const handlePush = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!token.trim()) return;
    setPushing(true);
    setError(null);
    setRepoUrl(null);

    try {
      const res = await apiFetch(`/api/projects/${projectId}/github/push`, {
        method: 'POST',
        body: JSON.stringify({
          github_token: token.trim(),
          repo_name: repoName.trim() || undefined,
        }),
      });
      setRepoUrl(res?.repo_url || 'https://github.com');
    } catch (e: any) {
      setError(e.message || 'GitHub push failed. Verify token permissions.');
    } finally {
      setPushing(false);
    }
  };

  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/80 backdrop-blur-sm animate-in fade-in duration-200">
      <div className="w-full max-w-md bg-zinc-900 border border-zinc-800 rounded-2xl p-6 shadow-2xl relative">
        <div className="flex items-center justify-between pb-4 border-b border-zinc-800">
          <div className="flex items-center gap-2">
            <GitBranch className="w-4 h-4 text-white" />
            <h3 className="text-base font-bold text-white">Push to GitHub</h3>
          </div>
          <button onClick={onClose} className="p-1 rounded-lg text-zinc-500 hover:text-white">
            <X className="w-4 h-4" />
          </button>
        </div>

        {repoUrl ? (
          <div className="py-6 text-center space-y-4">
            <div className="w-12 h-12 rounded-2xl bg-emerald-500/10 border border-emerald-500/20 flex items-center justify-center text-emerald-400 mx-auto">
              <Check className="w-6 h-6" />
            </div>
            <div>
              <h4 className="text-base font-bold text-white">Repository Created!</h4>
              <p className="text-xs text-zinc-400 mt-1">Your code is live on GitHub.</p>
            </div>
            <a
              href={repoUrl}
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-zinc-800 hover:bg-zinc-700 text-xs font-mono text-white transition-colors"
            >
              <span>{repoUrl}</span>
              <ExternalLink className="w-3.5 h-3.5" />
            </a>
          </div>
        ) : (
          <form onSubmit={handlePush} className="space-y-4 pt-4">
            {error && (
              <div className="p-3 rounded-xl bg-rose-950/60 border border-rose-500/30 text-rose-300 text-xs flex items-center gap-2">
                <AlertCircle className="w-4 h-4 shrink-0" />
                <span>{error}</span>
              </div>
            )}

            <div>
              <label className="block text-xs font-medium text-zinc-300 mb-1.5">
                GitHub Personal Access Token (repo scope)
              </label>
              <input
                type="password"
                required
                value={token}
                onChange={(e) => setToken(e.target.value)}
                placeholder="ghp_..."
                className="w-full px-3 py-2 bg-zinc-950 border border-zinc-800 rounded-xl text-white text-xs font-mono placeholder:text-zinc-600 focus:outline-none focus:border-pink-500/80"
              />
            </div>

            <div>
              <label className="block text-xs font-medium text-zinc-300 mb-1.5">
                Repository Name (Optional)
              </label>
              <input
                type="text"
                value={repoName}
                onChange={(e) => setRepoName(e.target.value)}
                placeholder="my-trivia-app"
                className="w-full px-3 py-2 bg-zinc-950 border border-zinc-800 rounded-xl text-white text-xs font-mono placeholder:text-zinc-600 focus:outline-none focus:border-pink-500/80"
              />
            </div>

            <div className="flex items-center justify-end gap-3 pt-3">
              <button
                type="button"
                onClick={onClose}
                className="px-4 py-2 rounded-xl text-xs font-medium text-zinc-400 hover:text-white"
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={pushing || !token.trim()}
                className="px-5 py-2 rounded-xl bg-gradient-to-r from-pink-500 to-rose-600 text-white font-bold text-xs shadow-md transition-all cursor-pointer disabled:opacity-40"
              >
                {pushing ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : 'Commit & Push'}
              </button>
            </div>
          </form>
        )}
      </div>
    </div>
  );
}
