# 🎨 Blockhost Studio

> **The AI Vibe-Coding Platform for the Blockhost Ecosystem.**  
> *Transform natural language ideas into fullstack applications, test them in live Docker sandboxes, and publish to Blockhost Cloud with one click.*

---

## 🌐 The Blockhost Ecosystem

Blockhost Studio is the visual IDE pillar of the **Blockhost Ecosystem**:

```
┌───────────────────────────────────────────────────────────────────────────────────┐
│                           CENTRAL IDENTITY & WALLET                               │
│         Argon2id SSO • 6-Digit Email OTP • RS256/HMAC JWT • Platform Credits      │
└────────────────────────────────────────┬──────────────────────────────────────────┘
                                         │
        ┌────────────────────────────────┼────────────────────────────────┐
        ▼                                ▼                                ▼
┌──────────────────────┐      ┌──────────────────────┐      ┌──────────────────────┐
│   BLOCKHOST STUDIO   │      │    BLOCKHOST CLI     │      │   BLOCKHOST CLOUD    │
│  (AI Vibe-Coding IDE)│      │  (Terminal AI & Dev) │      │  (Core PaaS Engine)  │
│                      │      │                      │      │                      │
│ • Natural Language UI│◄────►│ • Terminal AI (`bh`) │◄────►│ • Dynamic Ingress    │
│ • Docker Sandboxes   │ sync │ • Local Dev Server   │ push │ • Blue/Green Deploys │
│ • Live Web Preview   │`pull`│ • 1-Command Deploy   │`dep` │ • Managed Databases  │
│ • 1-Click Publishing │      │ • Context Memory     │      │ • Rate-Limit Guards  │
└──────────────────────┘      └──────────────────────┘      └──────────┬───────────┘
                                                                       │
                                                                       ▼
                                                            ┌──────────────────────┐
                                                            │ BLOCKHOST CLOUD VPS  │
                                                            │ (Dedicated Compute)  │
                                                            │                      │
                                                            │ • Bare-Metal / VPS   │
                                                            │ • Automated SSH/UFW  │
                                                            │ • In-VM Metrics Agent│
                                                            │ • Abuse Mitigation   │
                                                            └──────────────────────┘
```

### The 4 Ecosystem Pillars:
1. **[Blockhost PaaS](file:///home/seems/blockhost)**: The central compute engine, blue/green container runner, Caddy reverse proxy, and PostgreSQL/Redis database cluster.
2. **[Blockhost Studio](file:///home/seems/trivia)** *(this repository)*: The visual canvas for rapid AI vibe-coding, live sandbox previews, and one-click cloud deploys.
3. **[Blockhost CLI (`bh`)](file:///home/seems/Tiaga)**: Terminal pair programmer for offline hacking, local dev server (`bh dev`), and terminal deployments (`bh deploy`).
4. **[Blockhost Cloud VPS](file:///home/seems/blockhost-vps)**: Managed infrastructure tier providing dedicated cloud instances and raw server compute.

---

## 🌟 What is Blockhost Studio?

**Blockhost Studio** is a fullstack web IDE inspired by platforms like Lovable and v0. It allows creators to build and iterate on modern web applications simply by conversing with an autonomous AI agent:

- 💬 **Conversational AI Builder**: Multi-turn agent that designs, generates, and patches code using AST-aware diffing.
- 🐳 **Isolated Docker Sandboxes**: Every project gets an isolated container environment (`trivia-sandbox:latest`) with auto-assigned local ports and egress filtering.
- 🔄 **Self-Healing Sandbox Engine**: Automatically builds the sandbox Docker image on laptop restart or node reboots if not found locally.
- 👁️ **Live Interactive Preview**: Instant hot-reloading preview iframe with device toggles (desktop, tablet, mobile) and console logging.
- 🚀 **1-Click PaaS Publishing**: Bundles the application workspace into a tarball and triggers a blue/green zero-downtime deployment to **Blockhost PaaS**.
- ⏱️ **Abuse Prevention & Cooldown Timer**: Equipped with a 2-minute deployment rate-limit countdown timer (`Cooldown 1:45`) in the UI to prevent build spamming and race conditions.
- 💻 **Terminal Interoperability**: Every project can be pulled and run locally via Blockhost CLI:
  ```bash
  tiaga pull <project-id>
  ```

---

## 🏗️ Technical Architecture

```
┌────────────────────────────────────────────────────────┐
│               STUDIO FRONTEND (Next.js 14)             │
│   • Monaco Code Editor     • Chat & Agent Panel        │
│   • Live Iframe Preview    • Publish & Cooldown Modal  │
└───────────────────────────┬────────────────────────────┘
                            │ HTTP / WebSocket (Port :3000 -> :8001)
                            ▼
┌────────────────────────────────────────────────────────┐
│               STUDIO BACKEND (FastAPI)                 │
│                                                        │
│  ┌──────────────────┐  ┌──────────────────┐  ┌───────┐ │
│  │ LangGraph Agent  │  │ Sandbox Manager  │  │ Auth  │ │
│  │ & Code Generator │  │ & Port Pool      │  │ & SSO │ │
│  └─────────┬────────┘  └────────┬─────────┘  └───┬───┘ │
└────────────┼────────────────────┼────────────────┼─────┘
             │                    │                │
             ▼                    ▼                ▼
   ┌──────────────────┐ ┌──────────────────┐ ┌───────────────┐
   │ AI Providers     │ │ Docker Sandbox   │ │ Blockhost PaaS│
   │ (OpenAI, Claude, │ │ Container        │ │ API (:8080)   │
   │  GLM, Gemini)    │ │ (:8000 -> :327xx)│ │ (Deployments) │
   └──────────────────┘ └──────────────────┘ └───────────────┘
```

---

## 🛠️ Quickstart (Local Development)

### 1. Prerequisites
- Python 3.12+ & `uv` (or `virtualenv`)
- Node.js 20+ & `npm`
- Docker Engine

### 2. Backend Setup
```bash
cd backend
python3 -m venv venv
source venv/bin/activate
pip install -e .

# Start the FastAPI backend on port 8001
uvicorn backend.trivia.main:app --host 127.0.0.1 --port 8001 --reload
```

Configure `backend/.env`:
```env
DATABASE_URL=sqlite+aiosqlite:///./trivia.db
BLOCKHOST_API_URL=http://127.0.0.1:8080
JWT_SECRET=your-shared-jwt-secret-key
USE_DOCKER_SANDBOX=True
DOCKER_SANDBOX_IMAGE=trivia-sandbox:latest
```

### 3. Frontend Setup
```bash
cd frontend
npm install

# Start Next.js on port 3000
npm run dev -- -p 3000
```

Open `http://localhost:3000` in your browser.

---

## 📡 API Reference

### Projects & Sandboxes (`/api/projects`)
| Endpoint | Method | Description |
| :--- | :--- | :--- |
| `/api/projects` | `GET` / `POST` | List projects or create a new project |
| `/api/projects/{id}` | `GET` | Get workspace files, sandbox port, and live URL |
| `/api/projects/{id}/chat` | `POST` | Send prompt to AI agent to generate or patch code |
| `/api/projects/{id}/deploy` | `POST` | Bundle and trigger Blockhost PaaS deploy (enforces 120s cooldown) |
| `/api/projects/{id}/deployment-status` | `GET` | Poll live build state and remaining cooldown seconds |
| `/api/projects/{id}/sync` | `POST` | Receive `.tar.gz` bundle pushed from Blockhost CLI |

---

## 📄 License
Proprietary © Seems Engineering. All rights reserved.
