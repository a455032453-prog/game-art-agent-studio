<div align="center">

<p>
  <a href="./README.md">🇨🇳 简体中文</a> &nbsp;|&nbsp; <strong>🇺🇸 English (Current)</strong>
</p>

# 🎮 Game Art Agent Studio v4 — Open-Source AI 2.5D Sprite & Animation Workbench

**One-Line Game Conception → 45° Transparent Portrait → 8-Direction Laser Auto-Slicer → Anti-Floating 8/12-Frame Sprite Sheets → Voice & CC0 SFX → Drag & Play in Unity / Godot / Cocos**

[![License: MIT](https://img.shields.io/badge/License-MIT-2ee59d.svg)](./LICENSE)
[![Windows Portable EXE](https://img.shields.io/badge/Windows-Double--Click%20EXE-00e5ff.svg)](#1-installation-quality--30-second-quick-start)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776ab.svg)](#option-2-run-from-source--build-exe)
[![Unity | Godot | Cocos](https://img.shields.io/badge/Engine-Unity%20%7C%20Godot%20%7C%20Cocos-ffd166.svg)](#5-engine-ready-asset-bundle-structure)
[![Developer Site](https://img.shields.io/badge/More%20Source%20Code-www.jck123.cn-ff5a79.svg)](https://www.jck123.cn)
[![Game Agent API Hub](https://img.shields.io/badge/Game%20Agent%20API%20Hub-api.159p.vip-a855f7.svg)](https://api.159p.vip)

<br/>

<img src="./docs/assets/cover_hero_16x9.png" width="920" alt="Game Art Agent Studio v4 Hero Cover" />

<br/>

> **📺 Full 45-Second Interactive Showcase & Live Animated GIFs**:
> Watch the complete real-asset production pipeline — from batch game conception & Genesis Forge holographic loading to 360° character compass slicing, anti-floating 12-frame animations, locked vault refinement, and live 2.5D RPG boss combat.

<p align="center">
  <img src="./docs/assets/gif_03_actions_antifloat.gif" width="49%" alt="Character Motion Afterimage Loader and Anti-Floating 12-Frame Animations GIF" />
  <img src="./docs/assets/gif_05_engine_export_play.gif" width="49%" alt="Export SpriteSheet into 2.5D Game Engine Boss Battle GIF" />
</p>

</div>

---

## 📦 1. Installation Quality & 30-Second Quick Start

> **Installation & Runtime Quality Guarantees**:
> - ✅ **Zero-Port Native Desktop Architecture**: Powered by `PyWebView (Edge WebView2)` native IPC with Base64 memory transfer — **0 open TCP ports**, zero firewall warnings, zero port conflicts.
> - ✅ **Pre-Locked High-Speed Default AI Gateway**: The official unified AI gateway is hardcoded and locked out-of-the-box (supporting `tt-image-2.6`, `tt-image-2.5`, `banana-3`, `doubao-seedream-5-5-261028`, `tt-6.3-astra`, and `gem-3.1-flash`) — no manual proxy configuration required.
> - ✅ **100% Privacy-Clean Release**: Zero embedded personal keys or databases; first launch auto-creates a clean local SQLite workspace and guides you step-by-step to plug in your own API key.
> - 💻 **System Requirements**: Windows 10 / 11 (64-bit, double-click `游戏角色美术工作台.exe` to launch immediately); Python `3.10 ~ 3.12` for running from source.

### Option 1: Double-Click Windows Portable EXE (Recommended)
1. Download the release package (from GitHub Releases or **[www.jck123.cn](https://www.jck123.cn)**) and extract it to any folder.
2. Double-click **`游戏角色美术工作台.exe`** to open the zero-port desktop studio.
3. **Guided First-Run AI API Key Setup**:
   - On first launch without a key, a top banner immediately prompts you to click **Get API Key (`ai.jck123.cn`)**.
   - Register/sign in at **[https://ai.jck123.cn](https://ai.jck123.cn)**, copy your `sk-...` key, open **Settings (`⚙️ 接口与模型配置`)**, paste the key, and click **Save & Verify Balance** — you are ready to generate!

<p align="center">
  <img src="./docs/assets/v4_10_settings.png" width="840" alt="Locked Default AI Gateway and ai.jck123.cn API Key Setup" />
</p>

### Option 2: Run from Source / Build EXE
```bash
# 1. Clone the repository
git clone https://github.com/a455032453-prog/game-art-agent-studio.git
cd game-art-agent-studio

# 2. Install Python dependencies (Python 3.10 - 3.12 recommended)
pip install -r requirements.txt

# 3. Launch the zero-port desktop workbench
python main.py

# 4. (Optional) Build standalone single-file Windows EXE
python build_exe.py
```

---

## ✨ 2. Feature Highlights

| Module | Capabilities | Production Impact |
|---|---|---|
| **🗺️ Step 0 Batch Game Roster Planner** | Configure genre, heroes, NPCs & categorized monster counts; 1-click AI worldbuilding & batch generation queue | Lock a consistent art direction across your entire cast |
| **🎨 Step 1 45° Portrait & Clean Alpha** | 5 presets (Chibi 2.5D / Dark Fantasy / Xianxia / Retro Pixel Art / Anime Cel); pixel mode enforces crisp hard-edge matting | Zero green halo, clean `512×512` RGBA master sprite |
| **🧭 Step 2 Single-Call 4×2 8-Direction Slicer** | Dual remote + local Base64 reference generates all 8 angles in **1 single image call**, auto-sliced to `128/256/512` | **87.5% cost reduction** with rock-solid angle consistency |
| **⚡ Step 3 Anti-Floating 8/12-Frame Actions** | 7 built-in actions + custom AI-choreographed actions; **torso-core lock + global scale lock + 2.5D ground contact shadow** | Zero character shrinkage during huge spell VFX, zero vertical drift |
| **✨ Dual-Mode Holographic AI Forge Loader** | **Genesis Forge** holo-rings for new characters; **Character-Empowered** loader places your real character sprite center-stage with 360° compass, dual afterimages, or audio equalizer | Crisp real-time feedback on every stage & frame slot |
| **🔒 Locked Thumbnail Vault & Version Rollback** | Archive full sets as rich cards (4-angle mini strip + **hover GIF preview**), lock finalized sets with **`🔒`**, expand drawer for inline edits & **free instant rollback to any snapshot** | Never lose a great generation — iterate with total confidence |
| **🎙️ Voice, 320 CC0 SFX & Real-Time Ledger** | Built-in AI voice lines, AI skill SFX & 48kHz CC0 WAV browser; automatic verified cost logging per step | Complete visual + audio asset bundle with transparent cost receipts |

---

## 🎬 3. Interactive Feature Demos (Real Generated Assets + GIFs)

### 1. Batch Conception & Genesis Forge 45° Portrait
<p align="center">
  <img src="./docs/assets/gif_01_genesis_portrait.gif" width="880" alt="Genesis Forge Holographic Loader and 45-Degree Portrait GIF" />
</p>

### 2. Selected-Character 360° Compass Loader → 8-Direction Laser Slicer
<p align="center">
  <img src="./docs/assets/gif_02_dir8_slicer.gif" width="880" alt="Selected Character 360-Degree Compass Loader and 4x2 Slicer GIF" />
</p>

### 3. Selected-Character Motion Afterimage → 12-Frame Anti-Floating Sequences
<p align="center">
  <img src="./docs/assets/gif_03_actions_antifloat.gif" width="880" alt="12-Frame Anti-Floating Animation Sequence Generator GIF" />
</p>

### 4. Locked Thumbnail Vault, Inline AI Refiner & Version Rollback
<p align="center">
  <img src="./docs/assets/gif_04_vault_lock_refine.gif" width="880" alt="Character Thumbnail Vault Lock and Expandable AI Refiner GIF" />
</p>

### 5. One-Click Engine Export → Playable 2.5D Pixel RPG Combat
<p align="center">
  <img src="./docs/assets/gif_05_engine_export_play.gif" width="880" alt="Export SpriteSheet to 2.5D Game Engine Live Battle GIF" />
</p>

---

## 📖 4. Step-by-Step Usage Guide

1. **API Key Setup (First Run)**: Launch `游戏角色美术工作台.exe` → open **Settings** → click **Get API Key (`ai.jck123.cn`)** → paste your `sk-...` key and click **Save & Verify Balance**.
2. **Batch Roster Planning (Step 0)**: Choose your game style & entity counts → generate worldbuilding & full roster → run batch portrait queue.
3. **45° Portrait & 8-Direction Slicing (Steps 1–2)**: Confirm your 45° RGBA portrait → generate all 8 directions in one 4×2 call and inspect on the 360° turntable.
4. **One-Click 8/12-Frame Animations (Step 3)**: Pick direction & actions → run batch sequence generation → verify grounded feet on the `PIVOT (0.50, 0.86)` anti-floating player.
5. **Lock Vault & Refine**: Lock finished characters with **`🔒`** to prevent overwrites; expand any card to tweak prompts, run 1-click AI refinements, or restore any prior version snapshot for free.
6. **Export to Engine**: Click **Export Asset Bundle** and drop the standardized folder straight into Unity, Godot, or Cocos.

---

## 📂 5. Engine-Ready Asset Bundle Structure

```text
exports/<timestamp>-<character_name>/
├── 01_concept/portrait_rgba.png          # 512×512 clean transparent 45° portrait
├── 02_directions_8/                      # 4×2 sheet + dir_S..SE.png (8 unified 256px RGBA)
├── 03_animations/<action_name>/
│   ├── frames/frame_00..11.png           # 8/12 anti-floating grounded transparent frames
│   ├── spritesheet.png                   # Horizontal engine-ready SpriteSheet
│   ├── frames.json                       # Pivot (0.50, 0.86), FPS & slice metadata
│   └── preview.gif                       # Transparent animated preview GIF
├── 04_audio/                             # AI voice lines + bound open-source CC0 WAV SFX
├── character_bible.json                  # Bilingual character bible & visual anchor
└── 本次工作流消费汇总.md                   # Complete model cost receipt
```

---

## 🌐 Original Developer & Official Ecosystem

Developed & open-sourced by **JCK Source Hub**. Star this repo and visit the original developer site for more AI Agent tools and standalone builds:

| Resource | Direct Link | Description |
|---|---|---|
| 🏠 **Original Developer Site & More Source Code** | **[https://www.jck123.cn](https://www.jck123.cn)** | JCK Source Hub — Original developer portal for portable packages, tutorials & open-source Agent tools |
| ⚡ **AI API Gateway & Game Agent Hub** | **[https://api.159p.vip](https://api.159p.vip)** | High-speed multimodal AI API gateway optimized for game art & autonomous Agent development |
| 🔑 **API Key Portal & Model Pricing** | **[https://ai.jck123.cn](https://ai.jck123.cn)** | Get plug-and-play `sk-...` API keys and check live pricing across image, chat & audio models |
