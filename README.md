# 🎨 Blockhost Studio (formerly Trivia / PyLovable)

> **The Fullstack Python Vibe-Coding Platform**  
> *Turn natural language prompts into live, interactive Python web apps in seconds.*

---

## 🌟 Overview

**Blockhost Studio** is an AI-powered application generation platform built specifically for Python developers. Inspired by Lovable and v0, Blockhost Studio enables developers and non-technical creators to describe an app idea and watch it generate, run, and preview in real-time within an isolated Docker sandbox.

- ⚡ **Instant Python Web Apps**: Built on the lightweight, reactive **Xania** Python fullstack framework with Tailwind CSS and Alpine.js.
- 🐳 **Docker Sandboxing**: Every generated project runs in an isolated container with its own port binding, resource limits (CPU/RAM/PIDs), and live file-sync.
- 🔐 **Unified Identity (SSO)**: Shares a unified PostgreSQL `users` table with **Blockhost Cloud PaaS** and **Blockhost CLI (`bh`)** with Argon2 password hashing and 6-digit email OTP verification.
- ☁️ **One-Click Deployments**: Directly deploys to Blockhost Cloud (`blockhost.toml`) with automated Let's Encrypt SSL via Caddy.
- 💻 **Terminal Pairing**: Pull and refine any Studio project locally using Blockhost CLI (`bh pull` and `bh dev`).

---

## 🏗️ Architecture

```
                          ┌──────────────────────────────┐
                          │   BLOCKHOST STUDIO WEB UI    │
                          │     (Xania + Alpine.js)      │
                          └──────────────┬───────────────┘
                                         │ HTTP / WebSockets
                                         ▼
┌────────────────────────────────────────────────────────────────────────────┐
│                             FASTAPI BACKEND                                │
│                                                                            │
│  ┌──────────────────────┐ ┌──────────────────────┐ ┌─────────────────────┐ │
│  │   Auth & Security    │ │   Project & Sandbox  │ │    LLM Synthesizer  │ │
│  │ • Argon2 Password    │ │ • Docker Container   │ │ • Code Generation   │ │
│  │ • 6-Digit Email OTP  │ │   Manager (Port Pool)│ │ • AST Verification  │ │
│  │ • Shared JWT Secret  │ │ • Project Workspaces │ │ • Diff Applier      │ │
│  └──────────┬───────────┘ └──────────┬───────────┘ └──────────┬──────────┘ │
└─────────────┼────────────────────────┼────────────────────────┼────────────┘
              │                        │                        │
              ▼                        ▼                        ▼
    ┌──────────────────┐     ┌──────────────────┐     ┌──────────────────┐
    │  SHARED USERS DB │     │  DOCKER SANDBOX  │     │  BLOCKHOST PAAS  │
    │  PostgreSQL/EC2  │     │ trivia-sandbox   │     │  Caddy + Docker  │
    │  (Blockhost DB)  │     │ :latest          │     │  us-east-1       │
    └──────────────────┘     └──────────────────┘     └──────────────────┘
```

---

## 🔐 Unified Authentication & Email Verification

Blockhost Studio uses the unified identity schema shared with **Blockhost Cloud** and **Blockhost CLI (`bh`)**:

1. **User Schema**: Matches Blockhost's `users` table (`id`, `email`, `auth_hash`, `nickname`, `email_verified_at`, `email_verification_otp_hash`, `blockcoin_balance`).
2. **Password Security**: Uses Argon2id via `pwdlib` with transparent backwards compatibility for existing bcrypt hashes.
3. **6-Digit Email OTP Verification**:
   - New user registrations receive a 6-digit verification code via Gmail SMTP.
   - Accounts require verification before full access is granted.
   - Frontend includes an interactive 2-step registration and login modal with code resend options.
4. **Shared JWT**: Blockhost Studio, Cloud, and CLI verify JWTs signed with `JWT_SECRET_KEY` using HMAC-SHA256 / RS256 JWKS (`sub: user_id`).

---

## 🚀 Quick Start

### 1. Prerequisites
- Python 3.12+
- Docker Engine (for running sandboxes)
- Gmail SMTP credentials (or dev console fallback)

### 2. Setup Environment
```bash
cd blockhost-studio
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

Configure `.env`:
```env
# Database & Auth
DATABASE_URL=sqlite+aiosqlite:///./trivia.db
# For production PostgreSQL:
# DATABASE_URL=postgresql+asyncpg://postgres:password@your-ec2-ip:5432/blockhost
JWT_SECRET=yoursecretkeyyoursecretkeyyoursecretkeyyoursecretkey

# LLM Inference
OPENAI_API_KEY=sk-...
LLM_MODEL=gpt-4o

# SMTP Email Verification
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=your_email@gmail.com
SMTP_PASSWORD=your_app_password
SMTP_FROM_EMAIL=your_email@gmail.com

# Docker Sandboxing
USE_DOCKER_SANDBOX=True
DOCKER_SANDBOX_IMAGE=trivia-sandbox:latest
```

### 3. Build Sandbox Docker Image
```bash
docker build -t trivia-sandbox:latest -f sandbox.Dockerfile .
```

### 4. Run Server
```bash
uvicorn backend.trivia.main:app --host 0.0.0.0 --port 8000 --reload
```

Access the dashboard at `http://localhost:8000`.

---

## 📡 API Reference

### Authentication Endpoints (`/api/auth`)
| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `POST` | `/api/auth/register` | Create a new user account; issues 6-digit verification email. |
| `POST` | `/api/auth/verify-email` | Validate 6-digit OTP code and activate account. Returns JWT bearer token. |
| `POST` | `/api/auth/resend-verification` | Request a fresh 6-digit verification code. |
| `POST` | `/api/auth/login` | Authenticate with email and password. Returns 403 `verification_required` if unverified. |
| `GET` | `/api/auth/me` | Retrieve authenticated user profile, credits, and verification status. |
| `POST` | `/api/auth/logout` | Client sign-out endpoint. |

### Project & Deployment Endpoints (`/api/projects`)
| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/api/projects/` | List all projects belonging to the authenticated user. |
| `POST` | `/api/projects/` | Create a new empty project workspace. |
| `GET` | `/api/projects/{id}` | Get workspace files, sandbox port, and status. |
| `POST` | `/api/projects/{id}/chat` | Send a prompt to the AI agent to edit or build the app. |
| `POST` | `/api/projects/{id}/deploy` | Deploy workspace directly to Blockhost Cloud PaaS. |
| `POST` | `/api/projects/{id}/sync` | Sync local bundle uploaded from Blockhost CLI (`bh deploy`). |

---

## 📄 License

Proprietary © Seems Engineering. All rights reserved.
