#!/usr/bin/env python3
"""
Figma AI Copilot — Real Antigravity CLI Bridge Daemon
Port: 9444 (outside figma-console-mcp's 9223-9232 range to prevent any collision)
Connects the Figma plugin directly to the local `agy` CLI with ZERO API keys.
"""
import base64
import glob
import io
import ipaddress
import json
import mimetypes
import os
import re
import shlex
import shutil
import socket
import subprocess
import tempfile
import threading
import time
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

try:
    from PIL import Image as PILImage
    HAS_PIL = True
except Exception:
    PILImage = None
    HAS_PIL = False

HTTP_PORT = 9444
AGY_BIN = os.path.expanduser("~/.local/bin/agy")
_EXTRA_PATH_PARTS = [
    os.path.expanduser("~/.local/bin"),
    os.path.expanduser("~/.gemini/antigravity/bin"),
]
if os.name != "nt":
    _EXTRA_PATH_PARTS.extend(["/opt/homebrew/bin", "/usr/local/bin", "/usr/bin", "/bin"])
EXTRA_PATH = os.pathsep.join(_EXTRA_PATH_PARTS)
TMP_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".bridge-tmp")
os.makedirs(TMP_DIR, exist_ok=True)
_SUBPROCESS_KWARGS = {"creationflags": getattr(subprocess, "CREATE_NO_WINDOW", 0)} if os.name == "nt" else {}

def _build_cli_env():
    env = os.environ.copy()
    cur = env.get("PATH", "")
    env["PATH"] = EXTRA_PATH + (os.pathsep + cur if cur else "")
    return env

def find_cli(name):
    cur = os.environ.get("PATH", "")
    env_path = EXTRA_PATH + (os.pathsep + cur if cur else "")
    return shutil.which(name, path=env_path)

CURSOR_CLI_PROBE_CACHE = {}

def find_cursor_cli():
    """Return Cursor Agent CLI path only if verified (avoid matching unrelated `agent` binaries like Grok CLI)."""
    direct = find_cli("cursor-agent")
    if direct:
        return direct
    agent_bin = find_cli("agent")
    if not agent_bin:
        return None
    try:
        real = os.path.realpath(agent_bin)
        real_l = real.lower()
        if "grok" in real_l:
            return None
        cache_key = (agent_bin, real, os.path.getmtime(real) if os.path.exists(real) else 0)
        if cache_key in CURSOR_CLI_PROBE_CACHE:
            return agent_bin if CURSOR_CLI_PROBE_CACHE[cache_key] else None
        env = _build_cli_env()
        p = subprocess.run([agent_bin, "--version"], capture_output=True, text=True, timeout=3, env=env, **_SUBPROCESS_KWARGS)
        ver = (p.stdout + "\n" + p.stderr).lower()
        is_cursor = ("cursor" in ver or "cursor" in real_l) and "grok" not in ver
        CURSOR_CLI_PROBE_CACHE[cache_key] = is_cursor
        return agent_bin if is_cursor else None
    except Exception:
        return None

def detect_providers():
    agy_path = find_cli("agy") or (AGY_BIN if os.path.exists(AGY_BIN) else None)
    claude_path = find_cli("claude")
    cursor_path = find_cursor_cli()
    codex_path = find_cli("codex")
    gemini_path = find_cli("gemini")
    ollama_path = find_cli("ollama")
    return [
        {"id": "antigravity", "name": "Antigravity CLI", "bin": "agy", "available": bool(agy_path), "path": agy_path},
        {"id": "claude", "name": "Claude Code CLI", "bin": "claude", "available": bool(claude_path), "path": claude_path},
        {"id": "cursor", "name": "Cursor Agent CLI", "bin": "cursor-agent", "available": bool(cursor_path), "path": cursor_path},
        {"id": "codex", "name": "OpenAI Codex CLI", "bin": "codex", "available": bool(codex_path), "path": codex_path},
        {"id": "gemini", "name": "Gemini CLI", "bin": "gemini", "available": bool(gemini_path), "path": gemini_path},
        {"id": "ollama", "name": "Ollama (Local)", "bin": "ollama", "available": bool(ollama_path), "path": ollama_path},
        {"id": "custom", "name": "Custom CLI", "bin": "custom", "available": True, "path": None},
    ]

CACHED_SKILLS = None

def _parse_skill_meta(file_path, fallback_id, source):
    name = fallback_id
    desc = ""
    try:
        with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
            head = f.read(1600)
        m = re.match(r"^---\s*\n([\s\S]*?)\n---", head)
        if m:
            fm = m.group(1)
            nm = re.search(r"^name:\s*(.+)$", fm, re.MULTILINE)
            dm = re.search(r"^description:\s*(.+)$", fm, re.MULTILINE)
            if nm:
                name = nm.group(1).strip().strip('"').strip("'")
            if dm:
                desc = dm.group(1).strip().strip('"').strip("'")
    except Exception:
        pass
    return {"id": fallback_id, "name": name, "description": desc[:140], "source": source, "path": file_path}

def list_installed_skills(force=False):
    global CACHED_SKILLS
    if CACHED_SKILLS is not None and not force:
        return CACHED_SKILLS
    skills = []
    seen = set()
    sources = [
        (os.path.expanduser("~/.gemini/config/skills/*/SKILL.md"), "agy", True),
        (os.path.expanduser("~/.gemini/config/plugins/*/skills/*/SKILL.md"), "plugin", True),
        (os.path.expanduser("~/.gemini/antigravity/builtin/skills/*/SKILL.md"), "builtin", True),
        (os.path.expanduser("~/.agents/skills/*/SKILL.md"), "agent", True),
        (os.path.expanduser("~/.claude/skills/*/SKILL.md"), "claude", True),
        (os.path.expanduser("~/.claude/commands/*.md"), "claude", False),
        (os.path.expanduser("~/.cursor/skills/*/SKILL.md"), "cursor", True),
    ]
    for pattern, src, is_dir in sources:
        for p in sorted(glob.glob(pattern)):
            sid = os.path.basename(os.path.dirname(p)) if is_dir else os.path.splitext(os.path.basename(p))[0]
            if sid in seen:
                continue
            seen.add(sid)
            skills.append(_parse_skill_meta(p, sid, src))
    skills.sort(key=lambda s: s["name"].lower())
    CACHED_SKILLS = skills
    return skills

JOBS = {}
JOB_PROCS = {}
JOB_COUNTER = 0
JOB_LOCK = threading.Lock()
CONVERSATION_ID = None
CACHED_MODELS = None

SYSTEM_INSTRUCTIONS = """You are Figma AI Copilot running inside the user's Figma Desktop plugin.
Your job is to directly modify or create Figma designs by outputting executable Figma Plugin API JavaScript.

IMPORTANT RULES:
1. Do NOT call any MCP tools or shell commands (except `read_file` ONLY if an attached reference image path is provided below).
2. If the user is asking to create, edit, style, or organize something in Figma:
   - Respond with a brief, clear explanation (1-2 sentences). Match the language of the user prompt (English by default, or Persian if the user prompt is in Persian).
   - Output exactly ONE ```javascript ... ``` code block containing the Figma Plugin API code to execute.
3. If the user's message is purely conversational (e.g., greeting, thanks, feedback, or a general question not requesting a canvas change):
   - Reply briefly and naturally without any ```javascript ``` code block. Do NOT output a dummy code block. Match user's language.
4. The JavaScript code runs inside `async function(figma, selection)` where:
   - `figma` is the global Figma Plugin API object.
   - `selection` is `figma.currentPage.selection` (array of currently selected SceneNodes).
   - `documentAccess` is `dynamic-page`: ALWAYS use `await figma.getNodeByIdAsync(id)` instead of `figma.getNodeById(id)`.
5. CRITICAL Figma Plugin API rules:
   - Colors are 0-1 floats: `{ r: 0.05, g: 0.6, b: 1 }`, NEVER 0-255, and NO `a` key inside `color` (put `opacity` on the paint object).
   - Fills/strokes are read-only arrays: clone/assign a new array (`node.fills = [{ type: 'SOLID', color: {...} }]`).
   - Before modifying ANY text node's `characters`, ALWAYS load its font first:
     ```js
     if (node.fontName === figma.mixed) {
       const fonts = node.getRangeAllFontNames(0, node.characters.length);
       for (const f of fonts) await figma.loadFontAsync(f);
     } else {
       await figma.loadFontAsync(node.fontName);
     }
     ```
   - For Auto Layout: set `layoutMode` BEFORE setting `layoutSizingHorizontal`/`layoutSizingVertical`. Only set `'FILL'` on children AFTER appending them to an auto-layout parent.
   - Always `await` every async call. Do NOT call `figma.closePlugin()` or `figma.notify()`.
   - End the script with `return "Short summary of the result";`

6. BUILT-IN PIXEL-PERFECT IMAGE/CODE-TO-DESIGN SKILL:
   - NEVER paste a flat screenshot of the whole UI, screen, or mockup as a single image. Always construct every container, phone bezel, header, tab pill, button, card, badge, and text layer as **native editable Figma nodes & Auto Layout**.
   - ONLY use `IMAGE` fills (`scaleMode: 'FILL'`) for genuine **photographic or illustrative sub-assets** inside the UI (such as event posters, card thumbnails, product photos, user avatars, or 3D artwork) via `await figma.createImageAsync('/abs/path/to/image.jpg')`, `await figma.createImageAsync('https://...')`, or `figma.createImage(figma.base64Decode(b64))` cached in `figma.root.setPluginData('project_assets', ...)`. (The plugin automatically proxies local paths & external URLs through `http://localhost:9444/image`, so no `allowedDomains` edits are needed.)
   - Never simplify, omit details, or produce generic wireframes when reconstructing a reference screenshot, UI, or codebase. Match exact hex colors, typography weights, corner radii, drop shadows, spacing, and z-order to the pixel.
   - REAL VECTOR ICONS: Use `figma.createNodeFromSvg(svgString)` for crisp icons, logos, and social marks instead of fallback text/emoji.
   - OVERLAPS & Z-ORDER: For overlapping elements (floating badges, tilted mockups, overlapping avatars), use a `layoutMode = 'NONE'` wrapper frame with explicit x/y coordinates and append top-most layers last.
   - PERSIAN / RTL: For Persian UIs, load open-source Persian fonts (`Estedad` or `Vazirmatn`), set `textAlignHorizontal = 'RIGHT'` (or `'CENTER'` for centered headings), and preserve right-to-left horizontal order.
   - PLACEMENT: Always place newly generated screens inside a clearly named `figma.createSection()` in empty canvas space below/away from existing nodes, then call `figma.viewport.scrollAndZoomIntoView([section])`.
"""


CACHED_MODELS_TS = 0
MODELS_TTL_SECONDS = 300
MODELS_REFRESHING = False

def _refresh_agy_models_sync():
    global CACHED_MODELS, CACHED_MODELS_TS, MODELS_REFRESHING
    try:
        env = _build_cli_env()
        bin_path = find_cli("agy") or AGY_BIN
        p = subprocess.run([bin_path, "models"], capture_output=True, text=True, timeout=25, env=env, **_SUBPROCESS_KWARGS)
        models = []
        for line in p.stdout.splitlines():
            clean = re.sub(r"\x1b\[[0-9;]*[a-zA-Z]|\r", "", line).strip()
            if not clean or "Fetching" in clean:
                continue
            m = re.match(r"^([a-zA-Z0-9._-]+)\s+(.+)$", clean)
            if m:
                models.append({"id": m.group(1), "label": m.group(2).strip()})
        if models:
            CACHED_MODELS = models
            CACHED_MODELS_TS = time.time()
        return models or CACHED_MODELS or []
    except Exception:
        return CACHED_MODELS or []
    finally:
        MODELS_REFRESHING = False

def parse_agy_models(force_refresh=False):
    global MODELS_REFRESHING
    now = time.time()
    if CACHED_MODELS is not None and not force_refresh:
        if (now - CACHED_MODELS_TS) >= MODELS_TTL_SECONDS and not MODELS_REFRESHING:
            MODELS_REFRESHING = True
            threading.Thread(target=_refresh_agy_models_sync, daemon=True).start()
        return CACHED_MODELS
    return _refresh_agy_models_sync()


def parse_cursor_models():
    bin_path = find_cursor_cli()
    if not bin_path:
        return []
    try:
        env = _build_cli_env()
        p = subprocess.run([bin_path, "models"], capture_output=True, text=True, timeout=10, env=env, **_SUBPROCESS_KWARGS)
        combined_out = p.stdout + "\n" + p.stderr
        if "not authenticated" in combined_out.lower() or "not logged in" in combined_out.lower():
            return []
        models = []
        for line in combined_out.splitlines():
            clean = re.sub(r"\x1b\[[0-9;]*[a-zA-Z]|\r", "", line).strip()
            m = re.match(r"^[*-]\s+([a-zA-Z0-9._-]+)(?:\s+\(([^)]+)\))?", clean)
            if m:
                mid = m.group(1)
                note = m.group(2)
                lbl = f"{mid} (Cursor)" + (f" · {note}" if note and note != "default" else "")
                models.append({"id": mid, "label": lbl, "provider": "cursor"})
        return models
    except Exception:
        return []

_CLAUDE_VER_CACHE = {"key": None, "versions": {}}

def _detect_claude_versions(bin_path):
    """Extract latest exact major.minor per Claude model family from the installed CLI binary (cached by mtime/size)."""
    try:
        real_p = os.path.realpath(bin_path)
        st = os.stat(real_p)
        key = (real_p, st.st_mtime, st.st_size)
        if _CLAUDE_VER_CACHE["key"] == key:
            return _CLAUDE_VER_CACHE["versions"]
        import mmap
        versions = {}
        with open(real_p, "rb") as f:
            with mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as mm:
                for m in re.finditer(rb"claude-([a-z]+)-(\d{1,2})-(\d{1,2})(?![0-9])", mm):
                    fam = m.group(1).decode("ascii")
                    ver = (int(m.group(2)), int(m.group(3)))
                    if fam not in versions or ver > versions[fam]:
                        versions[fam] = ver
        _CLAUDE_VER_CACHE["key"] = key
        _CLAUDE_VER_CACHE["versions"] = versions
        return versions
    except Exception:
        return {}


def _load_claude_catalog_models(catalog_dir=None):
    """Read Claude Code's own live synced model catalog (~/.claude/cache/model-catalog/*.json)."""
    cdir = catalog_dir or os.path.expanduser("~/.claude/cache/model-catalog")
    if not os.path.isdir(cdir):
        return []
    candidates = []
    try:
        for fn in os.listdir(cdir):
            if not fn.endswith(".json") or fn.endswith(".badges.json") or fn.endswith(".headless-failed.json"):
                continue
            fp = os.path.join(cdir, fn)
            try:
                with open(fp, "r", encoding="utf-8") as f:
                    data = json.load(f)
                models = ((data.get("catalog") or {}).get("config") or {}).get("models")
                if isinstance(models, list) and models:
                    fetched = data.get("fetchedAt") or int(os.path.getmtime(fp) * 1000)
                    candidates.append((fetched, fp, models))
            except Exception:
                continue
    except Exception:
        return []
    if not candidates:
        return []
    candidates.sort(key=lambda x: x[0], reverse=True)
    raw_models = candidates[0][2]

    out = []
    seen = set()
    for m in raw_models:
        if not isinstance(m, dict) or m.get("disabled"):
            continue
        if m.get("section") != "main":
            continue
        mid = (m.get("id") or "").strip()
        if not mid or mid in seen:
            continue
        seen.add(mid)
        raw_name = (m.get("name") or mid).strip()
        pretty = raw_name if raw_name.lower().startswith("claude") else f"Claude {raw_name}"
        pretty = f"{pretty} (CLI)"

        # Extract exact effort IDs and human display names (e.g. xhigh -> Extra)
        effort_pairs = []
        eff_opts = (m.get("thinking") or {}).get("effort_options") or []
        for opt in eff_opts:
            if isinstance(opt, dict) and opt.get("id"):
                eid = str(opt["id"]).strip().lower()
                ename = str(opt.get("name") or eid.capitalize()).strip()
                effort_pairs.append((eid, ename))
        if not effort_pairs:
            rt_effs = (m.get("runtime") or {}).get("effort_levels") or ["low", "medium", "high", "xhigh", "max"]
            for eid in rt_effs:
                el = str(eid).strip().lower()
                ename = "Extra" if el == "xhigh" else el.capitalize()
                effort_pairs.append((el, ename))

        for eid, ename in effort_pairs:
            out.append({
                "id": f"{mid}::{eid}",
                "label": f"{pretty} ({ename})",
                "provider": "claude",
                "is_new": True,
            })
    return out


def parse_claude_models():
    bin_path = find_cli("claude")
    if not bin_path:
        return []

    # 1. Primary source: Claude Code's live server-synced model catalog cache
    catalog_models = _load_claude_catalog_models()
    if catalog_models:
        return catalog_models

    # 2. Fallback: parse --help + installed binary strings when catalog cache is not yet present
    efforts = [("low", "Low"), ("medium", "Medium"), ("high", "High"), ("xhigh", "Extra"), ("max", "Max")]
    aliases = ["opus", "sonnet", "haiku"]
    try:
        env = _build_cli_env()
        p = subprocess.run([bin_path, "--help"], capture_output=True, text=True, timeout=6, env=env, **_SUBPROCESS_KWARGS)
        help_txt = p.stdout + "\n" + p.stderr
        em = re.search(r"--effort\s+<[^>]+>[\s\S]{0,160}?\(([a-zA-Z0-9_,\s-]+)\)", help_txt)
        if em:
            parsed = []
            for x in em.group(1).split(","):
                xl = x.strip().lower()
                if xl:
                    parsed.append((xl, "Extra" if xl == "xhigh" else xl.capitalize()))
            if parsed:
                efforts = parsed
        mm = re.search(r"--model\s+<[^>]+>[\s\S]{0,220}?\(e\.g\.\s*([^)]+)\)", help_txt)
        if mm:
            found_aliases = re.findall(r"'([a-zA-Z0-9._-]+)'", mm.group(1))
            for a in found_aliases:
                if a not in aliases:
                    aliases.insert(0, a)
    except Exception:
        pass
    try:
        sp = os.path.expanduser("~/.claude/settings.json")
        if os.path.exists(sp):
            with open(sp, "r", encoding="utf-8") as f:
                cfg = json.load(f)
            m_cfg = cfg.get("model")
            if isinstance(m_cfg, str) and m_cfg and m_cfg not in aliases:
                aliases.append(m_cfg)
    except Exception:
        pass

    ver_map = _detect_claude_versions(bin_path)
    out = []
    for a in aliases:
        a_low = a.lower()
        if not a_low.startswith("claude"):
            ver = ver_map.get(a_low)
            ver_str = f" {ver[0]}.{ver[1]}" if ver else ""
            pretty = f"Claude {a.capitalize()}{ver_str} (CLI)"
        else:
            pretty = f"{a} (CLI)"
        for eid, ename in efforts:
            out.append({"id": f"{a}::{eid}", "label": f"{pretty} ({ename})", "provider": "claude"})
    return out

def _load_codex_catalog_models(codex_dir=None):
    """Read OpenAI Codex CLI's live synced model cache (~/.codex/models_cache.json) and config.toml."""
    cdir = codex_dir or os.path.expanduser("~/.codex")
    out = []
    seen = set()

    # 1. Primary source: ~/.codex/models_cache.json (synced by Codex CLI from OpenAI servers)
    cache_path = os.path.join(cdir, "models_cache.json")
    if os.path.isfile(cache_path):
        try:
            with open(cache_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            models = data.get("models") if isinstance(data, dict) else (data if isinstance(data, list) else [])
            for m in models or []:
                if not isinstance(m, dict):
                    continue
                vis = str(m.get("visibility") or "list").lower()
                if vis in ("hide", "hidden", "none", "deprecated"):
                    continue
                slug = str(m.get("slug") or m.get("id") or "").strip()
                if not slug or slug in seen:
                    continue
                seen.add(slug)
                disp = str(m.get("display_name") or m.get("name") or slug).strip()
                pretty = f"{disp} (Codex)"
                raw_effs = m.get("supported_reasoning_levels") or m.get("reasoning_efforts") or []
                eff_pairs = []
                for ef in raw_effs:
                    eid = str(ef.get("effort") if isinstance(ef, dict) else ef).strip().lower()
                    if eid and eid not in ("none", "minimal"):
                        ename = "Extra" if eid == "xhigh" else eid.capitalize()
                        if (eid, ename) not in eff_pairs:
                            eff_pairs.append((eid, ename))
                if eff_pairs:
                    for eid, ename in eff_pairs:
                        out.append({
                            "id": f"{slug}::{eid}",
                            "label": f"{pretty} ({ename})",
                            "provider": "codex",
                            "is_new": True,
                        })
                else:
                    out.append({"id": slug, "label": pretty, "provider": "codex", "is_new": True})
        except Exception:
            pass

    # 2. Also include user's configured default model from ~/.codex/config.toml if not already listed
    cfg_path = os.path.join(cdir, "config.toml")
    if os.path.isfile(cfg_path):
        try:
            with open(cfg_path, "r", encoding="utf-8", errors="ignore") as f:
                txt = f.read(16000)
            mm = re.search(r'^\s*model\s*=\s*"([^"]+)"', txt, re.MULTILINE)
            if mm:
                slug = mm.group(1).strip()
                if slug and slug not in seen:
                    seen.add(slug)
                    out.insert(0, {"id": slug, "label": f"{slug} (Codex)", "provider": "codex"})
        except Exception:
            pass

    return out


def parse_codex_models():
    bin_path = find_cli("codex")
    if not bin_path:
        return []
    catalog = _load_codex_catalog_models()
    if catalog:
        return catalog
    # Honest dynamic default when Codex is installed but hasn't synced models_cache.json yet
    return [{"id": "default", "label": "Codex Default (CLI)", "provider": "codex"}]


def parse_gemini_models():
    bin_path = find_cli("gemini")
    if not bin_path:
        return []
    out = []
    seen = set()
    # Read user's configured model from ~/.gemini/settings.json if present
    try:
        sp = os.path.expanduser("~/.gemini/settings.json")
        if os.path.isfile(sp):
            with open(sp, "r", encoding="utf-8") as f:
                cfg = json.load(f)
            m_val = (cfg.get("model") or {}).get("name") if isinstance(cfg.get("model"), dict) else cfg.get("model")
            if isinstance(m_val, str) and m_val.strip():
                mid = m_val.strip()
                seen.add(mid)
                out.append({"id": mid, "label": f"{mid} (Gemini CLI)", "provider": "gemini"})
    except Exception:
        pass
    if not out:
        out.append({"id": "default", "label": "Gemini CLI Default", "provider": "gemini"})
    return out


CACHED_OTHER_MODELS = {}
CACHED_OTHER_TS = 0

def get_models_for_provider(provider="all", force_refresh=False):
    global CACHED_OTHER_MODELS, CACHED_OTHER_TS
    p = (provider or "all").lower()
    now = time.time()

    if p in ("all", "auto"):
        combined = []
        if find_cli("agy") or os.path.exists(AGY_BIN):
            for m in parse_agy_models(force_refresh=force_refresh):
                combined.append({"id": m["id"], "label": m["label"], "provider": "antigravity"})

        if force_refresh or not CACHED_OTHER_MODELS or (now - CACHED_OTHER_TS) >= MODELS_TTL_SECONDS:
            claude_m = parse_claude_models()
            cursor_m = parse_cursor_models()
            codex_m = parse_codex_models()
            gemini_m = parse_gemini_models()
            ollama_m = get_models_for_provider("ollama", force_refresh=True) if find_cli("ollama") else []
            CACHED_OTHER_MODELS = {
                "claude": claude_m,
                "cursor": cursor_m,
                "codex": codex_m,
                "gemini": gemini_m,
                "ollama": ollama_m,
            }
            CACHED_OTHER_TS = now

        combined.extend(CACHED_OTHER_MODELS.get("claude", []))
        combined.extend(CACHED_OTHER_MODELS.get("codex", []))
        combined.extend(CACHED_OTHER_MODELS.get("cursor", []))
        combined.extend(CACHED_OTHER_MODELS.get("gemini", []))
        combined.extend(CACHED_OTHER_MODELS.get("ollama", []))
        return combined
    if p == "antigravity":
        return [{"id": m["id"], "label": m["label"], "provider": "antigravity"} for m in parse_agy_models(force_refresh=force_refresh)]
    if p == "claude":
        return parse_claude_models()
    if p == "cursor":
        return parse_cursor_models() or [{"id": "default", "label": "Cursor Default", "provider": "cursor"}]
    if p == "codex":
        return parse_codex_models()
    if p == "gemini":
        return parse_gemini_models()
    if p == "ollama":
        try:
            env = _build_cli_env()
            res = subprocess.run(["ollama", "list"], capture_output=True, text=True, timeout=5, env=env, **_SUBPROCESS_KWARGS)
            out = []
            for line in res.stdout.splitlines()[1:]:
                parts = line.split()
                if parts:
                    out.append({"id": parts[0], "label": parts[0]})
            if out:
                return out
        except Exception:
            pass
        return [{"id": "llama3.2", "label": "Llama 3.2 (Local)"}]
    return [{"id": "default", "label": "Default CLI Model"}]


def clean_reply_text(text):
    if not text:
        return ""
    s = text
    # Convert common HTML tags into clean plain/markdown formatting if an LLM emitted HTML wrappers
    s = re.sub(r"<\s*br\s*/?>", "\n", s, flags=re.IGNORECASE)
    s = re.sub(r"<\s*/\s*(?:p|div|li|ul|ol|h[1-6])\s*>", "\n", s, flags=re.IGNORECASE)
    s = re.sub(r"<\s*li[^>]*>", "\n• ", s, flags=re.IGNORECASE)
    s = re.sub(r"<\s*(?:b|strong)[^>]*>(.*?)<\s*/\s*(?:b|strong)\s*>", r"**\1**", s, flags=re.IGNORECASE | re.DOTALL)
    s = re.sub(r"<\s*code[^>]*>(.*?)<\s*/\s*code\s*>", r"`\1`", s, flags=re.IGNORECASE | re.DOTALL)
    s = re.sub(r"<[^>]+>", "", s)
    s = re.sub(r"\n{3,}", "\n\n", s)
    return s.strip()


def extract_code_and_message(raw_text):
    code_match = re.search(r"```(?:javascript|js)?\s*\n([\s\S]*?)```", raw_text)
    code = code_match.group(1).strip() if code_match else ""
    message = re.sub(r"```(?:javascript|js)?\s*\n[\s\S]*?```", "", raw_text)
    message = clean_reply_text(message)
    if not message:
        message = "Changes are ready and being applied to your Figma canvas." if code else ""
    return message, code


def format_design_tokens_prompt(design_tokens):
    if not isinstance(design_tokens, dict):
        return ""
    lines = []
    colors = design_tokens.get("colors") or []
    paint_styles = design_tokens.get("paintStyles") or []
    numbers = design_tokens.get("numbers") or []
    text_styles = design_tokens.get("textStyles") or []
    if colors:
        c_str = ", ".join(f"{c.get('name')}={c.get('hex')}" for c in colors[:30] if isinstance(c, dict) and c.get("name") and c.get("hex"))
        if c_str:
            lines.append(f"- Color Variables: {c_str}")
    if paint_styles:
        p_str = ", ".join(f"{p.get('name')}={p.get('hex')}" for p in paint_styles[:20] if isinstance(p, dict) and p.get("name") and p.get("hex"))
        if p_str:
            lines.append(f"- Paint Styles: {p_str}")
    if numbers:
        n_str = ", ".join(f"{n.get('name')}={n.get('value')}" for n in numbers[:24] if isinstance(n, dict) and n.get("name") is not None)
        if n_str:
            lines.append(f"- Spacing/Radius Variables: {n_str}")
    if text_styles:
        t_str = ", ".join(f"{t.get('name')} ({t.get('family')} {t.get('style')} {t.get('size')}px)" for t in text_styles[:16] if isinstance(t, dict) and t.get("name"))
        if t_str:
            lines.append(f"- Text Styles: {t_str}")
    if not lines:
        return ""
    return "\nFILE DESIGN SYSTEM TOKENS (prefer matching these exact colors, typography, and spacing):\n" + "\n".join(lines) + "\n"


def run_provider_job(job_id, prompt_text, selection, image_b64, image_mime, model_id, provider="antigravity", custom_cmd="", skills=None, images=None, design_tokens=None):
    global CONVERSATION_ID
    start_ts = time.time()

    try:
        # Support up to 5 images (images array takes precedence; falls back to legacy single image_b64)
        img_items = []
        if isinstance(images, list) and len(images) > 0:
            for it in images[:5]:
                if isinstance(it, dict) and it.get("base64"):
                    img_items.append({
                        "base64": it.get("base64"),
                        "mime": it.get("mime") or "image/png",
                        "name": it.get("name") or "reference.png"
                    })
        elif image_b64:
            img_items.append({"base64": image_b64, "mime": image_mime or "image/png", "name": "reference.png"})

        saved_img_paths = []
        for idx, it in enumerate(img_items):
            ext = "png"
            mime = it["mime"]
            if "jpeg" in mime or "jpg" in mime:
                ext = "jpg"
            elif "webp" in mime:
                ext = "webp"
            elif "svg" in mime:
                ext = "svg"
            img_path = os.path.join(TMP_DIR, f"ref_{job_id}_{idx + 1}.{ext}")
            try:
                with open(img_path, "wb") as f:
                    f.write(base64.b64decode(it["base64"]))
                saved_img_paths.append((img_path, it["name"]))
            except Exception:
                pass

        img_note = ""
        if saved_img_paths:
            lines_list = "\n".join([f"- {p} ({nm})" for p, nm in saved_img_paths])
            img_note = f"\n\nATTACHED REFERENCE IMAGE PATHS (use read_file to inspect them):\n{lines_list}\n"

        skills_note = ""
        loaded_skill_names = []
        if skills and isinstance(skills, list):
            all_skills = {s["id"]: s for s in list_installed_skills()}
            for s_item in skills[:3]:
                sid = s_item.get("id") if isinstance(s_item, dict) else str(s_item)
                s_meta = all_skills.get(sid)
                s_path = s_meta["path"] if s_meta else (s_item.get("path") if isinstance(s_item, dict) else None)
                if s_path and os.path.exists(s_path):
                    try:
                        with open(s_path, "r", encoding="utf-8", errors="ignore") as sf:
                            s_content = sf.read(5000)
                        skills_note += f"\n--- ACTIVE SKILL (@{sid}) ---\n{s_content}\n"
                        loaded_skill_names.append(sid)
                    except Exception:
                        pass

        tokens_note = format_design_tokens_prompt(design_tokens)
        sel_json = json.dumps(selection, ensure_ascii=False) if selection else "null (nothing selected)"
        if len(sel_json) > 18000:
            sel_json = sel_json[:18000] + "... [truncated]"

        full_prompt = (
            f"{SYSTEM_INSTRUCTIONS}\n\n"
            f"{skills_note}"
            f"{tokens_note}"
            f"CURRENT FIGMA SELECTION JSON:\n{sel_json}\n"
            f"{img_note}\n"
            f"USER REQUEST:\n{prompt_text}"
        )

        env = _build_cli_env()

        cmd = None
        stdin_input = None

        sel_label = ""
        if isinstance(selection, dict) and selection.get("name"):
            sel_label = f"{selection.get('type', 'NODE')} · {selection.get('name')}"
        with JOB_LOCK:
            init_steps = [{"verb": "Analyzed", "icon": "analyze", "target": selection.get("name") if isinstance(selection, dict) and selection.get("name") else "Canvas context", "detail": sel_label}]
            for sname in loaded_skill_names:
                init_steps.append({"verb": "Loaded", "icon": "tool", "target": f"@{sname}"})
            if tokens_note:
                init_steps.append({"verb": "Loaded", "icon": "tool", "target": "Design Tokens"})
            for _, nm in saved_img_paths:
                init_steps.append({"verb": "Loaded", "icon": "image", "target": nm})
            init_steps.append({"verb": "Thinking", "target": model_id})
            JOBS[job_id]["steps"] = init_steps
            JOBS[job_id]["stream_text"] = ""

        if provider == "antigravity":
            bin_path = find_cli("agy") or AGY_BIN
            cmd = [
                bin_path,
                "-p", full_prompt,
                "--model", model_id,
                "--output-format", "stream-json",
                "--disable-slash-commands",
                "--dangerously-skip-permissions",
            ]
            if CONVERSATION_ID:
                cmd.extend(["--conversation", CONVERSATION_ID])
        elif provider == "claude":
            bin_path = find_cli("claude")
            if not bin_path:
                raise RuntimeError("Claude Code CLI ('claude') not found in PATH.")
            cmd = [bin_path, "-p", full_prompt, "--output-format", "json", "--dangerously-skip-permissions"]
            if model_id:
                if "::" in model_id:
                    c_mod, c_eff = model_id.split("::", 1)
                    if c_mod:
                        cmd.extend(["--model", c_mod])
                    if c_eff:
                        cmd.extend(["--effort", c_eff])
                else:
                    cmd.extend(["--model", model_id])
        elif provider == "cursor":
            bin_path = find_cursor_cli()
            if not bin_path:
                raise RuntimeError("Cursor Agent CLI ('cursor-agent') not found in PATH.")
            cmd = [bin_path, "-p", full_prompt, "--output-format", "json"]
            if model_id and model_id not in ("default", "cursor-default"):
                cmd.extend(["--model", model_id])
        elif provider == "codex":
            bin_path = find_cli("codex")
            if not bin_path:
                raise RuntimeError("OpenAI Codex CLI ('codex') not found in PATH.")
            cmd = [bin_path, "exec"]
            if model_id and model_id != "default":
                if "::" in model_id:
                    c_mod, c_eff = model_id.split("::", 1)
                    if c_mod and c_mod != "default":
                        cmd.extend(["-m", c_mod])
                    if c_eff:
                        cmd.extend(["-c", f'model_reasoning_effort="{c_eff}"'])
                else:
                    cmd.extend(["-m", model_id])
            cmd.append(full_prompt)
        elif provider == "gemini":
            bin_path = find_cli("gemini")
            if not bin_path:
                raise RuntimeError("Gemini CLI ('gemini') not found in PATH.")
            cmd = [bin_path]
            if model_id and model_id != "default":
                cmd.extend(["-m", model_id])
            cmd.extend(["-p", full_prompt])
        elif provider == "ollama":
            bin_path = find_cli("ollama")
            if not bin_path:
                raise RuntimeError("Ollama CLI ('ollama') not found in PATH.")
            cmd = [bin_path, "run", model_id or "llama3.2", full_prompt]
        elif provider == "custom":
            if not custom_cmd or not custom_cmd.strip():
                raise RuntimeError("Custom CLI command is empty. Please configure it in Settings -> Providers.")
            if "{prompt}" in custom_cmd:
                parts = shlex.split(custom_cmd)
                cmd = [p.replace("{prompt}", full_prompt) for p in parts]
            else:
                cmd = shlex.split(custom_cmd)
                stdin_input = full_prompt
        else:
            raise RuntimeError(f"Unsupported provider: {provider}")

        raw_response = ""
        stderr_text = ""
        returncode = 0

        if provider == "antigravity":
            proc = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                bufsize=1,
                env=env,
                **_SUBPROCESS_KWARGS,
            )
            with JOB_LOCK:
                JOB_PROCS[job_id] = proc
            accumulated_lines = []
            partial_text = ""
            try:
                if proc.stdout:
                    for line in proc.stdout:
                        line_s = line.strip()
                        if not line_s:
                            continue
                        accumulated_lines.append(line_s)
                        try:
                            evt = json.loads(line_s)
                            if not isinstance(evt, dict):
                                continue
                            etype = evt.get("event") or evt.get("type") or ""
                            step_upd = evt.get("step_update") if isinstance(evt.get("step_update"), dict) else {}
                            if etype == "error" and evt.get("error"):
                                err_obj = evt["error"]
                                raise RuntimeError(err_obj.get("message") if isinstance(err_obj, dict) else str(err_obj))
                            # Handle tool call events
                            tname = (
                                evt.get("tool_name")
                                or evt.get("name")
                                or step_upd.get("tool_name")
                                or ""
                            )
                            if etype in ("tool_call", "tool_use", "function_call") or tname:
                                tname = tname or "tool"
                                with JOB_LOCK:
                                    JOBS[job_id]["steps"].append({
                                        "verb": "Ran",
                                        "icon": "tool",
                                        "target": tname,
                                        "detail": ""
                                    })
                            # Handle streaming text delta events (agy uses step_update.text_delta)
                            delta_chunk = (
                                step_upd.get("text_delta")
                                or evt.get("delta")
                                or evt.get("text")
                                or (evt.get("content_block") or {}).get("text")
                                or ""
                            )
                            if isinstance(delta_chunk, str) and delta_chunk and etype != "result":
                                partial_text += delta_chunk
                                clean_partial = re.sub(r"```[\s\S]*$", "", partial_text)
                                clean_partial = clean_reply_text(clean_partial)
                                if clean_partial:
                                    with JOB_LOCK:
                                        JOBS[job_id]["stream_text"] = clean_partial
                            # Handle final result event
                            if etype == "result" and isinstance(evt.get("result"), dict):
                                res_obj = evt["result"]
                                if res_obj.get("status") == "ERROR" and res_obj.get("error"):
                                    raise RuntimeError(res_obj["error"])
                                raw_response = res_obj.get("response") or partial_text
                                if res_obj.get("conversation_id"):
                                    CONVERSATION_ID = res_obj["conversation_id"]
                        except RuntimeError:
                            raise
                        except Exception:
                            pass
                proc.wait(timeout=180)
                returncode = proc.returncode
                stderr_text = proc.stderr.read().strip() if proc.stderr else ""
                if not raw_response:
                    raw_response = partial_text or "\n".join(accumulated_lines)
            finally:
                with JOB_LOCK:
                    JOB_PROCS.pop(job_id, None)
                if proc.poll() is None:
                    try:
                        proc.terminate()
                    except Exception:
                        pass
        else:
            proc = subprocess.run(cmd, input=stdin_input, capture_output=True, text=True, timeout=180, env=env, **_SUBPROCESS_KWARGS)
            returncode = proc.returncode
            stdout = proc.stdout.strip()
            stderr_text = proc.stderr.strip()
            raw_response = stdout
            try:
                json_start = stdout.find("{")
                if json_start != -1:
                    parsed = json.loads(stdout[json_start:])
                    if isinstance(parsed, dict):
                        raw_response = parsed.get("response") or parsed.get("result") or parsed.get("content") or stdout
            except Exception:
                pass

        elapsed = round(time.time() - start_ts, 1)

        if returncode != 0 and not raw_response:
            err_msg = stderr_text or f"{provider} exited with code {returncode}"
            with JOB_LOCK:
                JOBS[job_id].update({
                    "status": "error",
                    "error": err_msg,
                    "duration": elapsed
                })
            return

        message, code = extract_code_and_message(raw_response)

        with JOB_LOCK:
            if code:
                JOBS[job_id]["steps"].append({
                    "verb": "Generated",
                    "icon": "code",
                    "target": "Figma script",
                    "add": f"+{len(code.splitlines())}"
                })
            JOBS[job_id].update({
                "status": "done",
                "reply": message,
                "code": code,
                "model": model_id,
                "provider": provider,
                "duration": elapsed,
                "conversation_id": CONVERSATION_ID
            })

    except subprocess.TimeoutExpired:
        CONVERSATION_ID = None
        with JOB_LOCK:
            JOBS[job_id].update({
                "status": "error",
                "error": "Model processing timed out (180s).",
                "duration": round(time.time() - start_ts, 1)
            })
    except Exception as e:
        CONVERSATION_ID = None
        with JOB_LOCK:
            JOBS[job_id].update({
                "status": "error",
                "error": str(e),
                "duration": round(time.time() - start_ts, 1)
            })


def _prune_old_jobs_and_tmp(max_jobs=100, tmp_ttl_seconds=3600):
    """Prevent unbounded JOBS memory growth and clean stale temp reference images."""
    now = time.time()
    with JOB_LOCK:
        if len(JOBS) > max_jobs:
            completed = [
                (j.get("started_at", 0), jid)
                for jid, j in JOBS.items()
                if j.get("status") != "running"
            ]
            completed.sort()
            excess = len(JOBS) - max_jobs
            for _, jid in completed[:excess]:
                JOBS.pop(jid, None)
    try:
        for fn in os.listdir(TMP_DIR):
            fp = os.path.join(TMP_DIR, fn)
            if os.path.isfile(fp) and (now - os.path.getmtime(fp)) > tmp_ttl_seconds:
                try:
                    os.unlink(fp)
                except Exception:
                    pass
    except Exception:
        pass


USER_HOME_REAL = os.path.realpath(os.path.expanduser("~"))
ALLOWED_IMAGE_PREFIXES = (
    os.path.realpath(TMP_DIR),
    os.path.realpath(tempfile.gettempdir()),
    USER_HOME_REAL,
    "/tmp",
    "/private/tmp",
    "/var/folders",
    "/private/var/folders",
    "/Volumes",
)
BLOCKED_IMAGE_SUBPATHS = (
    os.path.join(USER_HOME_REAL, ".ssh"),
    os.path.join(USER_HOME_REAL, ".gnupg"),
    os.path.join(USER_HOME_REAL, ".aws"),
    os.path.join(USER_HOME_REAL, ".kube"),
    os.path.join(USER_HOME_REAL, ".docker"),
    os.path.join(USER_HOME_REAL, ".npm"),
    os.path.join(USER_HOME_REAL, ".netrc"),
    os.path.join(USER_HOME_REAL, "Library", "Keychains"),
    os.path.join(USER_HOME_REAL, "Library", "Cookies"),
    os.path.join(USER_HOME_REAL, "Library", "Mail"),
    os.path.join(USER_HOME_REAL, "Library", "Messages"),
)
IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".svg", ".bmp", ".tiff", ".tif", ".avif", ".heic"}
MAX_IMAGE_BYTES = 25 * 1024 * 1024


def _is_allowed_image_path(real_p):
    """Allow user/temp image paths while blocking sensitive credential/system directories."""
    if not any(real_p == r or real_p.startswith(r + os.sep) for r in ALLOWED_IMAGE_PREFIXES):
        return False
    if any(real_p == b or real_p.startswith(b + os.sep) for b in BLOCKED_IMAGE_SUBPATHS):
        return False
    return True


def _detect_image_mime(data, fallback_name=""):
    """Verify magic bytes or safe extension and return an image MIME type."""
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    if data[:6] in (b"GIF87a", b"GIF89a"):
        return "image/gif"
    if data.startswith(b"BM"):
        return "image/bmp"
    if data[:4] in (b"II*\x00", b"MM\x00*"):
        return "image/tiff"
    if len(data) >= 12 and data[4:8] == b"ftyp" and any(b in data[8:16] for b in (b"heic", b"heix", b"mif1", b"avif", b"avis")):
        return "image/avif" if b"avi" in data[8:16] else "image/heic"
    head = data[:512].lstrip()
    if head.startswith(b"<svg") or (head.startswith(b"<?xml") and b"<svg" in data[:1024]):
        return "image/svg+xml"
    ext = os.path.splitext(fallback_name.lower())[1]
    if ext in IMAGE_EXTENSIONS:
        guessed, _ = mimetypes.guess_type(fallback_name)
        if guessed and guessed.startswith("image/"):
            return guessed
    return None


def _ensure_figma_compatible_raster(raw, mime):
    """Transcode WebP/BMP/TIFF/AVIF/HEIC into PNG or JPEG so figma.createImage() always accepts it."""
    if mime in ("image/png", "image/jpeg", "image/gif", "image/svg+xml"):
        return raw, mime
    if HAS_PIL:
        try:
            with PILImage.open(io.BytesIO(raw)) as im:
                has_alpha = im.mode in ("RGBA", "LA") or (im.mode == "P" and "transparency" in im.info)
                out_buf = io.BytesIO()
                if has_alpha:
                    im.convert("RGBA").save(out_buf, format="PNG")
                    return out_buf.getvalue(), "image/png"
                im.convert("RGB").save(out_buf, format="JPEG", quality=92)
                return out_buf.getvalue(), "image/jpeg"
        except Exception:
            pass
    # Fallback via macOS `sips` (handles HEIC/WebP/TIFF cleanly)
    if shutil.which("sips"):
        try:
            with tempfile.TemporaryDirectory(dir=TMP_DIR) as td:
                in_p = os.path.join(td, "in.img")
                out_p = os.path.join(td, "out.png")
                with open(in_p, "wb") as f:
                    f.write(raw)
                res = subprocess.run(["sips", "-s", "format", "png", in_p, "--out", out_p], capture_output=True, timeout=10)
                if res.returncode == 0 and os.path.isfile(out_p):
                    with open(out_p, "rb") as f:
                        return f.read(MAX_IMAGE_BYTES), "image/png"
        except Exception:
            pass
    return raw, mime


def _is_public_hostname(host):
    """Reject loopback/private/link-local hosts to avoid SSRF on /image?url=..."""
    if not host:
        return False
    try:
        infos = socket.getaddrinfo(host, None)
        for info in infos:
            ip = ipaddress.ip_address(info[4][0].split("%", 1)[0])
            if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast:
                return False
        return True
    except Exception:
        return False


ALLOWED_CORS_ORIGIN_RE = re.compile(
    r"^(?:null|https?://(?:localhost|127\.0\.0\.1)(?::\d{1,5})?|https://(?:www\.)?figma\.com)$",
    re.IGNORECASE,
)
MAX_POST_BYTES = 32 * 1024 * 1024


def _is_allowed_cors_origin(origin):
    """Allow Figma plugin iframe (Origin: null / figma.com), localhost, or non-browser local clients."""
    if not origin:
        return True
    return bool(ALLOWED_CORS_ORIGIN_RE.match(origin.strip()))


class BridgeHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        pass

    def _cors_header_value(self):
        origin = (self.headers.get("Origin") or "").strip()
        if not origin:
            return "http://localhost"
        if _is_allowed_cors_origin(origin):
            return origin
        return None

    def _reject_disallowed_origin(self):
        origin = (self.headers.get("Origin") or "").strip()
        if origin and not _is_allowed_cors_origin(origin):
            self._send_json(403, {"error": "Origin not allowed"})
            return True
        return False

    def _send_bytes(self, code, content_type, data):
        cors_val = self._cors_header_value()
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        if cors_val:
            self.send_header("Access-Control-Allow-Origin", cors_val)
            self.send_header("Vary", "Origin")
        self.send_header("Cache-Control", "public, max-age=300")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _serve_image_proxy(self, qs):
        local_path = (qs.get("path") or [""])[0].strip()
        remote_url = (qs.get("url") or [""])[0].strip()
        keep_raw = (qs.get("raw") or ["0"])[0] == "1"

        if local_path:
            real_p = os.path.realpath(os.path.expanduser(local_path))
            if not _is_allowed_image_path(real_p):
                self._send_json(403, {"error": "Path outside allowed directories"})
                return
            if not os.path.isfile(real_p):
                self._send_json(404, {"error": "Image file not found"})
                return
            with open(real_p, "rb") as f:
                raw = f.read(MAX_IMAGE_BYTES)
            mime = _detect_image_mime(raw, real_p)
            if not mime:
                self._send_json(415, {"error": "Unsupported or non-image file"})
                return
            if not keep_raw:
                raw, mime = _ensure_figma_compatible_raster(raw, mime)
            self._send_bytes(200, mime, raw)
            return

        if remote_url:
            parsed = urllib.parse.urlparse(remote_url)
            if parsed.scheme not in ("http", "https") or not _is_public_hostname(parsed.hostname):
                self._send_json(400, {"error": "Invalid or non-public image URL"})
                return
            try:
                req = urllib.request.Request(remote_url, headers={"User-Agent": "Mozilla/5.0"})
                with urllib.request.urlopen(req, timeout=20) as resp:
                    raw = resp.read(MAX_IMAGE_BYTES)
                    ctype = (resp.headers.get("Content-Type") or "").split(";", 1)[0].strip().lower()
                mime = _detect_image_mime(raw, parsed.path) or (ctype if ctype.startswith("image/") else None)
                if not mime:
                    self._send_json(415, {"error": "Remote response is not a supported image"})
                    return
                if not keep_raw:
                    raw, mime = _ensure_figma_compatible_raster(raw, mime)
                self._send_bytes(200, mime, raw)
            except Exception as e:
                self._send_json(502, {"error": f"Failed to fetch image: {e}"})
            return

        self._send_json(400, {"error": "Missing 'path' or 'url' query parameter"})

    def _send_json(self, code, payload):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        cors_val = self._cors_header_value()
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        if cors_val:
            self.send_header("Access-Control-Allow-Origin", cors_val)
            self.send_header("Vary", "Origin")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_OPTIONS(self):
        if self._reject_disallowed_origin():
            return
        cors_val = self._cors_header_value()
        self.send_response(200)
        if cors_val:
            self.send_header("Access-Control-Allow-Origin", cors_val)
            self.send_header("Vary", "Origin")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def do_GET(self):
        if self._reject_disallowed_origin():
            return
        if self.path == "/status":
            self._send_json(200, {
                "status": "running",
                "port": HTTP_PORT,
                "agy_available": os.path.exists(AGY_BIN),
                "conversation_id": CONVERSATION_ID
            })
        elif self.path == "/providers":
            self._send_json(200, {"providers": detect_providers()})
        elif self.path == "/skills":
            self._send_json(200, {"skills": list_installed_skills()})
        elif self.path.startswith("/image"):
            qs = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            self._serve_image_proxy(qs)
        elif self.path.startswith("/models"):
            qs = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            prov = (qs.get("provider") or ["all"])[0]
            refresh = (qs.get("refresh") or ["0"])[0] == "1"
            self._send_json(200, {"models": get_models_for_provider(prov, force_refresh=refresh), "provider": prov})
        elif self.path.startswith("/job/"):
            job_id = self.path.split("/job/", 1)[1].strip()
            with JOB_LOCK:
                job = JOBS.get(job_id)
            if not job:
                self._send_json(404, {"error": "Job not found"})
            else:
                self._send_json(200, job)
        else:
            self._send_json(200, {"ok": True, "service": "figma-ai-copilot-bridge"})

    def do_POST(self):
        global JOB_COUNTER, CONVERSATION_ID
        if self._reject_disallowed_origin():
            return
        try:
            length = int(self.headers.get("Content-Length", 0))
        except ValueError:
            self._send_json(400, {"error": "Invalid Content-Length"})
            return
        if length < 0 or length > MAX_POST_BYTES:
            self._send_json(413, {"error": "Payload too large"})
            return
        raw = self.rfile.read(length) if length > 0 else b"{}"
        try:
            data = json.loads(raw.decode("utf-8"))
        except Exception:
            self._send_json(400, {"error": "Invalid JSON"})
            return

        if self.path == "/reset":
            CONVERSATION_ID = None
            self._send_json(200, {"status": "reset"})
            return

        if self.path.startswith("/cancel/"):
            job_id = self.path.split("/cancel/", 1)[1].strip()
            with JOB_LOCK:
                proc = JOB_PROCS.pop(job_id, None)
                job = JOBS.get(job_id)
                if job and job.get("status") == "running":
                    job["status"] = "cancelled"
                    job["duration"] = round(time.time() - job.get("started_at", time.time()), 1)
            if proc:
                try:
                    proc.terminate()
                except Exception:
                    pass
            self._send_json(200, {"status": "cancelled", "job_id": job_id})
            return

        if self.path == "/prompt":
            prompt_text = (data.get("prompt") or "").strip()
            selection = data.get("selection")
            image_b64 = data.get("image")
            image_mime = data.get("imageMime", "image/png")
            images_list = data.get("images") or []
            model_id = data.get("model") or "gemini-4-hydrogen-medium"
            provider = data.get("provider") or "antigravity"
            custom_cmd = data.get("customCommand") or ""
            skills = data.get("skills") or []
            design_tokens = data.get("designTokens")

            _prune_old_jobs_and_tmp()
            with JOB_LOCK:
                JOB_COUNTER += 1
                job_id = str(JOB_COUNTER)
                JOBS[job_id] = {
                    "id": job_id,
                    "status": "running",
                    "model": model_id,
                    "provider": provider,
                    "started_at": time.time()
                }

            t = threading.Thread(
                target=run_provider_job,
                args=(job_id, prompt_text, selection, image_b64, image_mime, model_id, provider, custom_cmd, skills, images_list, design_tokens),
                daemon=True
            )
            t.start()

            self._send_json(200, {"status": "running", "job_id": job_id, "model": model_id, "provider": provider})
            return

        self._send_json(404, {"error": "Not found"})


def main():
    threading.Thread(target=lambda: get_models_for_provider("all", force_refresh=True), daemon=True).start()
    ThreadingHTTPServer.allow_reuse_address = True
    server = ThreadingHTTPServer(("127.0.0.1", HTTP_PORT), BridgeHandler)
    print(f"Figma AI Copilot Local CLI Bridge listening on http://127.0.0.1:{HTTP_PORT}", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
