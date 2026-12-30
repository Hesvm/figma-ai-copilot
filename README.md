<div align="center">

<img src="assets/plugin-icon.png" alt="Figma AI Copilot Icon" width="84" height="84" />

# Figma AI Copilot
### **Use Claude, Gemini, or ChatGPT directly inside Figma — with zero API keys.**

Connects Figma Desktop to the AI tools you already have on your Mac or Windows PC (Antigravity, Claude Code, ChatGPT Codex, Cursor, Gemini, or Ollama). Edit layouts, match your design system, import local photos, or shrink it into a tiny background bar for external MCP agents.

[![CI](https://github.com/Hesvm/figma-ai-copilot/actions/workflows/ci.yml/badge.svg)](https://github.com/Hesvm/figma-ai-copilot/actions/workflows/ci.yml)
[![Latest Release](https://img.shields.io/github/v/release/Hesvm/figma-ai-copilot?color=10b981&label=Download&style=flat-square)](https://github.com/Hesvm/figma-ai-copilot/releases/latest)
[![Zero API Keys](https://img.shields.io/badge/API_Keys_Needed-None_(%240)-6366f1?style=flat-square)](#supported-ai-apps)
[![Languages](https://img.shields.io/badge/UI-English_%2B_Persian_(RTL)-FF298E?style=flat-square)](#what-you-can-do)
[![MIT License](https://img.shields.io/badge/License-MIT-111318?style=flat-square)](LICENSE)

[**Download & Install (3 Steps)**](#-install-in-3-easy-steps) · [**What You Can Do**](#-what-you-can-do) · [**Supported AI Apps**](#supported-ai-apps) · [**Troubleshooting**](#-quick-help) · [**راهنمای فارسی**](#-install-in-3-easy-steps)

</div>

<p align="center">
  <img src="assets/hero.png" alt="Figma AI Copilot — Light Mode, Active AI Editing, Persian Dark Mode RTL, and Compact Agent Bridge Bar" width="100%" />
</p>

---

## 🚀 Install in 3 Easy Steps

No coding experience or API keys needed. You only need **Figma Desktop** and at least one AI CLI installed on your computer (such as **Claude Code**, **Antigravity**, **ChatGPT Codex**, **Cursor**, **Gemini**, or **Ollama**).

<p align="center">
  <img src="assets/install-steps.png" alt="3-Step Visual Install Guide: Download ZIP, Run One Setup Command, Import manifest.json in Figma Desktop" width="100%" />
</p>

### Step 1 — Download & Unzip
1. Open the [**Latest Release page**](https://github.com/Hesvm/figma-ai-copilot/releases/latest) and download **`figma-ai-copilot-v2.2.0.zip`**.
2. Double-click the `.zip` file to unzip it into a folder you won't delete (for example, inside `Documents`).

### Step 2 — Run the One-Time Setup
This starts the tiny local bridge that lets Figma talk safely to the AI apps on your computer.

- **On Mac:**
  1. Right-click the unzipped `figma-ai-copilot` folder → **New Terminal at Folder** *(or open Terminal, type `cd ` with a space, drag the folder into Terminal, and press Enter)*.
  2. Paste this line and press **Enter**:
     ```bash
     bash bridge/install-bridge.sh
     ```
  3. Wait 2 seconds until you see `All set!` — you can close Terminal now. It auto-starts automatically after restarts.

- **On Windows:**
  1. Open the unzipped `figma-ai-copilot` folder, click the address bar, type `powershell`, and press **Enter**.
  2. Paste this line and press **Enter**:
     ```powershell
     powershell -ExecutionPolicy Bypass -File bridge\install-bridge.ps1
     ```

### Step 3 — Load the Plugin in Figma Desktop
1. Open **Figma Desktop** (works in the desktop app, not the browser tab).
2. In the top menu, click **Plugins → Development → Import plugin from manifest...**
3. Open your unzipped `figma-ai-copilot` folder and pick **`manifest.json`**.
4. Run **Figma AI Copilot (All-in-One)** — done! 🎉

> [!TIP]
> **Fast shortcut:** After running it once, press **`Cmd + Option + P`** (Mac) or **`Ctrl + Alt + P`** (Windows) anytime to reopen the plugin instantly.

<details>
<summary><strong>🇮🇷 راهنمای نصب سریع به زبان فارسی (۳ مرحلهٔ ساده)</strong></summary>

<div dir="rtl">

برای نصب این پلاگین هیچ نیازی به کلید API یا دانش برنامه‌نویسی نیست؛ فقط کافی است **اپ دسکتاپ Figma** و حداقل یکی از ابزارهای هوش مصنوعی (مثل **Claude Code**، **Antigravity**، **Codex**، **Cursor** یا **Ollama**) روی سیستم شما نصب باشد.

1. **دانلود و خارج کردن از زیپ:** از صفحهٔ [آخرین نسخه (Releases)](https://github.com/Hesvm/figma-ai-copilot/releases/latest) فایل `figma-ai-copilot-v2.2.0.zip` را دانلود کنید و در یک پوشهٔ ثابت (مثلاً `Documents`) از حالت فشرده خارج کنید.
2. **اجرای یک دستور راه‌اندازی (فقط یک‌بار):**
   - **در مک:** روی پوشهٔ اکسترکت‌شده کلیک راست کنید ← `New Terminal at Folder` را بزنید و این دستور را اجرا کنید:
     `bash bridge/install-bridge.sh`
   - **در ویندوز:** داخل پوشه، در نوار آدرس بالا عبارت `powershell` را تایپ کنید و Enter بزنید، سپس این دستور را اجرا کنید:
     `powershell -ExecutionPolicy Bypass -File bridge\install-bridge.ps1`
3. **افزودن به فیگما دسکتاپ:**
   - در Figma Desktop از منوی بالا بروید به **Plugins → Development → Import plugin from manifest...**
   - فایل **`manifest.json`** را از داخل همان پوشه انتخاب کنید و پلاگین را اجرا کنید. تمام!
   - *(برای تغییر زبان به فارسی و تم تیره/روشن، روی آیکون چرخ‌دنده ⚙️ بالای چپ پلاگین کلیک کنید.)*

</div>
</details>

---

## ✨ What You Can Do

Select any frame on your Figma canvas, type what you want in plain English or Persian, and watch it build live:

- **One-Click Quick Actions** — Scroll the pill bar above the input for **11 ready-made designer actions**: Tidy Workspace, Rename Layers, Auto Layout, Polish Spacing (8px), Dark Mode Variant, Mobile Variant (390px), Make Component, Connect Prototype (`Smart Animate`), Fix Contrast (WCAG AA), Clean Empty Layers, and Interactive Demo.
- **Sees Your Design & Matches Your Styles Automatically** — Behind the scenes, Copilot captures a quick snapshot of your selected layer and reads your file's local **Variables**, **Colors**, and **Text Styles**, so new designs actually match your project.
- **Fixes Its Own Mistakes (`Auto-Fix`)** — If a generated Figma edit hits an error, Copilot automatically retries and fixes it for you. Every result card also includes **`</>` View Code** and **`↩ Revert`** buttons.
- **Paste Reference Images (`Cmd+V`)** — Attach up to **5 reference screenshots** or drag-and-drop images directly from Finder/Explorer.
- **Shrinks Into a Tiny Bar (`292×54`)** — Using an external AI agent (Claude Desktop, Claude Code, Cursor, Antigravity) to control Figma via MCP? Click the **Collapse** button in the top-right to tuck the plugin into a tiny status bar while keeping the MCP bridge running.
- **Always Up-to-Date Models** — Automatically syncs live models from your installed AI apps (including **Claude Opus 5.6 / Extra**, **GPT / Codex**, **Gemini**, and **Ollama**) with zero hardcoded lists.
- **Bilingual UI + Resizable Window** — Switch between **English** and **Persian (RTL)**, **Light / Dark** themes, drag the bottom-right corner to resize, and keep your chat history saved per Figma file.

<p align="center">
  <img src="assets/showcase-features.png" alt="Settings with Auto-Detected AI CLIs, Interactive Setup Guide, and Creator Card" width="100%" />
</p>

---

## 🤖 Supported AI Apps

Only the apps **actually installed on your computer** appear in your menu — nothing cluttered:

| AI App | Command | How Models Stay Updated |
| :--- | :--- | :--- |
| **Claude Code** | `claude` | Reads Claude Code's live model catalog (`Opus 5.6`, `Sonnet 5.6`, `Fable 5.2`, `Haiku 5.5` + `Extra` / `Max` effort) |
| **Antigravity** | `agy` | Live streaming steps + `agy models` auto-discovery |
| **OpenAI Codex (ChatGPT)** | `codex` | Reads Codex's live `models_cache.json` + reasoning effort tiers |
| **Cursor Agent** | `cursor-agent` | Live `cursor-agent models` (hidden when not signed in) |
| **Gemini CLI** | `gemini` | Reads your local Gemini CLI configuration |
| **Ollama (Offline)** | `ollama` | Runs 100% offline local models via `ollama list` |
| **Custom CLI** | Any command | Plug in any custom command template (`my-cli -p {prompt}`) |

---

## 🛟 Quick Help

- **It says "Bridge offline" or port 9444 isn't reachable:** Re-run Step 2 (`bash bridge/install-bridge.sh` on Mac, or `bridge\install-bridge.ps1` on Windows). Make sure **Python 3.9+** is installed.
- **No AI models show up in the dropdown:** Click the small **`↻`** refresh icon inside the Model menu, or make sure you've signed in to at least one CLI (like `claude` or `agy`) in Terminal once.
- **Can I use this ONLY as a `figma-console-mcp` bridge?** Yes! Click the **Collapse** button in the top-right to shrink it to the `292×54` MCP bar.

---

<details>
<summary><strong>🛠️ For Developers: Local Image API, Architecture, Security &amp; Automated Tests</strong></summary>

### Local & Remote Image Import (No `manifest.json` Edits)
Both in-plugin chat and external MCP clients (`figma_execute`, `figma_set_image_fill`) can load local paths or external URLs directly via `figma.createImageAsync(...)`. `code.js` transparently proxies calls through `ui.html` → `http://127.0.0.1:9444/image` and automatically transcodes **WebP, AVIF, HEIC, BMP, and TIFF** to PNG/JPEG in memory:

```javascript
const localImg = await figma.createImageAsync('/path/to/photo.jpg');
const webImg = await figma.createImageAsync('https://example.com/hero.webp');
rect.fills = [{ type: 'IMAGE', scaleMode: 'FILL', imageHash: localImg.hash }];
```

### Architecture
```text
Figma Desktop Canvas ◄──► code.js (Async Plugin API + Proxy Image Bridge + MCP Bridge)
                            ├── ws://localhost:9223–9232 ──► figma-console-mcp (External AI Agents)
                            └── ui.html ──► http://127.0.0.1:9444 (bridge/bridge_daemon.py)
                                              └── Local CLIs (agy · claude · codex · cursor · gemini · ollama)
```

### Security & Privacy
- **Zero API Keys Stored:** No API keys are requested, saved, or sent anywhere.
- **Loopback-Only Bridge:** Binds strictly to `127.0.0.1:9444` (never `0.0.0.0`).
- **Strict Origin / CORS Allowlist:** Allows only `Origin: null` (Figma plugin iframe), `localhost`/`127.0.0.1`, and `figma.com`; untrusted web origins receive `HTTP 403`.
- **SSRF & Sensitive Path Guards on `/image`:** Resolves DNS to block loopback/private/link-local IPs on remote URLs, verifies image magic bytes, canonicalizes symlinks, and blocks sensitive directories (`~/.ssh`, `~/.aws`, `~/.gnupg`, `~/Library/Keychains`, `/etc`, etc.).
- **Bounded Resources:** Caps `POST` bodies at `32 MB`, images at `25 MB`, prunes old temp files in `.bridge-tmp`, and bounds completed job history.

### Clone from Source & Run Tests
```bash
git clone https://github.com/Hesvm/figma-ai-copilot.git
cd figma-ai-copilot

# Run all 19 automated tests (zero external test dependencies)
python3 -m unittest discover -s tests -v
node --test tests/test_plugin_integrity.mjs
```
All tests run automatically on every push and pull request via [`.github/workflows/ci.yml`](.github/workflows/ci.yml).

</details>

---

<div align="center">

Built by **Hesam** (`Product Builder`) — [GitHub (`@Hesvm`)](https://github.com/Hesvm) · [X (`@hesvvm`)](https://x.com/hesvvm)  
[MIT License](LICENSE) · [Third-Party Notices](THIRD_PARTY_NOTICES.md) *(includes Desktop Bridge derived from `southleft/figma-console-mcp` under MIT & SIL OFL fonts)*

</div>
