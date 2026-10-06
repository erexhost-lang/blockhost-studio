from typing import Annotated, Sequence, TypedDict, Literal, Optional, List, Dict, Any, Iterator, AsyncIterator, Tuple
from langchain_core.messages import BaseMessage, HumanMessage, AIMessage, ToolMessage, SystemMessage, AIMessageChunk
from langchain_openai import ChatOpenAI
from langgraph.graph import StateGraph, START, END
from langgraph.graph.message import add_messages
from langgraph.prebuilt import ToolNode, tools_condition
import os
import re
import json
import uuid
import logging
import sys
import litellm

from backend.trivia.config import settings
from backend.trivia.agent.tools import create_workspace_tools
from backend.trivia.agent.prompt import TRIVIA_SYSTEM_PROMPT
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.outputs import ChatResult, ChatGeneration, ChatGenerationChunk
from langchain_core.utils.function_calling import convert_to_openai_tool
from pydantic import PrivateAttr

logger = logging.getLogger("trivia.agent")
if not logger.handlers and not logger.propagate:
    pass  # configured by the app; standalone runs fall through to lastResort
if not logging.getLogger().handlers:
    _h = logging.StreamHandler(sys.stdout)
    _h.setFormatter(logging.Formatter("%(levelname)s %(name)s: %(message)s"))
    logging.getLogger().addHandler(_h)
    logging.getLogger().setLevel(logging.INFO)

TRIVIA_FALLBACK_LANDING_PAGE = '''import React, { useState } from 'react';
import { Sparkles, Heart, Zap, Rocket, ArrowRight, Code2 } from 'lucide-react';

export default function App() {
  const [likes, setLikes] = useState(142);
  const [hasLiked, setHasLiked] = useState(false);

  const handleLike = () => {
    if (!hasLiked) {
      setLikes(l => l + 1);
      setHasLiked(true);
    } else {
      setLikes(l => l - 1);
      setHasLiked(false);
    }
  };

  return (
    <div className="min-h-screen bg-zinc-950 text-zinc-100 font-sans selection:bg-pink-500/30 selection:text-pink-300">
      {/* Top Navigation */}
      <header className="sticky top-0 z-50 bg-zinc-950/80 backdrop-blur-md border-b border-zinc-800/80">
        <div className="max-w-7xl mx-auto px-6 h-16 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Sparkles className="w-6 h-6 text-pink-500 fill-pink-500" />
            <span className="text-xl font-bold bg-gradient-to-r from-pink-500 via-rose-400 to-amber-300 bg-clip-text text-transparent">
              Blockhost Studio
            </span>
          </div>

          <nav className="hidden md:flex items-center gap-8 text-sm font-medium text-zinc-400">
            <a href="#features" className="hover:text-zinc-100 transition">Features</a>
            <a href="#tech" className="hover:text-zinc-100 transition">Tech Stack</a>
          </nav>

          <div className="flex items-center gap-3">
            <button
              onClick={handleLike}
              className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium border transition ${
                hasLiked
                  ? 'bg-rose-500/10 border-rose-500/30 text-rose-400'
                  : 'bg-zinc-900 border-zinc-800 text-zinc-400 hover:text-zinc-200'
              }`}
            >
              <Heart className={`w-3.5 h-3.5 ${hasLiked ? 'fill-rose-500 text-rose-500' : ''}`} />
              <span>{likes}</span>
            </button>
            <a
              href="#start"
              className="px-4 py-2 text-xs font-semibold text-white bg-gradient-to-r from-pink-500 to-rose-600 hover:from-pink-600 hover:to-rose-700 rounded-xl shadow-lg shadow-pink-500/25 transition"
            >
              Get Started Free
            </a>
          </div>
        </div>
      </header>

      {/* Hero Section */}
      <section className="relative overflow-hidden pt-20 pb-28 text-center px-6">
        <div className="relative max-w-4xl mx-auto">
          <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full text-xs font-medium bg-pink-500/10 text-pink-400 border border-pink-500/20 mb-8">
            <Zap className="w-3.5 h-3.5 text-pink-400" />
            <span>React + Vite 5 + Tailwind CSS</span>
          </div>

          <h1 className="text-5xl sm:text-7xl font-extrabold tracking-tight text-zinc-100 leading-tight">
            Build Web Apps <br />
            <span className="bg-gradient-to-r from-pink-500 via-rose-400 to-amber-300 bg-clip-text text-transparent">
              Just by Chatting.
            </span>
          </h1>

          <p className="text-lg sm:text-xl text-zinc-400 max-w-2xl mx-auto mt-6 leading-relaxed">
            Blockhost Studio is the AI vibe-coding platform that transforms your ideas into clean React & Next.js applications. 
            0ms Vite instant refresh, full TypeScript, and 1-click cloud deployment.
          </p>

          <div className="mt-10 flex flex-col sm:flex-row items-center justify-center gap-4">
            <a
              href="#start"
              className="w-full sm:w-auto px-8 py-3.5 text-sm font-semibold text-white bg-gradient-to-r from-pink-500 to-rose-600 hover:from-pink-600 hover:to-rose-700 rounded-xl shadow-xl shadow-pink-500/25 transition flex items-center justify-center gap-2"
            >
              <span>Start Building Free</span>
              <ArrowRight className="w-4 h-4" />
            </a>
          </div>
        </div>
      </section>

      {/* Features Section */}
      <section id="features" className="py-20 border-t border-zinc-900 bg-zinc-950/50">
        <div className="max-w-7xl mx-auto px-6">
          <div className="text-center max-w-2xl mx-auto mb-16">
            <h2 className="text-3xl font-bold text-zinc-100">Everything You Need to Ship Fast</h2>
            <p className="text-sm text-zinc-400 mt-3">From prompt to production in seconds with modern frontend engineering.</p>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-8">
            <div className="p-6 bg-zinc-900/50 border border-zinc-800/80 rounded-2xl hover:border-pink-500/40 transition">
              <div className="w-10 h-10 rounded-xl bg-pink-500/10 flex items-center justify-center text-pink-400 mb-4">
                <Code2 className="w-5 h-5" />
              </div>
              <h3 className="text-base font-semibold text-zinc-100 mb-2">Native React & TypeScript</h3>
              <p className="text-xs text-zinc-400 leading-relaxed">
                Standard components, hooks, and clean modern code. No compilation lag or complex frameworks.
              </p>
            </div>

            <div className="p-6 bg-zinc-900/50 border border-zinc-800/80 rounded-2xl hover:border-rose-500/40 transition">
              <div className="w-10 h-10 rounded-xl bg-rose-500/10 flex items-center justify-center text-rose-400 mb-4">
                <Zap className="w-5 h-5" />
              </div>
              <h3 className="text-base font-semibold text-zinc-100 mb-2">Instant Vite 5 HMR</h3>
              <p className="text-xs text-zinc-400 leading-relaxed">
                Sub-second hot-module replacement in the preview panel. See live changes as the AI generates them.
              </p>
            </div>

            <div className="p-6 bg-zinc-900/50 border border-zinc-800/80 rounded-2xl hover:border-amber-500/40 transition">
              <div className="w-10 h-10 rounded-xl bg-amber-500/10 flex items-center justify-center text-amber-400 mb-4">
                <Rocket className="w-5 h-5" />
              </div>
              <h3 className="text-base font-semibold text-zinc-100 mb-2">1-Click Cloud Hosting</h3>
              <p className="text-xs text-zinc-400 leading-relaxed">
                Publish to Blockhost PaaS with custom domains, automatic SSL, and dedicated container scaling.
              </p>
            </div>
          </div>
        </div>
      </section>

      {/* Footer */}
      <footer className="border-t border-zinc-900 py-8 bg-zinc-950">
        <div className="max-w-7xl mx-auto px-6 flex flex-col sm:flex-row items-center justify-between gap-4 text-xs text-zinc-500">
          <p>© 2026 Blockhost Studio. Built with React & Vite.</p>
        </div>
      </footer>
    </div>
  );
}
'''

TRIVIA_FALLBACK_TODO_PAGE = '''import React, { useState, useEffect } from 'react';
import { 
  CheckCircle2, 
  Circle, 
  Trash2, 
  Plus, 
  Search, 
  ListTodo, 
  Sparkles,
  Tag
} from 'lucide-react';

interface Todo {
  id: string;
  text: string;
  completed: boolean;
  category: 'work' | 'personal' | 'urgent';
}

export default function App() {
  const [todos, setTodos] = useState<Todo[]>(() => {
    if (typeof window !== 'undefined') {
      const saved = localStorage.getItem('trivia-todos');
      if (saved) {
        try { return JSON.parse(saved); } catch (e) {}
      }
    }
    return [
      { id: '1', text: 'Build React vibe-coding platform', completed: true, category: 'urgent' },
      { id: '2', text: 'Connect instant Vite 5 HMR sandbox', completed: true, category: 'work' },
      { id: '3', text: 'Ship interactive Todo application', completed: false, category: 'work' },
      { id: '4', text: 'Take a short walk and stay hydrated', completed: false, category: 'personal' },
    ];
  });

  const [input, setInput] = useState('');
  const [category, setCategory] = useState<'work' | 'personal' | 'urgent'>('work');
  const [filter, setFilter] = useState<'all' | 'active' | 'completed'>('all');
  const [search, setSearch] = useState('');

  useEffect(() => {
    localStorage.setItem('trivia-todos', JSON.stringify(todos));
  }, [todos]);

  const addTodo = (e: React.FormEvent) => {
    e.preventDefault();
    if (!input.trim()) return;
    const newTodo: Todo = {
      id: Date.now().toString(),
      text: input.trim(),
      completed: false,
      category
    };
    setTodos([newTodo, ...todos]);
    setInput('');
  };

  const toggleTodo = (id: string) => {
    setTodos(todos.map(t => t.id === id ? { ...t, completed: !t.completed } : t));
  };

  const deleteTodo = (id: string) => {
    setTodos(todos.filter(t => t.id !== id));
  };

  const clearCompleted = () => {
    setTodos(todos.filter(t => !t.completed));
  };

  const filteredTodos = todos.filter(t => {
    const matchesFilter = filter === 'all' ? true : filter === 'active' ? !t.completed : t.completed;
    const matchesSearch = t.text.toLowerCase().includes(search.toLowerCase());
    return matchesFilter && matchesSearch;
  });

  const completedCount = todos.filter(t => t.completed).length;
  const progressPercent = todos.length === 0 ? 0 : Math.round((completedCount / todos.length) * 100);

  const getCategoryColor = (cat: string) => {
    switch(cat) {
      case 'urgent': return 'bg-rose-500/10 text-rose-400 border-rose-500/20';
      case 'work': return 'bg-pink-500/10 text-pink-400 border-pink-500/20';
      case 'personal': return 'bg-indigo-500/10 text-indigo-400 border-indigo-500/20';
      default: return 'bg-zinc-800 text-zinc-300 border-zinc-700';
    }
  };

  return (
    <div className="min-h-screen bg-zinc-950 text-zinc-100 font-sans selection:bg-pink-500/30 selection:text-pink-200 p-4 sm:p-8">
      {/* Background glow */}
      <div className="fixed top-1/4 left-1/2 -translate-x-1/2 w-96 h-96 bg-pink-500/10 rounded-full blur-3xl pointer-events-none" />

      <main className="relative max-w-2xl mx-auto space-y-6">
        {/* Header */}
        <header className="flex items-center justify-between pb-4 border-b border-zinc-900">
          <div className="flex items-center gap-3">
            <div className="p-2.5 rounded-2xl bg-gradient-to-br from-pink-500 to-rose-600 text-white shadow-lg shadow-pink-500/25">
              <ListTodo className="w-6 h-6" />
            </div>
            <div>
              <h1 className="text-2xl font-extrabold tracking-tight bg-gradient-to-r from-pink-400 via-rose-400 to-amber-300 bg-clip-text text-transparent">
                Task Master
              </h1>
              <p className="text-xs text-zinc-400 mt-0.5">Focus on what matters most today</p>
            </div>
          </div>

          <div className="flex items-center gap-2">
            <span className="text-xs font-semibold px-2.5 py-1 rounded-full bg-zinc-900 border border-zinc-800 text-zinc-300">
              {completedCount}/{todos.length} done
            </span>
          </div>
        </header>

        {/* Progress Bar */}
        <div className="p-4 rounded-2xl bg-zinc-900/60 border border-zinc-800/80 backdrop-blur-sm space-y-2">
          <div className="flex items-center justify-between text-xs font-medium text-zinc-400">
            <span className="flex items-center gap-1.5">
              <Sparkles className="w-3.5 h-3.5 text-pink-400" />
              Daily Progress
            </span>
            <span className="text-zinc-200 font-mono font-bold">{progressPercent}%</span>
          </div>
          <div className="w-full h-2 rounded-full bg-zinc-800 overflow-hidden">
            <div 
              className="h-full bg-gradient-to-r from-pink-500 to-rose-500 rounded-full transition-all duration-500" 
              style={{ width: `${progressPercent}%` }}
            />
          </div>
        </div>

        {/* Create Input Form */}
        <form onSubmit={addTodo} className="space-y-3">
          <div className="flex items-center gap-2 p-1.5 rounded-2xl bg-zinc-900 border border-zinc-800 focus-within:border-pink-500/50 shadow-lg transition">
            <input
              type="text"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder="What do you need to accomplish?"
              className="flex-1 bg-transparent px-3 py-2 text-sm text-zinc-100 placeholder-zinc-500 outline-none"
            />
            <button
              type="submit"
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-gradient-to-r from-pink-500 to-rose-600 hover:from-pink-600 hover:to-rose-700 text-white font-semibold text-xs shadow-md shadow-pink-500/25 transition active:scale-95 cursor-pointer"
            >
              <Plus className="w-4 h-4" />
              <span>Add</span>
            </button>
          </div>

          <div className="flex items-center gap-2 text-xs">
            <span className="text-zinc-500 flex items-center gap-1">
              <Tag className="w-3 h-3" /> Category:
            </span>
            {(['work', 'personal', 'urgent'] as const).map(cat => (
              <button
                key={cat}
                type="button"
                onClick={() => setCategory(cat)}
                className={`capitalize px-2.5 py-1 rounded-lg border text-xs transition ${
                  category === cat
                    ? getCategoryColor(cat)
                    : 'bg-zinc-900/50 border-zinc-800 text-zinc-500 hover:text-zinc-300'
                }`}
              >
                {cat}
              </button>
            ))}
          </div>
        </form>

        {/* Filters & Search */}
        <div className="flex flex-col sm:flex-row items-stretch sm:items-center justify-between gap-3 pt-2">
          <div className="flex items-center gap-1 p-1 rounded-xl bg-zinc-900/80 border border-zinc-800 text-xs">
            {(['all', 'active', 'completed'] as const).map(f => (
              <button
                key={f}
                onClick={() => setFilter(f)}
                className={`capitalize px-3 py-1 rounded-lg font-medium transition ${
                  filter === f
                    ? 'bg-zinc-800 text-white shadow-sm'
                    : 'text-zinc-400 hover:text-zinc-200'
                }`}
              >
                {f}
              </button>
            ))}
          </div>

          <div className="relative">
            <Search className="w-3.5 h-3.5 absolute left-3 top-1/2 -translate-y-1/2 text-zinc-500" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search tasks..."
              className="w-full sm:w-48 pl-8 pr-3 py-1.5 rounded-xl bg-zinc-900/80 border border-zinc-800 text-xs text-zinc-200 placeholder-zinc-500 outline-none focus:border-zinc-700"
            />
          </div>
        </div>

        {/* Tasks List */}
        <div className="space-y-2">
          {filteredTodos.length === 0 ? (
            <div className="p-12 text-center rounded-2xl bg-zinc-900/30 border border-dashed border-zinc-800 text-zinc-500 space-y-1">
              <p className="text-sm font-medium">No tasks found</p>
              <p className="text-xs">Add a task above or switch your filter</p>
            </div>
          ) : (
            filteredTodos.map((todo) => (
              <div
                key={todo.id}
                className={`group flex items-center justify-between p-3.5 rounded-xl border transition ${
                  todo.completed
                    ? 'bg-zinc-900/30 border-zinc-900/80 opacity-60'
                    : 'bg-zinc-900/60 border-zinc-800 hover:border-zinc-700'
                }`}
              >
                <div className="flex items-center gap-3 flex-1 min-w-0 mr-3">
                  <button
                    onClick={() => toggleTodo(todo.id)}
                    className="shrink-0 text-zinc-500 hover:text-pink-400 transition"
                  >
                    {todo.completed ? (
                      <CheckCircle2 className="w-5 h-5 text-pink-500 fill-pink-500/20" />
                    ) : (
                      <Circle className="w-5 h-5" />
                    )}
                  </button>

                  <span className={`text-sm truncate select-none ${todo.completed ? 'line-through text-zinc-500' : 'text-zinc-200'}`}>
                    {todo.text}
                  </span>
                </div>

                <div className="flex items-center gap-2">
                  <span className={`capitalize text-[10px] font-semibold px-2 py-0.5 rounded-md border ${getCategoryColor(todo.category)}`}>
                    {todo.category}
                  </span>

                  <button
                    onClick={() => deleteTodo(todo.id)}
                    title="Delete Task"
                    className="p-1 text-zinc-600 hover:text-rose-400 opacity-0 group-hover:opacity-100 transition rounded"
                  >
                    <Trash2 className="w-4 h-4" />
                  </button>
                </div>
              </div>
            ))
          )}
        </div>

        {/* Footer controls */}
        {completedCount > 0 && (
          <div className="flex justify-end pt-2">
            <button
              onClick={clearCompleted}
              className="text-xs text-zinc-500 hover:text-rose-400 transition cursor-pointer"
            >
              Clear completed ({completedCount})
            </button>
          </div>
        )}
      </main>
    </div>
  );
}
'''

TRIVIA_FALLBACK_ABOUT_PAGE = '''import React from 'react';
import { Users, Code, Award, ShieldCheck, Heart } from 'lucide-react';

export default function About() {
  return (
    <div className="min-h-screen bg-zinc-950 text-zinc-100 p-8">
      <div className="max-w-3xl mx-auto space-y-8">
        <div className="text-center space-y-3">
          <h1 className="text-4xl font-extrabold bg-gradient-to-r from-pink-500 to-rose-400 bg-clip-text text-transparent">
            About Our Mission
          </h1>
          <p className="text-zinc-400 text-sm">Empowering creators with instant AI vibe-coding capabilities.</p>
        </div>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div className="p-6 rounded-2xl bg-zinc-900 border border-zinc-800 space-y-2">
            <Code className="w-6 h-6 text-pink-400" />
            <h3 className="font-semibold text-white">Full-Stack React & Vite</h3>
            <p className="text-xs text-zinc-400">Zero latency, pure modern React 18, and sub-second HMR sandboxing.</p>
          </div>
          <div className="p-6 rounded-2xl bg-zinc-900 border border-zinc-800 space-y-2">
            <ShieldCheck className="w-6 h-6 text-rose-400" />
            <h3 className="font-semibold text-white">Cloud Ready</h3>
            <p className="text-xs text-zinc-400">One-click export and seamless deployment to scalable PaaS infrastructure.</p>
          </div>
        </div>
      </div>
    </div>
  );
}
'''

TRIVIA_FALLBACK_PORTFOLIO_PAGE = '''import React, { useState } from 'react';
import { 
  Github, 
  Linkedin, 
  Mail, 
  ExternalLink, 
  Code2, 
  Briefcase, 
  Sparkles, 
  Terminal, 
  Send,
  Cpu,
  ArrowRight,
  CheckCircle2
} from 'lucide-react';

interface Project {
  title: string;
  description: string;
  tags: string[];
  github: string;
  live: string;
}

export default function App() {
  const [formSubmitted, setFormSubmitted] = useState(false);
  const [formData, setFormData] = useState({ name: '', email: '', message: '' });

  const projects: Project[] = [
    {
      title: "Blockhost Studio",
      description: "AI-driven full-stack application generator with real-time Vite HMR sandboxing and instant preview.",
      tags: ["React 18", "TypeScript", "Tailwind CSS", "Vite", "FastAPI"],
      github: "https://github.com",
      live: "https://trivia.dev"
    },
    {
      title: "Blockhost Cloud PaaS",
      description: "Developer-first container orchestration platform with automated SSL, custom domains, and edge routing.",
      tags: ["Docker", "Next.js", "Python", "PostgreSQL", "Tailwind"],
      github: "https://github.com",
      live: "https://blockhost.dev"
    },
    {
      title: "Task Master Pro",
      description: "High-performance productivity dashboard featuring category tagging, progress metrics, and state persistence.",
      tags: ["React", "Lucide Icons", "Tailwind", "LocalStorage"],
      github: "https://github.com",
      live: "https://taskmaster.dev"
    }
  ];

  const skills = [
    { name: "React & Next.js", level: "Expert", category: "Frontend" },
    { name: "TypeScript", level: "Advanced", category: "Languages" },
    { name: "Tailwind CSS", level: "Expert", category: "Frontend" },
    { name: "Node.js & Python", level: "Advanced", category: "Backend" },
    { name: "Docker & Linux", level: "Advanced", category: "DevOps" },
    { name: "PostgreSQL & SQLite", level: "Advanced", category: "Database" },
  ];

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!formData.name || !formData.email) return;
    setFormSubmitted(true);
    setTimeout(() => {
      setFormData({ name: '', email: '', message: '' });
      setFormSubmitted(false);
    }, 4000);
  };

  return (
    <div className="min-h-screen bg-zinc-950 text-zinc-100 font-sans selection:bg-pink-500/30 selection:text-pink-200">
      {/* Background glow effects */}
      <div className="fixed top-20 left-1/2 -translate-x-1/2 w-[600px] h-[350px] bg-pink-500/10 rounded-full blur-[120px] pointer-events-none" />
      <div className="fixed bottom-20 right-10 w-[400px] h-[300px] bg-rose-500/5 rounded-full blur-[100px] pointer-events-none" />

      {/* Top Navbar */}
      <header className="sticky top-0 z-50 bg-zinc-950/80 backdrop-blur-md border-b border-zinc-900">
        <div className="max-w-6xl mx-auto px-6 h-16 flex items-center justify-between">
          <a href="#" className="flex items-center gap-2">
            <div className="p-2 rounded-xl bg-pink-500/10 text-pink-400 border border-pink-500/20">
              <Terminal className="w-4 h-4" />
            </div>
            <span className="font-bold text-sm tracking-tight text-white">dev.portfolio</span>
          </a>

          <nav className="hidden md:flex items-center gap-6 text-xs font-medium text-zinc-400">
            <a href="#about" className="hover:text-white transition">About</a>
            <a href="#projects" className="hover:text-white transition">Projects</a>
            <a href="#skills" className="hover:text-white transition">Skills</a>
            <a href="#contact" className="hover:text-white transition">Contact</a>
          </nav>

          <div className="flex items-center gap-3">
            <a 
              href="https://github.com" 
              target="_blank" 
              rel="noreferrer"
              className="p-2 rounded-lg bg-zinc-900 border border-zinc-800 text-zinc-400 hover:text-white transition"
            >
              <Github className="w-4 h-4" />
            </a>
            <a 
              href="#contact"
              className="px-3.5 py-1.5 text-xs font-semibold text-white bg-gradient-to-r from-pink-500 to-rose-600 hover:from-pink-600 hover:to-rose-700 rounded-xl shadow-md shadow-pink-500/20 transition"
            >
              Get in Touch
            </a>
          </div>
        </div>
      </header>

      {/* Hero Section */}
      <section id="about" className="relative pt-24 pb-20 px-6 max-w-4xl mx-auto text-center">
        <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full text-xs font-medium bg-pink-500/10 text-pink-400 border border-pink-500/20 mb-6">
          <span className="w-2 h-2 rounded-full bg-emerald-400 animate-pulse" />
          <span>Available for New Projects</span>
        </div>

        <h1 className="text-4xl sm:text-6xl font-extrabold tracking-tight text-white leading-tight">
          Full-Stack Web Developer <br />
          <span className="bg-gradient-to-r from-pink-400 via-rose-400 to-amber-300 bg-clip-text text-transparent">
            Crafting Scalable Digital Products
          </span>
        </h1>

        <p className="text-base sm:text-lg text-zinc-400 max-w-2xl mx-auto mt-6 leading-relaxed">
          I build high-performance web applications, responsive user interfaces, and robust backend systems with modern tools like React, Next.js, TypeScript, and cloud containers.
        </p>

        <div className="mt-8 flex flex-wrap items-center justify-center gap-4">
          <a
            href="#projects"
            className="inline-flex items-center gap-2 px-6 py-3 rounded-xl bg-gradient-to-r from-pink-500 to-rose-600 hover:from-pink-600 hover:to-rose-700 text-white font-semibold text-sm shadow-xl shadow-pink-500/25 transition active:scale-95"
          >
            <span>View Work</span>
            <ArrowRight className="w-4 h-4" />
          </a>
          <a
            href="#contact"
            className="inline-flex items-center gap-2 px-6 py-3 rounded-xl bg-zinc-900 hover:bg-zinc-800 border border-zinc-800 text-zinc-300 hover:text-white font-semibold text-sm transition"
          >
            <Mail className="w-4 h-4" />
            <span>Contact Me</span>
          </a>
        </div>
      </section>

      {/* Featured Projects */}
      <section id="projects" className="py-16 px-6 max-w-6xl mx-auto border-t border-zinc-900">
        <div className="flex items-center justify-between mb-10">
          <div>
            <h2 className="text-2xl font-bold text-white tracking-tight flex items-center gap-2">
              <Briefcase className="w-5 h-5 text-pink-500" />
              Featured Projects
            </h2>
            <p className="text-xs text-zinc-400 mt-1">Recent applications built with modern frontend & backend architectures.</p>
          </div>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
          {projects.map((proj, idx) => (
            <div 
              key={idx}
              className="group p-6 rounded-2xl bg-zinc-900/50 border border-zinc-800/80 hover:border-pink-500/40 flex flex-col justify-between transition-all duration-300 hover:-translate-y-1"
            >
              <div className="space-y-3">
                <div className="flex items-center justify-between">
                  <div className="p-2 rounded-xl bg-zinc-800 text-pink-400 group-hover:bg-pink-500/10 transition">
                    <Code2 className="w-5 h-5" />
                  </div>
                  <div className="flex items-center gap-2">
                    <a href={proj.github} className="text-zinc-500 hover:text-zinc-300 transition">
                      <Github className="w-4 h-4" />
                    </a>
                    <a href={proj.live} className="text-zinc-500 hover:text-pink-400 transition">
                      <ExternalLink className="w-4 h-4" />
                    </a>
                  </div>
                </div>

                <h3 className="text-lg font-bold text-white group-hover:text-pink-300 transition">
                  {proj.title}
                </h3>
                <p className="text-xs text-zinc-400 leading-relaxed">
                  {proj.description}
                </p>
              </div>

              <div className="mt-6 pt-4 border-t border-zinc-800/60 flex flex-wrap gap-1.5">
                {proj.tags.map((tag, tIdx) => (
                  <span 
                    key={tIdx}
                    className="text-[10px] font-medium px-2 py-0.5 rounded-md bg-zinc-800/80 text-zinc-400 border border-zinc-700/50"
                  >
                    {tag}
                  </span>
                ))}
              </div>
            </div>
          ))}
        </div>
      </section>

      {/* Skills Matrix */}
      <section id="skills" className="py-16 px-6 max-w-6xl mx-auto border-t border-zinc-900">
        <div className="mb-10 text-center max-w-xl mx-auto">
          <h2 className="text-2xl font-bold text-white tracking-tight flex items-center justify-center gap-2">
            <Cpu className="w-5 h-5 text-pink-500" />
            Skills & Technologies
          </h2>
          <p className="text-xs text-zinc-400 mt-1">Core proficiencies honed through production experience.</p>
        </div>

        <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-6 gap-4">
          {skills.map((s, sIdx) => (
            <div 
              key={sIdx}
              className="p-4 rounded-xl bg-zinc-900/40 border border-zinc-800/80 text-center space-y-1 hover:border-zinc-700 transition"
            >
              <p className="text-xs font-bold text-zinc-200">{s.name}</p>
              <p className="text-[10px] text-pink-400 font-medium">{s.level}</p>
              <span className="inline-block text-[9px] text-zinc-500 uppercase tracking-wider">{s.category}</span>
            </div>
          ))}
        </div>
      </section>

      {/* Contact Section */}
      <section id="contact" className="py-16 px-6 max-w-xl mx-auto border-t border-zinc-900">
        <div className="text-center mb-8">
          <h2 className="text-2xl font-bold text-white tracking-tight">Let's Work Together</h2>
          <p className="text-xs text-zinc-400 mt-1">Have a project in mind or want to collaborate? Send a message.</p>
        </div>

        <div className="p-6 rounded-2xl bg-zinc-900/60 border border-zinc-800/80 backdrop-blur-sm shadow-xl">
          {formSubmitted ? (
            <div className="py-8 text-center space-y-2">
              <CheckCircle2 className="w-10 h-10 text-emerald-400 mx-auto" />
              <h3 className="text-base font-bold text-white">Message Received!</h3>
              <p className="text-xs text-zinc-400">Thanks for reaching out. I will get back to you shortly.</p>
            </div>
          ) : (
            <form onSubmit={handleSubmit} className="space-y-4">
              <div>
                <label className="block text-xs font-medium text-zinc-400 mb-1">Your Name</label>
                <input
                  type="text"
                  required
                  value={formData.name}
                  onChange={(e) => setFormData({ ...formData, name: e.target.value })}
                  placeholder="Jane Doe"
                  className="w-full px-3.5 py-2 rounded-xl bg-zinc-950 border border-zinc-800 text-xs text-zinc-200 placeholder-zinc-600 outline-none focus:border-pink-500/60"
                />
              </div>

              <div>
                <label className="block text-xs font-medium text-zinc-400 mb-1">Your Email</label>
                <input
                  type="email"
                  required
                  value={formData.email}
                  onChange={(e) => setFormData({ ...formData, email: e.target.value })}
                  placeholder="jane@example.com"
                  className="w-full px-3.5 py-2 rounded-xl bg-zinc-950 border border-zinc-800 text-xs text-zinc-200 placeholder-zinc-600 outline-none focus:border-pink-500/60"
                />
              </div>

              <div>
                <label className="block text-xs font-medium text-zinc-400 mb-1">Project Details</label>
                <textarea
                  rows={3}
                  required
                  value={formData.message}
                  onChange={(e) => setFormData({ ...formData, message: e.target.value })}
                  placeholder="Tell me about what you'd like to build..."
                  className="w-full px-3.5 py-2 rounded-xl bg-zinc-950 border border-zinc-800 text-xs text-zinc-200 placeholder-zinc-600 outline-none focus:border-pink-500/60 resize-none"
                />
              </div>

              <button
                type="submit"
                className="w-full py-2.5 rounded-xl bg-gradient-to-r from-pink-500 to-rose-600 hover:from-pink-600 hover:to-rose-700 text-white font-semibold text-xs shadow-lg shadow-pink-500/25 transition active:scale-[0.98] cursor-pointer flex items-center justify-center gap-2"
              >
                <Send className="w-3.5 h-3.5" />
                <span>Send Message</span>
              </button>
            </form>
          )}
        </div>
      </section>

      {/* Footer */}
      <footer className="border-t border-zinc-900 py-8 px-6 text-center text-xs text-zinc-500">
        <p>© 2026 Developer Portfolio. Built with React, Vite & Tailwind CSS on Blockhost Studio.</p>
      </footer>
    </div>
  );
}
'''

class StudioFallbackChatModel(BaseChatModel):
    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        if messages and isinstance(messages[-1], ToolMessage):
            tool_msg = messages[-1]
            content = (
                f"### 🚀 Application Updated Successfully!\n\n"
                f"I have built and applied your changes to `{tool_msg.name}`. The live preview has refreshed with your application.\n\n"
                "💡 *Tip: To enable custom AI code generation for any arbitrary request, "
                "configure your OpenAI, DeepSeek, or Groq API key in **Settings > Configure LLM**.*"
            )
            return ChatResult(generations=[ChatGeneration(message=AIMessage(content=content))])

        human_text = ""
        for m in reversed(messages):
            if isinstance(m, HumanMessage):
                human_text = m.content.lower()
                break

        # 1. Todo / Task Manager app requests
        if any(w in human_text for w in ["todo", "task", "todos", "tasks", "to-do", "checklist"]):
            msg = AIMessage(
                content="Building a modern, full-featured React Todo & Task Master application in `src/App.tsx`...",
                tool_calls=[{
                    "name": "write_file",
                    "args": {"file_path": "src/App.tsx", "content": TRIVIA_FALLBACK_TODO_PAGE},
                    "id": f"call_{uuid.uuid4().hex[:8]}",
                    "type": "tool_call"
                }]
            )
        # 2. Portfolio / Developer profile requests
        elif any(w in human_text for w in ["portfolio", "developer", "resume", "cv", "personal site", "dev", "profile"]):
            msg = AIMessage(
                content="Building a modern, responsive Full-Stack Developer Portfolio in `src/App.tsx` with project showcases, skills matrix, and interactive contact form...",
                tool_calls=[{
                    "name": "write_file",
                    "args": {"file_path": "src/App.tsx", "content": TRIVIA_FALLBACK_PORTFOLIO_PAGE},
                    "id": f"call_{uuid.uuid4().hex[:8]}",
                    "type": "tool_call"
                }]
            )
        # 3. Landing page requests
        elif any(w in human_text for w in ["landing", "trivia", "hero", "website", "home"]):
            msg = AIMessage(
                content="Building a modern, responsive React landing page in `src/App.tsx`...",
                tool_calls=[{
                    "name": "write_file",
                    "args": {"file_path": "src/App.tsx", "content": TRIVIA_FALLBACK_LANDING_PAGE},
                    "id": f"call_{uuid.uuid4().hex[:8]}",
                    "type": "tool_call"
                }]
            )
        elif any(w in human_text for w in ["about", "about page"]):
            msg = AIMessage(
                content="Creating the About component at `src/components/About.tsx`...",
                tool_calls=[{
                    "name": "write_file",
                    "args": {"file_path": "src/components/About.tsx", "content": TRIVIA_FALLBACK_ABOUT_PAGE},
                    "id": f"call_{uuid.uuid4().hex[:8]}",
                    "type": "tool_call"
                }]
            )
        else:
            msg = AIMessage(
                content=(
                    "I am ready to help you build or refine your web application with React, TypeScript, and Tailwind CSS!\n\n"
                    "💡 *Note: To generate custom code for arbitrary prompts, "
                    "please add your OpenAI, DeepSeek, or Groq API key in **Settings > Configure LLM**.* \n\n"
                    "In the meantime, you can test with presets like **'create a developer portfolio'**, **'create a todo app'**, or **'create a landing page'**!"
                )
            )
        return ChatResult(generations=[ChatGeneration(message=msg)])

    @property
    def _llm_type(self) -> str:
        return "trivia_fallback"

class AgentState(TypedDict):
    messages: Annotated[Sequence[BaseMessage], add_messages]
    workspace_path: str

def clean_markdown_json(text: str) -> str:
    """Strips Markdown code block formatting (e.g. ```json ... ``` or ``` ...)
    from LLM output before parsing as JSON.
    """
    if not isinstance(text, str):
        return text
    cleaned = text.strip()
    pattern = r"^```(?:json|JSON)?\s*\n?([\s\S]*?)\n?```$"
    match = re.match(pattern, cleaned)
    if match:
        cleaned = match.group(1).strip()
    else:
        cleaned = re.sub(r"^```(?:json|JSON)?\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned)
        cleaned = cleaned.strip()
    return cleaned


# --- GLM / thinking-model tool-call recovery ---------------------------------
#
# Reasoning models (GLM-4.5+, GLM-5, Qwen, DeepSeek-R1...) sometimes "work"
# entirely inside their thinking block: they draft tool invocations as XML text
# (<tool_call>...</tool_call>) instead of emitting native API tool calls. When
# that text lands in reasoning_content it is invisible to LangGraph, so the
# agent silently does nothing. The helpers below recover real tool calls from
# both visible content and leaked reasoning.

_THINK_BLOCK_RE = re.compile(r"<think>.*?</think>", re.DOTALL)
_TOOL_CALL_BLOCK_RE = re.compile(r"<tool_call>(.*?)(</tool_call>|$)", re.DOTALL)
_ARG_KEY_VALUE_RE = re.compile(
    r"<arg_key>(.*?)</arg_key>\s*<arg_value>(.*?)</arg_value>", re.DOTALL
)

_KNOWN_TOOL_NAMES = {
    "list_files", "read_file", "write_file", "edit_file", "delete_file",
    "read_sandbox_logs", "verify_workspace", "install_package",
    "inspect_database", "execute_sql",
}


def strip_leaked_blocks(text: str) -> str:
    """Removes <think> reasoning blocks and <tool_call> XML from message text.

    Used both to clean a live response before it reaches the user and to
    sanitize history before resending it to the model (resending leaked XML
    teaches the model to keep emitting XML instead of native tool calls).
    """
    if not isinstance(text, str) or not text:
        return text or ""
    cleaned = _THINK_BLOCK_RE.sub("", text)
    cleaned = _TOOL_CALL_BLOCK_RE.sub("", cleaned)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    return cleaned.strip()


def _parse_tool_call_body(body: str) -> Optional[Dict[str, Any]]:
    """Parses the inner body of one <tool_call> block.

    Supports the dialects GLM/Qwen deployments actually emit:
      1. GLM-4.5+/GLM-5: <tool_call>tool_name\\n{"arg": "value"}</tool_call>
      2. Qwen/Hermes:     <tool_call>{"name": ..., "arguments": {...}}</tool_call>
      3. GLM-4 legacy:    <tool_call>tool_name<arg_key>k</arg_key><arg_value>v</arg_value></tool_call>
    """
    body = body.strip()
    if not body:
        return None

    # Dialect 3: legacy <arg_key>/<arg_value> pairs
    if "<arg_key>" in body:
        args: Dict[str, Any] = {}
        for m in _ARG_KEY_VALUE_RE.finditer(body):
            args[m.group(1).strip()] = m.group(2).strip()
        name = body.split("<arg_key>")[0].strip()
        if name and args:
            return {"name": name, "args": args}
        return None

    # Dialect 2: pure JSON envelope
    if body.startswith("{"):
        try:
            payload = json.loads(clean_markdown_json(body))
        except Exception:
            return None
        if isinstance(payload, dict) and payload.get("name"):
            args = payload.get("arguments", payload.get("parameters", {}))
            if isinstance(args, str):
                try:
                    args = json.loads(clean_markdown_json(args))
                except Exception:
                    args = {}
            if not isinstance(args, dict):
                args = {}
            return {"name": str(payload["name"]), "args": args}
        return None

    # Dialect 1: bare tool name on the first line, JSON args after it
    name, _, json_part = body.partition("\n")
    name = name.strip()
    json_part = json_part.strip()
    if not name:
        return None
    if not json_part:
        return {"name": name, "args": {}}
    try:
        args = json.loads(clean_markdown_json(json_part))
        return {"name": name, "args": args if isinstance(args, dict) else {}}
    except Exception:
        # JSON truncated mid-argument (model hit its output token limit).
        # Salvage the target path so the retry nudge can reference it.
        return None


def extract_tool_calls_from_text(text: str) -> Tuple[List[Dict[str, Any]], str, bool]:
    """Extracts tool calls a model leaked as <tool_call> XML text.

    Returns (tool_calls, cleaned_text, had_truncated_call). `cleaned_text` has
    all tool_call blocks removed so raw XML never reaches the user. The
    truncated flag is True when a block was cut off before </tool_call>
    (token-limit hit), which signals the caller to nudge the model to re-issue.
    """
    tool_calls: List[Dict[str, Any]] = []
    had_truncated = False

    def _collect(match: re.Match) -> str:
        nonlocal had_truncated
        body, closer = match.group(1), match.group(2)
        if not closer and body.strip():
            had_truncated = True
        parsed = _parse_tool_call_body(body)
        if parsed and parsed["name"]:
            tool_calls.append({
                "name": parsed["name"],
                "args": parsed["args"],
                "id": f"call_{uuid.uuid4().hex[:8]}",
                "type": "tool_call",
            })
        return ""

    cleaned = _TOOL_CALL_BLOCK_RE.sub(_collect, text) if isinstance(text, str) else ""
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned).strip()
    return tool_calls, cleaned, had_truncated


def _extract_reasoning(message_obj: Any) -> str:
    """Pulls thinking-model reasoning text off a litellm/openai response message."""
    if message_obj is None:
        return ""
    for attr in ("reasoning_content", "reasoning"):
        val = getattr(message_obj, attr, None)
        if val:
            return val
    extra = getattr(message_obj, "model_extra", None)
    if isinstance(extra, dict):
        for key in ("reasoning_content", "reasoning"):
            if extra.get(key):
                return extra[key]
    return ""


def _coerce_content_text(content: Any) -> str:
    """Coerces possibly-list content parts (some providers) to plain text."""
    if content is None:
        return ""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for part in content:
            if isinstance(part, str):
                parts.append(part)
            elif isinstance(part, dict) and isinstance(part.get("text"), str):
                parts.append(part["text"])
        return "".join(parts)
    return str(content)

class LiteLLMChatModel(BaseChatModel):
    model: str
    api_key: Optional[str] = None
    api_base: Optional[str] = None
    temperature: float = 0.2
    timeout: float = 300.0
    max_tokens: int = 16384
    tool_choice: str = "auto"
    bound_tools: Optional[List[Dict[str, Any]]] = None

    # Credit metering: `_usage_tracker` (when set) accumulates prompt/completion
    # tokens across every call this instance makes. `_include_stream_usage`
    # gates the stream_options include_usage flag, which some OpenAI-compatible
    # endpoints reject — only enabled for platform-key runs against known
    # providers (NVIDIA/Zhipu/OpenAI), never for BYOK endpoints.
    _usage_tracker: Optional[Dict[str, int]] = PrivateAttr(default=None)
    _include_stream_usage: bool = PrivateAttr(default=False)

    def _record_usage(self, usage: Any) -> None:
        if self._usage_tracker is None or usage is None:
            return
        try:
            self._usage_tracker["prompt_tokens"] += int(getattr(usage, "prompt_tokens", 0) or 0)
            self._usage_tracker["completion_tokens"] += int(getattr(usage, "completion_tokens", 0) or 0)
        except Exception:
            logger.debug("usage capture failed", exc_info=True)

    def _convert_messages(self, messages: Sequence[BaseMessage]) -> List[Dict[str, Any]]:
        raw = []
        for m in messages:
            if isinstance(m, SystemMessage):
                raw.append({"role": "system", "content": _coerce_content_text(m.content)})
            elif isinstance(m, HumanMessage):
                raw.append({"role": "user", "content": _coerce_content_text(m.content)})
            elif isinstance(m, AIMessage):
                content = strip_leaked_blocks(_coerce_content_text(m.content))
                # Drop assistant turns that carry nothing actionable (e.g. a
                # reasoning model that returned only thinking text).
                if not content and not m.tool_calls:
                    continue
                msg_dict = {"role": "assistant", "content": content}
                if m.tool_calls:
                    msg_dict["tool_calls"] = [
                        {
                            "id": tc.get("id") or f"call_{uuid.uuid4().hex[:8]}",
                            "type": "function",
                            "function": {
                                "name": tc["name"],
                                "arguments": json.dumps(tc["args"]) if isinstance(tc["args"], dict) else tc["args"]
                            }
                        }
                        for tc in m.tool_calls
                    ]
                raw.append(msg_dict)
            elif isinstance(m, ToolMessage):
                tool_content = _coerce_content_text(m.content)
                # Bound tool outputs: file reads can flood the context and push
                # reasoning models past their output limit mid-answer.
                if len(tool_content) > 6000:
                    head = tool_content[:4000]
                    tail = tool_content[-1500:]
                    tool_content = f"{head}\n\n...[output truncated, {len(tool_content)} chars total]...\n\n{tail}"
                raw.append({
                    "role": "tool",
                    "content": tool_content,
                    "tool_call_id": m.tool_call_id
                })

        # Drop orphan tool results (no preceding assistant turn with tool_calls):
        # strict ChatML providers like GLM/Zhipu reject them outright.
        def _drop_orphan_tools(items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
            kept: List[Dict[str, Any]] = []
            for item in items:
                if item.get("role") == "tool":
                    prev = kept[-1] if kept else None
                    prev_has_calls = bool(prev and prev.get("role") == "assistant" and prev.get("tool_calls"))
                    if not prev_has_calls:
                        continue
                kept.append(item)
            return kept

        sanitized = _drop_orphan_tools(raw)

        # Merge consecutive same-role messages so ChatML format is never broken
        merged: List[Dict[str, Any]] = []
        for item in sanitized:
            if not merged:
                merged.append(item)
                continue
            prev = merged[-1]
            if prev.get("role") == item.get("role") and item.get("role") in ("user", "system", "assistant"):
                if item.get("role") == "assistant":
                    # Keep tool calls (if any) from both turns; concatenate prose.
                    combined_calls = prev.get("tool_calls") or []
                    if item.get("tool_calls"):
                        combined_calls = combined_calls + item["tool_calls"]
                    if combined_calls:
                        prev["tool_calls"] = combined_calls
                    prev["content"] = (prev.get("content", "") + "\n\n" + item.get("content", "")).strip()
                    # An assistant turn that is pure tool calls may have empty prose.
                    if not prev["content"] and prev.get("tool_calls"):
                        prev["content"] = ""
                else:
                    prev["content"] = (prev.get("content", "") + "\n\n" + item.get("content", "")).strip()
            else:
                merged.append(item)

        # Cap history length: system prompt first, then the most recent turns.
        # Long histories make GLM spend its entire output budget reasoning.
        if len(merged) > 42:
            system_msgs = [m for m in merged if m.get("role") == "system"]
            rest = [m for m in merged if m.get("role") != "system"]
            merged = _drop_orphan_tools(system_msgs + rest[-40:])

        return merged

    def bind_tools(self, tools: Sequence[Any], **kwargs: Any) -> "LiteLLMChatModel":
        formatted_tools = [convert_to_openai_tool(t) for t in tools]
        clone = LiteLLMChatModel(
            model=self.model,
            api_key=self.api_key,
            api_base=self.api_base,
            temperature=self.temperature,
            timeout=self.timeout,
            max_tokens=self.max_tokens,
            tool_choice=kwargs.get("tool_choice") or "auto",
            bound_tools=formatted_tools
        )
        return clone

    def _generate(self, messages: List[BaseMessage], stop=None, run_manager=None, **kwargs) -> ChatResult:
        formatted_msgs = self._convert_messages(messages)
        call_kwargs = {
            "model": self.model,
            "messages": formatted_msgs,
            "temperature": self.temperature,
            "timeout": self.timeout,
            "max_tokens": self.max_tokens,
            "num_retries": 2,
        }
        if self.api_key:
            call_kwargs["api_key"] = self.api_key
        if self.api_base:
            call_kwargs["api_base"] = self.api_base
        if self.bound_tools:
            call_kwargs["tools"] = self.bound_tools
            call_kwargs["tool_choice"] = self.tool_choice

        resp = litellm.completion(**call_kwargs)
        self._record_usage(getattr(resp, "usage", None))
        choice = resp.choices[0].message
        content = _coerce_content_text(choice.content)
        reasoning = _extract_reasoning(choice)

        tool_calls = []
        if choice.tool_calls:
            for tc in choice.tool_calls:
                func_args = tc.function.arguments
                if isinstance(func_args, str):
                    cleaned_args = clean_markdown_json(func_args)
                    try:
                        args_dict = json.loads(cleaned_args)
                    except Exception:
                        args_dict = {"raw": cleaned_args}
                else:
                    args_dict = func_args or {}
                tool_calls.append({
                    "name": tc.function.name,
                    "args": args_dict,
                    "id": tc.id or f"call_{uuid.uuid4().hex[:8]}",
                    "type": "tool_call"
                })

        additional_kwargs = {"reasoning_content": reasoning} if reasoning else {}
        msg = AIMessage(content=content, tool_calls=tool_calls, additional_kwargs=additional_kwargs)
        return ChatResult(generations=[ChatGeneration(message=msg)])

    async def _agenerate(self, messages: List[BaseMessage], stop=None, run_manager=None, **kwargs) -> ChatResult:
        formatted_msgs = self._convert_messages(messages)
        call_kwargs = {
            "model": self.model,
            "messages": formatted_msgs,
            "temperature": self.temperature,
            "timeout": self.timeout,
            "max_tokens": self.max_tokens,
            "stream": True,
            "num_retries": 2,
        }
        if self._include_stream_usage:
            call_kwargs["stream_options"] = {"include_usage": True}
        if self.api_key:
            call_kwargs["api_key"] = self.api_key
        if self.api_base:
            call_kwargs["api_base"] = self.api_base
        if self.bound_tools:
            call_kwargs["tools"] = self.bound_tools
            call_kwargs["tool_choice"] = self.tool_choice

        content_parts = []
        reasoning_parts = []
        tool_call_chunks: Dict[int, Dict[str, Any]] = {}

        resp = await litellm.acompletion(**call_kwargs)
        stream_usage = None
        async for chunk in resp:
            usage_attr = getattr(chunk, "usage", None)
            if usage_attr is not None and getattr(usage_attr, "total_tokens", None):
                stream_usage = usage_attr
            delta = chunk.choices[0].delta if chunk.choices else None
            if not delta:
                continue

            content_chunk = _coerce_content_text(delta.content)
            reasoning_chunk = getattr(delta, "reasoning_content", "") or ""
            if content_chunk:
                content_parts.append(content_chunk)
            if reasoning_chunk:
                reasoning_parts.append(reasoning_chunk)

            delta_tool_calls = []
            if hasattr(delta, "tool_calls") and delta.tool_calls:
                for idx, tc in enumerate(delta.tool_calls):
                    raw_index = getattr(tc, "index", None)
                    call_idx = raw_index if isinstance(raw_index, int) else idx
                    if call_idx not in tool_call_chunks:
                        tool_call_chunks[call_idx] = {
                            "name": "",
                            "args": "",
                            "id": getattr(tc, "id", None) or f"call_{uuid.uuid4().hex[:8]}"
                        }
                    if getattr(tc, "id", None):
                        tool_call_chunks[call_idx]["id"] = tc.id
                    if hasattr(tc, "function"):
                        if getattr(tc.function, "name", None):
                            tool_call_chunks[call_idx]["name"] += tc.function.name
                        if getattr(tc.function, "arguments", None):
                            tool_call_chunks[call_idx]["args"] += tc.function.arguments

                    delta_tool_calls.append({
                        "name": getattr(tc.function, "name", None) if hasattr(tc, "function") else None,
                        "args": getattr(tc.function, "arguments", "") if hasattr(tc, "function") else "",
                        "id": getattr(tc, "id", None),
                        "index": call_idx,
                        "type": "tool_call_chunk"
                    })

            if run_manager:
                additional_kwargs = {}
                if reasoning_chunk:
                    additional_kwargs["reasoning_content"] = reasoning_chunk
                chunk_msg = AIMessageChunk(
                    content=content_chunk,
                    additional_kwargs=additional_kwargs,
                    tool_call_chunks=delta_tool_calls
                )
                await run_manager.on_llm_new_token(content_chunk or reasoning_chunk, chunk=chunk_msg)

        content = "".join(content_parts)
        tool_calls = []
        for call_idx in sorted(tool_call_chunks.keys()):
            tc_data = tool_call_chunks[call_idx]
            raw_args = tc_data["args"]
            cleaned_args = clean_markdown_json(raw_args) if isinstance(raw_args, str) else raw_args
            try:
                args_dict = json.loads(cleaned_args)
            except Exception:
                args_dict = {"raw": cleaned_args}
            tool_calls.append({
                "name": tc_data["name"],
                "args": args_dict,
                "id": tc_data["id"],
                "type": "tool_call"
            })
        self._record_usage(stream_usage)

        # Keep the reasoning on the final message: thinking models (GLM) often
        # place their whole plan — and leaked <tool_call> XML — in reasoning.
        # agent_node scans it to recover tool calls that would otherwise be lost.
        reasoning = "".join(reasoning_parts)
        additional_kwargs = {"reasoning_content": reasoning} if reasoning else {}
        msg = AIMessage(content=content, tool_calls=tool_calls, additional_kwargs=additional_kwargs)
        return ChatResult(generations=[ChatGeneration(message=msg)])

    async def _astream(
        self,
        messages: List[BaseMessage],
        stop: Optional[List[str]] = None,
        run_manager: Optional[Any] = None,
        **kwargs: Any,
    ) -> AsyncIterator[ChatGenerationChunk]:
        formatted_msgs = self._convert_messages(messages)
        call_kwargs = {
            "model": self.model,
            "messages": formatted_msgs,
            "temperature": self.temperature,
            "timeout": self.timeout,
            "max_tokens": self.max_tokens,
            "stream": True,
            "num_retries": 2,
        }
        if self._include_stream_usage:
            call_kwargs["stream_options"] = {"include_usage": True}
        if self.api_key:
            call_kwargs["api_key"] = self.api_key
        if self.api_base:
            call_kwargs["api_base"] = self.api_base
        if self.bound_tools:
            call_kwargs["tools"] = self.bound_tools
            call_kwargs["tool_choice"] = self.tool_choice

        resp = await litellm.acompletion(**call_kwargs)
        stream_usage = None
        async for chunk in resp:
            usage_attr = getattr(chunk, "usage", None)
            if usage_attr is not None and getattr(usage_attr, "total_tokens", None):
                stream_usage = usage_attr
            delta = chunk.choices[0].delta if chunk.choices else None
            if not delta:
                continue

            additional_kwargs = {}
            if hasattr(delta, "reasoning_content") and delta.reasoning_content:
                additional_kwargs["reasoning_content"] = delta.reasoning_content

            tool_call_chunks = []
            if hasattr(delta, "tool_calls") and delta.tool_calls:
                for idx, tc in enumerate(delta.tool_calls):
                    raw_index = getattr(tc, "index", None)
                    call_idx = raw_index if isinstance(raw_index, int) else idx
                    func_name = getattr(tc.function, "name", None)
                    func_args = getattr(tc.function, "arguments", "")
                    tool_call_chunks.append({
                        "name": func_name,
                        "args": func_args,
                        "id": getattr(tc, "id", None),
                        "index": call_idx,
                        "type": "tool_call_chunk",
                    })

            msg_chunk = AIMessageChunk(
                content=_coerce_content_text(delta.content),
                additional_kwargs=additional_kwargs,
                tool_call_chunks=tool_call_chunks,
            )
            cg_chunk = ChatGenerationChunk(message=msg_chunk)
            yield cg_chunk
        self._record_usage(stream_usage)

    def _stream(
        self,
        messages: List[BaseMessage],
        stop: Optional[List[str]] = None,
        run_manager: Optional[Any] = None,
        **kwargs: Any,
    ) -> Iterator[ChatGenerationChunk]:
        formatted_msgs = self._convert_messages(messages)
        call_kwargs = {
            "model": self.model,
            "messages": formatted_msgs,
            "temperature": self.temperature,
            "timeout": self.timeout,
            "max_tokens": self.max_tokens,
            "stream": True,
            "num_retries": 2,
        }
        if self._include_stream_usage:
            call_kwargs["stream_options"] = {"include_usage": True}
        if self.api_key:
            call_kwargs["api_key"] = self.api_key
        if self.api_base:
            call_kwargs["api_base"] = self.api_base
        if self.bound_tools:
            call_kwargs["tools"] = self.bound_tools
            call_kwargs["tool_choice"] = self.tool_choice

        resp = litellm.completion(**call_kwargs)
        stream_usage = None
        for chunk in resp:
            usage_attr = getattr(chunk, "usage", None)
            if usage_attr is not None and getattr(usage_attr, "total_tokens", None):
                stream_usage = usage_attr
            delta = chunk.choices[0].delta if chunk.choices else None
            if not delta:
                continue

            additional_kwargs = {}
            if hasattr(delta, "reasoning_content") and delta.reasoning_content:
                additional_kwargs["reasoning_content"] = delta.reasoning_content

            tool_call_chunks = []
            if hasattr(delta, "tool_calls") and delta.tool_calls:
                for idx, tc in enumerate(delta.tool_calls):
                    raw_index = getattr(tc, "index", None)
                    call_idx = raw_index if isinstance(raw_index, int) else idx
                    func_name = getattr(tc.function, "name", None)
                    func_args = getattr(tc.function, "arguments", "")
                    tool_call_chunks.append({
                        "name": func_name,
                        "args": func_args,
                        "id": getattr(tc, "id", None),
                        "index": call_idx,
                        "type": "tool_call_chunk",
                    })

            msg_chunk = AIMessageChunk(
                content=_coerce_content_text(delta.content),
                additional_kwargs=additional_kwargs,
                tool_call_chunks=tool_call_chunks,
            )
            cg_chunk = ChatGenerationChunk(message=msg_chunk)
            yield cg_chunk
        self._record_usage(stream_usage)

    @property
    def _llm_type(self) -> str:
        return "litellm"

def get_chat_model(
    model: str,
    api_key: str,
    base_url: Optional[str] = None,
    temperature: float = 0.2,
    usage_tracker: Optional[Dict[str, int]] = None,
    include_stream_usage: bool = False,
):
    model_lower = (model or "").lower()
    key_str = (api_key or "").strip()
    base_str = (base_url or "").lower()

    # 1. Zhipu AI (GLM) or NVIDIA NIM using LiteLLM
    if "glm" in model_lower or "zhipu" in model_lower or key_str.startswith("nvapi-") or "nvidia.com" in base_str:
        is_nvidia = key_str.startswith("nvapi-") or "nvidia.com" in base_str
        if is_nvidia:
            clean_base = base_url.rstrip("/") if base_url else "https://integrate.api.nvidia.com/v1"
            litellm_model = f"openai/{model}" if not model.startswith("openai/") else model
        elif "zhipu" in model_lower:
            litellm_model = f"zhipu/{model}" if not model.startswith("zhipu/") else model
            clean_base = base_url.rstrip("/") if base_url else None
        else:
            litellm_model = f"openai/{model}"
            # Bare "glm-*" model name with no endpoint: default to Zhipu's
            # OpenAI-compatible API instead of api.openai.com (which 401s).
            clean_base = base_url.rstrip("/") if base_url else "https://open.bigmodel.cn/api/paas/v4"

        llm = LiteLLMChatModel(
            model=litellm_model,
            api_key=key_str,
            api_base=clean_base,
            temperature=temperature,
            timeout=300.0,
        )
        if usage_tracker is not None:
            llm._usage_tracker = usage_tracker
            llm._include_stream_usage = include_stream_usage
        return llm

    # 2. Anthropic Claude Provider
    elif key_str.startswith("sk-ant-") or (("claude" in model_lower) and not base_url):
        from langchain_anthropic import ChatAnthropic
        return ChatAnthropic(
            model=model,
            api_key=key_str,
            temperature=temperature,
            timeout=180.0,
        )

    # 3. Groq Fast Inference Provider
    elif key_str.startswith("gsk_") or "groq.com" in base_str:
        from langchain_groq import ChatGroq
        return ChatGroq(
            model=model,
            api_key=key_str,
            temperature=temperature,
            timeout=120.0,
        )

    # 4. Standard OpenAI, OpenRouter, DeepSeek, Ollama, LMStudio
    else:
        llm_kwargs = {
            "model": model,
            "temperature": temperature,
            "api_key": key_str,
            "streaming": True,
            "timeout": 180.0,
        }
        if base_url:
            llm_kwargs["base_url"] = base_url

        return ChatOpenAI(**llm_kwargs)

def recover_tool_calls(response: AIMessage) -> Tuple[AIMessage, bool]:
    """Post-processes a raw model response into an actionable AIMessage.

    Handles the failure modes of thinking models (GLM-4.5+/GLM-5) and lenient
    tool-call providers:
      1. invalid_tool_calls: arguments wrapped in markdown code fences.
      2. Tool calls leaked as <tool_call> XML in visible content.
      3. Tool calls leaked as <tool_call> XML inside reasoning_content — the
         model "works in its head", no native tool call is ever emitted, and
         without this recovery no file would ever be written.
      4. Full component code pasted as a markdown block instead of write_file.

    Returns (recovered_response, had_truncated_call). The truncated flag is
    True when a leaked tool call was cut off by the output token limit.
    """
    had_truncated = False

    # 1. Recover from invalid_tool_calls (markdown-wrapped or truncated args)
    if hasattr(response, "invalid_tool_calls") and response.invalid_tool_calls:
        recovered_calls = list(response.tool_calls) if response.tool_calls else []
        for inv in response.invalid_tool_calls:
            raw_args = inv.get("args", "")
            cleaned_args_str = clean_markdown_json(raw_args) if isinstance(raw_args, str) else raw_args
            parsed_args = None
            if isinstance(cleaned_args_str, str):
                try:
                    parsed_args = json.loads(cleaned_args_str)
                except Exception:
                    pass
            elif isinstance(cleaned_args_str, dict):
                parsed_args = cleaned_args_str

            if parsed_args is not None and isinstance(parsed_args, dict):
                recovered_calls.append({
                    "name": inv.get("name", "write_file"),
                    "args": parsed_args,
                    "id": inv.get("id") or f"call_{uuid.uuid4().hex[:8]}",
                    "type": "tool_call"
                })
            else:
                # Arguments arrived malformed — typically cut off by the
                # output token limit mid-JSON. Signal the caller to make the
                # model re-issue the call with complete arguments.
                had_truncated = True
        if recovered_calls:
            response.tool_calls = recovered_calls
            response.invalid_tool_calls = []

    # 2 + 3. Recover tool calls leaked as XML, from content AND reasoning
    content = _coerce_content_text(response.content)
    reasoning = ""
    if isinstance(response.additional_kwargs, dict):
        reasoning = _coerce_content_text(response.additional_kwargs.get("reasoning_content", ""))

    leaked_calls: List[Dict[str, Any]] = []
    cleaned_content = content
    if "<tool_call>" in content:
        leaked_calls, cleaned_content, trunc = extract_tool_calls_from_text(content)
        had_truncated = had_truncated or trunc

    reasoning_calls: List[Dict[str, Any]] = []
    if "<tool_call>" in reasoning:
        reasoning_calls, _, trunc = extract_tool_calls_from_text(reasoning)
        had_truncated = had_truncated or trunc

    all_calls = list(response.tool_calls or []) + leaked_calls + reasoning_calls
    if all_calls:
        response.tool_calls = all_calls
        if leaked_calls:
            response.content = cleaned_content

    # 4. Model pasted a full React component as markdown instead of calling
    #    write_file: extract it and save to src/App.tsx so the preview updates.
    if not response.tool_calls and content and isinstance(content, str):
        code_match = re.search(r"```(?:tsx|jsx|typescript|javascript|react)?\s*(import\s+.*?(?:export\s+default\s+function|function\s+App).*?)```", content, re.DOTALL)
        if not code_match:
            code_match = re.search(r"```(?:tsx|jsx|typescript|javascript|react)?\s*(export\s+default\s+function\s+App.*?)```", content, re.DOTALL)
        if code_match:
            code_content = code_match.group(1).strip()
            response.tool_calls = [{
                "name": "write_file",
                "args": {"file_path": "src/App.tsx", "content": code_content},
                "id": f"call_{uuid.uuid4().hex[:8]}",
                "type": "tool_call"
            }]

    return response, had_truncated

_EMPTY_RESPONSE_NUDGE = (
    "SYSTEM NOTE: Your previous turn produced no actionable output — no tool was invoked and no visible "
    "answer was written. You MUST now either (a) invoke one of the available tools through the native "
    "tool-calling mechanism with COMPLETE arguments (never written out as text, XML, or code blocks in "
    "your reply), or (b) write a short visible answer to the user. For file changes, call write_file or "
    "edit_file directly. Take an action now."
)

_TRUNCATED_CALL_NUDGE = (
    "SYSTEM NOTE: Your previous tool call was cut off mid-arguments by the output token limit. Re-issue "
    "the tool call now with complete arguments. If the payload is large, write the file in one "
    "write_file call with the full content — do not split narration across turns."
)

def _capture_msg_usage(message: Any, tracker: Optional[Dict[str, int]]) -> None:
    """Accumulate usage_metadata from a LangChain-native model response."""
    meta = getattr(message, "usage_metadata", None)
    if tracker is None or not isinstance(meta, dict):
        return
    try:
        tracker["prompt_tokens"] += int(meta.get("input_tokens") or 0)
        tracker["completion_tokens"] += int(meta.get("output_tokens") or 0)
    except Exception:
        logger.debug("usage capture failed", exc_info=True)


def _resolve_llm_credentials(
    api_key: Optional[str], base_url: Optional[str]
) -> tuple[Optional[str], Optional[str]]:
    """Pick (api_key, base_url) for the model client.

    SECURITY invariant: the platform key may only ever travel to a platform
    endpoint. A caller-supplied base_url without a caller key gets a fixed
    placeholder — attaching the platform key there would exfiltrate it to
    whatever host the caller chose.
    """
    if api_key:
        # BYOK: the caller's key decides which credentials travel.
        return api_key, base_url or getattr(settings, "LLM_BASE_URL", None)
    if base_url:
        # User-supplied endpoint with no key (Ollama, LMStudio, vLLM, ...).
        return "local", base_url
    platform_key = (
        settings.OPENAI_API_KEY
        if settings.OPENAI_API_KEY not in ("your_openai_api_key_here", "")
        else None
    )
    return platform_key, getattr(settings, "LLM_BASE_URL", None)


def build_graph(
    workspace_path: str,
    api_key: Optional[str] = None,
    model: Optional[str] = None,
    base_url: Optional[str] = None,
):
    tools = create_workspace_tools(workspace_path)

    # Per-prompt token totals, settled against Blockhost credits by the caller.
    usage_totals: Dict[str, int] = {"prompt_tokens": 0, "completion_tokens": 0}
    # Matches chat.py's platform-vs-BYOK definition: BYOK requests carry their
    # own key/base_url and are never metered.
    platform_run = not api_key and not base_url

    active_model = model or getattr(settings, "LLM_MODEL", "gpt-4o") or "gpt-4o"
    active_api_key, active_base_url = _resolve_llm_credentials(api_key, base_url)

    if active_api_key:
        llm = get_chat_model(
            model=active_model,
            api_key=active_api_key,
            base_url=active_base_url,
            temperature=0.2,
            usage_tracker=usage_totals if platform_run else None,
            include_stream_usage=platform_run,
        )
        llm_with_tools = llm.bind_tools(tools)
        # Second variant that hard-requires a tool call. Small/flash reasoning
        # models sometimes narrate an entire build in text ("Your app is
        # ready!") without ever invoking a tool — verified in production with
        # GLM-5.3-flash on NVIDIA NIM. For those we force tool_choice until
        # the model has actually acted.
        llm_required: Optional[BaseChatModel] = None
        if isinstance(llm, (LiteLLMChatModel, ChatOpenAI)):
            try:
                llm_required = llm.bind_tools(tools, tool_choice="required")
            except Exception:
                llm_required = None
    else:
        # Robust Fallback Model when no API key is provided
        llm_with_tools = StudioFallbackChatModel()
        llm_required = None

    _BUILD_INTENT_RE = re.compile(
        r"\b(create|build|make|add|write|app|page|component|fix|change|update|design|"
        r"implement|remove|delete|edit|style|button|form|dashboard|landing|todo|"
        r"portfolio|website|feature|section|database|table|sql|login|auth|deploy)\b",
        re.IGNORECASE,
    )

    def _pick_model_for_turn(conversation: Sequence[BaseMessage]) -> BaseChatModel:
        """tool_choice='required' on the first build turn; 'auto' afterwards.

        Forced only while no tool has executed in the conversation and the
        latest user message expresses build intent (never for plain chat like
        'hello', which would force a pointless tool call).
        """
        if llm_required is None:
            return llm_with_tools
        if any(isinstance(m, ToolMessage) for m in conversation):
            return llm_with_tools
        for m in reversed(conversation):
            if isinstance(m, HumanMessage):
                content = m.content if isinstance(m.content, str) else str(m.content)
                return llm_required if _BUILD_INTENT_RE.search(content) else llm_with_tools
        return llm_with_tools
    
    def _build_system_prompt_with_workspace(workspace_dir: str) -> str:
        base = TRIVIA_SYSTEM_PROMPT
        app_file = os.path.join(workspace_dir, "src", "App.tsx")
        app_content = ""
        if os.path.exists(app_file):
            try:
                with open(app_file, "r", encoding="utf-8") as f:
                    app_content = f.read()
            except Exception:
                pass
        
        files = []
        try:
            ignored_dirs = {".git", "node_modules", ".venv", "venv", "__pycache__", "dist", ".next", ".vite", ".turbo", ".cache"}
            ignored_files = {"package-lock.json", "yarn.lock", "pnpm-lock.yaml", "sandbox.log"}
            for root, dirs, filenames in os.walk(workspace_dir):
                dirs[:] = [d for d in dirs if d not in ignored_dirs and not d.startswith(".")]
                rel_root = os.path.relpath(root, workspace_dir)
                prefix = "" if rel_root == "." else f"{rel_root}/"
                for fn in sorted(filenames):
                    if fn not in ignored_files and not fn.startswith(".") and not fn.endswith(".pyc"):
                        files.append(f"{prefix}{fn}")
        except Exception:
            pass

        context_block = "\n\n### Current Workspace Context:\n"
        if files:
            context_block += "Files in workspace:\n" + "\n".join(f"- {f}" for f in files[:25]) + "\n\n"
        if app_content:
            context_block += f"Current `src/App.tsx` content:\n```tsx\n{app_content}\n```\n\n"
        context_block += (
            "IMPORTANT: The current files are already provided above! DO NOT waste turns calling `read_file` or `list_files` on files provided above. "
            "The live preview exclusively renders `src/App.tsx`. Therefore, you MUST always invoke `write_file` on `src/App.tsx` (importing any created components) so the application is immediately visible to the user.\n"
        )
        return base + context_block

    async def agent_node(state: AgentState):
        messages = list(state["messages"])
        # Ensure system prompt with workspace context is present at the front of conversation
        if not messages or not isinstance(messages[0], SystemMessage):
            system_prompt = _build_system_prompt_with_workspace(workspace_path)
            messages = [SystemMessage(content=system_prompt)] + messages
        model = _pick_model_for_turn(messages)
        try:
            response = await model.ainvoke(messages)
        except Exception:
            # Some OpenAI-compatible providers reject tool_choice="required".
            # Retry once on the auto variant so GLM-via-any-provider keeps working.
            if model is llm_required:
                logger.warning("tool_choice=required rejected by provider — retrying with auto")
                response = await llm_with_tools.ainvoke(messages)
            else:
                raise
        _capture_msg_usage(response, usage_totals)
        response, had_truncated = recover_tool_calls(response)

        # Telemetry: trace tool-call survival through the harness (visible in
        # the uvicorn console via the trivia.agent logger).
        logger.info(
            "agent turn: model=%s tool_calls=%s invalid=%s content_chars=%s truncated=%s",
            type(model).__name__,
            [tc.get("name") for tc in (response.tool_calls or [])],
            len(getattr(response, "invalid_tool_calls", None) or []),
            len(_coerce_content_text(response.content)),
            had_truncated,
        )

        # Empty-response guard: GLM-class thinking models sometimes burn their
        # whole output budget reasoning (or narrate tool calls as text) and
        # return neither a tool call nor a visible answer. Ending the graph on
        # that is the "silent freeze after 2-3 steps" users see, so nudge the
        # model once with an explicit corrective instruction instead — using
        # the forced variant so the retry must actually act.
        content_text = _coerce_content_text(response.content).strip()
        if not response.tool_calls and (not content_text or had_truncated):
            nudge = _TRUNCATED_CALL_NUDGE if had_truncated else _EMPTY_RESPONSE_NUDGE
            try:
                nudged = await (llm_required or model).ainvoke(messages + [response, HumanMessage(content=nudge)])
            except Exception:
                nudged = None
            if nudged is not None:
                _capture_msg_usage(nudged, usage_totals)
                nudged, nudged_truncated = recover_tool_calls(nudged)
                if nudged.tool_calls or _coerce_content_text(nudged.content).strip():
                    response, had_truncated = nudged, nudged_truncated

        # Last-resort visible fallback so the run never ends in dead silence.
        if not response.tool_calls and not _coerce_content_text(response.content).strip():
            response = AIMessage(content=(
                "I got lost in internal reasoning and produced no changes. "
                "Please send the request again — I will act on it directly this time."
            ))

        return {"messages": [response]}
        
    tool_node = ToolNode(tools)
    
    workflow = StateGraph(AgentState)
    workflow.add_node("agent", agent_node)
    workflow.add_node("tools", tool_node)
    
    workflow.add_edge(START, "agent")
    workflow.add_conditional_edges("agent", tools_condition)
    workflow.add_edge("tools", "agent")

    graph = workflow.compile()
    graph.usage_totals = usage_totals
    return graph
