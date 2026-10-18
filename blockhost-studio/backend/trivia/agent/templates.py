"""Static fallback templates for BlockHost Studio generated apps."""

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
