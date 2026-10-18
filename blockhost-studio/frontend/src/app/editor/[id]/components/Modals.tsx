'use client';

import React, { useState, useEffect, useRef } from 'react';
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
  Key,
  RefreshCw,
  Sparkles,
  Trash2,
  Eye,
  EyeOff,
} from 'lucide-react';
import { apiFetch, VersionItem } from '@/lib/api';
import {
  CustomModelConfig,
  getCustomModelConfig,
  getCustomModels,
  saveCustomModelConfig,
  removeCustomModel,
  clearCustomModelConfig,
  saveSelectedModelId,
  DEFAULT_BLOCKHOST_MODEL,
  BLOCKHOST_MODELS,
} from '@/lib/models';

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
  onConfigSaved,
}: {
  isOpen: boolean;
  onClose: () => void;
  onConfigSaved?: () => void;
}) {
  const [apiKey, setApiKey] = useState('');
  const [model, setModel] = useState('gpt-4o');
  const [baseUrl, setBaseUrl] = useState('');
  const [label, setLabel] = useState('');
  const [showKey, setShowKey] = useState(false);
  const [saved, setSaved] = useState(false);
  const [hasExistingCustom, setHasExistingCustom] = useState(false);
  const [customModelsList, setCustomModelsList] = useState<CustomModelConfig[]>([]);

  useEffect(() => {
    if (typeof window !== 'undefined' && isOpen) {
      const list = getCustomModels();
      setCustomModelsList(list);
      setHasExistingCustom(list.length > 0);
      setApiKey('');
      setModel('gpt-4o');
      setBaseUrl('');
      setLabel('');
    }
  }, [isOpen]);

  const handleSave = (e: React.FormEvent) => {
    e.preventDefault();
    if (typeof window !== 'undefined') {
      if (apiKey.trim() || model.trim()) {
        const savedModelName = model.trim() || 'gpt-4o';
        saveCustomModelConfig({
          apiKey: apiKey.trim(),
          baseUrl: baseUrl.trim(),
          model: savedModelName,
          label: label.trim() || undefined,
        });
        saveSelectedModelId(`custom::${savedModelName}`);
      }
      const updated = getCustomModels();
      setCustomModelsList(updated);
      setHasExistingCustom(updated.length > 0);
      setSaved(true);
      onConfigSaved?.();
      setTimeout(() => {
        setSaved(false);
        onClose();
      }, 700);
    }
  };

  const handleRemoveOne = (modelNameToRemove: string) => {
    removeCustomModel(modelNameToRemove);
    const updated = getCustomModels();
    setCustomModelsList(updated);
    setHasExistingCustom(updated.length > 0);
    if (updated.length === 0) {
      saveSelectedModelId(DEFAULT_BLOCKHOST_MODEL);
    }
    onConfigSaved?.();
  };

  const handleClearCustom = () => {
    clearCustomModelConfig();
    saveSelectedModelId(DEFAULT_BLOCKHOST_MODEL);
    setApiKey('');
    setBaseUrl('');
    setModel('gpt-4o');
    setLabel('');
    setCustomModelsList([]);
    setHasExistingCustom(false);
    onConfigSaved?.();
  };

  const applyPreset = (presetModel: string, presetBase: string, presetLabel?: string) => {
    setModel(presetModel);
    setBaseUrl(presetBase);
    if (presetLabel) setLabel(presetLabel);
  };

  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/80 backdrop-blur-sm animate-in fade-in duration-200">
      <div className="w-full max-w-lg bg-zinc-900 border border-zinc-800 rounded-2xl p-6 shadow-2xl relative max-h-[90vh] overflow-y-auto">
        <div className="flex items-center justify-between pb-4 border-b border-zinc-800">
          <div className="flex items-center gap-2">
            <Settings className="w-4 h-4 text-pink-400" />
            <h3 className="text-base font-bold text-white">Project & AI Model Settings</h3>
          </div>
          <button onClick={onClose} className="p-1 rounded-lg text-zinc-500 hover:text-white">
            <X className="w-4 h-4" />
          </button>
        </div>

        {/* Mode Status Banner */}
        <div className="mt-4 p-3.5 rounded-xl border border-zinc-800 bg-zinc-950/70">
          {hasExistingCustom ? (
            <div className="flex items-start justify-between gap-2">
              <div className="space-y-0.5">
                <div className="flex items-center gap-1.5">
                  <span className="w-2 h-2 rounded-full bg-amber-400" />
                  <span className="text-xs font-bold text-white">Custom Model Configured (BYOK)</span>
                </div>
                <p className="text-[11px] text-zinc-400">
                  {customModelsList.length} personal custom model{customModelsList.length > 1 ? 's' : ''} saved locally.
                </p>
              </div>
              <button
                type="button"
                onClick={handleClearCustom}
                className="inline-flex items-center gap-1 px-2.5 py-1 text-[11px] font-medium text-rose-400 hover:text-rose-300 hover:bg-rose-500/10 rounded-lg transition-colors border border-rose-500/20"
                title="Remove all custom keys and revert to Blockhost platform credits"
              >
                <Trash2 className="w-3 h-3" />
                <span>Revert to Credits</span>
              </button>
            </div>
          ) : (
            <div className="flex items-center gap-2.5">
              <Sparkles className="w-4 h-4 text-pink-400 shrink-0" />
              <div>
                <span className="text-xs font-bold text-white">Blockhost Models Active</span>
                <p className="text-[11px] text-zinc-400">
                  Prompts are automatically powered by your platform credits via OpenRouter. No setup required.
                </p>
              </div>
            </div>
          )}
        </div>

        {/* Saved BYOK Models List */}
        {customModelsList.length > 0 && (
          <div className="mt-4 p-3.5 rounded-xl border border-zinc-800 bg-zinc-950/70 space-y-2">
            <div className="flex items-center justify-between">
              <label className="text-[11px] font-mono text-zinc-400 uppercase tracking-wider">
                Saved BYOK Models ({customModelsList.length})
              </label>
              <span className="text-[10px] text-zinc-500">Click Edit to load into form</span>
            </div>
            <div className="space-y-1.5 max-h-36 overflow-y-auto">
              {customModelsList.map((cm) => (
                <div
                  key={cm.model}
                  className="flex items-center justify-between p-2 rounded-lg bg-zinc-900/60 border border-zinc-800/80 text-xs"
                >
                  <div className="min-w-0 pr-2">
                    <div className="font-semibold text-white truncate flex items-center gap-1.5">
                      <span>{cm.label || cm.model}</span>
                      <span className="text-[9px] px-1 py-0.5 rounded bg-amber-500/10 text-amber-400 font-mono">BYOK</span>
                    </div>
                    <div className="text-[10px] text-zinc-500 font-mono truncate">
                      {cm.model} • {cm.baseUrl || 'https://api.openai.com/v1'}
                    </div>
                  </div>
                  <div className="flex items-center gap-1 shrink-0">
                    <button
                      type="button"
                      onClick={() => {
                        setModel(cm.model);
                        setBaseUrl(cm.baseUrl || '');
                        setApiKey(cm.apiKey || '');
                        setLabel(cm.label || '');
                      }}
                      className="px-2 py-1 text-[11px] text-zinc-300 hover:text-white rounded bg-zinc-800 hover:bg-zinc-700 transition"
                    >
                      Edit
                    </button>
                    <button
                      type="button"
                      onClick={() => handleRemoveOne(cm.model)}
                      className="p-1 text-zinc-500 hover:text-rose-400 hover:bg-rose-500/10 rounded transition"
                      title="Remove model"
                    >
                      <Trash2 className="w-3.5 h-3.5" />
                    </button>
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* Quick Presets */}
        <div className="pt-4">
          <div className="flex items-center justify-between mb-2">
            <label className="block text-[11px] font-mono text-zinc-400 uppercase tracking-wider">
              1-Click Provider Presets
            </label>
            <span className="text-[10px] text-zinc-500">Auto-fills base URL & model name</span>
          </div>
          <div className="grid grid-cols-2 gap-1.5 text-xs">
            <button
              type="button"
              onClick={() => applyPreset('gpt-4o', 'https://api.openai.com/v1', 'OpenAI (GPT-4o)')}
              className="p-2 rounded-xl bg-zinc-950 border border-zinc-800 hover:border-pink-500/40 text-left font-mono text-zinc-300 transition-colors"
            >
              OpenAI (GPT-4o)
            </button>
            <button
              type="button"
              onClick={() => applyPreset('claude-3-5-sonnet-20241022', 'https://api.anthropic.com/v1', 'Anthropic (Claude 3.5)')}
              className="p-2 rounded-xl bg-zinc-950 border border-zinc-800 hover:border-pink-500/40 text-left font-mono text-zinc-300 transition-colors"
            >
              Anthropic (Claude 3.5)
            </button>
            <button
              type="button"
              onClick={() => applyPreset('deepseek-chat', 'https://api.deepseek.com/v1', 'DeepSeek (V3)')}
              className="p-2 rounded-xl bg-zinc-950 border border-zinc-800 hover:border-pink-500/40 text-left font-mono text-zinc-300 transition-colors"
            >
              DeepSeek (V3 / R1)
            </button>
            <button
              type="button"
              onClick={() => applyPreset('anthropic/claude-3.5-sonnet', 'https://openrouter.ai/api/v1', 'OpenRouter Custom')}
              className="p-2 rounded-xl bg-zinc-950 border border-zinc-800 hover:border-pink-500/40 text-left font-mono text-zinc-300 transition-colors"
            >
              OpenRouter Personal
            </button>
            <button
              type="button"
              onClick={() => applyPreset('llama-3.3-70b-versatile', 'https://api.groq.com/openai/v1', 'Groq (Llama 3.3)')}
              className="p-2 rounded-xl bg-zinc-950 border border-zinc-800 hover:border-pink-500/40 text-left font-mono text-zinc-300 transition-colors"
            >
              Groq (Llama 3.3 70B)
            </button>
            <button
              type="button"
              onClick={() => applyPreset('qwen2.5-coder:32b', 'http://localhost:11434/v1', 'Ollama Local')}
              className="p-2 rounded-xl bg-zinc-950 border border-zinc-800 hover:border-pink-500/40 text-left font-mono text-zinc-300 transition-colors"
            >
              Ollama (Local)
            </button>
          </div>
        </div>

        <form onSubmit={handleSave} className="space-y-3.5 pt-4">
          <div>
            <label className="block text-xs font-medium text-zinc-300 mb-1">
              Custom Model Name / Identifier <span className="text-pink-400">*</span>
            </label>
            <input
              type="text"
              required={!!apiKey.trim()}
              value={model}
              onChange={(e) => setModel(e.target.value)}
              placeholder="e.g. gpt-4o, claude-3-7-sonnet, deepseek-chat"
              className="w-full px-3 py-2 bg-zinc-950 border border-zinc-800 rounded-xl text-white text-xs font-mono placeholder:text-zinc-600 focus:outline-none focus:border-pink-500/80"
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-zinc-300 mb-1">
              Base URL (API Endpoint)
            </label>
            <input
              type="text"
              value={baseUrl}
              onChange={(e) => setBaseUrl(e.target.value)}
              placeholder="e.g. https://api.openai.com/v1, https://openrouter.ai/api/v1"
              className="w-full px-3 py-2 bg-zinc-950 border border-zinc-800 rounded-xl text-white text-xs font-mono placeholder:text-zinc-600 focus:outline-none focus:border-pink-500/80"
            />
            <p className="text-[10px] text-zinc-500 mt-1">Leave empty for standard OpenAI API endpoint.</p>
          </div>

          <div>
            <div className="flex items-center justify-between mb-1">
              <label className="text-xs font-medium text-zinc-300">
                Personal API Key <span className="text-zinc-500">(BYOK)</span>
              </label>
              <button
                type="button"
                onClick={() => setShowKey(!showKey)}
                className="text-[11px] text-zinc-400 hover:text-zinc-200 inline-flex items-center gap-1"
              >
                {showKey ? <EyeOff className="w-3 h-3" /> : <Eye className="w-3 h-3" />}
                <span>{showKey ? 'Hide' : 'Show'}</span>
              </button>
            </div>
            <div className="relative">
              <Key className="w-4 h-4 text-zinc-500 absolute left-3 top-1/2 -translate-y-1/2" />
              <input
                type={showKey ? 'text' : 'password'}
                value={apiKey}
                onChange={(e) => setApiKey(e.target.value)}
                placeholder="Paste your personal API key (sk-...)"
                className="w-full pl-9 pr-3 py-2 bg-zinc-950 border border-zinc-800 rounded-xl text-white text-xs font-mono placeholder:text-zinc-600 focus:outline-none focus:border-pink-500/80"
              />
            </div>
            <p className="text-[10px] text-zinc-500 mt-1">
              Your key is saved locally in your browser and used only for requests where this model is selected.
            </p>
          </div>

          <div>
            <label className="block text-xs font-medium text-zinc-300 mb-1">
              Model Nickname / Display Label (Optional)
            </label>
            <input
              type="text"
              value={label}
              onChange={(e) => setLabel(e.target.value)}
              placeholder="e.g. My Claude 3.5, Team OpenAI"
              className="w-full px-3 py-2 bg-zinc-950 border border-zinc-800 rounded-xl text-white text-xs placeholder:text-zinc-600 focus:outline-none focus:border-pink-500/80"
            />
          </div>

          <div className="flex items-center justify-between gap-3 pt-3 border-t border-zinc-800">
            {hasExistingCustom ? (
              <button
                type="button"
                onClick={handleClearCustom}
                className="text-xs text-rose-400 hover:text-rose-300 font-medium"
              >
                Clear All Custom Models
              </button>
            ) : <span />}

            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={onClose}
                className="px-4 py-2 rounded-xl text-xs font-medium text-zinc-400 hover:text-white"
              >
                Cancel
              </button>
              <button
                type="submit"
                className="px-5 py-2 rounded-xl bg-gradient-to-r from-pink-500 to-rose-600 text-white font-bold text-xs shadow-md transition-all cursor-pointer hover:opacity-95"
              >
                {saved ? 'Saved!' : 'Save / Add Model'}
              </button>
            </div>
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
  const [cooldownSeconds, setCooldownSeconds] = useState<number>(0);
  const pollRef = useRef<NodeJS.Timeout | null>(null);

  const stopPolling = () => {
    if (pollRef.current) {
      clearInterval(pollRef.current);
      pollRef.current = null;
    }
  };

  const handleClose = () => {
    stopPolling();
    onClose();
  };

  useEffect(() => {
    if (cooldownSeconds <= 0) return;
    const interval = setInterval(() => {
      setCooldownSeconds((prev) => Math.max(0, prev - 1));
    }, 1000);
    return () => clearInterval(interval);
  }, [cooldownSeconds]);

  const startPolling = () => {
    stopPolling();
    pollRef.current = setInterval(async () => {
      try {
        const statusRes = await apiFetch(`/api/projects/${projectId}/deployment-status`);
        if (typeof statusRes?.cooldown_remaining === 'number') {
          setCooldownSeconds(statusRes.cooldown_remaining);
        }
        if (statusRes?.state === 'running' && statusRes?.url) {
          stopPolling();
          setPhase('live');
          setLiveUrl(statusRes.url);
        } else if (statusRes?.state === 'error' || statusRes?.error_message) {
          stopPolling();
          setPhase('error');
          setErrorMsg(statusRes.error_message || 'Container deployment failed');
        } else {
          setStatusMsg(`Building & spinning up container (${statusRes?.state || 'building'})...`);
        }
      } catch {
        // ignore transient poll error
      }
    }, 3000);
  };

  const startDeployment = async () => {
    if (cooldownSeconds > 0) return;
    stopPolling();
    setPhase('deploying');
    setStatusMsg('Packaging latest workspace changes & initiating Blockhost container deployment...');
    setErrorMsg(null);

    try {
      const deployRes = await apiFetch(`/api/projects/${projectId}/deploy`, { method: 'POST' });
      if (typeof deployRes?.cooldown_remaining === 'number') {
        setCooldownSeconds(deployRes.cooldown_remaining);
      } else {
        setCooldownSeconds(120);
      }
      startPolling();
    } catch (e: any) {
      stopPolling();
      setPhase('error');
      if (e.status === 429) {
        const match = (e.message || '').match(/(\d+)s/);
        const secs = match ? parseInt(match[1], 10) : 120;
        setCooldownSeconds(secs);
      }
      setErrorMsg(e.message || 'Failed to start deployment');
    }
  };

  const checkStatusAndInit = async () => {
    stopPolling();
    try {
      const statusRes = await apiFetch(`/api/projects/${projectId}/deployment-status`);
      if (typeof statusRes?.cooldown_remaining === 'number') {
        setCooldownSeconds(statusRes.cooldown_remaining);
      }
      if (statusRes?.state === 'running' && statusRes?.url) {
        setLiveUrl(statusRes.url);
        setPhase('live');
        return;
      }
      if (statusRes?.state === 'building') {
        setPhase('deploying');
        setStatusMsg('Container deployment in progress...');
        startPolling();
        return;
      }
    } catch {
      // fallback
    }
    // If not already live or building, trigger initial deploy
    startDeployment();
  };

  useEffect(() => {
    if (isOpen) {
      checkStatusAndInit();
    } else {
      stopPolling();
    }
    return () => stopPolling();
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
          <button onClick={handleClose} className="p-1 rounded-lg text-zinc-500 hover:text-white">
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
                <div className="space-y-2">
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
                  <div className="flex flex-col sm:flex-row gap-2">
                    <a
                      href={liveUrl}
                      target="_blank"
                      rel="noreferrer"
                      className="flex-1 py-2.5 px-4 rounded-xl bg-emerald-500 hover:bg-emerald-400 text-zinc-950 font-bold text-xs inline-flex items-center justify-center gap-2 transition-colors shadow-lg shadow-emerald-500/20"
                    >
                      <ExternalLink className="w-4 h-4" />
                      Open Live Application
                    </a>
                    <button
                      onClick={startDeployment}
                      disabled={cooldownSeconds > 0}
                      className={`py-2.5 px-4 rounded-xl border text-xs font-bold inline-flex items-center justify-center gap-2 transition-colors ${
                        cooldownSeconds > 0
                          ? 'border-zinc-800 bg-zinc-800/40 text-zinc-500 cursor-not-allowed'
                          : 'border-white/10 bg-zinc-800 hover:bg-zinc-700 text-white cursor-pointer'
                      }`}
                      title={cooldownSeconds > 0 ? `Rate limit cooldown: wait ${cooldownSeconds}s` : "Repackage and publish latest workspace edits"}
                    >
                      <RefreshCw className={`w-3.5 h-3.5 ${cooldownSeconds > 0 ? 'text-zinc-600' : 'text-emerald-400'}`} />
                      {cooldownSeconds > 0
                        ? `Cooldown (${Math.floor(cooldownSeconds / 60)}:${(cooldownSeconds % 60).toString().padStart(2, '0')})`
                        : 'Publish Latest Changes'}
                    </button>
                  </div>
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
                disabled={cooldownSeconds > 0}
                className={`px-4 py-2 rounded-xl text-xs font-bold transition-colors ${
                  cooldownSeconds > 0
                    ? 'bg-zinc-800/40 text-zinc-500 cursor-not-allowed'
                    : 'bg-zinc-800 hover:bg-zinc-700 text-white cursor-pointer'
                }`}
              >
                {cooldownSeconds > 0
                  ? `Cooldown (${Math.floor(cooldownSeconds / 60)}:${(cooldownSeconds % 60).toString().padStart(2, '0')})`
                  : 'Retry Deployment'}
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
