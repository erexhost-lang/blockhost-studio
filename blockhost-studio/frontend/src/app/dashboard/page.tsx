'use client';

import React, { useState, useEffect } from 'react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { apiFetch, checkSession, Project } from '@/lib/api';
import { 
  Plus, 
  Folder, 
  ArrowRight, 
  Activity, 
  AlertCircle, 
  Loader2, 
  Sparkles, 
  X,
  Server
} from 'lucide-react';

export default function DashboardPage() {
  const router = useRouter();
  const [projects, setProjects] = useState<Project[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // New Project Modal State
  const [showModal, setShowModal] = useState(false);
  const [projectName, setProjectName] = useState('');
  const [projectDesc, setProjectDesc] = useState('');
  const [creating, setCreating] = useState(false);
  const [createError, setCreateError] = useState<string | null>(null);

  useEffect(() => {
    checkSession().then((ok) => {
      if (!ok) {
        router.push('/login');
        return;
      }
      fetchProjects();
      consumeDraftPrompt();
    });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [router]);

  // v0-style flow: a prompt typed on the landing page before login continues
  // here — create the project and drop the user straight into the editor.
  // Hard navigation: the login page fires its own router.push('/dashboard')
  // after this, which would otherwise race and override the editor redirect.
  const consumeDraftPrompt = async () => {
    const draft = sessionStorage.getItem('studio_draft_prompt');
    if (!draft) return;
    try {
      const name = draft.split(/[.!?\n]/)[0].slice(0, 60) || 'New project';
      const proj = await apiFetch<Project>('/api/projects/', {
        method: 'POST',
        body: JSON.stringify({ name, description: draft.slice(0, 300) }),
      });
      if (proj?.id) {
        window.location.assign(`/editor/${proj.id}`);
        return;
      }
      sessionStorage.removeItem('studio_draft_prompt');
    } catch {
      sessionStorage.removeItem('studio_draft_prompt');
      // fall through to the normal dashboard view
    }
  };

  const fetchProjects = async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await apiFetch<Project[]>('/api/projects/');
      setProjects(data || []);
    } catch (err: any) {
      setError(err.message || 'Failed to load projects');
    } finally {
      setLoading(false);
    }
  };

  const handleCreateProject = async (e: React.FormEvent) => {
    e.preventDefault();
    setCreating(true);
    setCreateError(null);

    try {
      const newProj = await apiFetch<Project>('/api/projects/', {
        method: 'POST',
        body: JSON.stringify({
          name: projectName,
          description: projectDesc,
        }),
      });

      if (newProj?.id) {
        router.push(`/editor/${newProj.id}`);
      }
    } catch (err: any) {
      setCreateError(err.message || 'Failed to provision project sandbox');
      setCreating(false);
    }
  };

  const getStatusColor = (status: string) => {
    switch (status?.toLowerCase()) {
      case 'running':
        return 'bg-emerald-500/10 text-emerald-400 border-emerald-500/30';
      case 'initializing':
        return 'bg-amber-500/10 text-amber-400 border-amber-500/30';
      case 'deployed':
        return 'bg-cyan-500/10 text-cyan-400 border-cyan-500/30';
      default:
        return 'bg-zinc-800 text-zinc-400 border-zinc-700';
    }
  };

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-10 space-y-8">
      {/* Header Bar */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold text-white tracking-tight">Your Projects</h1>
          <p className="text-sm text-zinc-400 mt-1">Manage, edit, and preview your applications.</p>
        </div>

        <button
          onClick={() => {
            setProjectName('');
            setProjectDesc('');
            setCreateError(null);
            setShowModal(true);
          }}
          className="inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-lg bg-pink-500 hover:bg-pink-400 text-white font-semibold text-sm transition-colors cursor-pointer"
        >
          <Plus className="w-4 h-4" />
          <span>New Project</span>
        </button>
      </div>

      {/* Error state */}
      {error && (
        <div className="p-4 rounded-xl bg-rose-950/60 border border-rose-500/30 flex items-center justify-between text-rose-300 text-sm">
          <div className="flex items-center gap-2">
            <AlertCircle className="w-4 h-4 text-rose-400 shrink-0" />
            <span>{error}</span>
          </div>
          <button
            onClick={fetchProjects}
            className="text-xs font-semibold text-rose-200 underline hover:text-white"
          >
            Retry
          </button>
        </div>
      )}

      {/* Loading state */}
      {loading ? (
        <div className="flex flex-col items-center justify-center py-24 space-y-3">
          <Loader2 className="w-8 h-8 text-pink-500 animate-spin" />
          <p className="text-xs text-zinc-500 font-mono">Loading projects...</p>
        </div>
      ) : projects.length === 0 ? (
        /* Empty state */
        <div className="flex flex-col items-center justify-center py-20 px-4 rounded-3xl bg-zinc-900/40 border border-dashed border-zinc-800 text-center">
          <div className="w-16 h-16 rounded-2xl bg-zinc-800/80 border border-zinc-700/50 flex items-center justify-center text-zinc-500 mb-4 shadow-xl">
            <Folder className="w-8 h-8" />
          </div>
          <h3 className="text-xl font-bold text-white mb-2">No projects yet</h3>
          <p className="text-sm text-zinc-400 max-w-sm mb-6 leading-relaxed">
            Create your first full-stack application. Studio will scaffold a dedicated Docker sandbox and workspace in seconds.
          </p>
          <button
            onClick={() => setShowModal(true)}
            className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-zinc-800 hover:bg-zinc-700 text-pink-400 border border-pink-500/30 font-bold text-sm shadow-md transition-all cursor-pointer"
          >
            <Plus className="w-4 h-4" />
            <span>Create First Project</span>
          </button>
        </div>
      ) : (
        /* Projects Grid */
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-6">
          {projects.map((proj) => (
            <Link
              key={proj.id}
              href={`/editor/${proj.id}`}
              className="group block relative p-6 rounded-xl bg-zinc-900/60 hover:bg-zinc-900 border border-zinc-800 hover:border-zinc-600 transition-colors overflow-hidden"
            >
              <div className="relative z-10 space-y-4">
                <div className="flex items-center justify-between gap-2">
                  <h3 className="text-base font-semibold text-white truncate group-hover:text-pink-400 transition-colors">
                    {proj.name}
                  </h3>
                  <span
                    className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-[10px] font-bold uppercase tracking-wider border ${getStatusColor(
                      proj.status
                    )}`}
                  >
                    <span className="w-1.5 h-1.5 rounded-full bg-current" />
                    {proj.status || 'READY'}
                  </span>
                </div>

                <p className="text-xs text-zinc-400 line-clamp-2 min-h-[32px] leading-relaxed">
                  {proj.description || 'No description provided.'}
                </p>

                <div className="flex items-center justify-between pt-4 border-t border-zinc-800/80 text-xs">
                  <div className="flex items-center gap-1.5 text-zinc-500 font-mono">
                    <Server className="w-3.5 h-3.5" />
                    <span>{proj.sandbox_port ? `Port :${proj.sandbox_port}` : 'Ready'}</span>
                  </div>
                  <div className="flex items-center gap-1 text-pink-400 font-semibold group-hover:translate-x-0.5 transition-transform">
                    <span>Open Editor</span>
                    <ArrowRight className="w-3.5 h-3.5" />
                  </div>
                </div>
              </div>
            </Link>
          ))}
        </div>
      )}

      {/* New Project Modal */}
      {showModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/80 backdrop-blur-sm animate-in fade-in duration-200">
          <div className="w-full max-w-lg bg-zinc-900 border border-zinc-800 rounded-2xl p-6 sm:p-7 shadow-2xl relative">
            <div className="flex items-center justify-between mb-5">
              <div className="flex items-center gap-2">
                <div className="w-8 h-8 rounded-lg bg-pink-500/10 border border-pink-500/20 flex items-center justify-center text-pink-400">
                  <Sparkles className="w-4 h-4" />
                </div>
                <h2 className="text-xl font-bold text-white">Create New Project</h2>
              </div>
              <button
                onClick={() => !creating && setShowModal(false)}
                disabled={creating}
                className="p-1 rounded-lg text-zinc-500 hover:text-zinc-300 hover:bg-zinc-800 transition-colors"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            {createError && (
              <div className="mb-4 p-3 rounded-xl bg-rose-950/60 border border-rose-500/30 flex items-center gap-2 text-rose-300 text-xs">
                <AlertCircle className="w-4 h-4 text-rose-400 shrink-0" />
                <span>{createError}</span>
              </div>
            )}

            {creating ? (
              <div className="py-10 text-center space-y-4">
                <div className="relative w-12 h-12 mx-auto">
                  <div className="absolute inset-0 rounded-full border-2 border-pink-500/20 animate-ping" />
                  <Loader2 className="w-12 h-12 text-pink-500 animate-spin relative" />
                </div>
                <div>
                  <h4 className="text-base font-bold text-white">Provisioning Sandbox</h4>
                  <p className="text-xs text-zinc-400 max-w-xs mx-auto mt-1">
                    Spawning isolated container, assigning network port, and setting up workspace...
                  </p>
                </div>
              </div>
            ) : (
              <form onSubmit={handleCreateProject} className="space-y-4">
                <div>
                  <label className="block text-xs font-medium text-zinc-300 mb-1.5">Project Name</label>
                  <input
                    type="text"
                    required
                    autoFocus
                    value={projectName}
                    onChange={(e) => setProjectName(e.target.value)}
                    placeholder="e.g. Habit Tracker, Crypto Portfolio, CRM"
                    className="w-full px-4 py-2.5 bg-zinc-950 border border-zinc-800 rounded-xl text-white text-sm placeholder:text-zinc-600 focus:outline-none focus:border-pink-500/80 transition-colors"
                  />
                </div>

                <div>
                  <label className="block text-xs font-medium text-zinc-300 mb-1.5">
                    What do you want to build?
                  </label>
                  <textarea
                    rows={4}
                    value={projectDesc}
                    onChange={(e) => setProjectDesc(e.target.value)}
                    placeholder="Describe your app features, pages, database models, or design preferences..."
                    className="w-full px-4 py-2.5 bg-zinc-950 border border-zinc-800 rounded-xl text-white text-sm placeholder:text-zinc-600 focus:outline-none focus:border-pink-500/80 transition-colors resize-none"
                  />
                </div>

                <div className="flex items-center justify-end gap-3 pt-3">
                  <button
                    type="button"
                    onClick={() => setShowModal(false)}
                    className="px-4 py-2 rounded-xl text-xs font-medium text-zinc-400 hover:text-zinc-200 hover:bg-zinc-800 transition-colors"
                  >
                    Cancel
                  </button>
                  <button
                    type="submit"
                    disabled={!projectName.trim()}
                    className="px-5 py-2.5 rounded-xl bg-gradient-to-r from-pink-500 to-rose-600 hover:from-pink-400 hover:to-rose-500 text-white font-bold text-xs shadow-lg shadow-pink-500/25 transition-all disabled:opacity-50 cursor-pointer"
                  >
                    Create Project
                  </button>
                </div>
              </form>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
