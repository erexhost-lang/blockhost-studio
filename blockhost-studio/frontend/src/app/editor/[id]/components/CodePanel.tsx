'use client';

import React, { useState, useEffect } from 'react';
import Editor from '@monaco-editor/react';
import { 
  Folder, 
  FolderOpen,
  ChevronDown,
  ChevronRight,
  FileCode, 
  RotateCw, 
  Save, 
  Check, 
  AlertCircle, 
  Loader2,
  FileText,
  X,
  Code2
} from 'lucide-react';
import { apiFetch, FileItem } from '@/lib/api';

interface CodePanelProps {
  projectId: string;
  refreshTrigger?: number;
}

export default function CodePanel({ projectId, refreshTrigger }: CodePanelProps) {
  const [files, setFiles] = useState<FileItem[]>([]);
  const [loadingFiles, setLoadingFiles] = useState(true);
  const [selectedFile, setSelectedFile] = useState<string | null>(null);
  const [fileContent, setFileContent] = useState<string>('');
  const [isDirty, setIsDirty] = useState(false);
  const [loadingContent, setLoadingContent] = useState(false);
  const [saving, setSaving] = useState(false);
  const [savedSuccess, setSavedSuccess] = useState(false);
  const [saveError, setSaveError] = useState<string | null>(null);
  const [collapsedFolders, setCollapsedFolders] = useState<Set<string>>(new Set());

  // Fetch file explorer tree
  const fetchFiles = async () => {
    setLoadingFiles(true);
    try {
      const data = await apiFetch<FileItem[]>(`/api/projects/${projectId}/files`);
      // Filter out node_modules, build artifacts, lockfiles
      const cleanFiles = (data || []).filter(f => {
        const p = f.path.toLowerCase();
        return !p.includes('node_modules') && 
               !p.includes('.git') && 
               !p.includes('.venv') && 
               !p.includes('dist/') && 
               !p.includes('.next/') && 
               !p.includes('.vite/') && 
               !p.endsWith('package-lock.json') &&
               !p.endsWith('yarn.lock') &&
               !p.endsWith('pnpm-lock.yaml');
      });
      setFiles(cleanFiles);

      // Auto-select src/App.tsx, index.html or first file if available and none selected
      if (!selectedFile && cleanFiles.length > 0) {
        const defaultFile = cleanFiles.find(f => !f.is_dir && (f.path.includes('App.tsx') || f.path.includes('App.jsx') || f.path === 'src/App.tsx' || f.path === 'index.html')) || cleanFiles.find(f => !f.is_dir);
        if (defaultFile) {
          loadFileContent(defaultFile.path);
        }
      }
    } catch (e) {
      console.error('Failed to load files:', e);
    } finally {
      setLoadingFiles(false);
    }
  };

  useEffect(() => {
    fetchFiles();
  }, [projectId]);

  useEffect(() => {
    if (!refreshTrigger) return;
    fetchFiles();
    if (selectedFile && !isDirty) {
      loadFileContent(selectedFile);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [refreshTrigger]);

  // Load content of selected file
  const loadFileContent = async (path: string) => {
    setSelectedFile(path);
    setLoadingContent(true);
    setSaveError(null);
    setSavedSuccess(false);
    try {
      const res = await apiFetch<{ content: string }>(`/api/projects/${projectId}/files/content?path=${encodeURIComponent(path)}`);
      setFileContent(res?.content || '');
      setIsDirty(false);
    } catch (e: any) {
      setSaveError(e.message || 'Failed to read file content');
    } finally {
      setLoadingContent(false);
    }
  };

  // Close the active file
  const closeFile = () => {
    setSelectedFile(null);
    setFileContent('');
    setIsDirty(false);
    setSaveError(null);
    setSavedSuccess(false);
  };

  // Toggle folder open/closed
  const toggleFolder = (folderPath: string) => {
    setCollapsedFolders(prev => {
      const next = new Set(prev);
      if (next.has(folderPath)) {
        next.delete(folderPath);
      } else {
        next.add(folderPath);
      }
      return next;
    });
  };

  // Check if a file's parent folder is collapsed
  const isParentCollapsed = (filePath: string) => {
    const folders = Array.from(collapsedFolders);
    for (const folder of folders) {
      if (filePath.startsWith(folder + '/') && filePath !== folder) {
        return true;
      }
    }
    return false;
  };

  // Save modified file content
  const handleSave = async () => {
    if (!selectedFile || saving) return;
    setSaving(true);
    setSaveError(null);
    setSavedSuccess(false);

    try {
      await apiFetch(`/api/projects/${projectId}/files/content`, {
        method: 'PUT',
        body: JSON.stringify({
          path: selectedFile,
          content: fileContent,
        }),
      });
      setIsDirty(false);
      setSavedSuccess(true);
      setTimeout(() => setSavedSuccess(false), 2500);
    } catch (e: any) {
      setSaveError(e.message || 'Syntax error or failed to save file');
    } finally {
      setSaving(false);
    }
  };

  // Keyboard shortcut Ctrl+S / Cmd+S
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key === 's') {
        e.preventDefault();
        handleSave();
      }
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [selectedFile, fileContent]);

  // Determine Monaco editor language
  const getLanguage = (path: string | null) => {
    if (!path) return 'typescript';
    if (path.endsWith('.py')) return 'python';
    if (path.endsWith('.js') || path.endsWith('.jsx')) return 'javascript';
    if (path.endsWith('.ts') || path.endsWith('.tsx')) return 'typescript';
    if (path.endsWith('.html')) return 'html';
    if (path.endsWith('.css')) return 'css';
    if (path.endsWith('.json')) return 'json';
    if (path.endsWith('.toml')) return 'ini';
    if (path.endsWith('.md')) return 'markdown';
    return 'plaintext';
  };

  return (
    <div className="flex h-full bg-zinc-950 overflow-hidden">
      {/* File Tree Explorer (Left sidebar: 230px) */}
      <div className="w-56 border-r border-zinc-800/80 bg-zinc-950 flex flex-col shrink-0">
        <div className="h-10 px-3 border-b border-zinc-800/80 flex items-center justify-between bg-zinc-900/40">
          <span className="text-[11px] font-bold text-zinc-400 uppercase tracking-wider font-mono">
            Explorer
          </span>
          <button
            onClick={fetchFiles}
            title="Refresh Files"
            className="p-1 rounded text-zinc-500 hover:text-zinc-300 hover:bg-zinc-800 transition-colors cursor-pointer"
          >
            <RotateCw className="w-3.5 h-3.5" />
          </button>
        </div>

        <div className="flex-1 overflow-y-auto p-2 space-y-0.5">
          {loadingFiles ? (
            <div className="flex items-center justify-center p-6 text-zinc-500 text-xs">
              <Loader2 className="w-4 h-4 animate-spin mr-2" />
              <span>Scanning...</span>
            </div>
          ) : files.length === 0 ? (
            <div className="p-4 text-center text-zinc-500 text-xs font-mono">
              No files found
            </div>
          ) : (
            files.map((file) => {
              if (isParentCollapsed(file.path)) {
                return null;
              }
              const isCollapsed = collapsedFolders.has(file.path);

              if (file.is_dir) {
                return (
                  <button
                    key={file.path}
                    onClick={() => toggleFolder(file.path)}
                    style={{ paddingLeft: `${Math.max(file.depth * 12, 6)}px` }}
                    className="w-full flex items-center gap-1.5 py-1 pr-2 rounded-md text-xs font-mono text-left text-zinc-400 hover:text-zinc-200 hover:bg-zinc-900/60 transition-colors cursor-pointer group"
                  >
                    {isCollapsed ? (
                      <ChevronRight className="w-3 h-3 text-zinc-500 group-hover:text-zinc-300 shrink-0" />
                    ) : (
                      <ChevronDown className="w-3 h-3 text-zinc-500 group-hover:text-zinc-300 shrink-0" />
                    )}
                    {isCollapsed ? (
                      <Folder className="w-3.5 h-3.5 text-amber-500/80 shrink-0" />
                    ) : (
                      <FolderOpen className="w-3.5 h-3.5 text-amber-400 shrink-0" />
                    )}
                    <span className="truncate font-medium">{file.name}</span>
                  </button>
                );
              }

              return (
                <button
                  key={file.path}
                  onClick={() => loadFileContent(file.path)}
                  style={{ paddingLeft: `${Math.max(file.depth * 12 + 16, 22)}px` }}
                  className={`w-full flex items-center gap-1.5 py-1 pr-2 rounded-md text-xs font-mono text-left transition-colors cursor-pointer ${
                    selectedFile === file.path
                      ? 'bg-pink-500/15 text-pink-300 font-medium'
                      : 'text-zinc-300 hover:bg-zinc-900 hover:text-white'
                  }`}
                >
                  <FileCode className={`w-3.5 h-3.5 shrink-0 ${selectedFile === file.path ? 'text-pink-400' : 'text-zinc-500'}`} />
                  <span className="truncate">{file.name}</span>
                </button>
              );
            })
          )}
        </div>
      </div>

      {/* Code Editor Area */}
      <div className="flex-1 flex flex-col bg-[#0c0e14] overflow-hidden">
        {/* Editor Top Bar */}
        <div className="h-10 px-3 border-b border-zinc-800/80 flex items-center justify-between bg-zinc-950 shrink-0">
          {selectedFile ? (
            <div className="flex items-center gap-1 bg-zinc-900 border border-zinc-800 rounded-md px-2.5 py-1">
              <FileText className="w-3.5 h-3.5 text-pink-400" />
              <span className="text-xs font-mono text-zinc-200 font-medium truncate max-w-[280px]">
                {selectedFile}
              </span>
              <button
                onClick={closeFile}
                title="Close file"
                className="ml-1.5 p-0.5 rounded text-zinc-500 hover:text-zinc-200 hover:bg-zinc-800 transition-colors cursor-pointer"
              >
                <X className="w-3 h-3" />
              </button>
            </div>
          ) : (
            <div className="flex items-center gap-2 text-zinc-500 text-xs font-mono">
              <Code2 className="w-3.5 h-3.5 text-zinc-600" />
              <span>No file open</span>
            </div>
          )}

          <div className="flex items-center gap-2">
            {savedSuccess && (
              <span className="inline-flex items-center gap-1 text-[11px] font-mono text-emerald-400 bg-emerald-500/10 px-2 py-0.5 rounded-full border border-emerald-500/20">
                <Check className="w-3 h-3" />
                <span>Saved</span>
              </span>
            )}
            {saveError && (
              <span className="inline-flex items-center gap-1 text-[11px] font-mono text-rose-400 bg-rose-500/10 px-2 py-0.5 rounded-full border border-rose-500/20">
                <AlertCircle className="w-3 h-3" />
                <span className="truncate max-w-[200px]">{saveError}</span>
              </span>
            )}

            {selectedFile && (
              <button
                onClick={handleSave}
                disabled={saving}
                className="inline-flex items-center gap-1.5 px-3 py-1 rounded-lg bg-zinc-800 hover:bg-zinc-700 text-zinc-200 text-xs font-medium border border-zinc-700 transition-colors disabled:opacity-40 cursor-pointer shadow-sm"
              >
                {saving ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Save className="w-3.5 h-3.5" />}
                <span>Save</span>
              </button>
            )}
          </div>
        </div>

        {/* Monaco Editor Viewport */}
        <div className="flex-1 relative">
          {loadingContent ? (
            <div className="absolute inset-0 flex items-center justify-center bg-zinc-950/60 z-10">
              <Loader2 className="w-6 h-6 text-pink-500 animate-spin" />
            </div>
          ) : null}

          {selectedFile ? (
            <Editor
              height="100%"
              theme="vs-dark"
              language={getLanguage(selectedFile)}
              value={fileContent}
              onChange={(value) => {
                setFileContent(value || '');
                setIsDirty(true);
              }}
              options={{
                minimap: { enabled: false },
                fontSize: 13,
                lineNumbers: 'on',
                scrollBeyondLastLine: false,
                wordWrap: 'on',
                tabSize: 2,
                fontFamily: "'Fira Code', 'JetBrains Mono', Menlo, Monaco, Consolas, monospace",
                automaticLayout: true,
              }}
            />
          ) : (
            <div className="flex flex-col items-center justify-center h-full text-zinc-600 gap-3">
              <FileCode className="w-10 h-10 stroke-[1.2] text-zinc-700" />
              <p className="text-xs font-mono text-zinc-500">
                Click a file in the explorer to view and edit code
              </p>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
