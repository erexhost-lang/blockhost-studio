'use client';

import React, { useState, useEffect, useRef } from 'react';
import { useParams, useRouter } from 'next/navigation';
import { apiFetch, Project, ChatMessage, getToken } from '@/lib/api';
import EditorTopBar from './components/EditorTopBar';
import ChatPanel from './components/ChatPanel';
import PreviewPanel from './components/PreviewPanel';
import CodePanel from './components/CodePanel';
import LogsPanel from './components/LogsPanel';
import DataStudioPanel from './components/DataStudioPanel';
import { 
  CheckpointsModal, 
  LLMSettingsModal, 
  DeployModal, 
  GitHubModal 
} from './components/Modals';

export default function EditorPage() {
  const params = useParams();
  const router = useRouter();
  const projectId = (params?.id as string) || '';

  const [project, setProject] = useState<Project | null>(null);
  const [loading, setLoading] = useState(true);
  const [activeTab, setActiveTab] = useState<'preview' | 'code' | 'logs' | 'database'>('preview');

  // Chat & Streaming state
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [isStreaming, setIsStreaming] = useState(false);
  const [streamingStatus, setStreamingStatus] = useState('');
  const [previewKey, setPreviewKey] = useState(0);

  // Split-pane Resizer state
  const [chatWidth, setChatWidth] = useState(420);
  const isResizingRef = useRef(false);

  // Modals state
  const [showSettings, setShowSettings] = useState(false);
  const [showCheckpoints, setShowCheckpoints] = useState(false);
  const [showDeploy, setShowDeploy] = useState(false);
  const [showGitHub, setShowGitHub] = useState(false);
  const [isRestarting, setIsRestarting] = useState(false);

  // Load chat width from localStorage
  useEffect(() => {
    if (typeof window !== 'undefined') {
      const savedWidth = localStorage.getItem('trivia_chat_width');
      if (savedWidth) {
        const num = parseInt(savedWidth, 10);
        if (num >= 280 && num <= 800) setChatWidth(num);
      }
    }
  }, []);

  // Fetch project details & message history
  const loadProjectAndMessages = async () => {
    try {
      const proj = await apiFetch<Project>(`/api/projects/${projectId}`);
      setProject(proj);

      const history = await apiFetch<ChatMessage[]>(`/api/projects/${projectId}/messages`);
      setMessages(history || []);
    } catch (err) {
      console.error('Failed to load project:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (!getToken()) {
      router.push('/login');
      return;
    }
    if (projectId) {
      loadProjectAndMessages();
    }
  }, [projectId]);

  // Restart Sandbox
  const handleRestartSandbox = async () => {
    setIsRestarting(true);
    try {
      const res = await apiFetch<{ sandbox_port: number }>(`/api/projects/${projectId}/restart`, {
        method: 'POST',
      });
      if (res?.sandbox_port) {
        setProject((prev) => (prev ? { ...prev, sandbox_port: res.sandbox_port } : null));
        setPreviewKey((k) => k + 1);
      }
    } catch (e) {
      console.error('Failed to restart sandbox:', e);
    } finally {
      setIsRestarting(false);
    }
  };

  // AI Chat Streaming (Server-Sent Events)
  const handleSendMessage = async (text: string) => {
    // Optimistically add user message
    const userMsg: ChatMessage = { role: 'user', content: text };
    setMessages((prev) => [...prev, userMsg]);
    setIsStreaming(true);
    setStreamingStatus('Connecting to agent...');

    // Retrieve local LLM overrides if configured
    let apiKey = '';
    let model = '';
    let baseUrl = '';
    if (typeof window !== 'undefined') {
      apiKey = localStorage.getItem('llm_api_key') || '';
      model = localStorage.getItem('llm_model') || '';
      baseUrl = localStorage.getItem('llm_base_url') || '';
    }

    try {
      const token = getToken();
      const response = await fetch(`/api/projects/${projectId}/chat`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          Authorization: token ? `Bearer ${token}` : '',
        },
        body: JSON.stringify({
          message: text,
          api_key: apiKey || undefined,
          model: model || undefined,
          base_url: baseUrl || undefined,
        }),
      });

      if (!response.ok) {
        const errText = await response.text();
        throw new Error(errText || 'Chat request failed');
      }

      if (!response.body) throw new Error('ReadableStream not supported');

      const reader = response.body.getReader();
      const decoder = new TextDecoder('utf-8');
      let assistantContent = '';
      let assistantReasoning = '';

      // Create initial empty assistant message with tool activity container
      setMessages((prev) => [...prev, { role: 'assistant', content: '', reasoning: '', tool_calls: { activities: [] } }]);

      let updateTimeout: any = null;
      const flushTextUpdate = () => {
        if (updateTimeout) {
          clearTimeout(updateTimeout);
          updateTimeout = null;
        }
        setMessages((prev) => {
          const next = [...prev];
          const last = next[next.length - 1];
          if (last && last.role === 'assistant') {
            next[next.length - 1] = {
              ...last,
              content: assistantContent,
              reasoning: assistantReasoning,
            };
          }
          return next;
        });
      };

      const scheduleTextUpdate = () => {
        if (!updateTimeout) {
          updateTimeout = setTimeout(() => {
            updateTimeout = null;
            flushTextUpdate();
          }, 50);
        }
      };

      let buffer = '';
      while (true) {
        const { done, value } = await reader.read();
        if (done) break;

        buffer += decoder.decode(value, { stream: true });
        const lines = buffer.split('\n');
        buffer = lines.pop() || '';

        for (const line of lines) {
          const trimmed = line.trim();
          if (!trimmed.startsWith('data:')) continue;
          const jsonStr = trimmed.slice(5).trim();
          if (!jsonStr) continue;

          try {
            const data = JSON.parse(jsonStr);

            if (data.type === 'reasoning') {
              assistantReasoning += data.content || '';
              setStreamingStatus('Thinking & reasoning...');
              scheduleTextUpdate();
            } else if (data.type === 'token') {
              assistantContent += data.content || '';
              scheduleTextUpdate();
            } else if (data.type === 'status') {
              setStreamingStatus(data.content || 'Applying changes...');
            } else if (data.type === 'tool_start') {
              flushTextUpdate();
              setStreamingStatus(data.content || `Running ${data.tool}...`);
              setMessages((prev) => {
                const next = [...prev];
                const last = next[next.length - 1];
                if (last && last.role === 'assistant') {
                  const existing = last.tool_calls?.activities || [];
                  next[next.length - 1] = {
                    ...last,
                    tool_calls: {
                      activities: [
                        ...existing,
                        { tool: data.tool, input: data.input, status: 'running' }
                      ]
                    }
                  };
                }
                return next;
              });
            } else if (data.type === 'tool_end') {
              flushTextUpdate();
              setStreamingStatus('Thinking & applying changes...');
              setMessages((prev) => {
                const next = [...prev];
                const last = next[next.length - 1];
                if (last && last.role === 'assistant') {
                  const existing = (last.tool_calls?.activities || []).map((act: any) => {
                    if (act.tool === data.tool && act.status === 'running') {
                      return { ...act, status: 'completed' };
                    }
                    return act;
                  });
                  next[next.length - 1] = {
                    ...last,
                    tool_calls: { activities: existing }
                  };
                }
                return next;
              });
            } else if (data.type === 'error') {
              assistantContent += `\n\n> ⚠️ **Error**: ${data.content}`;
              flushTextUpdate();
            } else if (data.type === 'done') {
              flushTextUpdate();
              // Reload preview & refresh state
              setPreviewKey((k) => k + 1);
            }
          } catch {
            // ignore partial JSON parse error
          }
        }
      }
      flushTextUpdate();
    } catch (e: any) {
      setMessages((prev) => [
        ...prev,
        { role: 'assistant', content: `> ⚠️ **Failed to complete request**: ${e.message}` },
      ]);
    } finally {
      setIsStreaming(false);
      setStreamingStatus('');
      setPreviewKey((k) => k + 1);
    }
  };

  // Draggable Split Divider Handlers
  const startResizing = (e: React.MouseEvent) => {
    isResizingRef.current = true;
    document.body.style.cursor = 'col-resize';
    document.body.style.userSelect = 'none';

    const handleMouseMove = (moveEvent: MouseEvent) => {
      if (!isResizingRef.current) return;
      const newWidth = Math.min(Math.max(moveEvent.clientX, 280), window.innerWidth - 340);
      setChatWidth(newWidth);
    };

    const handleMouseUp = () => {
      isResizingRef.current = false;
      document.body.style.cursor = '';
      document.body.style.userSelect = '';
      window.removeEventListener('mousemove', handleMouseMove);
      window.removeEventListener('mouseup', handleMouseUp);
      if (typeof window !== 'undefined') {
        localStorage.setItem('trivia_chat_width', chatWidth.toString());
      }
    };

    window.addEventListener('mousemove', handleMouseMove);
    window.addEventListener('mouseup', handleMouseUp);
  };

  return (
    <div className="flex flex-col h-screen w-screen overflow-hidden bg-zinc-950 select-none">
      {/* Top IDE Bar */}
      <EditorTopBar
        project={project}
        activeTab={activeTab}
        setActiveTab={setActiveTab}
        onRestartSandbox={handleRestartSandbox}
        onOpenSettings={() => setShowSettings(true)}
        onOpenCheckpoints={() => setShowCheckpoints(true)}
        onOpenDeploy={() => setShowDeploy(true)}
        onOpenGitHub={() => setShowGitHub(true)}
        isRestarting={isRestarting}
      />

      {/* Main Dual-Pane Body */}
      <div className="flex-1 flex overflow-hidden relative">
        {/* Left Panel: Chat Assistant */}
        <div style={{ width: `${chatWidth}px` }} className="h-full shrink-0 flex flex-col">
          <ChatPanel
            projectId={projectId}
            messages={messages}
            onSendMessage={handleSendMessage}
            isStreaming={isStreaming}
            streamingStatus={streamingStatus}
            onOpenSettings={() => setShowSettings(true)}
          />
        </div>

        {/* Draggable Divider */}
        <div
          onMouseDown={startResizing}
          onDoubleClick={() => setChatWidth(420)}
          title="Drag to resize, double-click to reset"
          className="w-1.5 hover:w-2 bg-zinc-900 hover:bg-pink-500/60 transition-all cursor-col-resize shrink-0 relative z-30"
        />

        {/* Right Panel: Active Tab Viewport */}
        <div className="flex-1 h-full overflow-hidden bg-zinc-950">
          {activeTab === 'preview' && (
            <PreviewPanel
              project={project}
              onRestartSandbox={handleRestartSandbox}
              previewKey={previewKey}
            />
          )}

          {activeTab === 'code' && <CodePanel projectId={projectId} />}

          {activeTab === 'logs' && <LogsPanel projectId={projectId} />}

          {activeTab === 'database' && <DataStudioPanel projectId={projectId} />}
        </div>
      </div>

      {/* Modals */}
      <CheckpointsModal
        projectId={projectId}
        isOpen={showCheckpoints}
        onClose={() => setShowCheckpoints(false)}
        onRollbackComplete={() => {
          loadProjectAndMessages();
          setPreviewKey((k) => k + 1);
        }}
      />

      <LLMSettingsModal
        isOpen={showSettings}
        onClose={() => setShowSettings(false)}
      />

      <DeployModal
        projectId={projectId}
        isOpen={showDeploy}
        onClose={() => setShowDeploy(false)}
      />

      <GitHubModal
        projectId={projectId}
        isOpen={showGitHub}
        onClose={() => setShowGitHub(false)}
      />
    </div>
  );
}
