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
  X,
  Image as ImageIcon,
  Crosshair,
  Settings,
  Sparkles,
} from 'lucide-react';
import { ChatMessage, AssetItem, TargetElement, uploadProjectAsset } from '@/lib/api';
import { BLOCKHOST_MODELS, CustomModelConfig, getCustomModels } from '@/lib/models';

interface ChatPanelProps {
  projectId: string;
  messages: ChatMessage[];
  onSendMessage: (
    text: string,
    images?: string[],
    uploadedAssets?: AssetItem[],
    targetElement?: TargetElement | null
  ) => void;
  isStreaming: boolean;
  streamingStatus: string;
  onOpenSettings: () => void;
  selectedElement?: TargetElement | null;
  onClearSelectedElement?: () => void;
  selectedModel?: string;
  onSelectModel?: (id: string) => void;
  customModelConfig?: CustomModelConfig | null;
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
  selectedElement,
  onClearSelectedElement,
  selectedModel = 'anthropic/claude-3.5-sonnet',
  onSelectModel,
  customModelConfig,
}: ChatPanelProps) {
  const [input, setInput] = useState('');
  const [images, setImages] = useState<string[]>([]);
  const [uploadedAssets, setUploadedAssets] = useState<AssetItem[]>([]);
  const [uploading, setUploading] = useState(false);
  const [modelMenuOpen, setModelMenuOpen] = useState(false);
  const modelMenuRef = useRef<HTMLDivElement>(null);
  const messagesContainerRef = useRef<HTMLDivElement>(null);
  const textareaRef = useRef<HTMLTextAreaElement>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    const handleClickOutside = (e: MouseEvent) => {
      if (modelMenuRef.current && !modelMenuRef.current.contains(e.target as Node)) {
        setModelMenuOpen(false);
      }
    };
    if (modelMenuOpen) {
      document.addEventListener('mousedown', handleClickOutside);
      return () => document.removeEventListener('mousedown', handleClickOutside);
    }
  }, [modelMenuOpen]);

  const processAndUploadFile = async (file: File) => {
    if (!file.type.startsWith('image/')) return;
    const reader = new FileReader();
    reader.onload = (event) => {
      const result = event.target?.result as string;
      if (result) {
        setImages((prev) => [...prev, result]);
      }
    };
    reader.readAsDataURL(file);

    setUploading(true);
    try {
      const asset = await uploadProjectAsset(projectId, file);
      setUploadedAssets((prev) => [...prev, asset]);
    } catch (err) {
      console.error('Failed to upload image asset to workspace:', err);
    } finally {
      setUploading(false);
    }
  };

  const handleFileSelect = (e: React.ChangeEvent<HTMLInputElement>) => {
    const files = e.target.files;
    if (!files || files.length === 0) return;
    Array.from(files).forEach((file) => {
      processAndUploadFile(file);
    });
    e.target.value = '';
  };

  const handlePaste = (e: React.ClipboardEvent<HTMLTextAreaElement>) => {
    const items = e.clipboardData?.items;
    if (!items) return;
    for (let i = 0; i < items.length; i++) {
      if (items[i].type.startsWith('image/')) {
        const file = items[i].getAsFile();
        if (file) {
          processAndUploadFile(file);
        }
      }
    }
  };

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
    if ((!text && images.length === 0) || isStreaming || uploading) return;

    let defaultPrompt = '';
    if (selectedElement) {
      defaultPrompt = `Update the selected <${selectedElement.tag}> element.`;
    } else if (uploadedAssets.length > 0) {
      defaultPrompt = `Please use my uploaded image (${uploadedAssets[0].filename}) in the application.`;
    } else {
      defaultPrompt = 'Please inspect the attached reference image and build the exact design in the workspace.';
    }

    onSendMessage(
      text || defaultPrompt,
      images.length > 0 ? images : undefined,
      uploadedAssets.length > 0 ? uploadedAssets : undefined,
      selectedElement
    );
    setInput('');
    setImages([]);
    setUploadedAssets([]);
    onClearSelectedElement?.();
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

  const customModels = typeof window !== 'undefined' ? getCustomModels() : [];
  const selectedCustom = selectedModel?.startsWith('custom::')
    ? customModels.find((m) => m.model === selectedModel.replace('custom::', ''))
    : (selectedModel === 'custom' ? (customModelConfig || customModels[0]) : null);
  const isCustomSelected = Boolean(selectedCustom);
  const activeBlockhostModel = BLOCKHOST_MODELS.find((m) => m.id === selectedModel);
  const hasCustomConfig = customModels.length > 0 || Boolean(
    customModelConfig && (customModelConfig.apiKey || customModelConfig.model)
  );

  const activeModelDisplay = isCustomSelected && selectedCustom
    ? {
        name: selectedCustom.label || selectedCustom.model || 'Custom Model',
        badge: 'BYOK',
        isCustom: true,
      }
    : activeBlockhostModel
    ? {
        name: activeBlockhostModel.name,
        badge: activeBlockhostModel.badge || activeBlockhostModel.provider,
        isCustom: false,
      }
    : {
        name: 'Claude 3.5 Sonnet',
        badge: 'Popular',
        isCustom: false,
      };

  return (
    <div className="flex h-full flex-col overflow-hidden border-r border-zinc-800/80 bg-zinc-950">
      {/* Header */}
      <div className="flex h-12 shrink-0 items-center justify-between border-b border-zinc-800/80 bg-zinc-900/40 px-3">
        {/* Model Selector Dropdown */}
        <div className="relative" ref={modelMenuRef}>
          <button
            type="button"
            onClick={() => setModelMenuOpen((open) => !open)}
            aria-label="Select AI model"
            className="flex items-center gap-1.5 rounded-lg border border-zinc-800 bg-zinc-900/90 px-2.5 py-1.5 text-xs font-medium text-zinc-200 transition hover:border-zinc-700 hover:bg-zinc-800"
          >
            {activeModelDisplay.isCustom ? (
              <span className="flex h-4 w-4 items-center justify-center rounded bg-amber-500/20 text-[10px]">
                🔑
              </span>
            ) : (
              <Sparkles className="h-3.5 w-3.5 text-emerald-400" />
            )}
            <span className="max-w-[130px] truncate font-medium">
              {activeModelDisplay.name}
            </span>
            <ChevronDown
              className={`h-3 w-3 text-zinc-400 transition-transform ${
                modelMenuOpen ? 'rotate-180' : ''
              }`}
            />
          </button>

          {/* Model Selector Menu */}
          {modelMenuOpen && (
            <div className="absolute left-0 top-full z-50 mt-1.5 w-72 max-h-[380px] overflow-y-auto rounded-xl border border-zinc-800 bg-zinc-950 p-1.5 shadow-2xl animate-in fade-in zoom-in-95 duration-100">
              {/* Group 1: Blockhost Models */}
              <div className="flex items-center justify-between px-2 py-1 text-[10px] font-semibold uppercase tracking-wider text-zinc-400">
                <span className="flex items-center gap-1">
                  <Sparkles className="h-3 w-3 text-emerald-400" /> Blockhost Models
                </span>
                <span className="rounded bg-emerald-500/10 px-1.5 py-0.5 font-mono text-[9px] text-emerald-400">
                  Credits
                </span>
              </div>
              <div className="mt-1 space-y-0.5">
                {BLOCKHOST_MODELS.map((m) => {
                  const isSelected = selectedModel === m.id;
                  return (
                    <button
                      key={m.id}
                      type="button"
                      onClick={() => {
                        onSelectModel?.(m.id);
                        setModelMenuOpen(false);
                      }}
                      className={`flex w-full items-start justify-between rounded-lg px-2 py-1.5 text-left text-xs transition ${
                        isSelected
                          ? 'bg-zinc-800/90 text-white font-medium'
                          : 'text-zinc-300 hover:bg-zinc-900 hover:text-white'
                      }`}
                    >
                      <div className="min-w-0 pr-2">
                        <div className="flex items-center gap-1.5">
                          <span className="truncate">{m.name}</span>
                          {m.badge && (
                            <span className="rounded bg-zinc-800 px-1 py-0.2 text-[9px] text-zinc-400">
                              {m.badge}
                            </span>
                          )}
                        </div>
                        <div className="truncate text-[10px] text-zinc-500">
                          {m.description}
                        </div>
                      </div>
                      {isSelected && (
                        <Check className="mt-0.5 h-3.5 w-3.5 shrink-0 text-emerald-400" />
                      )}
                    </button>
                  );
                })}
              </div>

              {/* Group 2: Your Models (BYOK) */}
              <div className="mt-2 flex items-center justify-between border-t border-zinc-800/80 px-2 pt-2 pb-1 text-[10px] font-semibold uppercase tracking-wider text-zinc-400">
                <span className="flex items-center gap-1">
                  <Key className="h-3 w-3 text-amber-400" /> Your Models
                </span>
                <span className="rounded bg-amber-500/10 px-1.5 py-0.5 font-mono text-[9px] text-amber-400">
                  BYOK
                </span>
              </div>

              <div className="mt-1">
                {customModels.length > 0 ? (
                  <>
                    {customModels.map((cm) => {
                      const modelKey = `custom::${cm.model}`;
                      const isSelected = selectedModel === modelKey || (selectedModel === 'custom' && customModels[0].model === cm.model);
                      return (
                        <button
                          key={cm.model}
                          type="button"
                          onClick={() => {
                            onSelectModel?.(modelKey);
                            setModelMenuOpen(false);
                          }}
                          className={`flex w-full items-start justify-between rounded-lg px-2 py-1.5 text-left text-xs transition ${
                            isSelected
                              ? 'bg-zinc-800/90 text-white font-medium'
                              : 'text-zinc-300 hover:bg-zinc-900 hover:text-white'
                          }`}
                        >
                          <div className="min-w-0 pr-2">
                            <div className="flex items-center gap-1.5">
                              <span className="truncate">
                                {cm.label || cm.model}
                              </span>
                              <span className="rounded bg-amber-500/10 px-1 py-0.2 text-[9px] text-amber-400">
                                Custom
                              </span>
                            </div>
                            <div className="truncate text-[10px] text-zinc-500">
                              {cm.model} • {cm.baseUrl || 'Direct API'}
                            </div>
                          </div>
                          {isSelected && (
                            <Check className="mt-0.5 h-3.5 w-3.5 shrink-0 text-amber-400" />
                          )}
                        </button>
                      );
                    })}
                    <button
                      type="button"
                      onClick={() => {
                        setModelMenuOpen(false);
                        onOpenSettings();
                      }}
                      className="mt-1 flex w-full items-center justify-center gap-1 rounded-md py-1 text-[11px] text-zinc-400 transition hover:bg-zinc-900 hover:text-zinc-200"
                    >
                      <Settings className="h-3 w-3" />
                      <span>Manage Models…</span>
                    </button>
                  </>
                ) : (
                  <button
                    type="button"
                    onClick={() => {
                      setModelMenuOpen(false);
                      onOpenSettings();
                    }}
                    className="flex w-full items-center gap-2 rounded-lg border border-dashed border-zinc-800 bg-zinc-900/40 p-2 text-left transition hover:border-zinc-700 hover:bg-zinc-900"
                  >
                    <div className="flex h-6 w-6 shrink-0 items-center justify-center rounded bg-amber-500/10 text-amber-400">
                      <Plus className="h-3.5 w-3.5" />
                    </div>
                    <div>
                      <div className="text-xs font-medium text-zinc-300">
                        Add Custom Model / Key
                      </div>
                      <div className="text-[10px] text-zinc-500">
                        Use your own OpenAI, Anthropic, or DeepSeek API key
                      </div>
                    </div>
                  </button>
                )}
              </div>
            </div>
          )}
        </div>

        {/* Right side: Settings button */}
        <div className="flex items-center gap-1">
          <button
            onClick={onOpenSettings}
            title="Settings (API Key & LLM)"
            className="flex h-7 w-7 items-center justify-center rounded-lg border border-zinc-800/80 bg-zinc-900/60 text-zinc-400 transition-colors hover:border-zinc-700 hover:bg-zinc-800 hover:text-zinc-200"
          >
            <Settings className="h-3.5 w-3.5" />
          </button>
        </div>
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
                      {msg.images && msg.images.length > 0 && (
                        <div className="mb-2 flex flex-wrap gap-1.5">
                          {msg.images.map((img, imgIdx) => (
                            <img
                              key={imgIdx}
                              src={img}
                              alt="Attachment"
                              className="max-h-40 rounded-lg border border-zinc-700 object-contain"
                            />
                          ))}
                        </div>
                      )}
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
        {/* Selected Element Pill for Click-to-Inspect */}
        {selectedElement && (
          <div className="mb-2 flex items-center justify-between px-3 py-1.5 bg-pink-950/40 border border-pink-500/40 rounded-xl text-xs text-pink-300 animate-in fade-in">
            <div className="flex items-center gap-1.5 truncate">
              <Crosshair className="w-3.5 h-3.5 text-pink-400 shrink-0" />
              <span className="font-mono font-bold text-white">&lt;{selectedElement.tag}&gt;</span>
              <span className="truncate text-zinc-400 text-[11px]">
                {selectedElement.text ? `"${selectedElement.text}"` : selectedElement.className || selectedElement.selector}
              </span>
            </div>
            <button
              type="button"
              onClick={onClearSelectedElement}
              className="text-zinc-400 hover:text-white p-0.5 rounded transition-colors"
              title="Clear target element"
            >
              <X className="w-3.5 h-3.5" />
            </button>
          </div>
        )}

        {/* Thumbnail Preview Bar for Attached Images */}
        {images.length > 0 && (
          <div className="mb-2 flex flex-wrap gap-2 px-1">
            {images.map((img, idx) => {
              const asset = uploadedAssets[idx];
              return (
                <div key={idx} className="relative group rounded-lg overflow-hidden border border-zinc-700 bg-zinc-900 shadow-sm">
                  {/* eslint-disable-next-line @next/next/no-img-element */}
                  <img src={img} alt="Attached reference" className="h-16 w-16 object-cover" />
                  {asset ? (
                    <span className="absolute bottom-0 inset-x-0 truncate bg-black/80 px-1 py-0.5 text-[9px] font-mono text-emerald-400 text-center">
                      {asset.filename}
                    </span>
                  ) : (
                    <span className="absolute bottom-0 inset-x-0 truncate bg-black/80 px-1 py-0.5 text-[9px] font-mono text-zinc-400 text-center flex items-center justify-center gap-1">
                      <Loader2 className="w-2.5 h-2.5 animate-spin" /> Uploading...
                    </span>
                  )}
                  <button
                    type="button"
                    onClick={() => {
                      setImages((prev) => prev.filter((_, i) => i !== idx));
                      setUploadedAssets((prev) => prev.filter((_, i) => i !== idx));
                    }}
                    className="absolute top-1 right-1 rounded-full bg-black/80 p-0.5 text-zinc-300 hover:text-white transition-colors"
                    title="Remove image"
                  >
                    <X className="h-3 w-3" />
                  </button>
                </div>
              );
            })}
          </div>
        )}

        <form
          onSubmit={handleSubmit}
          className="flex items-end gap-2 rounded-2xl border border-zinc-800 bg-zinc-900/60 px-3 py-2.5 transition-colors focus-within:border-zinc-600"
        >
          <input
            ref={fileInputRef}
            type="file"
            accept="image/*"
            multiple
            onChange={handleFileSelect}
            className="hidden"
          />
          <button
            type="button"
            onClick={() => fileInputRef.current?.click()}
            className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full border border-zinc-800 text-zinc-400 hover:text-white hover:border-zinc-600 hover:bg-zinc-800 transition-colors cursor-pointer"
            title="Attach reference image / wireframe"
          >
            <Plus className="h-4 w-4" />
          </button>
          <textarea
            ref={textareaRef}
            rows={1}
            value={input}
            onChange={handleInputResize}
            onKeyDown={handleKeyDown}
            onPaste={handlePaste}
            placeholder="Make changes, ask for anything, or paste an image"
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
            disabled={(!input.trim() && images.length === 0 && !selectedElement) || isStreaming || uploading}
            className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-white text-black transition-colors hover:bg-zinc-200 disabled:bg-zinc-800 disabled:text-zinc-600"
          >
            {isStreaming || uploading ? (
              <Loader2 className="h-4 w-4 animate-spin" />
            ) : (
              <ArrowUp className="h-4 w-4" />
            )}
          </button>
        </form>
        <p className="mt-1.5 text-center text-[10px] text-zinc-700">
          Enter to send · Shift+Enter for a new line · Click + or paste image from clipboard
        </p>
      </div>
    </div>
  );
}
