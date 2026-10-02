'use client';

import React, { useState, useEffect, useRef } from 'react';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import { 
  Send, 
  Sparkles, 
  Bot, 
  User as UserIcon, 
  Loader2, 
  Key, 
  Terminal,
  AlertCircle,
  CheckCircle2,
  Code2
} from 'lucide-react';
import { ChatMessage, getToken } from '@/lib/api';

interface ChatPanelProps {
  projectId: string;
  messages: ChatMessage[];
  onSendMessage: (text: string) => void;
  isStreaming: boolean;
  streamingStatus: string;
  onOpenSettings: () => void;
}

const STARTER_PROMPTS = [
  '🎨 Build modern hero & features page',
  '📊 Create interactive dashboard with cards',
  '🌙 Add dark mode theme switcher',
  '🗄️ Create a database table & CRUD form',
];

function ReasoningBlock({
  reasoning,
  isStreaming,
}: {
  reasoning: string;
  isStreaming: boolean;
}) {
  const containerRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (isStreaming && containerRef.current) {
      containerRef.current.scrollTop = containerRef.current.scrollHeight;
    }
  }, [reasoning, isStreaming]);

  return (
    <details open className="rounded-xl bg-zinc-950/80 border border-purple-500/20 p-2.5 text-xs group">
      <summary className="flex items-center gap-2 cursor-pointer font-mono text-[11px] text-purple-300 font-semibold select-none list-none">
        <Sparkles className="w-3.5 h-3.5 text-purple-400 animate-pulse shrink-0" />
        <span>Thinking Process</span>
        {isStreaming ? (
          <span className="text-[10px] font-normal text-purple-400/90 animate-pulse ml-1">
            (Live Thinking & Planning...)
          </span>
        ) : (
          <span className="text-[10px] font-normal text-zinc-500 ml-1">
            (Completed)
          </span>
        )}
        <span className="text-[10px] text-zinc-500 font-normal ml-auto group-open:hidden">
          (click to expand)
        </span>
      </summary>
      <div
        ref={containerRef}
        className="mt-2 text-zinc-400 font-mono text-[11px] leading-relaxed whitespace-pre-wrap max-h-60 overflow-y-auto pl-2 border-l border-purple-500/30"
      >
        {reasoning}
        {isStreaming && (
          <span className="inline-block w-1.5 h-3 ml-1 bg-purple-400 animate-pulse align-middle" />
        )}
      </div>
    </details>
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
  }, [messages, streamingStatus]);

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
    e.target.style.height = `${Math.min(e.target.scrollHeight, 180)}px`;
  };

  return (
    <div className="flex flex-col h-full bg-zinc-950 border-r border-zinc-800/80 overflow-hidden">
      {/* Header */}
      <div className="h-12 border-b border-zinc-800/80 px-4 flex items-center justify-between bg-zinc-900/40 shrink-0">
        <div className="flex items-center gap-2">
          <div className="w-5 h-5 rounded-md bg-pink-500/10 border border-pink-500/20 flex items-center justify-center text-pink-400">
            <Bot className="w-3.5 h-3.5" />
          </div>
          <span className="text-xs font-bold text-zinc-200">AI Assistant</span>
          <span className="text-[10px] text-zinc-500 font-mono">LangGraph</span>
        </div>

        <button
          onClick={onOpenSettings}
          title="Configure API key / model"
          className="flex items-center gap-1 px-2 py-1 rounded-lg text-[10px] font-mono text-zinc-400 hover:text-zinc-200 hover:bg-zinc-800 transition-colors"
        >
          <Key className="w-3 h-3 text-pink-400" />
          <span>API Key</span>
        </button>
      </div>

      {/* Messages Feed */}
      <div ref={messagesContainerRef} className="flex-1 overflow-y-auto p-4 space-y-4">
        {messages.length === 0 ? (
          /* Empty / Welcome state */
          <div className="h-full flex flex-col justify-center items-center text-center p-4 space-y-4">
            <div className="w-12 h-12 rounded-2xl bg-gradient-to-br from-pink-500 to-rose-600 flex items-center justify-center text-white shadow-xl shadow-pink-500/20">
              <Sparkles className="w-6 h-6" />
            </div>
            <div>
              <h3 className="text-base font-bold text-white">How can Studio help?</h3>
              <p className="text-xs text-zinc-400 max-w-xs mt-1 leading-relaxed">
                Describe the web app, UI components, or logic you want to build. Studio generates full-stack code and deploys it live.
              </p>
            </div>

            {/* Quick Starters */}
            <div className="w-full max-w-sm space-y-2 pt-2">
              {STARTER_PROMPTS.map((prompt, idx) => (
                <button
                  key={idx}
                  onClick={() => {
                    setInput(prompt);
                    textareaRef.current?.focus();
                  }}
                  className="w-full text-left p-2.5 rounded-xl bg-zinc-900 hover:bg-zinc-800/80 border border-zinc-800 text-xs text-zinc-300 transition-all hover:border-pink-500/30"
                >
                  {prompt}
                </button>
              ))}
            </div>
          </div>
        ) : (
          messages.map((msg, i) => (
            <div
              key={i}
              className={`flex gap-3 text-sm ${
                msg.role === 'user' ? 'justify-end' : 'justify-start'
              }`}
            >
              {msg.role !== 'user' && (
                <div className="w-6 h-6 rounded-lg bg-pink-500/10 border border-pink-500/20 flex items-center justify-center text-pink-400 shrink-0 mt-0.5">
                  <Bot className="w-3.5 h-3.5" />
                </div>
              )}

              <div
                className={`max-w-[85%] rounded-2xl px-4 py-3 text-xs leading-relaxed ${
                  msg.role === 'user'
                    ? 'bg-gradient-to-r from-pink-500 to-rose-600 text-white shadow-md shadow-pink-500/15'
                    : 'bg-zinc-900 border border-zinc-800 text-zinc-200 shadow-sm'
                }`}
              >
                {msg.role === 'user' ? (
                  <p className="whitespace-pre-wrap">{msg.content}</p>
                ) : (
                  <div className="space-y-2.5">
                    {/* Tool Activities Badge List */}
                    {msg.tool_calls?.activities && msg.tool_calls.activities.length > 0 && (
                      <div className="space-y-1.5 pb-2 border-b border-zinc-800/80">
                        {msg.tool_calls.activities.map((act: any, actIdx: number) => {
                          const filePath = act.input?.file_path || act.file_path;
                          const isDone = act.status !== 'running';
                          return (
                            <div
                              key={actIdx}
                              className="flex items-center gap-2 px-2.5 py-1.5 rounded-lg bg-zinc-950/70 border border-zinc-800 font-mono text-[11px]"
                            >
                              {isDone ? (
                                <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400 shrink-0" />
                              ) : (
                                <Loader2 className="w-3.5 h-3.5 text-pink-400 animate-spin shrink-0" />
                              )}
                              <span className="text-zinc-400">
                                {act.tool === 'write_file' ? (isDone ? 'Saved' : 'Saving') : act.tool === 'edit_file' ? (isDone ? 'Updated' : 'Updating') : act.tool}
                              </span>
                              {filePath && (
                                <span className="text-pink-300 font-bold truncate">{filePath}</span>
                              )}
                            </div>
                          );
                        })}
                      </div>
                    )}

                    {/* Collapsible Reasoning Process Block (DeepSeek / GLM / NVIDIA Thinking) */}
                    {msg.reasoning && (
                      <ReasoningBlock
                        reasoning={msg.reasoning}
                        isStreaming={Boolean(isStreaming && i === messages.length - 1 && !msg.content)}
                      />
                    )}

                    {/* Thinking/Generating State when content and reasoning are empty during stream */}
                    {!msg.content && !msg.reasoning && isStreaming && i === messages.length - 1 && (
                      <div className="flex items-center gap-2 text-zinc-400 py-1">
                        <Loader2 className="w-3.5 h-3.5 animate-spin text-pink-400 shrink-0" />
                        <span className="italic">{streamingStatus || 'Studio is writing code & applying changes...'}</span>
                      </div>
                    )}

                    {/* Markdown Message Content */}
                    {msg.content && (
                      <div className="prose prose-invert prose-xs max-w-none prose-p:leading-relaxed prose-pre:bg-zinc-950 prose-pre:border prose-pre:border-zinc-800">
                        <ReactMarkdown remarkPlugins={[remarkGfm]}>
                          {msg.content}
                        </ReactMarkdown>
                      </div>
                    )}

                    {/* Quick Button to Configure Settings if prompt suggests it */}
                    {msg.content && msg.content.includes('Settings > Configure LLM') && (
                      <div className="pt-1.5">
                        <button
                          onClick={onOpenSettings}
                          className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-pink-500/10 border border-pink-500/30 text-pink-300 hover:bg-pink-500/20 text-xs font-medium transition cursor-pointer"
                        >
                          <Key className="w-3.5 h-3.5" />
                          <span>Configure LLM / API Key</span>
                        </button>
                      </div>
                    )}
                  </div>
                )}
              </div>

              {msg.role === 'user' && (
                <div className="w-6 h-6 rounded-lg bg-zinc-800 flex items-center justify-center text-zinc-300 shrink-0 mt-0.5">
                  <UserIcon className="w-3.5 h-3.5" />
                </div>
              )}
            </div>
          ))
        )}

        {/* Live streaming indicator banner */}
        {isStreaming && (
          <div className="flex items-center gap-2.5 p-3 rounded-xl bg-pink-950/40 border border-pink-500/30 text-pink-300 text-xs animate-pulse">
            <Loader2 className="w-4 h-4 animate-spin text-pink-400 shrink-0" />
            <span className="font-mono text-[11px] truncate">
              {streamingStatus || 'Studio is writing code & applying changes...'}
            </span>
          </div>
        )}
      </div>

      {/* Input Form */}
      <div className="p-3 border-t border-zinc-800/80 bg-zinc-900/40 shrink-0">
        <form onSubmit={handleSubmit} className="relative">
          <textarea
            ref={textareaRef}
            rows={2}
            value={input}
            onChange={handleInputResize}
            onKeyDown={handleKeyDown}
            placeholder="Ask Studio to build a page, component, or fix a bug... (Enter to send, Shift+Enter for newline)"
            className="w-full pl-3.5 pr-12 py-2.5 bg-zinc-950 border border-zinc-800 rounded-xl text-white text-xs placeholder:text-zinc-500 focus:outline-none focus:border-pink-500/80 transition-colors resize-none leading-relaxed"
          />

          <button
            type="submit"
            disabled={!input.trim() || isStreaming}
            className="absolute right-2.5 bottom-2.5 p-2 rounded-lg bg-gradient-to-r from-pink-500 to-rose-600 hover:from-pink-400 hover:to-rose-500 text-white disabled:opacity-40 disabled:pointer-events-none transition-all cursor-pointer shadow-md shadow-pink-500/20"
          >
            {isStreaming ? (
              <Loader2 className="w-3.5 h-3.5 animate-spin" />
            ) : (
              <Send className="w-3.5 h-3.5" />
            )}
          </button>
        </form>
      </div>
    </div>
  );
}
