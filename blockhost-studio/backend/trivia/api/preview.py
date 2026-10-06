from __future__ import annotations

import asyncio
import logging
import uuid

import httpx
import websockets
from fastapi import APIRouter, HTTPException, Request, Response, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse
from sqlalchemy import select

from backend.trivia.config import settings
from backend.trivia.db.models import Project
from backend.trivia.db.session import AsyncSessionLocal
from backend.trivia.sandbox.manager import sandbox_manager
from backend.trivia.services.preview_tokens import (
    create_preview_token,
    preview_cookie_name,
    verify_preview_token,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/preview", tags=["preview"])


def _preview_cookie_params() -> dict:
    """SameSite=None + Secure so the cookie survives the cross-site iframe.

    Chrome/Firefox treat 127.0.0.1/localhost as trustworthy origins, so Secure
    cookies work over http there in dev; production runs behind https.
    """
    return {
        "httponly": True,
        "secure": True,
        "samesite": "none",
        "max_age": settings.PREVIEW_COOKIE_MAX_AGE_SECONDS,
    }


def _cookie_value_for(project_id: uuid.UUID) -> str:
    # Re-mint a cookie-lifetime token bound to this project (the ?pt= bootstrap
    # token itself is too short-lived to store).
    return create_preview_token(
        project_id, user_id=uuid.UUID(int=0), ttl_seconds=settings.PREVIEW_COOKIE_MAX_AGE_SECONDS
    )


def _stamp_preview_cookie(response: Response, project_id: uuid.UUID) -> None:
    response.set_cookie(
        preview_cookie_name(project_id),
        _cookie_value_for(project_id),
        path=f"/preview/{project_id}",
        **_preview_cookie_params(),
    )


def _presented_preview_token(request_or_websocket, project_id: uuid.UUID) -> str | None:
    """Token from the ?pt= query, else the preview cookie, else None."""
    pt = request_or_websocket.query_params.get("pt")
    if pt and verify_preview_token(pt, project_id):
        return pt
    cookie_header = request_or_websocket.headers.get("cookie", "")
    wanted = preview_cookie_name(project_id)
    for part in cookie_header.split(";"):
        name, _, value = part.strip().partition("=")
        if name == wanted and value and verify_preview_token(value, project_id):
            return value
    return None


def _preview_interceptor_script(prefix: str) -> str:
    """
    Injected into sandboxed HTML so absolute URLs (fetch/XHR/history/<a>)
    stay under /preview/{id}/ instead of escaping to the Studio host root.
    Also posts navigation events to the parent editor address bar.
    """
    # prefix is a trusted path we generate ourselves (UUID project id).
    return f"""
<base href="{prefix}/">
<script>
(function () {{
  const PREFIX = {prefix!r};

  function shouldRewrite(pathname) {{
    if (!pathname || typeof pathname !== 'string') return false;
    if (pathname.startsWith(PREFIX + '/') || pathname === PREFIX) return false;
    // Never rewrite Studio host control APIs from the parent app.
    if (pathname.startsWith('/api/projects') || pathname.startsWith('/api/auth')) return false;
    return pathname.startsWith('/');
  }}

  function rewriteUrl(input) {{
    try {{
      if (input == null) return input;
      const raw = typeof input === 'string' ? input : (input.url || String(input));
      const u = new URL(raw, window.location.href);
      if (u.origin !== window.location.origin) return raw;
      if (!shouldRewrite(u.pathname)) return raw;
      u.pathname = PREFIX + u.pathname;
      return u.pathname + u.search + u.hash;
    }} catch (e) {{
      return input;
    }}
  }}

  function notifyParent() {{
    try {{
      const path = window.location.pathname + window.location.search + window.location.hash;
      // Strip the preview prefix so the address bar shows the app-relative path.
      let appPath = path;
      if (appPath === PREFIX || appPath === PREFIX + '/') {{
        appPath = '/';
      }} else if (appPath.startsWith(PREFIX + '/')) {{
        appPath = appPath.slice(PREFIX.length) || '/';
      }}
      parent.postMessage({{
        type: 'trivia-preview-nav',
        projectId: PREFIX.split('/').pop(),
        path: appPath,
        fullPath: path
      }}, '*');
    }} catch (e) {{}}
  }}

  // fetch
  const origFetch = window.fetch.bind(window);
  window.fetch = function (input, init) {{
    if (typeof input === 'string') {{
      input = rewriteUrl(input);
    }} else if (input && typeof Request !== 'undefined' && input instanceof Request) {{
      const rewritten = rewriteUrl(input.url);
      if (rewritten !== input.url) {{
        input = new Request(rewritten, input);
      }}
    }}
    return origFetch(input, init);
  }};

  // XHR
  const origOpen = XMLHttpRequest.prototype.open;
  XMLHttpRequest.prototype.open = function (method, url) {{
    const args = Array.prototype.slice.call(arguments, 2);
    return origOpen.apply(this, [method, rewriteUrl(url)].concat(args));
  }};

  // History API (React Router / client navigations)
  const origPush = history.pushState.bind(history);
  const origReplace = history.replaceState.bind(history);
  history.pushState = function (state, title, url) {{
    if (url != null) url = rewriteUrl(String(url));
    const ret = origPush(state, title, url);
    notifyParent();
    return ret;
  }};
  history.replaceState = function (state, title, url) {{
    if (url != null) url = rewriteUrl(String(url));
    const ret = origReplace(state, title, url);
    notifyParent();
    return ret;
  }};
  window.addEventListener('popstate', notifyParent);
  window.addEventListener('hashchange', notifyParent);

  // Absolute <a href="/..."> ignores <base>; rewrite on click.
  document.addEventListener('click', function (e) {{
    const a = e.target && e.target.closest ? e.target.closest('a') : null;
    if (!a) return;
    const href = a.getAttribute('href');
    if (!href || href.startsWith('#') || href.startsWith('mailto:') || href.startsWith('tel:')) return;
    if (/^https?:/i.test(href) || href.startsWith('//')) return;
    if (!shouldRewrite(href.split('?')[0].split('#')[0])) return;
    e.preventDefault();
    const next = rewriteUrl(href);
    if (a.target === '_blank') {{
      window.open(next, '_blank');
    }} else {{
      window.location.href = next;
    }}
  }}, true);

  // WebSocket → preview WS proxy
  const OrigWS = window.WebSocket;
  if (OrigWS) {{
    const PatchedWS = function (url, protocols) {{
      try {{
        const parsed = new URL(url, window.location.href);
        if (parsed.pathname === '/ws' || parsed.pathname.endsWith('/ws')) {{
          const proto = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
          url = proto + '//' + window.location.host + PREFIX + '/ws';
        }}
      }} catch (e) {{}}
      return protocols !== undefined ? new OrigWS(url, protocols) : new OrigWS(url);
    }};
    PatchedWS.prototype = OrigWS.prototype;
    PatchedWS.OPEN = OrigWS.OPEN;
    PatchedWS.CONNECTING = OrigWS.CONNECTING;
    PatchedWS.CLOSING = OrigWS.CLOSING;
    PatchedWS.CLOSED = OrigWS.CLOSED;
    Object.assign(PatchedWS, OrigWS);
    window.WebSocket = PatchedWS;
  }}

  if (document.readyState === 'loading') {{
    document.addEventListener('DOMContentLoaded', notifyParent);
  }} else {{
    notifyParent();
  }}
}})();
</script>
"""


async def _get_sandbox_port(project_id: uuid.UUID) -> int:
    async with AsyncSessionLocal() as db:
        res = await db.execute(select(Project).where(Project.id == project_id))
        project = res.scalar_one_or_none()
        if not project:
            raise HTTPException(status_code=404, detail="Project not found")

        # Check if sandbox is running; if not, restart it
        port = project.sandbox_port
        mapped_port = sandbox_manager._get_docker_mapped_port(
            sandbox_manager._get_container_name(str(project_id))
        )
        if mapped_port and mapped_port != port:
            port = mapped_port
            project.sandbox_port = mapped_port
            await db.commit()

        if not port or not sandbox_manager.is_sandbox_running(str(project_id), project.sandbox_pid):
            from backend.trivia.services.runtime_limits import (
                sandbox_single_flight,
                sandbox_start_slot,
            )

            with sandbox_single_flight(str(project_id)) as acquired:
                if not acquired:
                    # Another request is already starting this sandbox.
                    raise HTTPException(status_code=503, detail="Sandbox starting up")
                with sandbox_start_slot() as slot:
                    if not slot:
                        raise HTTPException(
                            status_code=503,
                            detail="Sandbox capacity reached, try again shortly",
                        )
                    try:
                        new_port, pid = sandbox_manager.start_sandbox(str(project_id))
                        project.sandbox_port = new_port
                        project.sandbox_pid = pid
                        project.status = "running"
                        await db.commit()
                        port = new_port
                    except HTTPException:
                        raise
                    except Exception as e:
                        logger.error("Failed to start sandbox for project %s: %s", project_id, e)
                        raise HTTPException(status_code=503, detail=f"Sandbox starting up: {e}")

        return port


@router.websocket("/{project_id}/ws")
@router.websocket("/{project_id}")
@router.websocket("/{project_id}/")
async def proxy_websocket(websocket: WebSocket, project_id: uuid.UUID):
    if not _presented_preview_token(websocket, project_id):
        await websocket.accept()
        await websocket.close(code=4401)
        return
    await websocket.accept()
    try:
        port = await _get_sandbox_port(project_id)
    except Exception as e:
        logger.warning("Could not obtain port for websocket proxy %s: %s", project_id, e)
        await websocket.close()
        return

    # Try Vite HMR endpoint or fallback to /ws
    sandbox_ws_url = f"ws://127.0.0.1:{port}/preview/{project_id}/"

    try:
        async with websockets.connect(sandbox_ws_url) as sandbox_ws:
            async def forward_client_to_sandbox():
                try:
                    while True:
                        msg = await websocket.receive_text()
                        await sandbox_ws.send(msg)
                except (WebSocketDisconnect, websockets.ConnectionClosed):
                    pass

            async def forward_sandbox_to_client():
                try:
                    while True:
                        msg = await sandbox_ws.recv()
                        await websocket.send_text(msg)
                except (WebSocketDisconnect, websockets.ConnectionClosed):
                    pass

            done, pending = await asyncio.wait(
                [
                    asyncio.create_task(forward_client_to_sandbox()),
                    asyncio.create_task(forward_sandbox_to_client()),
                ],
                return_when=asyncio.FIRST_COMPLETED,
            )
            for task in pending:
                task.cancel()
    except Exception as e:
        logger.debug("WebSocket proxy disconnected for %s: %s", project_id, e)
        try:
            await websocket.close()
        except Exception:
            pass


@router.api_route("/{project_id}", methods=["GET", "POST", "PUT", "DELETE", "PATCH", "HEAD", "OPTIONS"])
@router.api_route("/{project_id}/", methods=["GET", "POST", "PUT", "DELETE", "PATCH", "HEAD", "OPTIONS"])
@router.api_route("/{project_id}/{path:path}", methods=["GET", "POST", "PUT", "DELETE", "PATCH", "HEAD", "OPTIONS"])
async def proxy_http(
    project_id: uuid.UUID,
    request: Request,
    path: str = "",
):
    presented = _presented_preview_token(request, project_id)
    if not presented:
        raise HTTPException(
            status_code=401,
            detail="Preview access requires a valid preview token or cookie",
        )
    # Bootstrap: the request authenticated via ?pt= — hand back a cookie so the
    # generated app's own subresource requests authenticate without a URL token.
    bootstrap = presented == request.query_params.get("pt")
    port = await _get_sandbox_port(project_id)
    prefix = f"/preview/{project_id}"
    clean_path = path.lstrip("/")
    
    # Vite development servers are configured with base /preview/{project_id}/
    target_url = f"http://127.0.0.1:{port}{prefix}/{clean_path}" if clean_path else f"http://127.0.0.1:{port}{prefix}/"
    if request.url.query:
        target_url = f"{target_url}?{request.url.query}"

    headers = dict(request.headers)
    headers.pop("host", None)
    headers.pop("content-length", None)
    # SECURITY: never forward the browser's cookie jar (or Authorization) into
    # the sandbox. Cookies ignore ports, so on same-host deployments the
    # dashboard's studio_token cookie would ride along to the generated app,
    # which could then log it and hijack the session. Preview auth only ever
    # needs the pv_* cookies minted by this app.
    raw_cookie = request.headers.get("cookie", "")
    headers.pop("cookie", None)
    headers.pop("authorization", None)
    pv_parts = [
        part.strip()
        for part in raw_cookie.split(";")
        if part.strip().split("=", 1)[0].lower().startswith("pv_")
    ]
    if pv_parts:
        headers["cookie"] = "; ".join(pv_parts)
    headers["x-forwarded-prefix"] = prefix
    headers["x-forwarded-host"] = request.headers.get("host", "")
    headers["x-forwarded-proto"] = request.url.scheme

    body = await request.body()

    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.request(
                method=request.method,
                url=target_url,
                headers=headers,
                content=body,
                follow_redirects=False,
            )

            # If 404 on Vite base URL (e.g. older Python backend listening at root /), try root fallback
            if resp.status_code == 404 and not clean_path.startswith(("@", "node_modules", "src")):
                fallback_url = f"http://127.0.0.1:{port}/{clean_path}"
                if request.url.query:
                    fallback_url = f"{fallback_url}?{request.url.query}"
                fallback_resp = await client.request(
                    method=request.method,
                    url=fallback_url,
                    headers=headers,
                    content=body,
                    follow_redirects=False,
                )
                if fallback_resp.status_code != 404:
                    resp = fallback_resp

            # Rewrite absolute redirect Location headers back under the preview prefix.
            filtered_headers = {}
            for k, v in resp.headers.items():
                if k.lower() in ("content-length", "content-encoding", "transfer-encoding"):
                    continue
                if k.lower() == "location":
                    try:
                        loc = httpx.URL(v)
                        if not loc.is_relative_url and loc.host in (None, "127.0.0.1", "localhost"):
                            v = f"{prefix}{loc.path}" + (f"?{loc.query}" if loc.query else "")
                        elif v.startswith("/") and not v.startswith(prefix):
                            v = prefix + v
                    except Exception:
                        if v.startswith("/") and not v.startswith(prefix):
                            v = prefix + v
                filtered_headers[k] = v

            content_type = resp.headers.get("content-type", "")
            if "text/html" in content_type and resp.content:
                html = resp.text
                import re
                # Safely rewrite static attribute URLs if not already prefixed
                html = re.sub(r'href="/(?!preview/)', f'href="{prefix}/', html)
                html = re.sub(r"href='/(?!preview/)", f"href='{prefix}/", html)
                html = re.sub(r'src="/(?!preview/)', f'src="{prefix}/', html)
                html = re.sub(r"src='/(?!preview/)", f"src='{prefix}/", html)
                html = re.sub(r'action="/(?!preview/)', f'action="{prefix}/', html)
                html = re.sub(r"action='/(?!preview/)", f"action='{prefix}/", html)

                interceptor = _preview_interceptor_script(prefix)
                if "</head>" in html:
                    html = html.replace("</head>", f"{interceptor}</head>", 1)
                else:
                    html = interceptor + html

                response = HTMLResponse(content=html, status_code=resp.status_code, headers=filtered_headers)
                if bootstrap:
                    _stamp_preview_cookie(response, project_id)
                return response

            response = Response(content=resp.content, status_code=resp.status_code, headers=filtered_headers)
            if bootstrap:
                _stamp_preview_cookie(response, project_id)
            return response
    except httpx.ConnectError:
        response = HTMLResponse(
            content="""
            <div style="font-family:sans-serif;text-align:center;padding:50px;color:#a1a1aa;background:#09090b;min-height:100vh;">
                <h3 style="color:#f43f5e;font-size:18px;margin-bottom:8px;">Sandbox Initializing</h3>
                <p style="font-size:13px;max-width:400px;margin:0 auto 16px;">The sandbox container is booting up. Please wait a moment...</p>
                <div style="width:24px;height:24px;border:2px solid #ec4899;border-top-color:transparent;border-radius:50%;margin:0 auto;animation:spin 1s linear infinite;"></div>
                <style>@keyframes spin { to { transform: rotate(360deg); } }</style>
                <script>setTimeout(() => window.location.reload(), 2500);</script>
            </div>
            """,
            status_code=503,
        )
        if bootstrap:
            _stamp_preview_cookie(response, project_id)
        return response
    except Exception as e:
        logger.error("Preview proxy error for project %s: %s", project_id, e)
        raise HTTPException(status_code=502, detail=f"Proxy error: {e}")
