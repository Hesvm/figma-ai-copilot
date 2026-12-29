<div align="center">

<img src="assets/plugin-icon.png" alt="Figma AI Copilot Icon" width="84" height="84" />

# Figma AI Copilot (All-in-One)
### *Local-First AI Copilot & Built-In `figma-console-mcp` Bridge Inside Figma Desktop.*

Use the AI CLIs already installed on your machine — **Antigravity (`agy`)**, **Claude Code (`claude`)**, **Cursor (`cursor-agent`)**, **OpenAI Codex (`codex`)**, **Gemini CLI (`gemini`)**, **Ollama (`ollama`)**, or any **Custom CLI** — directly inside Figma Desktop with **zero API keys**, full **local/remote image import**, **Compact Agent Bridge Mode**, and the **`southleft/figma-console-mcp`** Desktop Bridge built right in.

[![CI](https://github.com/Hesvm/figma-ai-copilot/actions/workflows/ci.yml/badge.svg)](https://github.com/Hesvm/figma-ai-copilot/actions/workflows/ci.yml)
[![Zero API Keys](https://img.shields.io/badge/API_Keys_Needed-0_(%240%2Fmo)-10b981?style=flat-square)](#supported-local-ai-clis)
[![Local AI CLIs](https://img.shields.io/badge/Local_AI_CLIs-7_Supported-FF298E?style=flat-square)](#supported-local-ai-clis)
[![English & Persian RTL](https://img.shields.io/badge/Languages-EN_%2B_Persian_(RTL)-8b5cf6?style=flat-square)](#whats-included)
[![MIT License](https://img.shields.io/badge/License-MIT-111318?style=flat-square)](LICENSE)

[**What's Included**](#-whats-included) · [**Local Image Bridge**](#-local--remote-image-import-zero-manifest-edits) · [**Supported CLIs**](#supported-local-ai-clis) · [**Setup (60s)**](#-60-second-setup) · [**Security & Privacy**](#-security--privacy) · [**Tests & CI**](#-testing--ci)

</div>

<p align="center">
  <img src="assets/hero.png" alt="Figma AI Copilot — Selection Context & Live Light Mode UI" width="100%" />
</p>

> [!TIP]
> **TL;DR:** Import [`manifest.json`](manifest.json) into Figma Desktop and run `bash bridge/install-bridge.sh` (or `bridge\install-bridge.ps1` on Windows) once.  
> You get an **in-Figma AI Copilot** (live CLI model catalog sync, Auto-Fix self-healing, always-on Vision & Design Tokens, 11 scrollable quick actions, up to 5 reference images, bilingual EN + Persian RTL, and a collapsible `292×54` Agent Bridge bar) **PLUS** a built-in **`figma-console-mcp` WebSocket bridge (`ws://localhost:9223–9232`)** for external AI agents (Claude Desktop, Claude Code, Cursor, Antigravity, OpenBot).

---

## ✨ What's Included

### 1. Live In-Figma AI Copilot + Scrollable Quick-Action Rail
- **Direct Async Plugin API Execution (`code.js`)** — Reads the selected layer tree (Auto Layout, fills, corner radius, typography, hierarchy) and runs `dynamic-page`-safe Figma Plugin API code live on canvas with `figma.commitUndo()` grouping.
- **Auto-Fix Self-Healing Execution** — If a generated Figma script throws a runtime error, Copilot automatically performs a 1-shot self-heal repair pass (feeding the exact error and failed script back to the model) and provides a 1-click **`✨ Fix`** button on error cards.
- **Always-On Visual Vision & Design System Tokens** — Automatically captures a compact snapshot (`exportAsync`) of your selected layer so the AI *sees* your design, and injects your file's local **Variables**, **Paint Styles**, and **Text Styles** behind the scenes with zero toolbar clutter.
- **View Code (`</>`) & 1-Click Revert (`↩`)** — Inspect or copy the exact Figma Plugin JS executed by any step right on its artifact card, or revert newly created nodes in one click.
- **Scrollable Quick-Action Suggestions Above Input** — A single-row horizontally scrollable rail (supports trackpad swipe & vertical mouse wheel) with **11 bilingual (`EN` / `فا`) designer presets**:
  - 🧹 **Tidy Workspace** · 🏷️ **Rename Layers** · ✨ **Auto Layout** · 📐 **Polish Spacing (8px)** · 🌙 **Dark Mode Variant** · 📱 **Mobile Variant (390px)** · 🧩 **Make Component** · 🔗 **Connect Prototype** · ♿ **Fix Contrast (WCAG AA)** · 🗑️ **Clean Empty Layers** · ▶ **Interactive Demo (`/demo`)**
- **Per-File Chat History & Corner Resize Handle** — Persists your recent conversation per Figma file (`figma.clientStorage`) and lets you drag the bottom-right resize grip (`340–720px × 460–920px`) with remembered dimensions.
- **Expressive 4-Pose 3D Mascot** — Custom 3D character seamlessly morphs poses across **Idle**, **Hover** (wink & wave), **Typing** (curious listening), and **Working** (deep-focus hand-on-chin) states.
- **Real-Time Streaming, Cursor Pick Mode & Multi-Image Input** — Live activity steps with instant **Stop (`■`)**, **Cursor Pick Mode** for nested canvas layers, and up to **5 reference images** (`+`, `Cmd+V`, or Finder drag-and-drop).

### 2. Compact Agent Bridge Mode (`292×54` Collapsible Bar)
When you are driving Figma from an external AI agent (Claude Code, Antigravity, Cursor, OpenBot) and don't need the chat window taking up canvas space:
- Click the **Collapse** button in the top-right header to shrink the plugin from `420×680` down to a compact **`292×54`** floating bar.
- Displays live MCP connection status (`MCP Active`, connected agent count), a quick **Pause / Resume (`⏸` / `▶`)** button, and a **Chat** button (or double-click) to expand back with your conversation intact.
- Collapse preference persists across plugin reloads (`figma.clientStorage` + `localStorage`) while keeping all `ws://localhost:9223–9232` MCP bridge connections running uninterrupted.

### 3. Unified Live Model Discovery (Zero Hardcoded Model Lists)
- **Live CLI Catalog Sync** — Reads every installed CLI's real model source dynamically with a manual **`↻`** refresh button inside the Model menu:
  - **Claude Code (`claude`):** Syncs directly from Claude Code's live server catalog (`~/.claude/cache/model-catalog/*.json`), exposing current `main` models (e.g. `Claude Opus 5.6 (CLI)`, `Claude Sonnet 5.6 (CLI)`, `Claude Fable 5.2 (CLI)`, `Claude Haiku 5.5 (CLI)`) and exact effort tiers (`Low` → `Extra` → `Max`).
  - **OpenAI Codex (`codex`):** Reads `~/.codex/models_cache.json` and `~/.codex/config.toml` dynamically with reasoning effort support (`-m` + `model_reasoning_effort`).
  - **Antigravity (`agy`), Cursor (`cursor-agent`), Gemini CLI (`gemini`), Ollama (`ollama`):** Queries live CLI commands (`agy models`, `cursor-agent models`, `ollama list`) and `~/.gemini/settings.json`.
- **Clean Provider Auto-Detection** — Hides uninstalled or unauthenticated providers from Settings and the Model picker, and verifies `cursor-agent` vs unrelated `agent` symlinks (such as Grok CLI) to prevent false positives.

### 4. Local & Remote Image Import (Zero `manifest.json` Edits)
Figma's main plugin sandbox rejects `http://localhost` and any external domain not statically listed in `manifest.json` when calling `figma.createImageAsync()`. **Figma AI Copilot** solves this cleanly for both **in-plugin chat** and **external MCP agents (`figma_execute` & `figma_set_image_fill`)**:
- `code.js` wraps `EXECUTE_CODE` and `COPILOT_EXECUTE_CODE` via an indirect-eval-safe `Proxy` around `figma.createImageAsync(...)`.
- Local file paths (`/path/to/photo.jpg`, `~/...`, `file://...`), allowed local dev ports (`localhost:9223–9232`, `9444`), and external `https://` URLs automatically route through `ui.html` → `http://127.0.0.1:9444/image`, decode natively via `figma.base64Decode()`, and return a genuine Figma `Image`.
- Unsupported Figma raster formats (**WebP, AVIF, HEIC, BMP, TIFF**) are automatically transcoded in-memory to **PNG** (preserving alpha) or **JPEG** via Pillow / macOS `sips` so `figma.createImage()` never fails.

```javascript
// Works out of the box in figma_execute or Copilot Chat — no base64 bloat, no manifest edits:
const localImg = await figma.createImageAsync('/Users/you/Downloads/photo.jpg');
const webImg = await figma.createImageAsync('https://example.com/hero.webp');
rect.fills = [{ type: 'IMAGE', scaleMode: 'FILL', imageHash: localImg.hash }];
```

### 5. Built-In `figma-console-mcp` Desktop Bridge
Includes the WebSocket Desktop Bridge runtime derived from [`southleft/figma-console-mcp`](https://github.com/southleft/figma-console-mcp) (MIT) inside [`code.js`](code.js) and [`ui.html`](ui.html), auto-connecting across `ws://localhost:9223–9232` to support multiple simultaneous MCP clients (Variables, Components, Component Sets, Slots, Annotations, Screenshots, FigJam, Slides, and `figma_execute`).

### 6. Native English & Persian (RTL) + Light / Dark Themes
- Full bilingual UI (`EN` / `فا`) with Light and Dark themes, proper RTL layout (`dir="rtl"`), and bidi isolation (`<bdi dir="ltr">`) for code and handles.
- Uses **100% open-source SIL OFL fonts**: **`Plus Jakarta Sans`** (Latin) and **`Estedad`** / **`Vazirmatn`** (Persian) — zero commercial or unlicensed fonts.

---

## 🖼️ Interface Gallery

<p align="center">
  <img src="assets/showcase-features.png" alt="Auto-Detected Providers, Interactive 0-to-100 Setup Guide, and Creator Card" width="100%" />
</p>

---

## 🤖 Supported Local AI CLIs

The local Python daemon (`bridge/bridge_daemon.py` on `http://127.0.0.1:9444`) scans your `PATH` and exposes only the CLIs actually installed on your machine (plus `Custom CLI`):

| Provider | CLI Binary | Notes |
| :--- | :--- | :--- |
| **Antigravity CLI** | `agy` | Live `stream-json` step streaming + live model & effort discovery (`Low` / `Medium` / `High` / `XHigh`) |
| **Claude Code CLI** | `claude` | Reads Claude Code's live `model-catalog` cache (`Opus 5.6`, `Sonnet 5.6`, `Fable 5.2`, `Haiku 5.5`) + `--effort` tiers (`Low` → `Extra` → `Max`) |
| **Cursor Agent CLI** | `cursor-agent` | Verified Cursor binary detection + live `models` check (hidden when unauthenticated) |
| **OpenAI Codex CLI** | `codex` | Reads `~/.codex/models_cache.json` + `config.toml` and runs `codex exec -m ...` with reasoning effort |
| **Gemini CLI** | `gemini` | Reads `~/.gemini/settings.json` and runs `gemini -m ... -p` using your local Gemini CLI setup |
| **Ollama (Local)** | `ollama` | 100% offline open-weights models discovered via `ollama list` |
| **Custom CLI** | User command | Any custom CLI template (e.g. `my-cli -p {prompt}`) |

---

## 🚀 60-Second Setup

### Prerequisites
- **Figma Desktop** (macOS / Windows / Linux)
- **Python 3.9+** (standard library only; optional `Pillow` enables automatic WebP/AVIF transcoding)
- At least one supported local AI CLI (`agy`, `claude`, `cursor-agent`, `codex`, `gemini`, or `ollama`) — or use it purely as a `figma-console-mcp` bridge

### Option A — Download Official Release
Download the latest archive from [**GitHub Releases**](https://github.com/Hesvm/figma-ai-copilot/releases), unzip it, and follow Steps 2–3 below.

### Option B — Clone from Source

#### Step 1 — Clone
```bash
git clone https://github.com/Hesvm/figma-ai-copilot.git
cd figma-ai-copilot
```

#### Step 2 — Start the Local Bridge (and Optional MCP Auto-Wire)

**macOS / Linux:**
```bash
bash bridge/install-bridge.sh
```

**Windows (PowerShell):**
```powershell
powershell -ExecutionPolicy Bypass -File bridge\install-bridge.ps1
```

What the installer does:
1. Starts `bridge/bridge_daemon.py` bound strictly to `127.0.0.1:9444` (and registers auto-start on login via `LaunchAgent` on macOS or a Startup shortcut on Windows).
2. If `npx` is available, adds `figma-console` (`npx -y figma-console-mcp@latest`) to Claude Desktop, Cursor, and Antigravity configs if not already configured.

*(Prefer running manually without a background service? Just run `python3 bridge/bridge_daemon.py`.)*

#### Step 3 — Import `manifest.json` into Figma Desktop
1. Open **Figma Desktop**.
2. Go to **Plugins → Development → Import plugin from manifest...**
3. Select [`manifest.json`](manifest.json) from the `figma-ai-copilot` directory.
4. Run **Figma AI Copilot (All-in-One)** (`Cmd + Option + P` re-runs the last plugin anytime).

---

## 🧬 Architecture

```text
                       ┌──────────────────────────────┐
                       │     Figma Desktop Canvas     │
                       └──────────────┬───────────────┘
                                      │ Selection tree + live async Plugin API
                                      ▼
                       ┌──────────────────────────────┐
                       │           code.js            │
                       │ (Proxy figma.createImageAsync│
                       │  + EXECUTE_CODE + MCP Bridge)│
                       └──────┬───────────────┬───────┘
                              │               │
      ws://localhost:9223-9232│               │ postMessage (base64 / JSON)
                              ▼               ▼
               ┌────────────────────┐   ┌───────────────────────────────────┐
               │ figma-console-mcp  │   │             ui.html               │
               │ (Claude, Cursor,   │   │ (Chat UI · Compact 292×54 Mode · │
               │  Antigravity, etc.)│   │  Vision/Tokens · RTL · Image API)│
               └────────────────────┘   └─────────────────┬─────────────────┘
                                                          │ http://127.0.0.1:9444
                                                          ▼
                                        ┌───────────────────────────────────┐
                                        │      bridge/bridge_daemon.py      │
                                        │  (Loopback-only · CORS allowlist  │
                                        │   SSRF guard · /image transcoder) │
                                        └─────────────────┬─────────────────┘
                                                          │ subprocess / stream-json
                                                          ▼
                                        ┌───────────────────────────────────┐
                                        │ agy · claude · cursor-agent       │
                                        │ codex · gemini · ollama · custom  │
                                        └───────────────────────────────────┘
```

---

## 🔒 Security & Privacy

- **Zero API Keys Stored:** No API keys are ever requested, saved, or transmitted by the plugin. All inference runs through your own locally authenticated CLIs.
- **Loopback-Only Daemon:** `bridge_daemon.py` binds exclusively to `127.0.0.1:9444` (never `0.0.0.0`), so it is unreachable from other devices on your LAN.
- **Strict Origin / CORS Allowlist:** Only accepts requests with no `Origin` (local CLI), `Origin: null` (Figma Desktop plugin iframe), `http(s)://localhost:*`, `http(s)://127.0.0.1:*`, or `https://(www.)figma.com`. Untrusted web origins receive `HTTP 403`.
- **SSRF & Local Path Protection on `/image`:**
  - Remote `?url=` requests resolve DNS and block all loopback, private (`10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`), link-local (`169.254.0.0/16`), reserved, and multicast IP addresses.
  - Local `?path=` requests canonicalize symlinks via `os.path.realpath`, verify actual image magic bytes, and explicitly block sensitive directories (`~/.ssh`, `~/.gnupg`, `~/.aws`, `~/.kube`, `~/.docker`, `~/Library/Keychains`, `/etc`, etc.).
- **Request Size Guards:** `POST` payloads are capped at `32 MB` and proxied images at `25 MB`.

---

## 🧪 Testing & CI

Automated tests run on every push and pull request via [`.github/workflows/ci.yml`](.github/workflows/ci.yml) with zero external test dependencies:

```bash
# Python bridge unit + HTTP security tests (CORS, SSRF, path blocking, MIME detection)
python3 -m unittest discover -s tests -v

# Node.js plugin integrity tests (manifest validation, code.js & ui.html JS syntax, Proxy sandbox)
node --test tests/test_plugin_integrity.mjs
```

---

## 💜 Creator, Attribution & License

Built by **Hesam** (`Product Builder`) — [GitHub (`@Hesvm`)](https://github.com/Hesvm) · [X (`@hesvvm`)](https://x.com/hesvvm)

- **License:** [MIT License](LICENSE)
- **Third-Party Attributions:** See [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) for upstream credits (`southleft/figma-console-mcp` under MIT, `Estedad` and `Plus Jakarta Sans` under SIL OFL-1.1).
