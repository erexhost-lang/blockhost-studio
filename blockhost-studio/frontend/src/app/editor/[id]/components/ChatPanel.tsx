'use client';

import React, { useState, useEffect, useRef } from 'react';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import {
  ArrowUp,
  Bot,
  Check,
  ChevronDown,
  Clock,
  Database,
  FileText,
  Key,
  Loader2,
  Mic,
  Package,
  Plus,
  Search,
  Terminal,
  FileInput,
} from 'lucide-react';
import { ChatMessage } from '@/lib/api';

interface ChatPanelProps {
  projectId: string;
  messages: ChatMessage[];
  onSendMessage: (text: string) => void;
  isStreaming: boolean;
  streamingStatus: string;
  onOpenSettings: () => void;
}

const STARTER_PROMPTS = [
  'Build a hero section with a feature grid',
  'Create an interactive dashboard with cards',
  'Add a dark mode theme switcher',
  'Create a database table & CRUD form',
];

const FOLLOW_UPS = [
  'Make it responsive',
  'Polish the design',
  'Add input validation',
  'Write tests for it',
];

function toolActionLabel(tool: string, done: boolean): string {
  const map: Record<string, [string, string]> = {
    write_file: ['Writing file', 'Wrote file'],
    edit_file: ['Editing file', 'Edited file'],
    read_file: ['Reading file', 'Read file'],
    delete_file: ['Deleting file', 'Deleted file'],
    list_files: ['Listing files', 'Listed files'],
    execute_sql: ['Running SQL', 'Ran SQL'],
    install_package: ['Installing package', 'Installed package'],
    verify_workspace: ['Verifying build', 'Verified build'],
    read_sandbox_logs: ['Reading logs', 'Read logs'],
  };
  const pair = map[tool];
  if (!pair) return done ? tool : `${tool}…`;
  return done ? pair[1] : pair[0];
}

function toolIcon(tool: string) {
  if (tool === 'execute_sql') return Database;
  if (tool === 'read_sandbox_logs' || tool === 'verify_workspace') return Terminal;
  if (tool === 'install_package') return Package;
  if (tool === 'read_file') return FileInput;
  return FileText;
}

/** One compact action row: icon + label + detail + check/spinner. */
function ActionRow({
  icon: Icon,
  label,
  detail,
  done,
}: {
  icon: React.ComponentType<{ className?: string }>;
  label: string;
  detail?: string;
  done: boolean;
}) {
  return (
    <div className="flex items-start gap-2 py-1">
      {done ? (
        <span className="mt-0.5 flex h-4 w-4 shrink-0 items-center justify-center rounded-full border border-zinc-600">
          <Check className="h-2.5 w-2.5 text-zinc-300" />
        </span>
      ) : (
        <Loader2 className="mt-0.5 h-4 w-4 shrink-0 animate-spin text-zinc-500" />
      )}
      <div className="min-w-0">
        <p className={`text-xs leading-snug ${done ? 'text-zinc-300' : 'text-zinc-400'}`}>
          {label}
        </p>
        {detail && (
          <p className="truncate font-mono text-[10px] text-zinc-500">{detail}</p>
        )}
      </div>
    </div>
  );
}

/** Collapsed "Thought for Ns" row — expands to the full reasoning on click. */
function ThoughtRow({ reasoning, active }: { reasoning: string; active: boolean }) {
  const [open, setOpen] = useState(false);
  const [secs, setSecs] = useState<number | null>(null);
  const startRef = useRef<number | null>(null);

  useEffect(() => {
    if (active) {
      if (startRef.current === null) startRef.current = Date.now();
      const t = setInterval(() => {
        if (startRef.current !== null) {
          setSecs(Math.max(1, Math.round((Date.now() - startRef.current) / 1000)));
        }
      }, 1000);
      return () => clearInterval(t);
    }
    if (startRef.current !== null) {
      setSecs(Math.max(1, Math.round((Date.now() - startRef.current) / 1000)));
    }
  }, [active]);

  const bodyRef = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (open && bodyRef.current) bodyRef.current.scrollTop = bodyRef.current.scrollHeight;
  }, [open, reasoning]);

  return (
    <div className="py-1.5">
      <button
        onClick={() => setOpen((v) => !v)}
        className="group flex w-full items-start gap-2.5 text-left"
      >
        {active ? (
          <Loader2 className="mt-0.5 h-4 w-4 shrink-0 animate-spin text-zinc-500" />
        ) : (
          <Clock className="mt-0.5 h-4 w-4 shrink-0 text-zinc-600" />
        )}
        <span
          className={`text-xs leading-snug ${
            active ? 'text-zinc-300' : 'text-zinc-500 group-hover:text-zinc-300'
          }`}
        >
          {active ? (
            <>
              Thinking
              {secs !== null && secs > 0 ? ` · ${secs}s` : ''}
              <span className="ml-0.5 animate-pulse">…</span>
            </>
          ) : secs !== null ? (
            `Thought for ${secs}s`
          ) : (
            'Thought'
          )}
        </span>
        <ChevronDown
          className={`ml-auto mt-0.5 h-3.5 w-3.5 shrink-0 text-zinc-600 transition-transform ${
            open ? 'rotate-180' : ''
          }`}
        />
      </button>
      {open && (
        <div
          ref={bodyRef}
          className="ml-6 mt-1.5 max-h-40 overflow-y-auto whitespace-pre-wrap border-l border-zinc-800 pl-3 font-mono text-[11px] leading-relaxed text-zinc-500"
        >
          {reasoning}
        </div>
      )}
    </div>
  );
}

export default function ChatPanel({
  projectId,
  messages,
  onSendMessage,
  isStreaming,
  streamingStatus,
  onOpenSettings,
}: ChatPanelProps) {
  const [input, setInput] = useState('');
  const messagesContainerRef = useRef<HTMLDivElement>(null);
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  const scrollToBottom = () => {
    if (messagesContainerRef.current) {
      messagesContainerRef.current.scrollTop = messagesContainerRef.current.scrollHeight;
    }
  };

  useEffect(() => {
    scrollToBottom();
  }, [messages, streamingStatus, isStreaming]);

  const handleSubmit = (e?: React.FormEvent) => {
    e?.preventDefault();
    const text = input.trim();
    if (!text || isStreaming) return;
    onSendMessage(text);
    setInput('');
    if (textareaRef.current) {
      textareaRef.current.style.height = 'auto';
    }
  };

  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSubmit();
    }
  };

  const handleInputResize = (e: React.ChangeEvent<HTMLTextAreaElement>) => {
    setInput(e.target.value);
    e.target.style.height = 'auto';
    e.target.style.height = `${Math.min(e.target.scrollHeight, 160)}px`;
  };

  const showFollowUps = !isStreaming && messages.length > 0;

  return (
    <div className="flex h-full flex-col overflow-hidden border-r border-zinc-800/80 bg-zinc-950">
      {/* Header */}
      <div className="flex h-12 shrink-0 items-center justify-between border-b border-zinc-800/80 bg-zinc-900/40 px-4">
        <div className="flex items-center gap-2">
          <span className="flex h-5 w-5 items-center justify-center rounded-md border border-zinc-800 bg-zinc-900 text-zinc-300">
            <Bot className="h-3.5 w-3.5" />
          </span>
          <span className="text-xs font-semibold text-zinc-200">Assistant</span>
          <span className="font-mono text-[10px] text-zinc-600">LangGraph</span>
        </div>

        <button
          onClick={onOpenSettings}
          title="Configure API key / model"
          className="flex items-center gap-1 rounded-lg px-2 py-1 font-mono text-[10px] text-zinc-400 transition-colors hover:bg-zinc-800 hover:text-zinc-200"
        >
          <Key className="h-3 w-3" />
          <span>API Key</span>
        </button>
      </div>

      {/* Messages Feed */}
      <div ref={messagesContainerRef} className="flex-1 space-y-5 overflow-y-auto p-4">
        {messages.length === 0 ? (
          /* Empty / Welcome state */
          <div className="flex h-full flex-col items-center justify-center space-y-4 p-4 text-center">
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img src="/leaf-logo.svg" alt="" className="h-10 w-10 object-contain brightness-125" />
            <div>
              <h3 className="text-base font-semibold text-white">How can Studio help?</h3>
              <p className="mx-auto mt-1 max-w-xs text-xs leading-relaxed text-zinc-400">
                Describe the web app, UI components, or logic you want to build. Studio generates
                full-stack code and deploys it live.
              </p>
            </div>

            <div className="w-full max-w-sm space-y-2 pt-2">
              {STARTER_PROMPTS.map((prompt, idx) => (
                <button
                  key={idx}
                  onClick={() => {
                    setInput(prompt);
                    textareaRef.current?.focus();
                  }}
                  className="w-full rounded-xl border border-zinc-800 bg-zinc-900/60 p-2.5 text-left text-xs text-zinc-300 transition-colors hover:border-zinc-600 hover:bg-zinc-900"
                >
                  {prompt}
                </button>
              ))}
            </div>
          </div>
        ) : (
          messages.map((msg, i) => {
            const isLast = i === messages.length - 1;
            const activities = (msg.tool_calls?.activities || []) as any[];
            const reasoningActive = Boolean(isStreaming && isLast && !msg.content && msg.reasoning);
            const hasActionCard = Boolean(msg.reasoning) || activities.length > 0;

            return (
              <div key={i} className="space-y-3">
                {/* User message: compact right-aligned bubble */}
                {msg.role === 'user' ? (
                  <div className="flex justify-end">
                    <div className="max-w-[85%] whitespace-pre-wrap rounded-2xl rounded-br-md bg-zinc-800 px-3 py-2 text-xs leading-relaxed text-zinc-100">
                      {msg.content}
                    </div>
                  </div>
                ) : (
                  <>
                    {/* Action history card */}
                    {hasActionCard && (
                      <div className="overflow-hidden rounded-xl border border-zinc-800/80 bg-zinc-900/40">
                        <div className="flex items-center gap-2 border-b border-zinc-800/60 px-3.5 py-2 text-[11px] font-medium text-zinc-500">
                          <Terminal className="h-3 w-3" />
                          Action history
                          {reasoningActive && (
                            <span className="ml-auto animate-pulse font-mono text-[10px] text-zinc-600">
                              live
                            </span>
                          )}
                        </div>
                        <div className="px-3.5 py-1.5">
                          {msg.reasoning && (
                            <ThoughtRow reasoning={msg.reasoning} active={reasoningActive} />
                          )}
                          {activities.map((act: any, actIdx: number) => {
                            const done = act.status !== 'running';
                            const detail =
                              act.input?.file_path ||
                              act.input?.package_name ||
                              act.input?.sql_query?.slice(0, 60) ||
                              '';
                            return (
                              <ActionRow
                                key={actIdx}
                                icon={toolIcon(act.tool)}
                                label={toolActionLabel(act.tool, done)}
                                detail={detail}
                                done={done || !isStreaming}
                              />
                            );
                          })}
                          {/* Live working row while tools/reasoning stream */}
                          {isStreaming &&
                            isLast &&
                            streamingStatus &&
                            !streamingStatus.startsWith('Thinking') && (
                              <ActionRow
                                icon={Search}
                                label={streamingStatus}
                                done={false}
                              />
                            )}
                        </div>
                      </div>
                    )}

                    {/* Streaming indicator when nothing actionable yet */}
                    {!hasActionCard && isStreaming && isLast && (
                      <div className="flex items-center gap-2.5 py-1">
                        <Loader2 className="h-4 w-4 shrink-0 animate-spin text-zinc-500" />
                        <span className="text-xs text-zinc-400">
                          {streamingStatus || 'Working…'}
                        </span>
                      </div>
                    )}

                    {/* Assistant final text — plain, no bubble */}
                    {msg.content && (
                      <div className="prose prose-invert max-w-none prose-p:leading-relaxed prose-pre:rounded-lg prose-pre:border prose-pre:border-zinc-800 prose-pre:bg-zinc-950 prose-headings:text-zinc-100" style={{ fontSize: "12px" }}>
                        <ReactMarkdown remarkPlugins={[remarkGfm]}>{msg.content}</ReactMarkdown>
                      </div>
                    )}

                    {/* Configure LLM helper */}
                    {msg.content && msg.content.includes('Settings > Configure LLM') && (
                      <button
                        onClick={onOpenSettings}
                        className="inline-flex items-center gap-1.5 rounded-lg border border-zinc-700 bg-zinc-900 px-3 py-1.5 text-xs font-medium text-zinc-200 transition-colors hover:border-zinc-500"
                      >
                        <Key className="h-3.5 w-3.5" />
                        <span>Configure LLM / API Key</span>
                      </button>
                    )}
                  </>
                )}
              </div>
            );
          })
        )}
      </div>

      {/* Follow-up suggestions */}
      {showFollowUps && (
        <div className="flex flex-wrap gap-2 px-4 pb-2">
          {FOLLOW_UPS.map((f) => (
            <button
              key={f}
              onClick={() => onSendMessage(f)}
              className="rounded-full border border-zinc-800 bg-zinc-900/50 px-3 py-1.5 text-[11px] text-zinc-400 transition-colors hover:border-zinc-600 hover:text-zinc-200"
            >
              {f}
            </button>
          ))}
        </div>
      )}

      {/* Input — Firebase-Studio style */}
      <div className="shrink-0 p-3">
        <form
          onSubmit={handleSubmit}
          className="flex items-end gap-2 rounded-2xl border border-zinc-800 bg-zinc-900/60 px-3 py-2.5 transition-colors focus-within:border-zinc-600"
        >
          <span
            className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full border border-zinc-800 text-zinc-500"
            title="Attach (coming soon)"
          >
            <Plus className="h-4 w-4" />
          </span>
          <textarea
            ref={textareaRef}
            rows={1}
            value={input}
            onChange={handleInputResize}
            onKeyDown={handleKeyDown}
            placeholder="Make changes, add new features, ask for anything"
            className="max-h-36 flex-1 resize-none bg-transparent py-2 text-xs text-white placeholder:text-zinc-600 focus:outline-none"
          />
          <button
            type="button"
            className="hidden h-8 w-8 shrink-0 items-center justify-center rounded-full text-zinc-500 transition-colors hover:text-zinc-300 sm:flex"
            title="Voice input (coming soon)"
          >
            <Mic className="h-4 w-4" />
          </button>
          <button
            type="submit"
            disabled={!input.trim() || isStreaming}
            className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-white text-black transition-colors hover:bg-zinc-200 disabled:bg-zinc-800 disabled:text-zinc-600"
          >
            {isStreaming ? (
              <Loader2 className="h-4 w-4 animate-spin" />
            ) : (
              <ArrowUp className="h-4 w-4" />
            )}
          </button>
        </form>
        <p className="mt-1.5 text-center text-[10px] text-zinc-700">
          Enter to send · Shift+Enter for a new line
        </p>
      </div>
    </div>
  );
}
