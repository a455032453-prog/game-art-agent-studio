/* ============================================================================
 * 游戏角色美术创作 Agent 工作台 v3 — 零端口桌面前端控制引擎
 * 升级：
 * - 完整角色生成记录保留（asset_versions）+ 缩略图一键免费回滚
 * - 整套角色缩略图锁定归档库（view-vault + 项目页已生成缩略图墙）
 * - 一键展开角色总览/预览/AI定向优化/实时动作播放/版本回滚抽屉（#char-drawer）
 * ============================================================================ */

const state = {
  meta: null,
  settings: {},
  projects: [],
  activeProject: null,
  characters: [],
  activeCharId: null,
  charDetail: null,
  assetVersions: [],
  actionPresets: [],
  actionSheets: [],
  activeAction: null,
  audioAssets: [],
  costChar: null,
  costGlobal: null,
  modelCatalog: [],
  catalogFilter: "all",
  ledgerScope: "char",
  vaultFilter: "all",
  portraitViewMode: "rgba",
  dir8SheetViewMode: "rgba",
  selectedActionDir: "SE",
  selectedActionId: "walk",
  batchActionScope: "current_dir",
  batchActionChecked: new Set(["idle", "walk", "attack", "hit"]),
  rosterSelectedUids: new Set(),
  rosterBatchRunning: false,
  rosterBatchAbort: false,
  actionBatchRunning: false,
  actionBatchAbort: false,
  sfxActionFilter: "all",
  lastExportDir: "",
  // Main View 3 Sprite Canvas Player
  player: {
    playing: true,
    fps: 12,
    frameIdx: 0,
    images: [],
    bgMode: "checker",
    showCrosshair: true,
    timerId: null,
  },
  // Expandable Character Inspector Drawer state & mini animator
  drawer: {
    open: false,
    detail: null,
    verFilter: "all",
    activeActionId: null,
    playing: true,
    fps: 12,
    frameIdx: 0,
    images: [],
    timerId: null,
  },
};

const $ = (sel) => document.querySelector(sel);
const $$ = (sel) => Array.from(document.querySelectorAll(sel));

function esc(str) {
  return String(str ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function fmtCost(v) {
  return Number(v || 0).toFixed(4);
}

function unitStr() {
  return (state.settings && state.settings.last_balance_unit) || "算力";
}

function toast(msg, kind = "info") {
  const box = $("#toast-container");
  const el = document.createElement("div");
  el.className = `toast ${kind}`;
  el.textContent = msg;
  box.appendChild(el);
  setTimeout(() => el.remove(), 4200);
}

const holoLoader = {
  timerId: null,
  tickId: null,
  startTs: 0,
  stepIdx: 0,
  slotIdx: 0,
  previewMode: false,
};

const HOLO_PRESETS = {
  genesis: {
    pill: "✦ GENESIS FORGE · 创世角色铸造舱",
    steps: ["① 语义锚点解析", "② 45° 造型构图", "③ 绿幕零毛边抠图", "④ 历史快照归档"],
    slots: ["CONCEPT", "ANCHOR", "45° POSE", "CHROMA", "RGBA 512"],
  },
  dir8: {
    pill: "🧭 360° COMPASS FORGE · 所选角色八方位铸造",
    steps: ["① 锁死角色立绘锚点", "② 4×2 全景视角推演", "③ 激光网线自动切片", "④ 躯干中心统一校准"],
    slots: ["S", "SW", "W", "NW", "N", "NE", "E", "SE"],
  },
  action: {
    pill: "⚡ MOTION AFTERIMAGE · 所选角色序列帧充能",
    steps: ["① 挂载对应方向参考图", "② 生物力学逐格推演", "③ 防漂浮接地锁稳", "④ 合成合图与动图"],
    slots: ["F01", "F02", "F03", "F04", "F05", "F06", "F07", "F08"],
  },
  optimize: {
    pill: "✨ REFORGE PRISM · 所选角色定向精修重塑",
    steps: ["① 自动快照保护旧版", "② 改写视觉一致锚点", "③ 携带原图精准重绘", "④ 刷新透明定妆资产"],
    slots: ["BACKUP", "REWRITE", "IMG2IMG", "DESPILL", "ARCHIVE"],
  },
  audio: {
    pill: "🎙️ SONIC RESONANCE · 所选角色声波合成",
    steps: ["① 角色音色情绪建模", "② 高采样音频波形生成", "③ 响度动态平衡处理", "④ 自动绑定角色资产"],
    slots: ["VOICE", "48KHZ", "DSP", "BIND"],
  },
};

function _resolveActiveCharSprite(opts = {}) {
  if (opts.spriteB64) return opts.spriteB64;
  const c = state.charDetail || {};
  if (opts.mode === "action" && opts.dirId && c.dir8_frames_view && c.dir8_frames_view[opts.dirId]?.b64) {
    return c.dir8_frames_view[opts.dirId].b64;
  }
  if (c.concept_rgba_b64) return c.concept_rgba_b64;
  const firstWithThumb = (state.characters || []).find((x) => x.thumb_b64);
  return firstWithThumb ? firstWithThumb.thumb_b64 : "";
}

function setLoading(show, title = "AI 正在处理中...", sub = "完成后将自动防抖抠图、留存历史版本并精确记账", opts = {}) {
  const ov = $("#loading-overlay");
  if (!ov) return;
  if (holoLoader.timerId) { clearInterval(holoLoader.timerId); holoLoader.timerId = null; }
  if (holoLoader.tickId) { clearInterval(holoLoader.tickId); holoLoader.tickId = null; }

  if (!show) {
    holoLoader.previewMode = false;
    $("#btn-close-preview-loader")?.classList.add("hidden");
    $("#holo-preview-bar")?.classList.add("hidden");
    ov.classList.add("hidden");
    return;
  }

  let mode = opts.mode || "genesis";
  const sprite = mode === "genesis" ? "" : _resolveActiveCharSprite({ ...opts, mode });
  // If a character-empowered mode has no sprite yet, gracefully fall back to Genesis Forge
  if (mode !== "genesis" && !sprite) mode = "genesis";

  const preset = HOLO_PRESETS[mode] || HOLO_PRESETS.genesis;
  const frameCnt = Number(opts.frameCount || 8);
  const slots = mode === "action"
    ? Array.from({ length: Math.min(12, Math.max(4, frameCnt)) }, (_, i) => `F${String(i + 1).padStart(2, "0")}`)
    : preset.slots;

  ov.dataset.mode = mode;
  $("#holo-mode-pill").textContent = opts.pill || preset.pill;
  $("#loading-title").textContent = title;
  $("#loading-sub").textContent = sub;

  const isGenesis = mode === "genesis";
  $("#holo-genesis-rig").classList.toggle("hidden", !isGenesis);
  $("#holo-char-rig").classList.toggle("hidden", isGenesis);
  if (!isGenesis && sprite) {
    $("#holo-char-img").src = sprite;
    $("#holo-ghost-left").src = sprite;
    $("#holo-ghost-right").src = sprite;
    const isPix = (state.charDetail && state.charDetail.style_id === "pixel");
    $("#holo-char-img").classList.toggle("pixelated", isPix);
  }

  // Build 4 pipeline steps & bottom slot rail
  const stepsEl = $("#holo-steps");
  stepsEl.innerHTML = (opts.steps || preset.steps)
    .map((s, idx) => `<div class="holo-step ${idx === 0 ? "active" : ""}">${esc(s)}</div>`)
    .join("");
  const railEl = $("#holo-slot-rail");
  railEl.innerHTML = slots
    .map((sl, idx) => `<span class="holo-slot ${idx === 0 ? "active" : ""}">${esc(sl)}</span>`)
    .join("");

  const isPreview = Boolean(opts.preview);
  holoLoader.previewMode = isPreview;
  $("#btn-close-preview-loader").classList.toggle("hidden", !isPreview);
  $("#holo-preview-bar").classList.toggle("hidden", !isPreview);

  holoLoader.startTs = Date.now();
  holoLoader.stepIdx = 0;
  holoLoader.slotIdx = 0;
  $("#holo-timer").textContent = "00:00.0s";
  $("#holo-progress-bar").style.width = "16%";
  ov.classList.remove("hidden");

  // 100ms timer ticker
  holoLoader.timerId = setInterval(() => {
    const sec = (Date.now() - holoLoader.startTs) / 1000;
    const mm = String(Math.floor(sec / 60)).padStart(2, "0");
    const ss = (sec % 60).toFixed(1).padStart(4, "0");
    $("#holo-timer").textContent = `${mm}:${ss}s`;
  }, 100);

  // 550ms stage/compass/slot animation ticker
  holoLoader.tickId = setInterval(() => {
    const stepNodes = $$("#holo-steps .holo-step");
    const slotNodes = $$("#holo-slot-rail .holo-slot");
    const compassNodes = $$("#holo-dir8-compass .compass-node");

    holoLoader.slotIdx = (holoLoader.slotIdx + 1) % Math.max(1, slotNodes.length);
    slotNodes.forEach((el, i) => {
      el.classList.toggle("active", i === holoLoader.slotIdx);
      el.classList.toggle("done", i < holoLoader.slotIdx);
    });
    if (mode === "dir8" && compassNodes.length) {
      const cIdx = holoLoader.slotIdx % compassNodes.length;
      compassNodes.forEach((el, i) => el.classList.toggle("lit", i === cIdx));
    }

    const elapsedSec = (Date.now() - holoLoader.startTs) / 1000;
    const sIdx = Math.min(stepNodes.length - 1, Math.floor(elapsedSec / 2.2));
    stepNodes.forEach((el, i) => {
      el.classList.toggle("done", i < sIdx);
      el.classList.toggle("active", i === sIdx);
    });
    const pct = Math.min(94, 18 + Math.round(elapsedSec * 7.5));
    $("#holo-progress-bar").style.width = `${pct}%`;
  }, 480);
}

function openLoaderPreview(mode = "genesis") {
  const cname = (state.charDetail && state.charDetail.name) || "当前角色";
  const samples = {
    genesis: ["✨ 创世铸造模式 · 正在生成 45° 定妆立绘...", "尚未生成角色图时启用：三重全息星环 + 骨架能量扫描 + 自动绿幕抠图"],
    dir8: [`🧭 所选角色赋能 · 正在为「${cname}」推演八方位...`, "以所选角色真实立绘为核心：360° 八方位罗盘逐点充能 + 4×2 激光自动切片"],
    action: [`⚡ 所选角色赋能 · 正在为「${cname}」生成 12 帧动作...`, "真实方向立绘 + 双色能量残影分身 + 2.5D 接地防漂浮帧槽充能"],
    optimize: [`✨ 所选角色赋能 · 正在定向重塑「${cname}」细节...`, "星穹重塑滤镜舱 + 旧版本自动快照保护，随时免费回滚对比"],
    audio: [`🎙️ 所选角色赋能 · 正在为「${cname}」合成角色语音...`, "所选角色声波共振舞台 + 48kHz 音频波形实时动态合成"],
  };
  const [t, s] = samples[mode] || samples.genesis;
  setLoading(true, t, s, {
    mode,
    dirId: state.selectedActionDir || "W",
    frameCount: 12,
    preview: true,
  });
}

function updateKeyBannerVisibility() {
  const hasKey = Boolean(state.settings && String(state.settings.api_key || "").trim().length > 6);
  $("#global-key-banner")?.classList.toggle("hidden", hasKey);
}

function openPortalUrl(kind) {
  const links = (state.meta && state.meta.portal_links) || {};
  const map = {
    key: links.api_key_portal || "https://ai.jck123.cn",
    pricing: links.pricing_portal || "https://ai.jck123.cn/api/pricing",
    source: links.source_hub || "https://www.jck123.cn",
    gateway: links.agent_gateway || "https://api.159p.vip",
  };
  api("open_external_url", map[kind] || "https://ai.jck123.cn").catch((e) => toast(e.message, "err"));
}

async function api(method, ...args) {
  const bridge = window.pywebview && window.pywebview.api;
  if (!bridge || typeof bridge[method] !== "function") {
    throw new Error(`桌面桥接方法未就绪: ${method}`);
  }
  const res = await bridge[method](...args);
  if (!res || !res.ok) {
    throw new Error((res && res.error) || "操作失败");
  }
  return res.data;
}

function estimateImgPrice(modelId) {
  const map = { "tt-image-2.6": 0.0185, "tt-image-2.5": 0.015, "banana-3": 0.025, "doubao-seedream-5-5-261028": 0.02 };
  const found = (state.modelCatalog || []).find((m) => m.model_name === modelId);
  if (found && found.observed_avg_cost > 0) return found.observed_avg_cost;
  return map[modelId] || 0.0185;
}

// ==================== Navigation ====================

function switchView(viewName) {
  $$(".nav-item").forEach((b) => b.classList.toggle("active", b.dataset.view === viewName));
  $$(".view").forEach((v) => v.classList.toggle("active", v.id === `view-${viewName}`));
  if (viewName === "billing") {
    renderBillingView();
  } else if (viewName === "audio") {
    loadCc0Sfx();
  } else if (viewName === "actions") {
    renderActionDirPicker();
    renderBatchActionChecks();
  } else if (viewName === "vault") {
    renderVaultView();
  }
  updateLockBannerVisibility(viewName);
}

function currentActiveView() {
  return $(".nav-item.active")?.dataset.view || "project";
}

function updateLockBannerVisibility(viewName = null) {
  const vn = viewName || currentActiveView();
  const isLocked = Boolean(state.charDetail && Number(state.charDetail.is_locked) === 1);
  const editViews = ["concept", "dir8", "actions"];
  $("#global-lock-banner").classList.toggle("hidden", !(isLocked && editViews.includes(vn)));
}

// ==================== Bootstrap ====================

async function initApp() {
  try {
    const data = await api("bootstrap");
    state.meta = data;
    state.settings = data.settings || {};
    state.projects = data.projects || [];
    state.characters = data.characters || [];
    state.actionPresets = data.action_presets || [];
    state.modelCatalog = data.model_catalog || [];
    state.costGlobal = data.cost_global || null;

    populateSelects();
    renderGameTypePills();
    renderStyleCards();
    renderActionPresetPills();
    renderBatchActionChecks();
    renderSettingsForm();
    updateKeyBannerVisibility();
    renderCharacterSidebar();
    renderVaultView();
    initProjectWorkspace();
    updateHud();

    if (state.characters.length > 0) {
      await selectCharacter(state.characters[0].id);
    } else {
      await createNewCharacter(true);
    }

    refreshBalance(true);
  } catch (e) {
    toast("初始化失败：" + e.message, "err");
  }
}

function populateSelects() {
  const imgOpts = (state.meta.image_models || [])
    .map((m) => `<option value="${esc(m.id)}">${esc(m.name)}</option>`)
    .join("");
  ["#sel-proj-img-model", "#sel-portrait-model", "#sel-dir8-model", "#sel-act-model", "#set-image-model", "#sel-drw-opt-model"].forEach((id) => {
    const el = $(id);
    if (el) {
      el.innerHTML = imgOpts;
      el.value = state.settings.image_model || "tt-image-2.6";
    }
  });

  const styleOpts = (state.meta.art_styles || [])
    .map((s) => `<option value="${esc(s.id)}">${esc(s.name)}</option>`)
    .join("");
  const pStyle = $("#sel-proj-style");
  if (pStyle) {
    pStyle.innerHTML = styleOpts;
    pStyle.value = state.settings.default_style || "q_cartoon";
  }

  const ttsOpts = (state.meta.audio_models || [])
    .filter((m) => m.kind === "tts")
    .map((m) => `<option value="${esc(m.id)}">${esc(m.name)}</option>`)
    .join("");
  ["#sel-tts-model", "#set-tts-model"].forEach((id) => {
    const el = $(id);
    if (el) {
      el.innerHTML = ttsOpts;
      el.value = state.settings.tts_model || "doubao-seed-tts-3.0";
    }
  });

  const sfxOpts = (state.meta.audio_models || [])
    .filter((m) => m.kind === "sfx")
    .map((m) => `<option value="${esc(m.id)}">${esc(m.name)}</option>`)
    .join("");
  const sfxSel = $("#sel-aisfx-model");
  if (sfxSel) sfxSel.innerHTML = sfxOpts;
}

// ==================== CHARACTER VAULT (Thumbnail Cards + Lock Archive) ====================

function renderVaultView() {
  const lockedCnt = state.characters.filter((c) => Number(c.is_locked) === 1).length;
  $("#nav-vault-badge").textContent = lockedCnt > 0 ? `🔒${lockedCnt}/${state.characters.length}` : String(state.characters.length);

  const q = ($("#inp-vault-search")?.value || "").trim().toLowerCase();
  const filtered = state.characters.filter((c) => {
    const locked = Number(c.is_locked) === 1;
    if (state.vaultFilter === "locked" && !locked) return false;
    if (state.vaultFilter === "unlocked" && locked) return false;
    if (["hero", "npc", "monster"].includes(state.vaultFilter) && c.role_category !== state.vaultFilter) return false;
    if (q) {
      const hay = `${c.name} ${c.role_title || ""} ${c.project_title || ""} ${c.role_sub_type || ""}`.toLowerCase();
      if (!hay.includes(q)) return false;
    }
    return true;
  });

  $("#lbl-vault-stats").textContent = `共 ${state.characters.length} 个角色（🔒 已锁定定稿 ${lockedCnt} 个 · 当前显示 ${filtered.length} 个）`;
  const grid = $("#vault-grid");
  if (!filtered.length) {
    grid.innerHTML = `<div class="panel-card" style="grid-column:1/-1;"><div class="empty-hint"><div class="empty-ico">🗂️</div><div>暂无匹配的角色资产</div><div class="empty-sub">在「0. 游戏立项与批量生成」或「1. 人设与45°定妆」中生成角色后，会自动归档到这里</div></div></div>`;
    return;
  }

  grid.innerHTML = filtered
    .map((c) => {
      const locked = Number(c.is_locked) === 1;
      const rc = c.role_category || "hero";
      const roleTxt = c.role_sub_type || (rc === "monster" ? "怪物" : rc === "npc" ? "NPC" : "主角");
      const thumb = c.thumb_b64
        ? `<img class="vault-main-img ${c.style_id === "pixel" ? "pixelated" : ""}" src="${c.thumb_b64}" data-static="${c.thumb_b64}" data-gif="${c.preview_gif_b64 || ""}" alt="${esc(c.name)}" />`
        : `<div class="empty-sub" style="font-size:34px;">${rc === "monster" ? "👹" : rc === "npc" ? "🏪" : "🧑"}</div>`;
      const miniDirs = Array.isArray(c.dir8_mini_thumbs) && c.dir8_mini_thumbs.length
        ? `<div class="vault-mini-dir-row">${c.dir8_mini_thumbs
            .map(
              (d) =>
                `<div class="vault-mini-dir-cell checker-bg"><img class="${c.style_id === "pixel" ? "pixelated" : ""}" src="${d.b64}" alt="${esc(d.id)}" /><span>${esc(d.id)}</span></div>`
            )
            .join("")}</div>`
        : "";
      return `
        <div class="vault-card ${locked ? "is-locked" : ""}" data-vcid="${c.id}">
          <div class="vault-thumb-box checker-bg" data-expand-cid="${c.id}" title="${c.preview_gif_b64 ? "悬停播放动作动图 · 点击展开详情与优化" : "点击展开完整预览、AI优化与版本记录"}">
            ${thumb}
            <div class="vault-top-left">
              <span class="role-tag role-${esc(rc)}">${esc(roleTxt)}</span>
              ${c.project_title ? `<span class="v-chip">${esc(c.project_title)}</span>` : ""}
            </div>
            <div class="vault-top-right">
              <span class="lock-pill ${locked ? "locked" : ""}">${locked ? "🔒 已锁定" : "🔓 编辑中"}</span>
            </div>
            ${c.is_full_set ? `<span class="vault-full-badge">★ 整套已齐</span>` : ""}
            ${c.preview_gif_b64 ? `<span class="vault-gif-pill">▶ 悬停动图</span>` : ""}
          </div>
          ${miniDirs}
          <div class="vault-card-title">
            <span style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap;">${esc(c.name)}</span>
            <span class="mono gold" style="font-size:11px;">${fmtCost(c.total_cost)} ${esc(unitStr())}</span>
          </div>
          <div class="vault-chips">
            <span class="v-chip ${c.has_portrait ? "ok" : ""}">${c.has_portrait ? "✓ 定妆" : "待定妆"}</span>
            <span class="v-chip ${c.has_dir8 ? "ok" : ""}">${c.has_dir8 ? "✓ 8方位" : "待8方位"}</span>
            <span class="v-chip ${c.actions_count > 0 ? "ok" : ""}">${c.actions_count || 0} 动作</span>
            <span class="v-chip ${c.audios_count > 0 ? "ok" : ""}">${c.audios_count || 0} 音效</span>
            <span class="v-chip">📜 ${c.versions_count || 0} 版</span>
          </div>
          <div class="vault-card-foot">
            <button class="btn btn-cyan btn-sm grow" data-expand-cid="${c.id}">🔍 展开预览 / 优化</button>
            <button class="btn ${locked ? "btn-ghost" : "btn-gold"} btn-sm" data-lock-cid="${c.id}" data-lock-next="${locked ? "0" : "1"}" title="${locked ? "解锁修改" : "锁定定稿防误覆写"}">${locked ? "🔓" : "🔒"}</button>
          </div>
        </div>`;
    })
    .join("");

  grid.querySelectorAll(".vault-thumb-box").forEach((box) => {
    const img = box.querySelector(".vault-main-img");
    if (img && img.dataset.gif) {
      box.onmouseenter = () => { img.src = img.dataset.gif; };
      box.onmouseleave = () => { img.src = img.dataset.static; };
    }
  });
  grid.querySelectorAll("[data-expand-cid]").forEach((el) => {
    el.onclick = () => openCharacterDrawer(Number(el.dataset.expandCid));
  });
  grid.querySelectorAll("[data-lock-cid]").forEach((btn) => {
    btn.onclick = (ev) => {
      ev.stopPropagation();
      toggleCharacterLock(Number(btn.dataset.lockCid), btn.dataset.lockNext === "1");
    };
  });
}

async function toggleCharacterLock(charId, locked) {
  try {
    const res = await api("toggle_character_lock", charId, Boolean(locked));
    state.characters = res.characters || state.characters;
    state.projects = res.projects || state.projects;
    if (state.activeProject) {
      const freshProj = state.projects.find((p) => p.id === state.activeProject.id);
      if (freshProj) {
        state.activeProject = JSON.parse(JSON.stringify(freshProj));
        if (locked) {
          // Auto-uncheck locked items from batch roster queue
          (state.activeProject.roster || []).forEach((r) => {
            if (r.character_id === charId) state.rosterSelectedUids.delete(r.uid);
          });
        }
        renderRosterList();
      }
    }
    if (state.activeCharId === charId && state.charDetail) {
      state.charDetail = res.character;
      updateTopbarLockButton();
      updateLockBannerVisibility();
    }
    if (state.drawer.open && state.drawer.detail && state.drawer.detail.character.id === charId) {
      state.drawer.detail.character = res.character;
      renderDrawerHeaderAndOverview();
    }
    renderCharacterSidebar();
    renderVaultView();
    toast(locked ? "🔒 已锁定该角色定稿（已开启防误覆写与防删除保护）" : "🔓 已解锁该角色，现在可自由精修或重绘", "ok");
  } catch (e) {
    toast(e.message, "err");
  }
}

async function lockAllCompleted(projectId = null) {
  try {
    const res = await api("lock_all_completed_characters", projectId);
    state.characters = res.characters || state.characters;
    state.projects = res.projects || state.projects;
    if (state.activeProject) {
      const freshProj = state.projects.find((p) => p.id === state.activeProject.id);
      if (freshProj) {
        state.activeProject = JSON.parse(JSON.stringify(freshProj));
        (state.activeProject.roster || []).forEach((r) => {
          if (r.is_locked) state.rosterSelectedUids.delete(r.uid);
        });
        renderRosterList();
      }
    }
    if (state.activeCharId) {
      const cur = state.characters.find((x) => x.id === state.activeCharId);
      if (cur && state.charDetail) {
        state.charDetail.is_locked = cur.is_locked;
        updateTopbarLockButton();
        updateLockBannerVisibility();
      }
    }
    renderCharacterSidebar();
    renderVaultView();
    toast(`🔒 已一键锁定 ${res.locked_count} 个已完成定妆的角色！`, "ok");
  } catch (e) {
    toast(e.message, "err");
  }
}

// ==================== EXPANDABLE CHARACTER INSPECTOR & OPTIMIZER DRAWER ====================

async function openCharacterDrawer(charId, initialTab = "overview") {
  setLoading(true, "正在展开角色整套档案与历史版本...", "加载定妆图、八方位、动作序列与版本记录");
  try {
    const detail = await api("get_character_detail", charId);
    state.drawer.open = true;
    state.drawer.detail = detail;
    state.drawer.verFilter = "all";
    $("#char-drawer").classList.remove("hidden");
    switchDrawerTab(initialTab);
    renderDrawerAll();
  } catch (e) {
    toast("展开角色失败：" + e.message, "err");
  } finally {
    setLoading(false);
  }
}

function closeCharacterDrawer() {
  state.drawer.open = false;
  if (state.drawer.timerId) clearInterval(state.drawer.timerId);
  $("#char-drawer").classList.add("hidden");
}

function switchDrawerTab(tabName) {
  $$("#drawer-tabs .drw-tab").forEach((b) => b.classList.toggle("active", b.dataset.dtab === tabName));
  $$(".drw-pane").forEach((p) => p.classList.toggle("active", p.id === `drw-pane-${tabName}`));
}

function renderDrawerAll() {
  renderDrawerHeaderAndOverview();
  renderDrawerDir8();
  renderDrawerAnimAndAudio();
  renderDrawerHistory();
}

function renderDrawerHeaderAndOverview() {
  const det = state.drawer.detail;
  if (!det) return;
  const c = det.character;
  const d = c.design || {};
  const locked = Number(c.is_locked) === 1;

  $("#drw-name").textContent = c.name || "未命名角色";
  const rc = c.role_category || "hero";
  const roleCn = c.role_sub_type || (rc === "monster" ? "怪物" : rc === "npc" ? "NPC" : "主角");
  $("#drw-sub").textContent = `${roleCn} · ${c.style_id} · ${c.frame_size}px · ${(det.action_sheets || []).length} 个动作 · ${(det.audio_assets || []).length} 个音频`;

  const mini = $("#drw-thumb");
  if (c.concept_rgba_b64) {
    mini.src = c.concept_rgba_b64;
    mini.classList.remove("hidden");
  } else {
    mini.classList.add("hidden");
  }

  const lp = $("#drw-lock-pill");
  lp.textContent = locked ? "🔒 已锁定定稿" : "🔓 编辑中";
  lp.classList.toggle("locked", locked);

  const lockBtn = $("#btn-drw-lock-toggle");
  lockBtn.textContent = locked ? "🔓 解锁修改" : "🔒 锁定定稿";
  lockBtn.className = `btn ${locked ? "btn-ghost" : "btn-gold"} btn-sm`;

  // Overview portrait
  const pImg = $("#drw-portrait-img");
  const pEmp = $("#drw-portrait-empty");
  if (c.concept_rgba_b64) {
    pImg.src = c.concept_rgba_b64;
    pImg.classList.remove("hidden");
    pEmp.classList.add("hidden");
  } else {
    pImg.classList.add("hidden");
    pEmp.classList.remove("hidden");
  }

  $("#drw-role-title").textContent = `称号：${d.role_title || c.name}`;
  $("#drw-archetype").textContent = `定位：${d.archetype || roleCn}`;
  $("#drw-cost-chip").textContent = `总消费：${fmtCost(det.cost_character?.total_cost || 0)} ${unitStr()}`;
  $("#drw-palette").innerHTML = (Array.isArray(d.color_palette) ? d.color_palette : [])
    .map((hex) => `<span class="p-dot" style="background:${esc(hex)}" title="${esc(hex)}"></span>`)
    .join("");
  $("#inp-drw-name").value = c.name || "";
  $("#inp-drw-appearance").value = d.appearance_cn || c.brief_input || "";
  $("#inp-drw-anchor").value = c.anchor_prompt_en || d.visual_anchor_en || "";
  $("#drw-ver-cnt").textContent = String((det.asset_versions || []).length);

  // Disable inline editing & AI optimization when locked
  ["#inp-drw-name", "#inp-drw-appearance", "#inp-drw-anchor", "#btn-drw-save-manual", "#inp-drw-opt-instr", "#btn-drw-run-opt"].forEach((sel) => {
    const el = $(sel);
    if (el) el.disabled = locked;
  });
  $$("#drw-opt-chips .opt-chip").forEach((ch) => (ch.disabled = locked));
  $("#inp-drw-opt-instr").placeholder = locked
    ? "🔒 该角色已锁定定稿，请先点击右上角「🔓 解锁修改」再执行 AI 定向优化"
    : "例如：把披风和铠甲改成暗黑紫金配色，武器换成发光双刃斧，眼神更凌厉...";
}

async function onDrawerSaveManual() {
  const det = state.drawer.detail;
  if (!det) return;
  const c = det.character;
  try {
    const newName = $("#inp-drw-name").value.trim() || c.name;
    const newApp = $("#inp-drw-appearance").value.trim();
    const newAnc = $("#inp-drw-anchor").value.trim();
    const design = Object.assign({}, c.design || {}, {
      appearance_cn: newApp,
      visual_anchor_en: newAnc,
    });
    const updated = await api("update_character", c.id, {
      name: newName,
      design,
      anchor_prompt_en: newAnc,
    });
    state.drawer.detail.character = updated;
    if (state.activeCharId === c.id) {
      state.charDetail = updated;
      $("#topbar-char-badge").textContent = `当前角色：${updated.name}`;
      renderBibleFields();
    }
    renderDrawerHeaderAndOverview();
    await reloadCharList();
    toast("已保存角色名称与设定微调！", "ok");
  } catch (e) {
    toast(e.message, "err");
  }
}

function renderDrawerDir8() {
  const det = state.drawer.detail;
  if (!det) return;
  const c = det.character;
  const frames = c.dir8_frames_view || {};
  const dirs = (state.meta && state.meta.directions_8) || [];
  const grid = $("#drw-dir8-grid");
  grid.innerHTML = dirs
    .map((d) => {
      const f = frames[d.id];
      const has = f && f.b64;
      return `
        <div class="dir-card">
          <div class="dir-card-head">
            <span class="dir-badge">${esc(d.id)} · ${esc(d.cn)}</span>
            <span class="dir-size-tag">${has ? `${f.size}px` : "未生成"}</span>
          </div>
          <div class="dir-preview checker-bg" style="height:132px;">
            ${has ? `<img src="${f.b64}" alt="${esc(d.id)}" />` : `<span class="empty-sub">待生成</span>`}
          </div>
          <button class="btn btn-ghost btn-xs btn-full" data-drw-dir="${esc(d.id)}">🎬 去制作此方向动作</button>
        </div>`;
    })
    .join("");
  grid.querySelectorAll("[data-drw-dir]").forEach((btn) => {
    btn.onclick = async () => {
      const cid = det.character.id;
      const did = btn.dataset.drwDir;
      closeCharacterDrawer();
      await selectCharacter(cid);
      state.selectedActionDir = did;
      switchView("actions");
      renderActionDirPicker();
    };
  });
}

function renderDrawerAnimAndAudio() {
  const det = state.drawer.detail;
  if (!det) return;
  const sheets = det.action_sheets || [];
  const chips = $("#drw-action-chips");
  if (!sheets.length) {
    chips.innerHTML = `<div class="empty-sub">该角色尚未生成动作序列，可在「总览」点「精修动作序列」前往制作。</div>`;
    clearDrawerCanvas();
  } else {
    chips.innerHTML = sheets
      .map(
        (a) => `
        <div class="act-chip ${state.drawer.activeActionId === a.id ? "active" : ""}" data-drw-sid="${a.id}">
          <div>
            <div class="act-chip-title">[${esc(a.direction_id)}] ${esc(a.action_name)}</div>
            <div class="act-chip-sub">${a.frame_count}帧 · ${a.fps} FPS</div>
          </div>
        </div>`
      )
      .join("");
    chips.querySelectorAll("[data-drw-sid]").forEach((el) => {
      el.onclick = async () => {
        const sid = Number(el.dataset.drwSid);
        try {
          const full = await api("get_action_detail", sid);
          loadActionIntoDrawerPlayer(full);
          chips.querySelectorAll("[data-drw-sid]").forEach((x) => x.classList.toggle("active", Number(x.dataset.drwSid) === sid));
        } catch (e) {
          toast(e.message, "err");
        }
      };
    });
    loadActionIntoDrawerPlayer(sheets[0]);
  }

  const auds = det.audio_assets || [];
  const alist = $("#drw-audio-list");
  if (!auds.length) {
    alist.innerHTML = `<div class="empty-sub">暂未绑定角色配音或开源音效</div>`;
  } else {
    alist.innerHTML = auds
      .map(
        (a) => `
        <div class="audio-row">
          <span class="audio-kind kind-${esc(a.kind)}">${a.kind === "voice" ? "AI配音" : a.kind === "ai_sfx" ? "AI音效" : "开源CC0"}</span>
          <div class="audio-info"><div class="audio-title">${esc(a.label)}</div><div class="audio-sub">${esc(a.model_or_source)}</div></div>
          <button class="btn btn-ghost btn-xs" data-drw-play="${esc(a.file_path)}">▶ 试听</button>
        </div>`
      )
      .join("");
    alist.querySelectorAll("[data-drw-play]").forEach((b) => (b.onclick = () => playLocalAudio(b.dataset.drwPlay)));
  }
}

function clearDrawerCanvas() {
  if (state.drawer.timerId) clearInterval(state.drawer.timerId);
  state.drawer.images = [];
  state.drawer.activeActionId = null;
  const cv = $("#drw-sprite-canvas");
  if (cv) cv.getContext("2d").clearRect(0, 0, cv.width, cv.height);
  $("#drw-frame-counter").textContent = "0 / 0";
}

function loadActionIntoDrawerPlayer(sheet) {
  if (!sheet || !(sheet.frames_view || []).length) return clearDrawerCanvas();
  state.drawer.activeActionId = sheet.id;
  state.drawer.fps = Number(sheet.fps || 12);
  state.drawer.frameIdx = 0;
  state.drawer.playing = true;
  $("#rng-drw-fps").value = String(state.drawer.fps);
  $("#lbl-drw-fps").textContent = String(state.drawer.fps);
  $("#btn-drw-play-toggle").textContent = "⏸ 暂停";

  state.drawer.images = sheet.frames_view.map((fr) => {
    const im = new Image();
    im.onload = () => drawDrawerFrame();
    im.src = fr.b64;
    return im;
  });
  restartDrawerLoop();
}

function restartDrawerLoop() {
  if (state.drawer.timerId) clearInterval(state.drawer.timerId);
  const ms = Math.max(35, Math.round(1000 / Math.max(1, state.drawer.fps)));
  state.drawer.timerId = setInterval(() => {
    if (!state.drawer.open || !state.drawer.playing || !state.drawer.images.length) return;
    state.drawer.frameIdx = (state.drawer.frameIdx + 1) % state.drawer.images.length;
    drawDrawerFrame();
  }, ms);
  drawDrawerFrame();
}

function drawDrawerFrame() {
  const cv = $("#drw-sprite-canvas");
  if (!cv) return;
  const ctx = cv.getContext("2d");
  const w = cv.width, h = cv.height;
  ctx.clearRect(0, 0, w, h);
  const imgs = state.drawer.images;
  if (!imgs.length) return;
  const idx = state.drawer.frameIdx % imgs.length;
  const im = imgs[idx];
  if (im && im.complete && im.naturalWidth > 0) {
    ctx.drawImage(im, 0, 0, w, h);
  }
  // Subtle 2.5D ground ellipse guide
  ctx.save();
  ctx.strokeStyle = "rgba(0, 229, 255, 0.45)";
  ctx.setLineDash([4, 4]);
  ctx.beginPath();
  ctx.ellipse(w * 0.5, h * 0.86, w * 0.16, w * 0.056, 0, 0, Math.PI * 2);
  ctx.stroke();
  ctx.restore();
  $("#drw-frame-counter").textContent = `${idx + 1} / ${imgs.length}`;
}

function renderDrawerHistory() {
  const det = state.drawer.detail;
  if (!det) return;
  const allVers = det.asset_versions || [];
  const vf = state.drawer.verFilter || "all";
  const vers = allVers.filter((v) => vf === "all" || v.asset_type === vf);
  const locked = Number(det.character.is_locked) === 1;
  const grid = $("#drw-ver-grid");
  if (!vers.length) {
    grid.innerHTML = `<div class="empty-sub">暂无历史生成版本记录</div>`;
    return;
  }
  grid.innerHTML = vers
    .map((v) => {
      const typeCn = v.asset_type === "portrait" ? "45°定妆" : v.asset_type === "dir8" ? "八方位" : "动作序列";
      return `
        <div class="ver-card">
          <div class="ver-card-img checker-bg">
            ${v.thumb_b64 ? `<img src="${v.thumb_b64}" alt="${esc(v.label)}" />` : `<span class="empty-sub">无预览</span>`}
          </div>
          <div class="ver-card-title">${esc(v.label || typeCn)}</div>
          <div class="ver-card-meta">${esc(typeCn)} · ${esc(v.model_name || "-")} · ${fmtCost(v.cost)} ${esc(unitStr())}<br/>${esc(v.created_at || "")}</div>
          <div class="ver-card-foot">
            <button class="btn btn-cyan btn-xs grow" data-restore-vid="${v.id}" ${locked ? "disabled" : ""}>↩ 恢复此版本</button>
            <button class="btn btn-danger btn-xs" data-del-vid="${v.id}" title="删除此历史快照">✕</button>
          </div>
        </div>`;
    })
    .join("");

  grid.querySelectorAll("[data-restore-vid]").forEach((btn) => {
    btn.onclick = () => onRestoreAssetVersion(Number(btn.dataset.restoreVid));
  });
  grid.querySelectorAll("[data-del-vid]").forEach((btn) => {
    btn.onclick = async () => {
      if (!confirm("删除此历史快照记录？")) return;
      try {
        const res = await api("remove_asset_version", Number(btn.dataset.delVid), det.character.id);
        state.drawer.detail.asset_versions = res.versions || [];
        if (state.activeCharId === det.character.id) {
          state.assetVersions = res.versions || [];
          renderPortraitVersionStrip();
        }
        renderDrawerHistory();
        $("#drw-ver-cnt").textContent = String(state.drawer.detail.asset_versions.length);
      } catch (e) {
        toast(e.message, "err");
      }
    };
  });
}

async function onRestoreAssetVersion(versionId) {
  setLoading(true, "正在免费恢复该历史版本快照...", "零 API 费用，自动重新加载对应切片");
  try {
    const res = await api("restore_asset_version", versionId);
    state.characters = res.characters || state.characters;
    if (state.drawer.open && state.drawer.detail && state.drawer.detail.character.id === res.character.id) {
      state.drawer.detail = res;
      renderDrawerAll();
    }
    if (state.activeCharId === res.character.id) {
      applyCharacterDetail(res);
    }
    renderCharacterSidebar();
    renderVaultView();
    toast(`✅ 已免费恢复至历史版本「${res.restored_label || "选中版本"}」！`, "ok");
  } catch (e) {
    toast("恢复版本失败：" + e.message, "err");
  } finally {
    setLoading(false);
  }
}

async function onDrawerAiOptimize() {
  const det = state.drawer.detail;
  if (!det) return;
  const instr = $("#inp-drw-opt-instr").value.trim();
  if (!instr) return toast("请输入你想优化修改的具体要求", "err");
  const regen = $("#chk-drw-opt-regen").checked;
  const model = $("#sel-drw-opt-model").value;

  setLoading(
    true,
    regen ? `正在定向精修「${det.character.name}」并重绘 45° 定妆...` : `tt-6.3-astra 正在定向优化「${det.character.name}」设定...`,
    "旧版本已自动保留在「生成记录与版本回滚」中，随时可对比切回",
    { mode: "optimize", spriteB64: det.character.concept_rgba_b64 || "" }
  );
  try {
    const res = await api("ai_optimize_character", det.character.id, instr, regen, model);
    state.drawer.detail = res;
    state.characters = res.characters || state.characters;
    state.costGlobal = res.cost_global || state.costGlobal;
    state.settings = res.settings || state.settings;
    if (state.activeCharId === res.character.id) {
      applyCharacterDetail(res);
    }
    $("#inp-drw-opt-instr").value = "";
    renderDrawerAll();
    renderCharacterSidebar();
    renderVaultView();
    updateHud();
    toast(`✨ 定向优化完成！（消费 ${fmtCost(res.cost)} ${unitStr()}，旧版已保留）`, "ok");
  } catch (e) {
    toast("定向优化失败：" + e.message, "err");
  } finally {
    setLoading(false);
  }
}

// ==================== VIEW 0: Game Conception & Batch Roster Planner ====================

function renderGameTypePills() {
  const box = $("#game-type-pills");
  const types = (state.meta && state.meta.game_types) || [];
  box.innerHTML = types
    .map((t) => `<button class="act-pill" data-gtype="${esc(t.name)}" data-gstyle="${esc(t.default_style)}" title="${esc(t.hint)}">${esc(t.name)}</button>`)
    .join("");
  box.querySelectorAll(".act-pill").forEach((b) => {
    b.onclick = () => {
      box.querySelectorAll(".act-pill").forEach((x) => x.classList.toggle("active", x === b));
      $("#inp-proj-type").value = b.dataset.gtype;
      if (b.dataset.gstyle) $("#sel-proj-style").value = b.dataset.gstyle;
      if (state.activeProject) {
        state.activeProject.game_type = b.dataset.gtype;
        state.activeProject.style_id = b.dataset.gstyle;
      }
    };
  });
}

function makeBlankProject() {
  return {
    id: null,
    title: "新游戏美术立项",
    game_type: "Q版萌系 RPG / 塔防",
    style_id: state.settings.default_style || "q_cartoon",
    frame_size: Number(state.settings.default_frame_size || 256),
    world_setting: "",
    hero_count: 1,
    npc_count: 2,
    monster_types: JSON.parse(JSON.stringify((state.meta && state.meta.default_monster_types) || [
      { type_name: "普通小怪", count: 2 },
      { type_name: "精英怪", count: 1 },
      { type_name: "关底BOSS", count: 1 },
    ])),
    roster: [],
  };
}

function initProjectWorkspace() {
  if (state.projects.length > 0) loadProjectIntoForm(state.projects[0]);
  else loadProjectIntoForm(makeBlankProject());
  renderProjectSelector();
}

function renderProjectSelector() {
  const sel = $("#sel-project-list");
  if (!state.projects.length) {
    sel.innerHTML = `<option value="">（当前新建未保存立项）</option>`;
    return;
  }
  sel.innerHTML = state.projects
    .map((p) => `<option value="${p.id}" ${state.activeProject && state.activeProject.id === p.id ? "selected" : ""}>${esc(p.title)}（${esc(p.game_type)} · ${(p.roster || []).length}角色）</option>`)
    .join("");
}

function loadProjectIntoForm(proj) {
  state.activeProject = JSON.parse(JSON.stringify(proj));
  $("#inp-proj-title").value = proj.title || "";
  $("#inp-proj-type").value = proj.game_type || "";
  $("#inp-proj-world").value = proj.world_setting || "";
  $("#sel-proj-style").value = proj.style_id || "q_cartoon";
  $("#sel-proj-size").value = String(proj.frame_size || 256);
  $("#inp-proj-heroes").value = String(proj.hero_count ?? 1);
  $("#inp-proj-npcs").value = String(proj.npc_count ?? 2);

  // Sync game type pill active highlight
  $$("#game-type-pills .act-pill").forEach((b) => b.classList.toggle("active", b.dataset.gtype === (proj.game_type || "")));

  state.rosterSelectedUids = new Set(
    (proj.roster || []).filter((r) => r.status !== "done" && !r.is_locked).map((r) => r.uid)
  );
  renderMonsterTypesList();
  renderRosterList();
  updateProjectTotalBadge();
  $("#dot-step0").classList.toggle("done", (proj.roster || []).some((r) => r.status === "done"));
}

function renderMonsterTypesList() {
  const box = $("#monster-types-list");
  const list = (state.activeProject && state.activeProject.monster_types) || [];
  box.innerHTML = list
    .map(
      (m, idx) => `
      <div class="mtype-row" data-midx="${idx}">
        <input type="text" class="mt-name" value="${esc(m.type_name)}" placeholder="怪物类型" />
        <input type="number" class="mt-cnt" min="0" max="12" value="${Number(m.count || 0)}" />
        <button class="btn btn-danger btn-xs mt-del">✕</button>
      </div>`
    )
    .join("");

  box.querySelectorAll(".mtype-row").forEach((row) => {
    const idx = Number(row.dataset.midx);
    row.querySelector(".mt-name").oninput = (e) => (state.activeProject.monster_types[idx].type_name = e.target.value);
    row.querySelector(".mt-cnt").oninput = (e) => {
      state.activeProject.monster_types[idx].count = Math.max(0, Number(e.target.value || 0));
      updateProjectTotalBadge();
    };
    row.querySelector(".mt-del").onclick = () => {
      state.activeProject.monster_types.splice(idx, 1);
      renderMonsterTypesList();
      updateProjectTotalBadge();
    };
  });
}

function updateProjectTotalBadge() {
  const h = Math.max(0, Number($("#inp-proj-heroes").value || 0));
  const n = Math.max(0, Number($("#inp-proj-npcs").value || 0));
  const ms = ((state.activeProject && state.activeProject.monster_types) || []).reduce(
    (acc, x) => acc + Math.max(0, Number(x.count || 0)),
    0
  );
  $("#lbl-proj-total-plan").textContent = `计划总计：${h + n + ms} 个（主角 ${h} · NPC ${n} · 怪物 ${ms}）`;
}

function collectProjectPayload() {
  const p = state.activeProject || makeBlankProject();
  p.title = $("#inp-proj-title").value.trim() || "新游戏美术立项";
  p.game_type = $("#inp-proj-type").value.trim() || "Q版萌系 RPG / 塔防";
  p.world_setting = $("#inp-proj-world").value.trim();
  p.style_id = $("#sel-proj-style").value;
  p.frame_size = Number($("#sel-proj-size").value || 256);
  p.hero_count = Math.max(0, Number($("#inp-proj-heroes").value || 0));
  p.npc_count = Math.max(0, Number($("#inp-proj-npcs").value || 0));
  return p;
}

function renderProjectCompletedStrip() {
  const roster = (state.activeProject && state.activeProject.roster) || [];
  const doneItems = roster.filter((r) => r.character_id && r.status === "done");
  const card = $("#proj-completed-strip-card");
  if (!doneItems.length) {
    card.classList.add("hidden");
    return;
  }
  card.classList.remove("hidden");
  const strip = $("#proj-completed-strip");
  strip.innerHTML = doneItems
    .map((r) => {
      const locked = Number(r.is_locked) === 1;
      return `
        <div class="mini-vault-card ${locked ? "is-locked" : ""}" data-pexp-cid="${r.character_id}">
          <div class="mini-vault-img checker-bg">
            ${r.thumb_b64 ? `<img src="${r.thumb_b64}" alt="${esc(r.name)}" />` : `<span class="empty-sub">无图</span>`}
            <span class="vault-top-right lock-pill ${locked ? "locked" : ""}" style="font-size:10px;padding:1px 6px;">${locked ? "🔒" : "🔓"}</span>
          </div>
          <div class="char-name" style="text-align:center;">${esc(r.name)}</div>
          <div class="btn-group" style="justify-content:center;">
            <button class="btn btn-cyan btn-xs" data-pexp-cid="${r.character_id}">🔍 展开</button>
            <button class="btn ${locked ? "btn-ghost" : "btn-gold"} btn-xs" data-plock-cid="${r.character_id}" data-plock-next="${locked ? "0" : "1"}">${locked ? "解锁" : "锁定"}</button>
          </div>
        </div>`;
    })
    .join("");
  strip.querySelectorAll("[data-pexp-cid]").forEach((el) => {
    el.onclick = (ev) => {
      if (ev.target.dataset.plockCid) return;
      openCharacterDrawer(Number(el.dataset.pexpCid));
    };
  });
  strip.querySelectorAll("[data-plock-cid]").forEach((btn) => {
    btn.onclick = (ev) => {
      ev.stopPropagation();
      toggleCharacterLock(Number(btn.dataset.plockCid), btn.dataset.plockNext === "1");
    };
  });
}

function renderRosterList() {
  renderProjectCompletedStrip();
  const box = $("#roster-list");
  const roster = (state.activeProject && state.activeProject.roster) || [];
  if (!roster.length) {
    box.innerHTML = `<div class="empty-hint"><div class="empty-ico">🗺️</div><div>尚未生成角色规划清单</div><div class="empty-sub">填写上方游戏类型与主角/NPC/怪物数量，点击「✨ 一键 AI 生成立项与全部角色清单」即可自动填满全套清单！</div></div>`;
    updateRosterEstimate();
    return;
  }

  box.innerHTML = roster
    .map((item, idx) => {
      const locked = Number(item.is_locked) === 1;
      const checked = !locked && state.rosterSelectedUids.has(item.uid) ? "checked" : "";
      const thumb = item.thumb_b64
        ? `<img class="roster-thumb checker-bg" src="${item.thumb_b64}" data-open-drw="${item.character_id}" title="点击展开预览与优化" />`
        : `<div class="char-thumb-ph" style="width:44px;height:44px;">${item.role_category === "monster" ? "👹" : item.role_category === "npc" ? "🏪" : "🧑"}</div>`;
      const stBadge = locked
        ? `<span class="gold" style="font-weight:700;">🔒 已锁</span>`
        : item.status === "done"
        ? `<span class="badge-ok">✅ 定妆</span>`
        : item.status === "running"
        ? `<span class="cyan">⏳ 生成中</span>`
        : item.status === "failed"
        ? `<span class="badge-off" title="${esc(item.error || "")}">❌ 失败</span>`
        : `<span class="hint-text">待生成</span>`;
      const expandBtn = item.character_id
        ? `<button class="btn btn-cyan btn-xs" data-open-drw="${item.character_id}">🔍 展开</button>
           <button class="btn ${locked ? "btn-ghost" : "btn-gold"} btn-xs" data-rlock-cid="${item.character_id}" data-rlock-next="${locked ? "0" : "1"}">${locked ? "🔓" : "🔒"}</button>`
        : "";
      return `
        <div class="roster-row ${esc(item.status || "pending")} ${locked ? "locked-roster" : ""}" data-ridx="${idx}" data-uid="${esc(item.uid)}">
          <input type="checkbox" class="r-chk" ${checked} ${locked ? "disabled" : ""} />
          ${thumb}
          <select class="r-cat" ${locked ? "disabled" : ""}>
            <option value="hero" ${item.role_category === "hero" ? "selected" : ""}>🧑 主角</option>
            <option value="npc" ${item.role_category === "npc" ? "selected" : ""}>🏪 NPC</option>
            <option value="monster" ${item.role_category === "monster" ? "selected" : ""}>👹 怪物</option>
          </select>
          <input type="text" class="r-sub" value="${esc(item.sub_type)}" placeholder="细分定位" ${locked ? "disabled" : ""} />
          <input type="text" class="r-name" value="${esc(item.name)}" placeholder="角色名" ${locked ? "disabled" : ""} />
          <input type="text" class="r-brief" value="${esc(item.brief)}" placeholder="外貌、武器、配色特征..." ${locked ? "disabled" : ""} />
          <div class="roster-actions">
            ${stBadge}
            ${expandBtn}
            <button class="btn btn-danger btn-xs r-del" title="移除" ${locked ? "disabled" : ""}>✕</button>
          </div>
        </div>`;
    })
    .join("");

  box.querySelectorAll(".roster-row").forEach((row) => {
    const idx = Number(row.dataset.ridx);
    const uid = row.dataset.uid;
    row.querySelector(".r-chk").onchange = (e) => {
      if (e.target.checked) state.rosterSelectedUids.add(uid);
      else state.rosterSelectedUids.delete(uid);
      updateRosterEstimate();
    };
    row.querySelector(".r-cat").onchange = (e) => (state.activeProject.roster[idx].role_category = e.target.value);
    row.querySelector(".r-sub").oninput = (e) => (state.activeProject.roster[idx].sub_type = e.target.value);
    row.querySelector(".r-name").oninput = (e) => (state.activeProject.roster[idx].name = e.target.value);
    row.querySelector(".r-brief").oninput = (e) => (state.activeProject.roster[idx].brief = e.target.value);
    row.querySelector(".r-del").onclick = () => {
      state.rosterSelectedUids.delete(uid);
      state.activeProject.roster.splice(idx, 1);
      renderRosterList();
    };
    row.querySelectorAll("[data-open-drw]").forEach((el) => {
      el.onclick = () => openCharacterDrawer(Number(el.dataset.openDrw));
    });
    const lbtn = row.querySelector("[data-rlock-cid]");
    if (lbtn) {
      lbtn.onclick = () => toggleCharacterLock(Number(lbtn.dataset.rlockCid), lbtn.dataset.rlockNext === "1");
    }
  });
  updateRosterEstimate();
}

function updateRosterEstimate() {
  const selCnt = state.rosterSelectedUids.size;
  const imgModel = $("#sel-proj-img-model").value || "tt-image-2.6";
  const est = selCnt * (estimateImgPrice(imgModel) + 0.007);
  $("#lbl-roster-est").textContent = selCnt > 0
    ? `当前已勾选 ${selCnt} 个角色，预计批量生成（人设 + 45°透明定妆）约消耗 ${fmtCost(est)} ${unitStr()}`
    : "请先勾选要批量生成的角色条目，或点击上方「✨ 一键 AI 生成立项与全部角色清单」";
}

async function onAiGenerateProjectPlan() {
  const payload = collectProjectPayload();
  setLoading(true, "tt-6.3-astra 正在一键策划游戏世界观与全套角色清单...", "自动生成统一世界观文案，并按你的数量要求生成全部主角、NPC 与各类型怪物设定", { mode: "genesis" });
  try {
    const res = await api("ai_generate_project_plan", payload);
    state.projects = res.projects || [];
    state.costGlobal = res.cost_global || state.costGlobal;
    state.settings = res.settings || state.settings;
    loadProjectIntoForm(res.project);
    renderProjectSelector();
    updateHud();
    toast(`立项与 ${(res.project.roster || []).length} 个角色规划已一键生成！（消费 ${fmtCost(res.cost)} ${unitStr()}）`, "ok");
  } catch (e) {
    toast("一键生成立项失败：" + e.message, "err");
  } finally {
    setLoading(false);
  }
}

async function onSaveProject(silent = false) {
  const payload = collectProjectPayload();
  const res = await api("save_project", payload);
  state.projects = res.projects || [];
  state.activeProject = res.project;
  renderProjectSelector();
  if (!silent) toast("游戏立项与角色清单已保存", "ok");
  return res.project;
}

async function onRunRosterBatch() {
  if (state.rosterBatchRunning) return;
  const saved = await onSaveProject(true);
  const targets = (saved.roster || []).filter((r) => state.rosterSelectedUids.has(r.uid) && !r.is_locked);
  if (!targets.length) return toast("请至少勾选 1 个未锁定的角色再开始批量生成", "err");

  const imgModel = $("#sel-proj-img-model").value || "tt-image-2.6";
  state.rosterBatchRunning = true;
  state.rosterBatchAbort = false;
  $("#btn-run-roster-batch").classList.add("hidden");
  $("#btn-stop-roster-batch").classList.remove("hidden");
  $("#roster-batch-progress").classList.remove("hidden");

  let doneCount = 0;
  let batchCost = 0;

  for (let i = 0; i < targets.length; i++) {
    if (state.rosterBatchAbort) break;
    const item = targets[i];
    const rIdx = state.activeProject.roster.findIndex((x) => x.uid === item.uid);
    if (rIdx >= 0) state.activeProject.roster[rIdx].status = "running";
    renderRosterList();

    $("#roster-prog-text").textContent = `正在批量生成 [${i + 1}/${targets.length}] ${item.name}（${item.sub_type}）— 人设锚点 + 45°透明定妆...`;
    $("#roster-prog-bar").style.width = `${Math.round((i / targets.length) * 100)}%`;

    try {
      const res = await api("batch_generate_roster_item", saved.id, item.uid, imgModel, item);
      state.activeProject = res.project;
      if (res.characters) state.characters = res.characters;
      state.costGlobal = res.cost_global || state.costGlobal;
      state.settings = res.settings || state.settings;
      if (!res.skipped_locked) {
        batchCost += Number(res.step_cost || 0);
        doneCount++;
      }
      state.rosterSelectedUids.delete(item.uid);
      $("#roster-prog-cost").textContent = `本批已消费：${fmtCost(batchCost)} ${unitStr()}`;
      renderRosterList();
      renderCharacterSidebar();
      renderVaultView();
      updateHud();
    } catch (err) {
      if (rIdx >= 0) {
        state.activeProject.roster[rIdx].status = "failed";
        state.activeProject.roster[rIdx].error = err.message;
      }
      renderRosterList();
      toast(`[${item.name}] 生成失败：${err.message}`, "err");
    }
  }

  $("#roster-prog-bar").style.width = "100%";
  $("#roster-prog-text").textContent = state.rosterBatchAbort
    ? `已中止批量队列（已完成 ${doneCount}/${targets.length} 个角色）`
    : `🎉 批量生成完毕！已完成 ${doneCount}/${targets.length} 个角色定妆，上方已展示缩略图墙，可点击展开预览或锁定归档`;
  state.rosterBatchRunning = false;
  $("#btn-run-roster-batch").classList.remove("hidden");
  $("#btn-stop-roster-batch").classList.add("hidden");
  $("#dot-step0").classList.toggle("done", doneCount > 0);

  if (doneCount > 0) {
    openBatchReceiptModal(
      `🎉 批量角色定妆完成（${doneCount} 个角色）`,
      `已完成 ${doneCount} 个角色的人设与 45° 透明定妆（全部已留存版本快照），可在缩略图墙或「🗂️ 角色归档库」点击展开预览、AI 定向优化或一键锁定定稿！`,
      batchCost,
      doneCount * 2
    );
  }
}

// ==================== Style Cards & Character Sidebar ====================

function renderStyleCards() {
  const box = $("#style-grid");
  const curStyle = (state.charDetail && state.charDetail.style_id) || state.settings.default_style || "q_cartoon";
  box.innerHTML = (state.meta.art_styles || [])
    .map(
      (st) => `
      <div class="style-card ${st.id === curStyle ? "active" : ""}" data-style="${esc(st.id)}">
        <div class="style-name">${esc(st.name)}</div>
        <div class="style-desc">${esc(st.desc)}</div>
      </div>`
    )
    .join("");
  box.querySelectorAll(".style-card").forEach((el) => {
    el.onclick = async () => {
      const sid = el.dataset.style;
      if (state.activeCharId) {
        try {
          state.charDetail = await api("update_character", state.activeCharId, { style_id: sid });
          box.querySelectorAll(".style-card").forEach((x) => x.classList.toggle("active", x === el));
          renderPortraitStage();
        } catch (e) {
          toast(e.message, "err");
        }
      }
    };
  });
}

function renderCharacterSidebar() {
  $("#lbl-char-count").textContent = String(state.characters.length);
  const list = $("#char-lib-list");
  if (!state.characters.length) {
    list.innerHTML = `<div class="empty-sub" style="padding:8px;">暂无角色，可在立项页批量生成或点单建</div>`;
    return;
  }
  list.innerHTML = state.characters
    .map((c) => {
      const locked = Number(c.is_locked) === 1;
      const rc = c.role_category || (c.entity_type === "monster" ? "monster" : "hero");
      const roleLabel = rc === "monster" ? (c.role_sub_type || "怪物") : rc === "npc" ? (c.role_sub_type || "NPC") : (c.role_sub_type || "主角");
      const thumb = c.thumb_b64
        ? `<img class="char-thumb checker-bg" src="${c.thumb_b64}" />`
        : `<div class="char-thumb-ph">${rc === "monster" ? "👹" : rc === "npc" ? "🏪" : "🧑"}</div>`;
      return `
        <div class="char-row ${c.id === state.activeCharId ? "active" : ""} ${locked ? "locked-row" : ""}" data-cid="${c.id}">
          ${thumb}
          <div class="char-meta">
            <div class="char-name">${locked ? "🔒 " : ""}${esc(c.name)}</div>
            <div class="char-sub"><span class="role-tag role-${esc(rc)}">${esc(roleLabel)}</span> · ${c.actions_count || 0}动</div>
          </div>
          <div class="char-row-btns">
            <button class="char-mini-act" data-sb-exp="${c.id}" title="展开预览/优化">🔍</button>
            <button class="char-del" data-del="${c.id}" title="${locked ? "已锁定无法删除" : "删除角色"}">✕</button>
          </div>
        </div>`;
    })
    .join("");

  list.querySelectorAll(".char-row").forEach((row) => {
    row.onclick = (ev) => {
      if (ev.target.dataset.del || ev.target.dataset.sbExp) return;
      selectCharacter(Number(row.dataset.cid));
    };
  });
  list.querySelectorAll("[data-sb-exp]").forEach((btn) => {
    btn.onclick = (ev) => {
      ev.stopPropagation();
      openCharacterDrawer(Number(btn.dataset.sbExp));
    };
  });
  list.querySelectorAll(".char-del").forEach((btn) => {
    btn.onclick = async (ev) => {
      ev.stopPropagation();
      const cid = Number(btn.dataset.del);
      if (!confirm("确定删除该角色及其所有切片和历史记录吗？")) return;
      try {
        await api("delete_character", cid);
        await reloadCharList();
        if (state.activeCharId === cid) {
          if (state.characters.length) await selectCharacter(state.characters[0].id);
          else await createNewCharacter(true);
        }
        toast("角色已删除");
      } catch (e) {
        toast(e.message, "err");
      }
    };
  });
}

async function reloadCharList() {
  const b = await api("bootstrap");
  state.characters = b.characters || [];
  state.costGlobal = b.cost_global || state.costGlobal;
  renderCharacterSidebar();
  renderVaultView();
}

async function createNewCharacter(silent = false) {
  try {
    const res = await api("create_character", {
      name: `新角色_${state.characters.length + 1}`,
      role_category: "hero",
      entity_type: "character",
      style_id: state.settings.default_style || "q_cartoon",
      frame_size: Number(state.settings.default_frame_size || 256),
      brief_input: "",
    });
    applyCharacterDetail(res);
    await reloadCharList();
    if (!silent) {
      switchView("concept");
      toast("已新建单个角色工程", "ok");
    }
  } catch (e) {
    toast("新建角色失败：" + e.message, "err");
  }
}

async function selectCharacter(charId) {
  try {
    const res = await api("get_character_detail", charId);
    applyCharacterDetail(res);
    renderCharacterSidebar();
  } catch (e) {
    toast("加载角色失败：" + e.message, "err");
  }
}

function updateTopbarLockButton() {
  const locked = Boolean(state.charDetail && Number(state.charDetail.is_locked) === 1);
  const btn = $("#btn-topbar-lock");
  btn.textContent = locked ? "🔒 已锁定定稿" : "🔓 锁定定稿";
  btn.className = `btn ${locked ? "btn-gold" : "btn-ghost"} btn-xs`;
  const actLock = $("#btn-lock-from-actions");
  if (actLock) actLock.textContent = locked ? "🔓 解锁该角色" : "🔒 锁定整套角色";
}

function applyCharacterDetail(detail) {
  state.charDetail = detail.character;
  state.activeCharId = detail.character.id;
  state.actionSheets = detail.action_sheets || [];
  state.audioAssets = detail.audio_assets || [];
  state.assetVersions = detail.asset_versions || [];
  state.costChar = detail.cost_character || null;
  if (detail.cost_global) state.costGlobal = detail.cost_global;

  const c = state.charDetail;
  const rc = c.role_category || (c.entity_type === "monster" ? "monster" : "hero");
  $("#topbar-char-badge").textContent = `当前角色：${c.name}`;
  $("#inp-char-name").value = c.name || "";
  $("#inp-char-brief").value = c.brief_input || "";
  $("#sel-frame-size").value = String(c.frame_size || 256);
  $("#sel-dir8-size").value = String(c.frame_size || 256);
  $$("#seg-entity-type .seg-btn").forEach((b) => b.classList.toggle("active", b.dataset.val === rc));

  updateTopbarLockButton();
  updateLockBannerVisibility();
  renderStyleCards();
  renderBibleFields();
  renderPortraitStage();
  renderPortraitVersionStrip();
  renderDir8Grid();
  renderActionDirPicker();
  renderActionSheetsList();
  renderAudioView();
  updatePipelineStatus();
  updateHud();

  if (state.actionSheets.length > 0) loadActionIntoPlayer(state.actionSheets[0]);
  else clearPlayer();
}

function updatePipelineStatus() {
  const c = state.charDetail;
  if (!c) return;
  const hasBible = Boolean(c.anchor_prompt_en);
  const hasPortrait = Boolean(c.concept_rgba_b64);
  const hasDir8 = Object.keys(c.dir8_frames_view || {}).length >= 8;
  const hasActions = state.actionSheets.length > 0;
  const hasAudio = state.audioAssets.length > 0;

  $("#pill-bible").classList.toggle("done", hasBible);
  $("#pill-portrait").classList.toggle("done", hasPortrait);
  $("#pill-dir8").classList.toggle("done", hasDir8);
  $("#pill-actions").classList.toggle("done", hasActions);
  $("#pill-audio").classList.toggle("done", hasAudio);

  $("#dot-step1").classList.toggle("done", hasPortrait);
  $("#dot-step2").classList.toggle("done", hasDir8);
  $("#dot-step3").classList.toggle("done", hasActions);
  $("#dot-step4").classList.toggle("done", hasAudio);
}

function updateHud() {
  const unit = unitStr();
  const bal = state.settings.last_balance;
  $("#hud-balance").textContent = bal ? `${Number(bal).toFixed(2)} ${unit}` : `-- ${unit}`;
  const cTotal = state.costChar ? state.costChar.total_cost : 0;
  $("#hud-char-cost").textContent = `${fmtCost(cTotal)} ${unit}`;
}

// ==================== Step 1: Bible, Portrait & Portrait Version Strip ====================

function renderBibleFields() {
  const c = state.charDetail || {};
  const d = c.design || {};
  $("#bible-role-title").textContent = `称号：${d.role_title || "待生成"}`;
  $("#bible-archetype").textContent = `定位：${d.archetype || "待生成"}`;
  $("#inp-appearance-cn").value = d.appearance_cn || "";
  $("#inp-anchor-en").value = c.anchor_prompt_en || d.visual_anchor_en || "";
  $("#bible-palette").innerHTML = (Array.isArray(d.color_palette) ? d.color_palette : [])
    .map((hex) => `<span class="p-dot" style="background:${esc(hex)}" title="${esc(hex)}"></span>`)
    .join("");
}

function renderPortraitStage() {
  const c = state.charDetail || {};
  const img = $("#img-portrait-preview");
  const emp = $("#portrait-empty");
  const b64 = state.portraitViewMode === "raw" ? c.concept_raw_b64 : c.concept_rgba_b64;
  if (b64) {
    img.src = b64;
    img.classList.remove("hidden");
    img.classList.toggle("pixelated", c.style_id === "pixel");
    emp.classList.add("hidden");
    $("#portrait-status-text").textContent = c.concept_confirmed
      ? "✅ 已锁定定妆形象，八方位将自动参考此图"
      : "每次重绘均自动留存历史版本，满意点下方确认锁定";
  } else {
    img.classList.add("hidden");
    emp.classList.remove("hidden");
    $("#portrait-status-text").textContent = "锁定形象后即可携带参考图一键生成八方位";
  }
}

function renderPortraitVersionStrip() {
  const pVers = (state.assetVersions || []).filter((v) => v.asset_type === "portrait");
  const wrap = $("#portrait-ver-wrap");
  if (!pVers.length) {
    wrap.classList.add("hidden");
    return;
  }
  wrap.classList.remove("hidden");
  const strip = $("#portrait-ver-strip");
  strip.innerHTML = pVers
    .map(
      (v) => `
      <div class="ver-mini-item" data-pver-id="${v.id}" title="${esc(v.label)} (${esc(v.created_at)}) — 点击免费切回">
        <img class="checker-bg" src="${v.thumb_b64}" alt="${esc(v.label)}" />
        <span>${esc(v.label)}</span>
      </div>`
    )
    .join("");
  strip.querySelectorAll("[data-pver-id]").forEach((el) => {
    el.onclick = () => onRestoreAssetVersion(Number(el.dataset.pverId));
  });
}

async function syncConceptHeaderPatch() {
  if (!state.activeCharId) return;
  const rc = $("#seg-entity-type .seg-btn.active")?.dataset.val || "hero";
  const activeStyle = $("#style-grid .style-card.active")?.dataset.style || "q_cartoon";
  const patch = {
    name: $("#inp-char-name").value.trim() || "未命名角色",
    role_category: rc,
    entity_type: rc === "monster" ? "monster" : "character",
    style_id: activeStyle,
    frame_size: Number($("#sel-frame-size").value || 256),
    brief_input: $("#inp-char-brief").value.trim(),
  };
  state.charDetail = await api("update_character", state.activeCharId, patch);
  $("#topbar-char-badge").textContent = `当前角色：${state.charDetail.name}`;
  return patch;
}

async function onGenerateBible() {
  if (!state.activeCharId) return;
  setLoading(true, "tt-6.3-astra 正在生成角色人设与视觉锚点...", "构建 45° 俯视外貌、配色、台词与英文一致性锚点", { mode: "genesis" });
  try {
    const patch = await syncConceptHeaderPatch();
    const res = await api("generate_bible", state.activeCharId, patch);
    state.charDetail = res.character;
    state.costChar = res.cost_character;
    state.costGlobal = res.cost_global;
    state.settings = res.settings || state.settings;
    renderBibleFields();
    renderAudioView();
    updatePipelineStatus();
    updateHud();
    await reloadCharList();
    toast(`人设已生成（模型 ${res.model}，消费 ${fmtCost(res.cost)} ${unitStr()}）`, "ok");
  } catch (e) {
    toast("生成人设失败：" + e.message, "err");
  } finally {
    setLoading(false);
  }
}

async function onSaveBibleEdits() {
  if (!state.activeCharId) return;
  try {
    const design = Object.assign({}, state.charDetail.design || {}, {
      appearance_cn: $("#inp-appearance-cn").value.trim(),
      visual_anchor_en: $("#inp-anchor-en").value.trim(),
    });
    state.charDetail = await api("update_character", state.activeCharId, {
      name: $("#inp-char-name").value.trim() || state.charDetail.name,
      brief_input: $("#inp-char-brief").value.trim(),
      design,
      anchor_prompt_en: $("#inp-anchor-en").value.trim(),
    });
    $("#topbar-char-badge").textContent = `当前角色：${state.charDetail.name}`;
    await reloadCharList();
    toast("人设与英文锚点已保存", "ok");
  } catch (e) {
    toast(e.message, "err");
  }
}

async function onFastQa() {
  const q = $("#inp-fast-qa").value.trim();
  if (!q) return;
  const ans = $("#qa-answer");
  ans.textContent = "gem-3.1-flash 正在思考...";
  try {
    const res = await api("fast_qa", q, state.activeCharId);
    ans.textContent = `${res.answer}\n\n— 模型: ${res.model} | 消费: ${fmtCost(res.cost)} ${unitStr()}`;
    if (res.cost_character) state.costChar = res.cost_character;
    if (res.cost_global) state.costGlobal = res.cost_global;
    if (res.settings) state.settings = res.settings;
    updateHud();
  } catch (e) {
    ans.textContent = "问答失败：" + e.message;
  }
}

async function onGeneratePortrait() {
  if (!state.activeCharId) return;
  const model = $("#sel-portrait-model").value;
  const customPrompt = $("#inp-portrait-custom-prompt").value.trim();
  setLoading(true, `正在调用 ${model} 铸造 45° 单张定妆图...`, "自动透明抠图并留存版本快照，旧版本永不丢失", { mode: "genesis" });
  try {
    await syncConceptHeaderPatch();
    const res = await api("generate_portrait", state.activeCharId, model, customPrompt);
    state.charDetail = res.character;
    state.assetVersions = res.asset_versions || state.assetVersions;
    state.costChar = res.cost_character;
    state.costGlobal = res.cost_global;
    state.settings = res.settings || state.settings;
    state.portraitViewMode = "rgba";
    $$("#seg-portrait-view .seg-btn").forEach((b) => b.classList.toggle("active", b.dataset.val === "rgba"));
    renderPortraitStage();
    renderPortraitVersionStrip();
    updatePipelineStatus();
    updateHud();
    await reloadCharList();
    toast(`45° 定妆图完成并已存档！（消费 ${fmtCost(res.cost)} ${unitStr()}）`, "ok");
  } catch (e) {
    toast("生图失败：" + e.message, "err");
  } finally {
    setLoading(false);
  }
}

// ==================== Step 2: 8-Direction Sheet ====================

function renderDir8Grid() {
  const grid = $("#dir8-grid");
  const c = state.charDetail || {};
  const frames = c.dir8_frames_view || {};
  const dirs = (state.meta && state.meta.directions_8) || [];
  const isPix = c.style_id === "pixel";

  grid.innerHTML = dirs
    .map((d) => {
      const f = frames[d.id];
      const hasImg = f && f.b64;
      return `
        <div class="dir-card">
          <div class="dir-card-head">
            <span class="dir-badge">${esc(d.id)} · ${esc(d.cn)}</span>
            <span class="dir-size-tag">${hasImg ? `${f.size}×${f.size} RGBA` : "待切片"}</span>
          </div>
          <div class="dir-preview checker-bg">
            ${hasImg ? `<img src="${f.b64}" class="${isPix ? "pixelated" : ""}" alt="${esc(d.id)}" />` : `<span class="empty-sub">等待生成</span>`}
          </div>
          <button class="btn ${hasImg ? "btn-cyan" : "btn-ghost"} btn-sm btn-full" data-goto-dir="${esc(d.id)}">
            🎬 生成此方向动作序列 →
          </button>
        </div>`;
    })
    .join("");

  grid.querySelectorAll("[data-goto-dir]").forEach((btn) => {
    btn.onclick = () => {
      state.selectedActionDir = btn.dataset.gotoDir;
      switchView("actions");
      renderActionDirPicker();
      updateBatchActionEst();
      toast(`已切换到 [${state.selectedActionDir}] 方向，将自动参考该方向切片生成动作`);
    };
  });

  const sheetImg = $("#img-dir8-sheet");
  const sheetEmp = $("#dir8-sheet-empty");
  const sheetB64 = state.dir8SheetViewMode === "raw" ? c.dir8_sheet_raw_b64 : c.dir8_sheet_rgba_b64;
  if (sheetB64) {
    sheetImg.src = sheetB64;
    sheetImg.classList.remove("hidden");
    sheetEmp.classList.add("hidden");
  } else {
    sheetImg.classList.add("hidden");
    sheetEmp.classList.remove("hidden");
  }
}

async function onGenerateDir8() {
  if (!state.activeCharId) return;
  const model = $("#sel-dir8-model").value;
  const fsize = Number($("#sel-dir8-size").value || 256);
  const shadow = $("#chk-dir8-shadow").checked;
  setLoading(true, `正在以「${state.charDetail?.name || "所选角色"}」为核心生成八方位整图...`, `${model} · 4×2 整图自动透明抠图 + 躯干对齐 + 保留历史版本快照`, { mode: "dir8" });
  try {
    const res = await api("generate_8dir_sheet", state.activeCharId, model, fsize, shadow);
    state.charDetail = res.character;
    state.assetVersions = res.asset_versions || state.assetVersions;
    state.costChar = res.cost_character;
    state.costGlobal = res.cost_global;
    state.settings = res.settings || state.settings;
    renderDir8Grid();
    renderActionDirPicker();
    updatePipelineStatus();
    updateHud();
    await reloadCharList();
    toast(`八方位透明切片完成并已留存版本！（消费 ${fmtCost(res.cost)} ${unitStr()}）`, "ok");
  } catch (e) {
    toast("八方位生成失败：" + e.message, "err");
  } finally {
    setLoading(false);
  }
}

async function onResliceDir8() {
  if (!state.activeCharId) return;
  const fsize = Number($("#sel-dir8-size").value || 256);
  const shadow = $("#chk-dir8-shadow").checked;
  setLoading(true, `正在免费本地重裁为 ${fsize}×${fsize}...`, "应用防漂浮核心对齐 + 接触阴影开关", { mode: "dir8" });
  try {
    const res = await api("reslice_8dir", state.activeCharId, fsize, shadow);
    state.charDetail = res.character;
    $("#sel-frame-size").value = String(fsize);
    renderDir8Grid();
    renderActionDirPicker();
    toast(`已免费重裁 8 张 ${fsize}×${fsize} 透明方位图`, "ok");
  } catch (e) {
    toast(e.message, "err");
  } finally {
    setLoading(false);
  }
}

// ==================== Step 3: Actions, Custom Actions & Batch All Actions ====================

function renderActionDirPicker() {
  const row = $("#act-dir-picker");
  const dirs = (state.meta && state.meta.directions_8) || [];
  const frames = (state.charDetail && state.charDetail.dir8_frames_view) || {};
  row.innerHTML = dirs
    .map((d) => {
      const f = frames[d.id];
      const thumb = f && f.b64 ? `<img class="dir-pick-thumb checker-bg" src="${f.b64}" />` : `<div class="char-thumb-ph">🧭</div>`;
      return `
        <button class="dir-pick-btn ${d.id === state.selectedActionDir ? "active" : ""}" data-dir="${esc(d.id)}">
          ${thumb}
          <span>${esc(d.id)} ${esc(d.cn.split(" ")[0])}</span>
        </button>`;
    })
    .join("");
  row.querySelectorAll(".dir-pick-btn").forEach((b) => {
    b.onclick = () => {
      state.selectedActionDir = b.dataset.dir;
      row.querySelectorAll(".dir-pick-btn").forEach((x) => x.classList.toggle("active", x === b));
      updateBatchActionEst();
    };
  });
}

function renderActionPresetPills() {
  const box = $("#act-preset-pills");
  const presets = state.actionPresets || [];
  box.innerHTML = presets
    .map(
      (a) => `
      <span class="act-pill ${a.id === state.selectedActionId ? "active" : ""} ${a.is_builtin ? "" : "custom-pill"}" data-aid="${esc(a.id)}" title="${esc(a.motion_desc_cn || "")}">
        <span>${esc(a.name)}</span>
        ${a.is_builtin ? "" : `<span class="pill-del" data-del-custom="${esc(a.id)}" title="删除自定义动作">✕</span>`}
      </span>`
    )
    .join("");

  box.querySelectorAll(".act-pill").forEach((b) => {
    b.onclick = (ev) => {
      if (ev.target.dataset.delCustom) return;
      const aid = b.dataset.aid;
      state.selectedActionId = aid;
      box.querySelectorAll(".act-pill").forEach((x) => x.classList.toggle("active", x === b));
      const p = presets.find((x) => x.id === aid);
      if (p) {
        $("#inp-act-name").value = p.name;
        $("#sel-act-frames").value = String(p.default_frames || 8);
        $("#inp-act-fps").value = String(p.default_fps || 12);
      }
    };
  });

  box.querySelectorAll("[data-del-custom]").forEach((del) => {
    del.onclick = async (ev) => {
      ev.stopPropagation();
      const aid = del.dataset.delCustom;
      if (!confirm("确定从动作库永久删除该自定义动作？")) return;
      try {
        const res = await api("remove_custom_action", aid);
        state.actionPresets = res.action_presets || [];
        state.batchActionChecked.delete(aid);
        if (state.selectedActionId === aid) state.selectedActionId = "walk";
        renderActionPresetPills();
        renderBatchActionChecks();
        toast("已删除自定义动作");
      } catch (e) {
        toast(e.message, "err");
      }
    };
  });
}

function renderBatchActionChecks() {
  const box = $("#batch-act-checks");
  const presets = state.actionPresets || [];
  box.innerHTML = presets
    .map(
      (a) => `
      <label class="bact-chk">
        <input type="checkbox" value="${esc(a.id)}" ${state.batchActionChecked.has(a.id) ? "checked" : ""} />
        <span>${esc(a.name.split(" ")[0])}</span>
      </label>`
    )
    .join("");

  box.querySelectorAll("input[type='checkbox']").forEach((chk) => {
    chk.onchange = () => {
      if (chk.checked) state.batchActionChecked.add(chk.value);
      else state.batchActionChecked.delete(chk.value);
      updateBatchActionEst();
    };
  });
  updateBatchActionEst();
}

function updateBatchActionEst() {
  const actCnt = state.batchActionChecked.size;
  const dirCnt = state.batchActionScope === "all_8dirs" ? 8 : 1;
  const totalTasks = actCnt * dirCnt;
  const model = $("#sel-act-model").value || "tt-image-2.6";
  const est = totalTasks * estimateImgPrice(model);
  const scopeTxt = state.batchActionScope === "all_8dirs" ? "全部 8 个方向" : `当前 [${state.selectedActionDir}] 方向`;
  $("#lbl-batch-act-est").textContent =
    totalTasks > 0
      ? `范围：${scopeTxt} × ${actCnt} 个动作 = 共 ${totalTasks} 张序列图（${$("#sel-act-frames").value}帧/张），预计约 ${fmtCost(est)} ${unitStr()}`
      : "请勾选至少 1 个动作以启动一键批量生成";
}

async function onCreateCustomAction() {
  const name = $("#inp-new-act-name").value.trim();
  const desc = $("#inp-new-act-desc").value.trim();
  const frames = Number($("#sel-new-act-frames").value || 8);
  const fps = Number($("#inp-new-act-fps").value || 12);
  const useAi = $("#chk-new-act-ai").checked;
  if (!name) return toast("请输入动作名称", "err");

  setLoading(true, `正在创建自定义动作「${name}」...`, useAi ? "gem-3.1-flash 正在编排 8/12 帧逐格运动规律英文剧本" : "保存至本地动作库");
  try {
    const res = await api("create_custom_action", name, desc, frames, fps, useAi);
    state.actionPresets = res.action_presets || [];
    state.selectedActionId = res.action.id;
    state.batchActionChecked.add(res.action.id);
    if (res.cost_global) state.costGlobal = res.cost_global;
    if (res.settings) state.settings = res.settings;

    $("#inp-act-name").value = res.action.name;
    $("#sel-act-frames").value = String(res.action.default_frames);
    $("#inp-act-fps").value = String(res.action.default_fps);
    $("#action-modal").classList.add("hidden");
    $("#inp-new-act-name").value = "";
    $("#inp-new-act-desc").value = "";

    renderActionPresetPills();
    renderBatchActionChecks();
    updateHud();
    toast(`自定义动作「${res.action.name}」已永久保存！`, "ok");
  } catch (e) {
    toast("创建动作失败：" + e.message, "err");
  } finally {
    setLoading(false);
  }
}

async function onGenerateAction() {
  if (!state.activeCharId) return;
  const dirId = state.selectedActionDir || "SE";
  const actName = $("#inp-act-name").value.trim() || state.selectedActionId;
  const frameCount = Number($("#sel-act-frames").value || 8);
  const fps = Number($("#inp-act-fps").value || 12);
  const model = $("#sel-act-model").value;
  const motion = $("#inp-act-motion").value.trim();
  const shadow = $("#chk-act-shadow").checked;

  setLoading(
    true,
    `正在以「${state.charDetail?.name || "所选角色"}」生成 [${dirId}]「${actName}」${frameCount} 帧...`,
    `${model} · 挂载该方向切片参考图 + 生物力学剧本 + 防漂浮锁稳`,
    { mode: "action", dirId, frameCount }
  );
  try {
    const res = await api(
      "generate_action_sequence",
      state.activeCharId,
      dirId,
      state.selectedActionId || "custom",
      actName,
      frameCount,
      fps,
      model,
      motion,
      shadow
    );
    state.actionSheets = res.action_sheets || [];
    state.assetVersions = res.asset_versions || state.assetVersions;
    state.costChar = res.cost_character;
    state.costGlobal = res.cost_global;
    state.settings = res.settings || state.settings;
    renderActionSheetsList();
    loadActionIntoPlayer(res.sheet);
    updatePipelineStatus();
    updateHud();
    await reloadCharList();
    toast(`「${actName}」${frameCount} 帧防抖序列已完成并存档！（消费 ${fmtCost(res.cost)} ${unitStr()}）`, "ok");
  } catch (e) {
    toast("序列帧生成失败：" + e.message, "err");
  } finally {
    setLoading(false);
  }
}

async function onRunBatchActions() {
  if (!state.activeCharId || state.actionBatchRunning) return;
  const checkedIds = Array.from(state.batchActionChecked);
  if (!checkedIds.length) return toast("请至少勾选 1 个动作", "err");

  const dirs = state.batchActionScope === "all_8dirs"
    ? (state.meta.directions_8 || []).map((d) => d.id)
    : [state.selectedActionDir || "SE"];

  const tasks = [];
  for (const did of dirs) {
    for (const aid of checkedIds) {
      const p = state.actionPresets.find((x) => x.id === aid);
      if (p) tasks.push({ dirId: did, action: p });
    }
  }
  if (!tasks.length) return;

  const frameCount = Number($("#sel-act-frames").value || 8);
  const model = $("#sel-act-model").value;
  const shadow = $("#chk-act-shadow").checked;
  if (tasks.length >= 10) {
    const est = tasks.length * estimateImgPrice(model);
    if (!confirm(`即将批量生成 ${tasks.length} 个动作序列（预计约 ${fmtCost(est)} ${unitStr()}），期间可随时点「中止队列」，确认开始吗？`)) return;
  }

  state.actionBatchRunning = true;
  state.actionBatchAbort = false;
  $("#btn-run-batch-actions").classList.add("hidden");
  $("#btn-stop-batch-actions").classList.remove("hidden");
  $("#act-batch-progress").classList.remove("hidden");

  let doneCnt = 0;
  let batchCost = 0;

  for (let i = 0; i < tasks.length; i++) {
    if (state.actionBatchAbort) break;
    const t = tasks[i];
    $("#act-prog-text").textContent = `批量生成中 [${i + 1}/${tasks.length}]：[${t.dirId}] 方向 · ${t.action.name}（${frameCount}帧）...`;
    $("#act-prog-bar").style.width = `${Math.round((i / tasks.length) * 100)}%`;

    try {
      const res = await api(
        "generate_action_sequence",
        state.activeCharId,
        t.dirId,
        t.action.id,
        t.action.name,
        frameCount,
        t.action.default_fps || 12,
        model,
        "",
        shadow
      );
      state.actionSheets = res.action_sheets || [];
      state.assetVersions = res.asset_versions || state.assetVersions;
      state.costChar = res.cost_character;
      state.costGlobal = res.cost_global;
      state.settings = res.settings || state.settings;
      batchCost += Number(res.cost || 0);
      doneCnt++;
      $("#act-prog-cost").textContent = `本批已消费：${fmtCost(batchCost)} ${unitStr()}`;
      renderActionSheetsList();
      loadActionIntoPlayer(res.sheet);
      updatePipelineStatus();
      updateHud();
    } catch (err) {
      toast(`[${t.dirId}·${t.action.name}] 失败：${err.message}`, "err");
      if (String(err.message).includes("已锁定")) break;
    }
  }

  $("#act-prog-bar").style.width = "100%";
  $("#act-prog-text").textContent = state.actionBatchAbort
    ? `队列已中止（已完成 ${doneCnt}/${tasks.length} 个动作序列）`
    : `🎉 一键全动作完成！共生成 ${doneCnt}/${tasks.length} 个防抖序列帧（可点击「🔒 锁定整套角色」归档保护）`;
  state.actionBatchRunning = false;
  $("#btn-run-batch-actions").classList.remove("hidden");
  $("#btn-stop-batch-actions").classList.add("hidden");
  await reloadCharList();

  if (doneCnt > 0) {
    openBatchReceiptModal(
      `🎉 一键动作批量生成汇总（${doneCnt} 个序列）`,
      `已为「${state.charDetail.name}」生成 ${doneCnt} 套防抖对齐动作序列并全部留存版本历史。如整套满意，建议点击「🔒 锁定整套角色」防误改归档！`,
      batchCost,
      doneCnt
    );
  }
}

function renderActionSheetsList() {
  const list = $("#action-sheets-list");
  if (!state.actionSheets.length) {
    list.innerHTML = `<div class="empty-sub">尚未生成动作序列，可在上方单个生成或勾选多个动作一键批量生成。</div>`;
    return;
  }
  list.innerHTML = state.actionSheets
    .map(
      (a) => `
      <div class="act-chip ${state.activeAction && state.activeAction.id === a.id ? "active" : ""}" data-sid="${a.id}">
        <div>
          <div class="act-chip-title">[${esc(a.direction_id)}] ${esc(a.action_name)}</div>
          <div class="act-chip-sub">${a.frame_count} 帧 · ${a.frame_size}px · ${a.fps} FPS</div>
        </div>
        <button class="char-del" style="opacity:0.75;" data-del-sheet="${a.id}" title="删除动作">✕</button>
      </div>`
    )
    .join("");

  list.querySelectorAll(".act-chip").forEach((el) => {
    el.onclick = async (ev) => {
      if (ev.target.dataset.delSheet) return;
      try {
        const full = await api("get_action_detail", Number(el.dataset.sid));
        loadActionIntoPlayer(full);
        renderActionSheetsList();
      } catch (e) {
        toast(e.message, "err");
      }
    };
  });
  list.querySelectorAll("[data-del-sheet]").forEach((btn) => {
    btn.onclick = async (ev) => {
      ev.stopPropagation();
      const sid = Number(btn.dataset.delSheet);
      if (!confirm("删除此动作序列？")) return;
      try {
        await api("delete_action", sid);
        state.actionSheets = state.actionSheets.filter((x) => x.id !== sid);
        if (state.activeAction && state.activeAction.id === sid) {
          if (state.actionSheets.length) loadActionIntoPlayer(await api("get_action_detail", state.actionSheets[0].id));
          else clearPlayer();
        }
        renderActionSheetsList();
        updatePipelineStatus();
        await reloadCharList();
      } catch (e) {
        toast(e.message, "err");
      }
    };
  });
}

function clearPlayer() {
  state.activeAction = null;
  state.player.images = [];
  if (state.player.timerId) clearInterval(state.player.timerId);
  const canvas = $("#sprite-canvas");
  canvas.getContext("2d").clearRect(0, 0, canvas.width, canvas.height);
  $("#player-meta-badge").textContent = "未选中动作";
  $("#frame-counter").textContent = "0 / 0";
  $("#frames-strip").innerHTML = "";
  $("#img-spritesheet").classList.add("hidden");
}

function loadActionIntoPlayer(sheet) {
  if (!sheet) return clearPlayer();
  state.activeAction = sheet;
  state.player.fps = Number(sheet.fps || 12);
  state.player.frameIdx = 0;
  state.player.playing = true;
  $("#rng-player-fps").value = String(state.player.fps);
  $("#lbl-player-fps").textContent = String(state.player.fps);
  $("#btn-play-toggle").textContent = "⏸ 暂停";
  $("#player-meta-badge").textContent = `[${sheet.direction_id}] ${sheet.action_name} · ${sheet.frame_count}帧 · ${sheet.frame_size}px`;

  const ssImg = $("#img-spritesheet");
  if (sheet.spritesheet_b64) {
    ssImg.src = sheet.spritesheet_b64;
    ssImg.classList.remove("hidden");
  } else {
    ssImg.classList.add("hidden");
  }

  const frames = sheet.frames_view || [];
  const strip = $("#frames-strip");
  strip.innerHTML = frames
    .map(
      (fr, idx) => `
      <div class="frame-tile checker-bg ${idx === 0 ? "active" : ""}" data-fidx="${idx}">
        <img src="${fr.b64}" alt="F${idx}" />
        <span>#${idx + 1}</span>
      </div>`
    )
    .join("");
  strip.querySelectorAll(".frame-tile").forEach((t) => {
    t.onclick = () => {
      state.player.playing = false;
      $("#btn-play-toggle").textContent = "▶ 播放";
      state.player.frameIdx = Number(t.dataset.fidx);
      drawCurrentFrame();
    };
  });

  state.player.images = frames.map((fr) => {
    const im = new Image();
    im.onload = () => drawCurrentFrame();
    im.src = fr.b64;
    return im;
  });

  restartPlayerLoop();
}

function restartPlayerLoop() {
  if (state.player.timerId) clearInterval(state.player.timerId);
  const ms = Math.max(35, Math.round(1000 / Math.max(1, state.player.fps)));
  state.player.timerId = setInterval(() => {
    if (!state.player.playing || !state.player.images.length) return;
    state.player.frameIdx = (state.player.frameIdx + 1) % state.player.images.length;
    drawCurrentFrame();
  }, ms);
  drawCurrentFrame();
}

function drawCurrentFrame() {
  const canvas = $("#sprite-canvas");
  const ctx = canvas.getContext("2d");
  const w = canvas.width, h = canvas.height;
  ctx.clearRect(0, 0, w, h);

  const imgs = state.player.images;
  if (!imgs.length) return;
  const idx = state.player.frameIdx % imgs.length;
  const im = imgs[idx];
  const isPix = state.charDetail && state.charDetail.style_id === "pixel";
  ctx.imageSmoothingEnabled = !isPix;

  if (im && im.complete && im.naturalWidth > 0) ctx.drawImage(im, 0, 0, w, h);

  if (state.player.showCrosshair) {
    const cx = w * 0.5, cy = h * 0.86;
    ctx.save();
    ctx.strokeStyle = "rgba(0, 229, 255, 0.65)";
    ctx.lineWidth = 1.2;
    ctx.setLineDash([4, 4]);
    ctx.beginPath();
    ctx.ellipse(cx, cy, w * 0.16, w * 0.056, 0, 0, Math.PI * 2);
    ctx.stroke();

    ctx.strokeStyle = "rgba(255, 90, 121, 0.72)";
    ctx.beginPath();
    ctx.moveTo(0, cy); ctx.lineTo(w, cy);
    ctx.moveTo(cx, 0); ctx.lineTo(cx, h);
    ctx.stroke();

    ctx.fillStyle = "#ff5a79";
    ctx.beginPath();
    ctx.arc(cx, cy, 3.8, 0, Math.PI * 2);
    ctx.fill();
    ctx.restore();
  }

  $("#frame-counter").textContent = `${idx + 1} / ${imgs.length}`;
  $$("#frames-strip .frame-tile").forEach((t, i) => t.classList.toggle("active", i === idx));
}

// ==================== Step 4: Audio & Open-Source CC0 SFX ====================

function renderAudioView() {
  const d = (state.charDetail && state.charDetail.design) || {};
  const vlines = Array.isArray(d.voice_lines) ? d.voice_lines : [];
  const sugBox = $("#voice-suggestions");
  if (vlines.length) {
    sugBox.innerHTML = vlines
      .map(
        (vl, i) => `
        <div class="voice-sug-row">
          <span class="voice-sug-lbl">${esc(vl.label || `台词${i + 1}`)}</span>
          <span class="voice-sug-txt">「${esc(vl.text || "")}」</span>
          <button class="btn btn-cyan btn-xs" data-quick-tts="${i}">🎙️ 一键配音</button>
        </div>`
      )
      .join("");
    sugBox.querySelectorAll("[data-quick-tts]").forEach((btn) => {
      btn.onclick = () => {
        const vl = vlines[Number(btn.dataset.quickTts)];
        generateVoiceLine(vl.label || "台词", vl.text || "");
      };
    });
  } else {
    sugBox.innerHTML = `<div class="empty-sub">在步骤 1 生成人设后，这里会自动列出推荐角色台词供一键配音。</div>`;
  }

  const list = $("#bound-audio-list");
  if (!state.audioAssets.length) {
    list.innerHTML = `<div class="empty-sub">尚未绑定配音或音效，左侧可 AI 生成，右侧可免费选用 320 个开源 CC0 音效。</div>`;
  } else {
    list.innerHTML = state.audioAssets
      .map((a) => {
        const kindCn = a.kind === "voice" ? "AI配音" : a.kind === "ai_sfx" ? "AI音效" : "开源CC0";
        const costTxt = a.cost > 0 ? `${fmtCost(a.cost)} ${unitStr()}` : "免费";
        return `
          <div class="audio-row">
            <span class="audio-kind kind-${esc(a.kind)}">${kindCn}</span>
            <div class="audio-info">
              <div class="audio-title">${esc(a.label)}</div>
              <div class="audio-sub">${esc(a.model_or_source)} · ${costTxt} · ${esc(a.prompt_or_text)}</div>
            </div>
            <button class="btn btn-ghost btn-xs" data-play-path="${esc(a.file_path)}">▶</button>
            <button class="btn btn-danger btn-xs" data-del-aud="${a.id}">✕</button>
          </div>`;
      })
      .join("");

    list.querySelectorAll("[data-play-path]").forEach((b) => (b.onclick = () => playLocalAudio(b.dataset.playPath)));
    list.querySelectorAll("[data-del-aud]").forEach((b) => {
      b.onclick = async () => {
        try {
          const res = await api("delete_audio", Number(b.dataset.delAud), state.activeCharId);
          state.audioAssets = res.audio_assets || [];
          renderAudioView();
          updatePipelineStatus();
          await reloadCharList();
        } catch (e) {
          toast(e.message, "err");
        }
      };
    });
  }
}

async function generateVoiceLine(label, text) {
  if (!state.activeCharId) return;
  const model = $("#sel-tts-model").value;
  setLoading(true, `正在为「${state.charDetail?.name || "所选角色"}」合成角色配音...`, `${model} · ${text}`, { mode: "audio" });
  try {
    const res = await api("generate_voice_line", state.activeCharId, label, text, model);
    state.audioAssets = res.audio_assets || [];
    state.costChar = res.cost_character;
    state.costGlobal = res.cost_global;
    state.settings = res.settings || state.settings;
    renderAudioView();
    updatePipelineStatus();
    updateHud();
    await reloadCharList();
    if (res.audio_b64) playAudioB64(res.audio_b64);
    toast(`角色语音已生成（消费 ${fmtCost(res.cost)} ${unitStr()}）`, "ok");
  } catch (e) {
    toast("配音失败：" + e.message, "err");
  } finally {
    setLoading(false);
  }
}

async function playLocalAudio(filePath) {
  try {
    const res = await api("get_audio_b64", filePath);
    playAudioB64(res.b64);
  } catch (e) {
    toast("音频播放失败：" + e.message, "err");
  }
}

function playAudioB64(dataUrl) {
  const player = $("#global-audio-player");
  player.src = dataUrl;
  player.classList.remove("hidden");
  player.play().catch(() => {});
}

async function loadCc0Sfx() {
  try {
    const q = ($("#inp-sfx-search") && $("#inp-sfx-search").value.trim()) || "";
    const data = await api("search_cc0_sfx", q, state.sfxActionFilter);
    $("#sfx-lib-status").textContent = data.available
      ? `已连接本地开源 CC0 音效库：共 ${data.total} 个无损 WAV（当前匹配 ${data.matched} 个）`
      : `未找到本地 SFX 目录（${data.root}），可在「配置」页修改路径`;

    const list = $("#sfx-list");
    if (!data.items || !data.items.length) {
      list.innerHTML = `<div class="empty-sub" style="padding:12px;">没有匹配的音效</div>`;
      return;
    }
    list.innerHTML = data.items
      .map(
        (it) => `
        <div class="sfx-item">
          <div class="audio-info">
            <div class="sfx-name">${esc(it.name)}</div>
            <div class="sfx-cat">${esc(it.category_cn)} · ${it.size_kb} KB · ${esc(it.license)}</div>
          </div>
          <button class="btn btn-ghost btn-xs" data-sfx-play="${esc(it.path)}">▶ 试听</button>
          <button class="btn btn-emerald btn-xs" data-sfx-bind="${esc(it.path)}" data-sfx-name="${esc(it.name)}">＋ 绑定</button>
        </div>`
      )
      .join("");

    list.querySelectorAll("[data-sfx-play]").forEach((b) => (b.onclick = () => playLocalAudio(b.dataset.sfxPlay)));
    list.querySelectorAll("[data-sfx-bind]").forEach((b) => {
      b.onclick = async () => {
        if (!state.activeCharId) return;
        try {
          const res = await api("bind_cc0_sfx", state.activeCharId, b.dataset.sfxName, b.dataset.sfxBind);
          state.audioAssets = res.audio_assets || [];
          renderAudioView();
          updatePipelineStatus();
          await reloadCharList();
          toast(`已绑定开源 CC0 音效「${b.dataset.sfxName}」（免费）`, "ok");
        } catch (e) {
          toast(e.message, "err");
        }
      };
    });
  } catch (e) {
    toast("加载开源音效失败：" + e.message, "err");
  }
}

// ==================== Step 5: Billing & Model Plaza ====================

async function refreshBalance(silent = false) {
  try {
    const res = await api("refresh_balance");
    state.settings.last_balance = String(res.balance);
    state.settings.last_balance_unit = res.unit || "算力";
    updateHud();
    if (!$("#view-billing").classList.contains("hidden")) renderBillingView();
    if (!silent) toast(`实时余额：${Number(res.balance).toFixed(4)} ${res.unit || "算力"}`, "ok");
  } catch (e) {
    if (!silent) toast("余额查询失败：" + e.message, "err");
  }
}

function renderBillingView() {
  const unit = unitStr();
  const bal = state.settings.last_balance;
  $("#kpi-balance").textContent = bal ? `${Number(bal).toFixed(2)} ${unit}` : `-- ${unit}`;
  const cc = state.costChar || { total_cost: 0, by_category: {} };
  $("#kpi-char-total").textContent = `${fmtCost(cc.total_cost)} ${unit}`;
  const bc = cc.by_category || {};
  $("#kpi-char-split").textContent = `对话 ${fmtCost(bc.chat)} | 生图 ${fmtCost(bc.image)} | 音频 ${fmtCost(bc.audio)}`;
  const cg = state.costGlobal || { global_total_cost: 0, call_count: 0 };
  $("#kpi-global-total").textContent = `${fmtCost(cg.global_total_cost)} ${unit}`;
  $("#kpi-global-calls").textContent = `共 ${cg.call_count || 0} 次模型调用`;
  const availCnt = state.modelCatalog.filter((m) => m.available).length;
  $("#kpi-plaza-count").textContent = `${availCnt} / ${state.modelCatalog.length}`;

  const filtered = state.modelCatalog.filter((m) => state.catalogFilter === "all" || m.model_type === state.catalogFilter);
  $("#tbl-model-catalog").innerHTML = filtered
    .map((m) => {
      let priceStr = "-";
      if (m.observed_avg_cost > 0) priceStr = `实测 ${fmtCost(m.observed_avg_cost)} /次`;
      else if (m.billing_mode === "per_1m_tokens" && (m.input_price > 0 || m.output_price > 0))
        priceStr = `入${m.input_price} / 出${m.output_price} (每M)`;
      else if (m.per_call_price > 0) priceStr = `约 ${fmtCost(m.per_call_price)} /次`;
      else priceStr = "按平台实时扣费";
      return `
        <tr>
          <td class="mono"><strong>${esc(m.model_name)}</strong><div class="hint-text">${esc(m.description || "")}</div></td>
          <td>${esc(m.model_type)}</td>
          <td class="mono">${esc(priceStr)}</td>
          <td class="${m.available ? "badge-ok" : "badge-off"}">${m.available ? "● 在线" : "● 不可用"}</td>
        </tr>`;
    })
    .join("");

  const ledgerSrc = state.ledgerScope === "global" ? state.costGlobal : state.costChar;
  const rows = (ledgerSrc && ledgerSrc.recent_items) || [];
  $("#tbl-cost-ledger").innerHTML = rows.length
    ? rows
        .map(
          (r) => `
          <tr>
            <td>${esc(r.workflow_step)}</td>
            <td class="mono">${esc(r.model_name)}</td>
            <td class="mono gold">${fmtCost(r.cost)} ${esc(unit)}</td>
            <td class="hint-text">${esc((r.created_at || "").slice(5, 16))}</td>
          </tr>`
        )
        .join("")
    : `<tr><td colspan="4" class="empty-sub">暂无消费记录</td></tr>`;
}

async function onSyncPlaza() {
  setLoading(true, "正在同步模型广场最新可用模型与余额...", "拉取 /v1/skills/models 与 /v1/skills/balance");
  try {
    const res = await api("sync_model_plaza");
    state.modelCatalog = res.model_catalog || [];
    state.settings = res.settings || state.settings;
    updateHud();
    renderBillingView();
    toast(`模型广场同步成功，共收录 ${res.sync.synced_count} 个模型`, "ok");
  } catch (e) {
    toast("同步失败：" + e.message, "err");
  } finally {
    setLoading(false);
  }
}

async function onDiagnoseModels() {
  setLoading(true, "正在同步模型广场并由 AI 巡检所有配置模型...", "检测是否存在下线或异常模型并给出最优替换方案");
  try {
    const res = await api("diagnose_and_fix_models", "");
    state.modelCatalog = res.model_catalog || state.modelCatalog;
    const diag = res.diagnosis || {};
    const rec = diag.recommended || {};
    const box = $("#diag-box");
    box.classList.remove("hidden");
    box.innerHTML = `
      <div><strong>诊断结论：</strong>${esc(diag.summary || "巡检完成")}</div>
      <div class="mono" style="font-size:11.5px; color:#9ec5ff;">
        建议配置 → 简单问答: ${esc(rec.fast_chat_model)} | 复杂文本: ${esc(rec.complex_chat_model)} | 生图: ${esc(rec.image_model)} | 语音: ${esc(rec.tts_model)} | AI音效: ${esc(rec.sfx_ai_model)}
      </div>
      <div class="row-end">
        <button class="btn btn-emerald btn-sm" id="btn-apply-diag-rec">✅ 一键应用推荐模型配置</button>
      </div>`;
    $("#btn-apply-diag-rec").onclick = async () => {
      try {
        state.settings = await api("apply_recommended_models", rec);
        populateSelects();
        renderSettingsForm();
        toast("已应用最新推荐模型配置！", "ok");
      } catch (err) {
        toast(err.message, "err");
      }
    };
    renderBillingView();
  } catch (e) {
    toast("AI 诊断失败：" + e.message, "err");
  } finally {
    setLoading(false);
  }
}

// ==================== Cost Summary Modals & Export ====================

function openBatchReceiptModal(title, desc, batchCost, callCnt) {
  const unit = unitStr();
  $("#modal-cost-title").textContent = title;
  $("#modal-cost-body").innerHTML = `
    <div class="diag-box" style="border-color: var(--emerald);"><div>${esc(desc)}</div></div>
    <div class="receipt-hero">
      <div>
        <div class="hint-text">本次批量流程总消费（约 ${callCnt} 次模型调用）</div>
        <div class="receipt-big">${fmtCost(batchCost)} ${esc(unit)}</div>
      </div>
      <div style="text-align:right; font-size:12px;">
        <div>账户实时余额：<strong class="mono cyan">${esc(state.settings.last_balance || "--")} ${esc(unit)}</strong></div>
        <div class="hint-text" style="margin-top:4px;">工作台累计消费：${fmtCost(state.costGlobal?.global_total_cost || 0)} ${esc(unit)}</div>
      </div>
    </div>`;
  $("#btn-modal-open-dir").style.display = "none";
  $("#cost-modal").classList.remove("hidden");
}

function openCostSummaryModal(costSum, exportInfo = null) {
  const unit = unitStr();
  const c = state.charDetail || { name: "当前角色" };
  const sum = costSum || state.costChar || { total_cost: 0, call_count: 0, by_category: {}, by_model: [] };
  const bc = sum.by_category || {};

  $("#modal-cost-title").textContent = exportInfo
    ? `🎉 资产导出成功 & 本次工作流总消费汇总 — ${c.name}`
    : `🧾 本次工作流总消费汇总 — ${c.name}`;

  const modelRows = (sum.by_model || [])
    .map(
      (bm) => `
      <tr>
        <td class="mono">${esc(bm.model)}</td>
        <td>${esc(bm.category)}</td>
        <td>${bm.calls} 次</td>
        <td class="mono gold">${fmtCost(bm.cost)} ${esc(unit)}</td>
      </tr>`
    )
    .join("");

  const exportBanner = exportInfo
    ? `<div class="diag-box" style="border-color: var(--emerald);">
        <div><strong class="emerald">✅ 已导出 ${exportInfo.file_count} 个标准游戏资产文件</strong>（含 45°定妆 + 8方位透明PNG + 动作序列散图/SpriteSheet/frames.json/GIF + 音效 + 消费账单 MD）</div>
        <div class="mono hint-text">${esc(exportInfo.export_dir)}</div>
      </div>`
    : "";

  $("#modal-cost-body").innerHTML = `
    ${exportBanner}
    <div class="receipt-hero">
      <div>
        <div class="hint-text">本角色工作流总消费（共 ${sum.call_count || 0} 次模型调用）</div>
        <div class="receipt-big">${fmtCost(sum.total_cost)} ${esc(unit)}</div>
      </div>
      <div style="text-align:right; font-size:12px;">
        <div>💬 对话文本：<strong class="mono">${fmtCost(bc.chat)}</strong></div>
        <div>🎨 AI 生图：<strong class="mono">${fmtCost(bc.image)}</strong></div>
        <div>🔊 音频配音：<strong class="mono">${fmtCost(bc.audio)}</strong></div>
        <div class="hint-text" style="margin-top:4px;">账户余额：${esc(state.settings.last_balance || "--")} ${esc(unit)}</div>
      </div>
    </div>
    <div>
      <div class="sub-label">按大模型消费明细：</div>
      <table class="data-table">
        <thead><tr><th>大模型</th><th>分类</th><th>调用次数</th><th>小计消费</th></tr></thead>
        <tbody>${modelRows || '<tr><td colspan="4" class="empty-sub">本角色尚未产生大模型消费</td></tr>'}</tbody>
      </table>
    </div>`;

  const openBtn = $("#btn-modal-open-dir");
  if (exportInfo && exportInfo.export_dir) {
    state.lastExportDir = exportInfo.export_dir;
    openBtn.style.display = "inline-flex";
  } else {
    openBtn.style.display = "none";
  }
  $("#cost-modal").classList.remove("hidden");
}

async function onExportPackage(targetCid = null) {
  const cid = targetCid || state.activeCharId;
  if (!cid) return;
  setLoading(true, "正在打包标准游戏引擎资产并结算总消费...", "输出 PNG 序列帧 + SpriteSheet + frames.json + GIF + 音频 + 消费汇总账单");
  try {
    const res = await api("export_package", cid, true);
    if (cid === state.activeCharId) state.costChar = res.cost_summary;
    if (res.settings) state.settings = res.settings;
    updateHud();
    openCostSummaryModal(res.cost_summary, res);
  } catch (e) {
    toast("导出失败：" + e.message, "err");
  } finally {
    setLoading(false);
  }
}

// ==================== Settings ====================

function renderSettingsForm() {
  const s = state.settings || {};
  $("#set-api-key").value = s.api_key || "";
  $("#set-fast-chat").value = s.fast_chat_model || "gem-3.1-flash";
  $("#set-complex-chat").value = s.complex_chat_model || "tt-6.3-astra";
  $("#set-image-model").value = s.image_model || "tt-image-2.6";
  $("#set-tts-model").value = s.tts_model || "doubao-seed-tts-3.0";
  $("#set-aisfx-model").value = s.sfx_ai_model || "music-2.5+";
  $("#set-sfx-dir").value = s.sfx_kit_dir || "";
}

async function onSaveSettings() {
  const patch = {
    api_key: $("#set-api-key").value.trim(),
    fast_chat_model: $("#set-fast-chat").value.trim() || "gem-3.1-flash",
    complex_chat_model: $("#set-complex-chat").value.trim() || "tt-6.3-astra",
    image_model: $("#set-image-model").value,
    tts_model: $("#set-tts-model").value,
    sfx_ai_model: $("#set-aisfx-model").value.trim() || "music-2.5+",
    sfx_kit_dir: $("#set-sfx-dir").value.trim(),
  };
  try {
    state.settings = await api("update_settings", patch);
    populateSelects();
    updateKeyBannerVisibility();
    toast("配置已永久保存（已绑定官方内置默认高速网关），正在校验余额...", "ok");
    await refreshBalance(false);
  } catch (e) {
    toast("保存失败：" + e.message, "err");
  }
}

// ==================== Event Bindings ====================

function bindEvents() {
  $$(".nav-item").forEach((b) => (b.onclick = () => switchView(b.dataset.view)));
  $("#btn-new-char").onclick = () => createNewCharacter(false);
  $("#btn-hud-refresh-bal").onclick = () => refreshBalance(false);
  $("#btn-bill-refresh-bal").onclick = () => refreshBalance(false);
  $("#btn-hud-export").onclick = () => onExportPackage();
  $("#btn-export-from-actions").onclick = () => onExportPackage();

  // Topbar & Lock Banner
  $("#btn-topbar-lock").onclick = () => {
    if (!state.activeCharId || !state.charDetail) return;
    toggleCharacterLock(state.activeCharId, Number(state.charDetail.is_locked) !== 1);
  };
  $("#btn-topbar-expand").onclick = () => state.activeCharId && openCharacterDrawer(state.activeCharId);
  $("#btn-banner-expand").onclick = () => state.activeCharId && openCharacterDrawer(state.activeCharId);
  $("#btn-banner-unlock").onclick = () => state.activeCharId && toggleCharacterLock(state.activeCharId, false);
  $("#btn-lock-from-actions").onclick = () => {
    if (!state.activeCharId || !state.charDetail) return;
    toggleCharacterLock(state.activeCharId, Number(state.charDetail.is_locked) !== 1);
  };

  // Vault View
  $("#inp-vault-search").oninput = renderVaultView;
  $$("#vault-filter-tabs .tab-pill").forEach((b) => {
    b.onclick = () => {
      state.vaultFilter = b.dataset.vf;
      $$("#vault-filter-tabs .tab-pill").forEach((x) => x.classList.toggle("active", x === b));
      renderVaultView();
    };
  });
  $("#btn-vault-lock-all").onclick = () => lockAllCompleted(null);
  $("#btn-proj-lock-all").onclick = () => lockAllCompleted(state.activeProject?.id || null);

  // Expandable Character Drawer
  $("#btn-close-drawer").onclick = closeCharacterDrawer;
  $("#char-drawer").onclick = (e) => {
    if (e.target.id === "char-drawer") closeCharacterDrawer();
  };
  $$("#drawer-tabs .drw-tab").forEach((b) => (b.onclick = () => switchDrawerTab(b.dataset.dtab)));
  $("#btn-drw-lock-toggle").onclick = () => {
    const c = state.drawer.detail?.character;
    if (c) toggleCharacterLock(c.id, Number(c.is_locked) !== 1);
  };
  $("#btn-drw-export").onclick = () => {
    const c = state.drawer.detail?.character;
    if (c) onExportPackage(c.id);
  };
  $$("[data-drw-jump]").forEach((btn) => {
    btn.onclick = async () => {
      const c = state.drawer.detail?.character;
      const targetView = btn.dataset.drwJump;
      closeCharacterDrawer();
      if (c) await selectCharacter(c.id);
      switchView(targetView);
    };
  });
  $("#btn-drw-run-opt").onclick = onDrawerAiOptimize;
  $("#btn-drw-save-manual").onclick = onDrawerSaveManual;
  $$("#drw-opt-chips .opt-chip").forEach((ch) => {
    ch.onclick = () => {
      $("#inp-drw-opt-instr").value = ch.dataset.optPreset || "";
      $("#inp-drw-opt-instr").focus();
    };
  });

  // Holographic Loader Preview & Portal Links
  $("#btn-preview-loader").onclick = () => openLoaderPreview(state.charDetail?.concept_rgba_b64 ? "dir8" : "genesis");
  $("#btn-close-preview-loader").onclick = () => setLoading(false);
  $$("#holo-preview-bar [data-prev-mode]").forEach((btn) => {
    btn.onclick = () => openLoaderPreview(btn.dataset.prevMode);
  });
  $("#btn-banner-get-key").onclick = () => openPortalUrl("key");
  $("#btn-banner-goto-settings").onclick = () => switchView("settings");
  $("#btn-get-api-key").onclick = () => openPortalUrl("key");
  $("#btn-get-api-key-inline").onclick = () => openPortalUrl("key");
  $("#btn-settings-pricing").onclick = () => openPortalUrl("pricing");
  $("#btn-portal-key").onclick = () => openPortalUrl("key");
  $("#btn-portal-source").onclick = () => openPortalUrl("source");
  $("#btn-portal-gateway").onclick = () => openPortalUrl("gateway");
  $("#btn-drw-play-toggle").onclick = () => {
    state.drawer.playing = !state.drawer.playing;
    $("#btn-drw-play-toggle").textContent = state.drawer.playing ? "⏸ 暂停" : "▶ 播放";
  };
  $("#rng-drw-fps").oninput = (e) => {
    state.drawer.fps = Number(e.target.value);
    $("#lbl-drw-fps").textContent = String(state.drawer.fps);
    restartDrawerLoop();
  };
  $$("#drw-ver-filters .tab-pill").forEach((b) => {
    b.onclick = () => {
      state.drawer.verFilter = b.dataset.vf;
      $$("#drw-ver-filters .tab-pill").forEach((x) => x.classList.toggle("active", x === b));
      renderDrawerHistory();
    };
  });

  // Cost modal
  $("#btn-open-cost-modal").onclick = async () => {
    try {
      const res = await api("get_cost_summary", state.activeCharId);
      state.costChar = res.character_cost;
      state.costGlobal = res.global_cost;
      openCostSummaryModal(res.character_cost, null);
    } catch (e) {
      toast(e.message, "err");
    }
  };
  $("#btn-close-cost-modal").onclick = () => $("#cost-modal").classList.add("hidden");
  $("#btn-modal-ok").onclick = () => $("#cost-modal").classList.add("hidden");
  $("#btn-modal-open-dir").onclick = () => state.lastExportDir && api("open_folder", state.lastExportDir);

  // View 0
  $("#sel-project-list").onchange = (e) => {
    const p = state.projects.find((x) => x.id === Number(e.target.value));
    if (p) loadProjectIntoForm(p);
  };
  $("#btn-new-project").onclick = () => {
    loadProjectIntoForm(makeBlankProject());
    toast("已切换为空白游戏立项表单");
  };
  $("#btn-save-project").onclick = () => onSaveProject(false).catch((e) => toast(e.message, "err"));
  $("#btn-del-project").onclick = async () => {
    if (!state.activeProject || !state.activeProject.id) return;
    if (!confirm("确定删除该立项记录？（不会删除已生成的角色资产）")) return;
    try {
      const res = await api("delete_project", state.activeProject.id);
      state.projects = res.projects || [];
      initProjectWorkspace();
      toast("立项已删除");
    } catch (e) {
      toast(e.message, "err");
    }
  };
  $("#inp-proj-heroes").oninput = updateProjectTotalBadge;
  $("#inp-proj-npcs").oninput = updateProjectTotalBadge;
  $("#sel-proj-img-model").onchange = updateRosterEstimate;
  $("#btn-add-monster-type").onclick = () => {
    state.activeProject.monster_types.push({ type_name: "新怪物类型", count: 1 });
    renderMonsterTypesList();
    updateProjectTotalBadge();
  };
  $("#btn-ai-gen-project").onclick = onAiGenerateProjectPlan;
  $("#btn-add-roster-row").onclick = () => {
    const uid = Math.random().toString(16).slice(2, 10);
    state.activeProject.roster.push({
      uid, role_category: "monster", sub_type: "普通小怪", name: "新怪物", brief: "", status: "pending", character_id: null, is_locked: 0,
    });
    state.rosterSelectedUids.add(uid);
    renderRosterList();
  };
  $("#btn-roster-select-pending").onclick = () => {
    state.rosterSelectedUids = new Set(
      (state.activeProject.roster || []).filter((r) => r.status !== "done" && !r.is_locked).map((r) => r.uid)
    );
    renderRosterList();
  };
  $("#btn-run-roster-batch").onclick = onRunRosterBatch;
  $("#btn-stop-roster-batch").onclick = () => {
    state.rosterBatchAbort = true;
    toast("正在中止批量队列，等待当前角色完成后停止...");
  };

  // View 1
  $$("#seg-entity-type .seg-btn").forEach((b) => {
    b.onclick = () => {
      $$("#seg-entity-type .seg-btn").forEach((x) => x.classList.toggle("active", x === b));
      syncConceptHeaderPatch().catch((e) => toast(e.message, "err"));
    };
  });
  $("#sel-frame-size").onchange = () => {
    $("#sel-dir8-size").value = $("#sel-frame-size").value;
    syncConceptHeaderPatch().catch((e) => toast(e.message, "err"));
  };
  $("#btn-gen-bible").onclick = onGenerateBible;
  $("#btn-save-bible").onclick = onSaveBibleEdits;
  $("#btn-fast-qa").onclick = onFastQa;
  $("#inp-fast-qa").onkeydown = (e) => e.key === "Enter" && onFastQa();
  $("#btn-gen-portrait").onclick = onGeneratePortrait;
  $("#btn-reprocess-portrait").onclick = async () => {
    if (!state.activeCharId) return;
    try {
      const res = await api("reprocess_portrait_rgba", state.activeCharId);
      state.charDetail = res.character;
      renderPortraitStage();
      toast("已免费重新提取透明背景", "ok");
    } catch (e) {
      toast(e.message, "err");
    }
  };
  $("#btn-fill-portrait-prompt").onclick = async () => {
    if (!state.activeCharId) return;
    try {
      const res = await api("preview_portrait_prompt", state.activeCharId);
      $("#inp-portrait-custom-prompt").value = res.prompt;
    } catch (e) {
      toast(e.message, "err");
    }
  };
  $$("#seg-portrait-view .seg-btn").forEach((b) => {
    b.onclick = () => {
      state.portraitViewMode = b.dataset.val;
      $$("#seg-portrait-view .seg-btn").forEach((x) => x.classList.toggle("active", x === b));
      renderPortraitStage();
    };
  });
  $("#btn-confirm-portrait").onclick = async () => {
    if (!state.activeCharId) return;
    try {
      const res = await api("confirm_portrait", state.activeCharId, true);
      state.charDetail = res.character;
      renderPortraitStage();
      switchView("dir8");
      toast("形象已锁定！现在可一键生成八方位透明切片", "ok");
    } catch (e) {
      toast(e.message, "err");
    }
  };

  // View 2
  $("#btn-gen-dir8").onclick = onGenerateDir8;
  $("#btn-reslice-dir8").onclick = onResliceDir8;
  $$("#seg-dir8-sheet-view .seg-btn").forEach((b) => {
    b.onclick = () => {
      state.dir8SheetViewMode = b.dataset.val;
      $$("#seg-dir8-sheet-view .seg-btn").forEach((x) => x.classList.toggle("active", x === b));
      renderDir8Grid();
    };
  });
  $("#btn-confirm-dir8").onclick = async () => {
    if (!state.activeCharId) return;
    try {
      const res = await api("confirm_8dir", state.activeCharId, true);
      state.charDetail = res.character;
      switchView("actions");
      toast("八方位已确认！可单个生成或一键生成全部动作", "ok");
    } catch (e) {
      toast(e.message, "err");
    }
  };

  // View 3
  $("#btn-open-new-action").onclick = () => $("#action-modal").classList.remove("hidden");
  $("#btn-close-action-modal").onclick = () => $("#action-modal").classList.add("hidden");
  $("#btn-cancel-new-act").onclick = () => $("#action-modal").classList.add("hidden");
  $("#btn-save-new-act").onclick = onCreateCustomAction;
  $("#sel-act-frames").onchange = updateBatchActionEst;
  $("#sel-act-model").onchange = updateBatchActionEst;
  $$("#seg-batch-act-scope .seg-btn").forEach((b) => {
    b.onclick = () => {
      state.batchActionScope = b.dataset.val;
      $$("#seg-batch-act-scope .seg-btn").forEach((x) => x.classList.toggle("active", x === b));
      updateBatchActionEst();
    };
  });
  $("#btn-bact-core4").onclick = () => { state.batchActionChecked = new Set(["idle", "walk", "attack", "hit"]); renderBatchActionChecks(); };
  $("#btn-bact-all").onclick = () => { state.batchActionChecked = new Set((state.actionPresets || []).map((a) => a.id)); renderBatchActionChecks(); };
  $("#btn-bact-none").onclick = () => { state.batchActionChecked = new Set(); renderBatchActionChecks(); };
  $("#btn-gen-action").onclick = onGenerateAction;
  $("#btn-run-batch-actions").onclick = onRunBatchActions;
  $("#btn-stop-batch-actions").onclick = () => { state.actionBatchAbort = true; toast("正在中止动作队列..."); };

  $("#btn-play-toggle").onclick = () => {
    state.player.playing = !state.player.playing;
    $("#btn-play-toggle").textContent = state.player.playing ? "⏸ 暂停" : "▶ 播放";
  };
  $("#btn-prev-frame").onclick = () => {
    if (!state.player.images.length) return;
    state.player.playing = false;
    $("#btn-play-toggle").textContent = "▶ 播放";
    state.player.frameIdx = (state.player.frameIdx - 1 + state.player.images.length) % state.player.images.length;
    drawCurrentFrame();
  };
  $("#btn-next-frame").onclick = () => {
    if (!state.player.images.length) return;
    state.player.playing = false;
    $("#btn-play-toggle").textContent = "▶ 播放";
    state.player.frameIdx = (state.player.frameIdx + 1) % state.player.images.length;
    drawCurrentFrame();
  };
  $("#rng-player-fps").oninput = (e) => {
    state.player.fps = Number(e.target.value);
    $("#lbl-player-fps").textContent = String(state.player.fps);
    restartPlayerLoop();
  };
  $("#chk-crosshair").onchange = (e) => { state.player.showCrosshair = e.target.checked; drawCurrentFrame(); };
  $$("#seg-player-bg .seg-btn").forEach((b) => {
    b.onclick = () => {
      const val = b.dataset.val;
      $$("#seg-player-bg .seg-btn").forEach((x) => x.classList.toggle("active", x === b));
      const stage = $("#canvas-stage");
      stage.classList.remove("checker-bg", "bg-dark-stage", "bg-grass-stage");
      stage.classList.add(val === "dark" ? "bg-dark-stage" : val === "grass" ? "bg-grass-stage" : "checker-bg");
    };
  });
  $("#btn-reslice-action").onclick = async () => {
    if (!state.activeAction) return;
    const fsize = Number($("#sel-frame-size").value || 256);
    const shadow = $("#chk-act-shadow").checked;
    setLoading(true, "正在免费应用防漂浮算法重裁序列帧...", `全局等比核心对齐 · 阴影:${shadow ? "开启" : "关闭"}`, { mode: "action", dirId: state.activeAction.direction_id, frameCount: state.activeAction.frame_count });
    try {
      const updated = await api("reslice_action", state.activeAction.id, fsize, state.player.fps, shadow);
      loadActionIntoPlayer(updated);
      toast("已免费完成防抖重裁并更新 SpriteSheet / GIF！", "ok");
    } catch (e) {
      toast(e.message, "err");
    } finally {
      setLoading(false);
    }
  };

  // View 4
  $("#btn-gen-tts").onclick = () => generateVoiceLine($("#inp-tts-label").value.trim() || "角色语音", $("#inp-tts-text").value.trim());
  $("#btn-gen-aisfx").onclick = async () => {
    if (!state.activeCharId) return;
    const lbl = $("#inp-aisfx-label").value.trim() || "AI 音效";
    const p = $("#inp-aisfx-prompt").value.trim();
    const m = $("#sel-aisfx-model").value;
    if (!p) return toast("请输入音效描述", "err");
    setLoading(true, `正在为「${state.charDetail?.name || "所选角色"}」生成专属音效/配乐...`, `${m} · ${p}`, { mode: "audio" });
    try {
      const res = await api("generate_ai_sfx", state.activeCharId, lbl, p, m);
      state.audioAssets = res.audio_assets || [];
      state.costChar = res.cost_character;
      state.costGlobal = res.cost_global;
      state.settings = res.settings || state.settings;
      renderAudioView();
      updatePipelineStatus();
      updateHud();
      await reloadCharList();
      if (res.audio_b64) playAudioB64(res.audio_b64);
      toast(`AI 音效已生成（消费 ${fmtCost(res.cost)} ${unitStr()}）`, "ok");
    } catch (e) {
      toast("AI 音效生成失败：" + e.message, "err");
    } finally {
      setLoading(false);
    }
  };
  $("#inp-sfx-search").oninput = () => loadCc0Sfx();
  $$("#sfx-action-tabs .tab-pill").forEach((b) => {
    b.onclick = () => {
      state.sfxActionFilter = b.dataset.act;
      $$("#sfx-action-tabs .tab-pill").forEach((x) => x.classList.toggle("active", x === b));
      loadCc0Sfx();
    };
  });

  // View 5
  $("#btn-sync-plaza").onclick = onSyncPlaza;
  $("#btn-diagnose-models").onclick = onDiagnoseModels;
  $("#btn-open-pricing-portal").onclick = () =>
    api("open_external_url", state.settings.pricing_portal_url || "https://ai.jck123.cn/api/pricing");
  $$("#seg-catalog-filter .seg-btn").forEach((b) => {
    b.onclick = () => {
      state.catalogFilter = b.dataset.val;
      $$("#seg-catalog-filter .seg-btn").forEach((x) => x.classList.toggle("active", x === b));
      renderBillingView();
    };
  });
  $$("#seg-ledger-scope .seg-btn").forEach((b) => {
    b.onclick = () => {
      state.ledgerScope = b.dataset.val;
      $$("#seg-ledger-scope .seg-btn").forEach((x) => x.classList.toggle("active", x === b));
      renderBillingView();
    };
  });

  // View 6
  $("#btn-save-settings").onclick = onSaveSettings;
  $("#btn-toggle-key").onclick = () => {
    const inp = $("#set-api-key");
    inp.type = inp.type === "password" ? "text" : "password";
  };
}

function startWhenReady() {
  bindEvents();
  if (window.pywebview && window.pywebview.api) {
    initApp();
  } else {
    window.addEventListener("pywebviewready", () => initApp(), { once: true });
  }
}

document.addEventListener("DOMContentLoaded", startWhenReady);
