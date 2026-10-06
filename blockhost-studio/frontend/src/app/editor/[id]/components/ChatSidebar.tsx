'use client';

import React, { useMemo, useState } from 'react';
import { useRouter } from 'next/navigation';
import { Folder, MessageSquare, Plus, Search, X } from 'lucide-react';
import { apiFetch, Project } from '@/lib/api';

interface ChatSidebarProps {
  open: boolean;
  projects: Project[];
  currentId: string;
  onNewChat: () => void;
  onClose: () => void;
  creating: boolean;
}

function timeAgo(iso?: string): string {
  if (!iso) return '';
  const diff = Date.now() - new Date(iso).getTime();
  const mins = Math.floor(diff / 60000);
  if (mins < 1) return 'just now';
  if (mins < 60) return `${mins}m ago`;
  const hrs = Math.floor(mins / 60);
  if (hrs < 24) return `${hrs}h ago`;
  const days = Math.floor(hrs / 24);
  return `${days}d ago`;
}

export default function ChatSidebar({
  open,
  projects,
  currentId,
  onNewChat,
  onClose,
  creating,
}: ChatSidebarProps) {
  const router = useRouter();
  const [query, setQuery] = useState('');
  const [showCreate, setShowCreate] = useState(false);
  const [name, setName] = useState('');
  const [desc, setDesc] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return projects;
    return projects.filter((p) => (p.name || '').toLowerCase().includes(q));
  }, [projects, query]);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!name.trim() || submitting) return;
    setSubmitting(true);
    setError(null);
    try {
      const proj = await apiFetch<Project>('/api/projects/', {
        method: 'POST',
        body: JSON.stringify({ name: name.trim(), description: desc.trim() }),
      });
      if (proj?.id) {
        setShowCreate(false);
        onNewChat();
        router.push(`/editor/${proj.id}`);
        return;
      }
      setError('Failed to create project');
    } catch (err: any) {
      setError(err?.message || 'Failed to create project');
    } finally {
      setSubmitting(false);
    }
  };

  if (!open) return null;

  return (
    <aside className="relative hidden w-60 shrink-0 flex-col border-r border-zinc-800/80 bg-zinc-950 md:flex">
      {/* Create Project button */}
      <div className="p-2.5">
        <button
          onClick={() => {
            setName('');
            setDesc('');
            setError(null);
            setShowCreate(true);
          }}
          disabled={creating}
          className="flex w-full items-center justify-between rounded-lg border border-zinc-800 bg-zinc-900/70 px-3.5 py-2.5 text-sm font-medium text-zinc-100 transition-colors hover:border-zinc-600 hover:bg-zinc-900 disabled:opacity-50"
        >
          Create Project
          <Plus className="h-4 w-4 text-zinc-500" />
        </button>
      </div>

      {/* Search */}
      <div className="px-2.5 pb-2.5">
        <div className="flex items-center gap-2 rounded-lg border border-zinc-800/80 bg-zinc-900/40 px-3 py-2">
          <Search className="h-3.5 w-3.5 text-zinc-500" />
          <input
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search projects..."
            className="w-full bg-transparent text-xs text-zinc-200 placeholder-zinc-600 outline-none"
          />
        </div>
      </div>

      {/* Projects list */}
      <div className="flex-1 overflow-y-auto px-2.5 pb-3">
        <p className="px-1.5 pb-2 pt-1 text-[10px] font-medium uppercase tracking-wider text-zinc-600">
          Projects
        </p>
        {filtered.length === 0 ? (
          <div className="rounded-lg border border-dashed border-zinc-800 px-3 py-6 text-center text-xs text-zinc-600">
            No projects found
          </div>
        ) : (
          <div className="space-y-0.5">
            {filtered.map((p) => {
              const active = p.id === currentId;
              return (
                <button
                  key={p.id}
                  onClick={() => {
                    if (!active) router.push(`/editor/${p.id}`);
                  }}
                  className={`flex w-full items-center gap-2.5 rounded-lg px-3 py-2 text-left transition-colors ${
                    active
                      ? 'bg-zinc-900 text-zinc-100'
                      : 'text-zinc-400 hover:bg-zinc-900/60 hover:text-zinc-200'
                  }`}
                >
                  {active ? (
                    <MessageSquare className="h-3.5 w-3.5 shrink-0 text-zinc-300" />
                  ) : (
                    <Folder className="h-3.5 w-3.5 shrink-0 text-zinc-600" />
                  )}
                  <span className="min-w-0 flex-1">
                    <span className="block truncate text-[13px] leading-tight">
                      {p.name || 'Untitled project'}
                    </span>
                    <span className="block truncate text-[10px] text-zinc-600">
                      {timeAgo((p as unknown as { updated_at?: string }).updated_at) ||
                        timeAgo((p as unknown as { created_at?: string }).created_at)}
                    </span>
                  </span>
                </button>
              );
            })}
          </div>
        )}
      </div>

      {/* Footer */}
      <div className="border-t border-zinc-800/80 p-2.5">
        <button
          onClick={onClose}
          className="w-full rounded-lg px-3 py-2 text-left text-xs text-zinc-500 transition-colors hover:bg-zinc-900 hover:text-zinc-300"
        >
          Collapse sidebar
        </button>
      </div>

      {/* Create Project modal */}
      {showCreate && (
        <div className="absolute inset-0 z-50 flex items-center justify-center bg-black/70 backdrop-blur-sm">
          <div className="w-[calc(100%-2rem)] max-w-xs rounded-2xl border border-zinc-800 bg-zinc-950 p-5 shadow-2xl shadow-black/70">
            <div className="mb-4 flex items-center justify-between">
              <h3 className="text-sm font-semibold text-zinc-100">Create New Project</h3>
              <button
                onClick={() => setShowCreate(false)}
                className="rounded-md p-1 text-zinc-500 transition-colors hover:bg-zinc-900 hover:text-zinc-200"
                aria-label="Close"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
            <form onSubmit={handleCreate} className="space-y-3">
              <div>
                <label className="mb-1 block text-[11px] font-medium text-zinc-400">
                  Project Name
                </label>
                <input
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  placeholder="e.g. Habit Tracker"
                  autoFocus
                  className="w-full rounded-lg border border-zinc-800 bg-zinc-900 px-3 py-2 text-xs text-zinc-100 placeholder-zinc-600 outline-none focus:border-zinc-600"
                />
              </div>
              <div>
                <label className="mb-1 block text-[11px] font-medium text-zinc-400">
                  Description
                </label>
                <textarea
                  value={desc}
                  onChange={(e) => setDesc(e.target.value)}
                  rows={2}
                  placeholder="What do you want to build?"
                  className="w-full resize-none rounded-lg border border-zinc-800 bg-zinc-900 px-3 py-2 text-xs text-zinc-100 placeholder-zinc-600 outline-none focus:border-zinc-600"
                />
              </div>
              {error && <p className="text-[11px] text-rose-400">{error}</p>}
              <div className="flex gap-2 pt-1">
                <button
                  type="button"
                  onClick={() => setShowCreate(false)}
                  className="flex-1 rounded-lg border border-zinc-800 px-3 py-2 text-xs text-zinc-300 transition-colors hover:bg-zinc-900"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={!name.trim() || submitting}
                  className="cta-glow flex-1 rounded-lg bg-white px-3 py-2 text-xs font-semibold text-black transition-colors hover:bg-zinc-200 disabled:opacity-40"
                >
                  {submitting ? 'Creating…' : 'Create Project'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </aside>
  );
}
