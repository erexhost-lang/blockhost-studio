'use client';

import React, { useState, useEffect, useRef } from 'react';
import { useParams, useRouter } from 'next/navigation';
import { apiFetch, checkSession, Project, ChatMessage, TargetElement, AssetItem } from '@/lib/api';
import EditorTopBar from './components/EditorTopBar';
import ChatPanel from './components/ChatPanel';
import ChatSidebar from './components/ChatSidebar';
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
import {
  getSelectedModelId,
  saveSelectedModelId,
  getCustomModelConfig,
  DEFAULT_BLOCKHOST_MODEL,
  CustomModelConfig,
} from '@/lib/models';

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
  const [selectedElement, setSelectedElement] = useState<TargetElement | null>(null);

  // Model & BYOK settings state
  const [selectedModel, setSelectedModel] = useState<string>(DEFAULT_BLOCKHOST_MODEL);
  const [customModelConfig, setCustomModelConfig] = useState<CustomModelConfig | null>(null);

  // v0-style workspace state
  const [sidebarOpen, setSidebarOpen] = useState(true);
  const [projects, setProjects] = useState<Project[]>([]);
  const [creatingChat, setCreatingChat] = useState(false);
  const [inviteCopied, setInviteCopied] = useState(false);

  // Split-pane Resizer state
  const [chatWidth, setChatWidth] = useState(380);
  const isResizingRef = useRef(false);
  const streamAbortRef = useRef<AbortController | null>(null);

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
        if (num >= 300 && num <= 700) setChatWidth(num);
      }
      const savedSidebar = localStorage.getItem('studio_sidebar_open');
      if (savedSidebar !== null) {
        setSidebarOpen(savedSidebar === 'true' && window.innerWidth >= 1024);
      } else if (window.innerWidth < 1024) {
        setSidebarOpen(false);
      }
    }
  }, []);

  // Load model selection and custom BYOK config
  useEffect(() => {
    if (typeof window !== 'undefined') {
      setSelectedModel(getSelectedModelId());
      setCustomModelConfig(getCustomModelConfig());
    }
  }, []);

  const handleSelectModel = (id: string) => {
    setSelectedModel(id);
    saveSelectedModelId(id);
  };

  const handleConfigSaved = () => {
    const custom = getCustomModelConfig();
    setCustomModelConfig(custom);
    setSelectedModel(getSelectedModelId());
  };

  // Fetch all chats (projects) for the sidebar
  useEffect(() => {
    apiFetch<Project[]>('/api/projects/')
      .then((data) => setProjects(data || []))
      .catch(() => {});
  }, [projectId]);

  // v0-style: consume a draft prompt saved from the Studio landing page and
  // auto-send it as the first message of this chat.
  const draftSentRef = useRef(false);
  useEffect(() => {
    if (draftSentRef.current || loading) return;
    const draft = typeof window !== 'undefined' ? sessionStorage.getItem('studio_draft_prompt') : null;
    if (!draft) return;
    draftSentRef.current = true;
    sessionStorage.removeItem('studio_draft_prompt');
    const t = setTimeout(() => {
      handleSendMessage(draft);
    }, 800);
    return () => clearTimeout(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [loading]);

  const handleNewChat = async () => {
    if (creatingChat) return;
    setCreatingChat(true);
    try {
      const label = new Date().toLocaleDateString(undefined, { month: 'short', day: 'numeric' });
      const proj = await apiFetch<Project>('/api/projects/', {
        method: 'POST',
        body: JSON.stringify({ name: `Chat · ${label}`, description: 'Started from the sidebar' }),
      });
      if (proj?.id) router.push(`/editor/${proj.id}`);
    } catch {
      // keep the user here if provisioning fails
    } finally {
      setCreatingChat(false);
    }
  };

  const handleInvite = async () => {
    try {
      await navigator.clipboard.writeText(window.location.href);
      setInviteCopied(true);
      setTimeout(() => setInviteCopied(false), 1600);
    } catch {
      // clipboard unavailable — no-op
    }
  };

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
    // Abort any active SSE stream from the previous project
    if (streamAbortRef.current) {
      streamAbortRef.current.abort();
      streamAbortRef.current = null;
      setIsStreaming(false);
      setStreamingStatus('');
    }
    checkSession().then((ok) => {
      if (!ok) {
        router.push('/login');
        return;
      }
      if (projectId) {
        loadProjectAndMessages();
      }
    });
    return () => {
      if (streamAbortRef.current) {
        streamAbortRef.current.abort();
        streamAbortRef.current = null;
      }
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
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
  const handleSendMessage = async (
    text: string,
    images?: string[],
    uploadedAssets?: AssetItem[],
    targetElement?: TargetElement | null
  ) => {
    if (streamAbortRef.current) {
      streamAbortRef.current.abort();
    }
    const controller = new AbortController();
    streamAbortRef.current = controller;

    // Optimistically add user message
    const userMsg: ChatMessage = { 
      role: 'user', 
      content: text,
      images: images && images.length > 0 ? images : undefined,
    };
    setMessages((prev) => [...prev, userMsg]);
    setIsStreaming(true);
    setStreamingStatus('Connecting to agent...');

    // Resolve model and credentials based on active selection
    let apiKey = '';
    let model = '';
    let baseUrl = '';

    const currentModelId = selectedModel;

    if (currentModelId.startsWith('custom::') || currentModelId === 'custom') {
      const targetModel = currentModelId.startsWith('custom::')
        ? currentModelId.replace('custom::', '')
        : undefined;
      const custom = getCustomModelConfig(targetModel);
      if (custom && (custom.apiKey || custom.model)) {
        apiKey = custom.apiKey;
        baseUrl = custom.baseUrl;
        model = custom.model || 'gpt-4o';
      } else {
        model = DEFAULT_BLOCKHOST_MODEL;
      }
    } else {
      // Using Blockhost curated models via automated OpenRouter credits gateway
      model = currentModelId || DEFAULT_BLOCKHOST_MODEL;
      apiKey = '';
      baseUrl = '';
    }

    try {
      const activeTarget = targetElement !== undefined ? targetElement : selectedElement;
      const response = await fetch(`/api/projects/${projectId}/chat`, {
        method: 'POST',
        credentials: 'same-origin',
        signal: controller.signal,
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          message: text,
          images: images && images.length > 0 ? images : undefined,
          uploaded_assets: uploadedAssets && uploadedAssets.length > 0 ? uploadedAssets : undefined,
          target_element: activeTarget || undefined,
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
        if (controller.signal.aborted) return;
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
        if (done || controller.signal.aborted) break;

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
      if (e?.name === 'AbortError' || controller.signal.aborted) {
        return;
      }
      setMessages((prev) => [
        ...prev,
        { role: 'assistant', content: `> ⚠️ **Failed to complete request**: ${e.message}` },
      ]);
    } finally {
      if (streamAbortRef.current === controller) {
        streamAbortRef.current = null;
        setIsStreaming(false);
        setStreamingStatus('');
        setPreviewKey((k) => k + 1);
      }
    }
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
        onInvite={handleInvite}
        inviteCopied={inviteCopied}
        isRestarting={isRestarting}
        sidebarOpen={sidebarOpen}
        onToggleSidebar={() =>
          setSidebarOpen((v) => {
            localStorage.setItem('studio_sidebar_open', String(!v));
            return !v;
          })
        }
      />

      {/* Main Dual-Pane Body */}
      <div className="flex-1 flex overflow-hidden relative">
        {/* v0-style Chats Sidebar */}
        <ChatSidebar
          open={sidebarOpen}
          projects={projects}
          currentId={projectId}
          onNewChat={handleNewChat}
          onClose={() => setSidebarOpen(false)}
          creating={creatingChat}
        />

        {/* Left Panel: Chat Assistant — fixed 40% (preview keeps 60%) */}
        <div className="h-full w-[40%] min-w-[320px] max-w-[560px] shrink-0 flex flex-col border-r border-zinc-800/80">
          <ChatPanel
            projectId={projectId}
            messages={messages}
            onSendMessage={handleSendMessage}
            isStreaming={isStreaming}
            streamingStatus={streamingStatus}
            onOpenSettings={() => setShowSettings(true)}
            selectedElement={selectedElement}
            onClearSelectedElement={() => setSelectedElement(null)}
            selectedModel={selectedModel}
            onSelectModel={handleSelectModel}
            customModelConfig={customModelConfig}
          />
        </div>

        {/* Right Panel: Active Tab Viewport */}
        <div className="flex-1 h-full overflow-hidden bg-zinc-950">
          {activeTab === 'preview' && (
            <PreviewPanel
              project={project}
              onRestartSandbox={handleRestartSandbox}
              previewKey={previewKey}
              onFixWithAi={handleSendMessage}
              onSelectElement={(el) => setSelectedElement(el)}
            />
          )}

          {activeTab === 'code' && <CodePanel projectId={projectId} refreshTrigger={previewKey} />}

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
        onConfigSaved={handleConfigSaved}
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
