"""
零端口桌面 IPC 桥接层（v3 升级版 · window.pywebview.api.*）
新增：
- 角色锁定归档保护（is_locked）：锁定定稿防误覆盖/防误删，支持批量跳过与一键锁全套
- 完整生成记录与版本快照留存（asset_versions）：每次生成定妆/八方位/动作均自动保留独立快照目录，随时缩略图对比并免费一键回滚
- 一键 AI 定向微调优化（ai_optimize_character）：展开详情抽屉内输入一句话修改意见，定向改写锚点并携带旧图参考重绘，旧版自动保留
- 生图全流程加固：4 款模型专属参数适配 + 本地 Base64 内联参考图（动作序列直接喂入步骤 2 切好的对应方向精准图！）+ 瞬时重试
- 100% 本地 Base64 Data URL 直传，严格保持 0 TCP 监听端口！
"""

import base64
import io
import os
import re
import shutil
import uuid
import webbrowser
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from PIL import Image

from .ai_media import (
    ai_diagnose_and_fix_models,
    ask_fast_qa,
    build_8dir_sheet_prompt,
    build_action_sheet_prompt,
    build_portrait_prompt,
    fetch_live_balance,
    generate_audio,
    generate_character_bible,
    generate_custom_action_choreography,
    generate_game_conception_and_roster,
    generate_image,
    get_all_actions,
    optimize_character_design,
    sync_model_plaza,
)
from .config import (
    AGENT_GATEWAY_URL,
    API_KEY_PORTAL_URL,
    ASSETS_DIR,
    LOCKED_API_BASE,
    PRICING_PORTAL_URL,
    SOURCE_HUB_URL,
)
from .database import (
    add_asset_version,
    add_audio_asset,
    count_character_stats,
    create_character,
    delete_action_sheet,
    delete_asset_version,
    delete_audio_asset,
    delete_character,
    delete_custom_action,
    delete_game_project,
    get_action_sheet,
    get_asset_version,
    get_character,
    get_cost_summary,
    get_game_project,
    get_settings,
    init_db,
    list_action_sheets,
    list_asset_versions,
    list_audio_assets,
    list_characters,
    list_game_projects,
    list_model_catalog,
    now_iso,
    save_game_project,
    update_character,
    update_settings,
    upsert_action_sheet,
    upsert_custom_action,
)
from .exporter import export_character_package
from .presets import (
    ART_STYLES,
    AUDIO_MODELS,
    DEFAULT_MONSTER_TYPES,
    DIRECTIONS_8,
    FRAME_GRID_SPECS,
    FRAME_SIZES,
    GAME_TYPE_PRESETS,
    IMAGE_MODELS,
)
from .sfx_library import scan_open_source_sfx
from .sprite_cv import (
    process_8dir_sheet,
    process_action_spritesheet,
    process_portrait_rgba,
)


def _ok(data: Any) -> Dict[str, Any]:
    return {"ok": True, "data": data}


def _err(msg: Any) -> Dict[str, Any]:
    return {"ok": False, "error": str(msg)}


def _is_pixel_style(style_id: str) -> bool:
    st = next((x for x in ART_STYLES if x["id"] == style_id), None)
    return bool(st and st.get("pixel_mode"))


def _safe_slug(text: str, fallback: str = "item") -> str:
    s = re.sub(r"[^a-zA-Z0-9_\-\u4e00-\u9fa5]+", "_", (text or "").strip()).strip("_")
    return (s[:28] or fallback)


def _img_to_b64(path_str: str, max_dim: Optional[int] = None) -> str:
    if not path_str:
        return ""
    p = Path(path_str)
    if not p.exists():
        return ""
    ext = p.suffix.lower()
    if ext == ".gif":
        return "data:image/gif;base64," + base64.b64encode(p.read_bytes()).decode("ascii")
    try:
        if max_dim:
            with Image.open(p) as im:
                im = im.convert("RGBA")
                if max(im.width, im.height) > max_dim:
                    im.thumbnail((max_dim, max_dim), Image.Resampling.LANCZOS)
                buf = io.BytesIO()
                im.save(buf, format="PNG")
                return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii")
        raw = p.read_bytes()
        mime = "image/jpeg" if ext in (".jpg", ".jpeg") else ("image/webp" if ext == ".webp" else "image/png")
        return f"data:{mime};base64," + base64.b64encode(raw).decode("ascii")
    except Exception:
        return ""


def _audio_to_b64(path_str: str) -> str:
    if not path_str:
        return ""
    p = Path(path_str)
    if not p.exists():
        return ""
    ext = p.suffix.lower()
    mime = "audio/wav" if ext == ".wav" else ("audio/ogg" if ext == ".ogg" else "audio/mpeg")
    return f"data:{mime};base64," + base64.b64encode(p.read_bytes()).decode("ascii")


def _check_unlocked(char: Dict[str, Any]):
    if int(char.get("is_locked") or 0) == 1:
        raise RuntimeError(f"角色「{char.get('name')}」已锁定定稿（防误改保护中），请先点击「🔓 解锁修改」后再操作！")


def _copy_to_history(char_id: int, tag: str, files: Dict[str, str]) -> Dict[str, str]:
    """Copy current generated files into an immutable timestamped snapshot folder so nothing is ever lost."""
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S") + "_" + uuid.uuid4().hex[:4]
    hdir = ASSETS_DIR / f"char_{char_id}" / "history" / f"{_safe_slug(tag, 'ver')}_{stamp}"
    hdir.mkdir(parents=True, exist_ok=True)
    archived: Dict[str, str] = {}
    for k, src in files.items():
        if src and Path(src).exists():
            dst = hdir / f"{k}{Path(src).suffix or '.png'}"
            shutil.copy2(src, dst)
            archived[k] = str(dst)
        else:
            archived[k] = ""
    return archived


def _hydrate_version(v: Dict[str, Any]) -> Dict[str, Any]:
    out = dict(v)
    prev = v.get("preview_path") or v.get("rgba_path") or v.get("raw_path") or ""
    out["thumb_b64"] = _img_to_b64(prev, max_dim=220)
    return out


def _hydrate_character(char: Dict[str, Any]) -> Dict[str, Any]:
    out = dict(char)
    out["is_locked"] = int(char.get("is_locked") or 0)
    out["concept_rgba_b64"] = _img_to_b64(char.get("concept_rgba_path", ""), max_dim=512)
    out["concept_raw_b64"] = _img_to_b64(char.get("concept_raw_path", ""), max_dim=512)
    out["dir8_sheet_rgba_b64"] = _img_to_b64(char.get("dir8_sheet_rgba_path", ""), max_dim=960)
    out["dir8_sheet_raw_b64"] = _img_to_b64(char.get("dir8_sheet_raw_path", ""), max_dim=960)

    dir8_previews: Dict[str, Dict[str, Any]] = {}
    for did, info in (char.get("dir8_frames") or {}).items():
        if isinstance(info, dict):
            item = dict(info)
            item["b64"] = _img_to_b64(info.get("path", ""), max_dim=256)
            dir8_previews[did] = item
    out["dir8_frames_view"] = dir8_previews
    return out


def _hydrate_action(act: Dict[str, Any], include_frames_b64: bool = False) -> Dict[str, Any]:
    out = dict(act)
    out["gif_b64"] = _img_to_b64(act.get("gif_path", ""))
    out["spritesheet_b64"] = _img_to_b64(act.get("spritesheet_path", ""), max_dim=1400)
    out["rgba_sheet_b64"] = _img_to_b64(act.get("rgba_sheet_path", ""), max_dim=800)
    if include_frames_b64:
        frames_b64 = []
        for fr in act.get("frames") or []:
            if isinstance(fr, dict):
                f_item = dict(fr)
                f_item["b64"] = _img_to_b64(fr.get("path", ""))
                frames_b64.append(f_item)
        out["frames_view"] = frames_b64
    return out


def _hydrate_project(proj: Dict[str, Any]) -> Dict[str, Any]:
    """Attach fresh character portrait thumbnails, lock state & completion flags to roster entries."""
    out = dict(proj)
    roster = []
    for item in (proj.get("roster") or []):
        entry = dict(item)
        cid = entry.get("character_id")
        if cid:
            c = get_character(int(cid))
            if c:
                entry["thumb_b64"] = _img_to_b64(c.get("concept_rgba_path", ""), max_dim=140)
                entry["has_dir8"] = len(c.get("dir8_frames") or {}) >= 8
                entry["is_locked"] = int(c.get("is_locked") or 0)
                if c.get("concept_rgba_path"):
                    entry["status"] = "done"
            else:
                entry["character_id"] = None
                entry["status"] = "pending"
                entry["thumb_b64"] = ""
                entry["is_locked"] = 0
        else:
            entry["is_locked"] = 0
        roster.append(entry)
    out["roster"] = roster
    return out


def _ensure_backfill_versions():
    """One-time safe backfill so pre-existing characters (like char_2) also have initial history snapshots."""
    for c in list_characters():
        cid = c["id"]
        if list_asset_versions(cid):
            continue
        if c.get("concept_rgba_path") and Path(c["concept_rgba_path"]).exists():
            arch = _copy_to_history(cid, "portrait_init", {"raw": c.get("concept_raw_path", ""), "rgba": c["concept_rgba_path"]})
            add_asset_version(
                {
                    "character_id": cid,
                    "asset_type": "portrait",
                    "ref_key": "portrait",
                    "label": "45°定妆图 (已有记录)",
                    "model_name": "已归档",
                    "raw_path": arch["raw"],
                    "rgba_path": arch["rgba"],
                    "preview_path": arch["rgba"],
                    "remote_url": c.get("concept_remote_url", ""),
                    "meta": {"frame_size": 512, "anchor_prompt_en": c.get("anchor_prompt_en", "")},
                }
            )
        if c.get("dir8_sheet_rgba_path") and Path(c["dir8_sheet_rgba_path"]).exists():
            arch = _copy_to_history(cid, "dir8_init", {"raw": c.get("dir8_sheet_raw_path", ""), "rgba": c["dir8_sheet_rgba_path"]})
            add_asset_version(
                {
                    "character_id": cid,
                    "asset_type": "dir8",
                    "ref_key": "dir8",
                    "label": f"八方位整图 ({c.get('frame_size', 256)}px)",
                    "model_name": "已归档",
                    "raw_path": arch["raw"],
                    "rgba_path": arch["rgba"],
                    "preview_path": arch["rgba"],
                    "remote_url": c.get("dir8_sheet_remote_url", ""),
                    "meta": {"frame_size": c.get("frame_size", 256)},
                }
            )
        for act in list_action_sheets(cid):
            if act.get("raw_sheet_path") and Path(act["raw_sheet_path"]).exists():
                arch = _copy_to_history(
                    cid,
                    f"act_{act['action_id']}_{act['direction_id']}",
                    {"raw": act["raw_sheet_path"], "rgba": act.get("rgba_sheet_path", ""), "preview": act.get("gif_path") or act.get("spritesheet_path", "")},
                )
                add_asset_version(
                    {
                        "character_id": cid,
                        "asset_type": "action",
                        "ref_key": f"{act['action_id']}_{act['direction_id']}",
                        "label": f"[{act['direction_id']}] {act['action_name']} ({act['frame_count']}帧)",
                        "model_name": "已归档",
                        "raw_path": arch["raw"],
                        "rgba_path": arch["rgba"],
                        "preview_path": arch["preview"] or arch["rgba"],
                        "remote_url": act.get("remote_url", ""),
                        "meta": {
                            "direction_id": act["direction_id"],
                            "action_id": act["action_id"],
                            "action_name": act["action_name"],
                            "frame_count": act["frame_count"],
                            "grid_rows": act["grid_rows"],
                            "grid_cols": act["grid_cols"],
                            "fps": act["fps"],
                            "frame_size": act["frame_size"],
                            "contact_shadow": bool(act.get("contact_shadow", 1)),
                        },
                    }
                )


class GameArtBridge:
    def __init__(self):
        init_db()
        try:
            _ensure_backfill_versions()
        except Exception:
            pass
        self._window = None

    def attach_window(self, win):
        self._window = win

    def _build_char_summary_list(self) -> List[Dict[str, Any]]:
        chars = list_characters()
        stats_map = count_character_stats()
        proj_map = {p["id"]: p["title"] for p in list_game_projects()}
        char_list = []
        for c in chars:
            cid = c["id"]
            st = stats_map.get(cid, {"actions": 0, "audios": 0, "versions": 0, "cost": 0.0})
            has_portrait = bool(c.get("concept_rgba_path") and Path(c["concept_rgba_path"]).exists())
            dir8_map = c.get("dir8_frames") or {}
            has_dir8 = len(dir8_map) >= 8
            dir8_mini_thumbs = []
            for did in ("S", "W", "N", "E"):
                info = dir8_map.get(did)
                if isinstance(info, dict) and info.get("path"):
                    b64 = _img_to_b64(info.get("path", ""), max_dim=72)
                    if b64:
                        dir8_mini_thumbs.append({"id": did, "b64": b64})
            preview_gif_b64 = ""
            if st["actions"] > 0:
                acts = list_action_sheets(cid)
                # Prefer attack / cast / walk / idle GIF for instant vault card hover preview
                acts_sorted = sorted(
                    acts,
                    key=lambda a: (
                        0 if a.get("action_id") in ("attack", "cast") else (1 if a.get("action_id") == "walk" else 2),
                        -int(a.get("frame_count") or 0),
                    ),
                )
                for a in acts_sorted:
                    if a.get("gif_path") and Path(a["gif_path"]).exists():
                        preview_gif_b64 = _img_to_b64(a["gif_path"])
                        break
            design = c.get("design") or {}
            char_list.append(
                {
                    "id": cid,
                    "project_id": c.get("project_id"),
                    "project_title": proj_map.get(c.get("project_id"), ""),
                    "role_category": c.get("role_category") or ("monster" if c.get("entity_type") == "monster" else "hero"),
                    "role_sub_type": c.get("role_sub_type") or "",
                    "name": c["name"],
                    "role_title": design.get("role_title") or "",
                    "entity_type": c["entity_type"],
                    "style_id": c["style_id"],
                    "frame_size": c["frame_size"],
                    "is_locked": int(c.get("is_locked") or 0),
                    "locked_at": c.get("locked_at") or "",
                    "concept_confirmed": int(c.get("concept_confirmed") or 0),
                    "dir8_confirmed": int(c.get("dir8_confirmed") or 0),
                    "has_portrait": has_portrait,
                    "has_dir8": has_dir8,
                    "is_full_set": bool(has_portrait and has_dir8 and st["actions"] > 0),
                    "actions_count": st["actions"],
                    "audios_count": st["audios"],
                    "versions_count": st["versions"],
                    "total_cost": st["cost"],
                    "updated_at": c["updated_at"],
                    "thumb_b64": _img_to_b64(c.get("concept_rgba_path", ""), max_dim=180),
                    "dir8_mini_thumbs": dir8_mini_thumbs,
                    "preview_gif_b64": preview_gif_b64,
                }
            )
        return char_list

    # ---------------- Bootstrap & Settings ----------------

    def bootstrap(self) -> Dict[str, Any]:
        try:
            settings = get_settings()
            char_list = self._build_char_summary_list()
            projects = [_hydrate_project(p) for p in list_game_projects()]
            sfx_info = scan_open_source_sfx(limit=40)
            catalog = list_model_catalog()
            cost_global = get_cost_summary(None)

            return _ok(
                {
                    "game_types": GAME_TYPE_PRESETS,
                    "default_monster_types": DEFAULT_MONSTER_TYPES,
                    "art_styles": ART_STYLES,
                    "image_models": IMAGE_MODELS,
                    "audio_models": AUDIO_MODELS,
                    "frame_sizes": FRAME_SIZES,
                    "frame_grid_specs": FRAME_GRID_SPECS,
                    "directions_8": DIRECTIONS_8,
                    "action_presets": get_all_actions(),
                    "settings": settings,
                    "portal_links": {
                        "api_locked": True,
                        "api_base_display": LOCKED_API_BASE,
                        "api_key_portal": API_KEY_PORTAL_URL,
                        "pricing_portal": PRICING_PORTAL_URL,
                        "source_hub": SOURCE_HUB_URL,
                        "agent_gateway": AGENT_GATEWAY_URL,
                    },
                    "projects": projects,
                    "characters": char_list,
                    "model_catalog": catalog,
                    "cost_global": cost_global,
                    "sfx_summary": {
                        "available": sfx_info["available"],
                        "total": sfx_info["total"],
                        "root": sfx_info["root"],
                        "categories": sfx_info["categories"],
                    },
                }
            )
        except Exception as e:
            return _err(e)

    def get_settings(self) -> Dict[str, Any]:
        try:
            return _ok(get_settings())
        except Exception as e:
            return _err(e)

    def update_settings(self, updates: Dict[str, Any]) -> Dict[str, Any]:
        try:
            return _ok(update_settings(updates or {}))
        except Exception as e:
            return _err(e)

    # ---------------- Character Lock Vault & Version History ----------------

    def toggle_character_lock(self, char_id: int, locked: bool) -> Dict[str, Any]:
        try:
            cid = int(char_id)
            updated = update_character(
                cid,
                {
                    "is_locked": 1 if locked else 0,
                    "locked_at": now_iso() if locked else "",
                },
            )
            if not updated:
                return _err("角色不存在")
            return _ok(
                {
                    "character": _hydrate_character(updated),
                    "characters": self._build_char_summary_list(),
                    "projects": [_hydrate_project(p) for p in list_game_projects()],
                }
            )
        except Exception as e:
            return _err(e)

    def lock_all_completed_characters(self, project_id: Optional[int] = None) -> Dict[str, Any]:
        """Lock all characters that already have at least a transparent 45° portrait."""
        try:
            cnt = 0
            ts = now_iso()
            for c in list_characters():
                if project_id is not None and c.get("project_id") != int(project_id):
                    continue
                if c.get("concept_rgba_path") and Path(c["concept_rgba_path"]).exists() and not int(c.get("is_locked") or 0):
                    update_character(c["id"], {"is_locked": 1, "locked_at": ts})
                    cnt += 1
            return _ok(
                {
                    "locked_count": cnt,
                    "characters": self._build_char_summary_list(),
                    "projects": [_hydrate_project(p) for p in list_game_projects()],
                }
            )
        except Exception as e:
            return _err(e)

    def get_character_versions(self, char_id: int, asset_type: str = "all") -> Dict[str, Any]:
        try:
            vers = list_asset_versions(int(char_id), asset_type)
            return _ok([_hydrate_version(v) for v in vers])
        except Exception as e:
            return _err(e)

    def restore_asset_version(self, version_id: int) -> Dict[str, Any]:
        """Restore any archived portrait / 8-dir / action version back as active (ZERO API cost!)."""
        try:
            v = get_asset_version(int(version_id))
            if not v:
                return _err("未找到该历史版本记录")
            cid = int(v["character_id"])
            char = get_character(cid)
            if not char:
                return _err("角色不存在")
            _check_unlocked(char)

            atype = v["asset_type"]
            meta = v.get("meta") or {}

            if atype == "portrait":
                char_dir = ASSETS_DIR / f"char_{cid}" / "portrait"
                char_dir.mkdir(parents=True, exist_ok=True)
                raw_dst = char_dir / "portrait_raw.png"
                rgba_dst = char_dir / "portrait_rgba.png"
                if v.get("raw_path") and Path(v["raw_path"]).exists():
                    shutil.copy2(v["raw_path"], raw_dst)
                if v.get("rgba_path") and Path(v["rgba_path"]).exists():
                    shutil.copy2(v["rgba_path"], rgba_dst)
                elif raw_dst.exists():
                    process_portrait_rgba(str(raw_dst), str(rgba_dst), 512, _is_pixel_style(char.get("style_id", "")))
                patch: Dict[str, Any] = {
                    "concept_raw_path": str(raw_dst) if raw_dst.exists() else char.get("concept_raw_path", ""),
                    "concept_rgba_path": str(rgba_dst) if rgba_dst.exists() else char.get("concept_rgba_path", ""),
                    "concept_remote_url": v.get("remote_url", ""),
                }
                if meta.get("anchor_prompt_en"):
                    patch["anchor_prompt_en"] = meta["anchor_prompt_en"]
                update_character(cid, patch)

            elif atype == "dir8":
                src_raw = v.get("raw_path") or ""
                if not src_raw or not Path(src_raw).exists():
                    return _err("该八方位历史原图文件缺失，无法恢复")
                out_dir = ASSETS_DIR / f"char_{cid}" / "dir8"
                out_dir.mkdir(parents=True, exist_ok=True)
                raw_dst = out_dir / "dir8_sheet_raw.png"
                shutil.copy2(src_raw, raw_dst)
                fsize = int(meta.get("frame_size") or char.get("frame_size") or 256)
                cv_res = process_8dir_sheet(
                    raw_sheet_path=str(raw_dst),
                    out_dir=out_dir,
                    frame_size=fsize,
                    pixel_mode=_is_pixel_style(char.get("style_id", "")),
                    contact_shadow=bool(meta.get("contact_shadow", True)),
                )
                update_character(
                    cid,
                    {
                        "frame_size": fsize,
                        "dir8_sheet_raw_path": str(raw_dst),
                        "dir8_sheet_rgba_path": cv_res["rgba_sheet_path"],
                        "dir8_sheet_remote_url": v.get("remote_url", ""),
                        "dir8_frames": cv_res["frames"],
                    },
                )

            elif atype == "action":
                src_raw = v.get("raw_path") or ""
                if not src_raw or not Path(src_raw).exists():
                    return _err("该动作序列历史原图文件缺失，无法恢复")
                aid = meta.get("action_id") or "custom"
                did = meta.get("direction_id") or "SE"
                aname = meta.get("action_name") or aid
                fcount = int(meta.get("frame_count") or 8)
                rows = int(meta.get("grid_rows") or 2)
                cols = int(meta.get("grid_cols") or 4)
                fps = int(meta.get("fps") or 12)
                fsize = int(meta.get("frame_size") or char.get("frame_size") or 256)
                shadow = bool(meta.get("contact_shadow", True))

                out_dir = ASSETS_DIR / f"char_{cid}" / "actions" / f"{aid}_{did}"
                out_dir.mkdir(parents=True, exist_ok=True)
                raw_dst = out_dir / "action_raw.png"
                shutil.copy2(src_raw, raw_dst)
                cv_res = process_action_spritesheet(
                    raw_sheet_path=str(raw_dst),
                    out_dir=out_dir,
                    rows=rows,
                    cols=cols,
                    frame_count=fcount,
                    frame_size=fsize,
                    fps=fps,
                    pixel_mode=_is_pixel_style(char.get("style_id", "")),
                    contact_shadow=shadow,
                )
                upsert_action_sheet(
                    {
                        "character_id": cid,
                        "direction_id": did,
                        "action_id": aid,
                        "action_name": aname,
                        "frame_count": len(cv_res["frames"]),
                        "grid_rows": rows,
                        "grid_cols": cols,
                        "fps": fps,
                        "frame_size": fsize,
                        "contact_shadow": shadow,
                        "anchor_mode": "core_ground",
                        "raw_sheet_path": str(raw_dst),
                        "rgba_sheet_path": cv_res["rgba_sheet_path"],
                        "remote_url": v.get("remote_url", ""),
                        "spritesheet_path": cv_res["spritesheet_path"],
                        "gif_path": cv_res["gif_path"],
                        "frames": cv_res["frames"],
                        "meta": cv_res["meta"],
                        "status": "ready",
                    }
                )

            detail = self.get_character_detail(cid)
            if detail["ok"]:
                detail["data"]["characters"] = self._build_char_summary_list()
                detail["data"]["restored_label"] = v.get("label") or atype
            return detail
        except Exception as e:
            return _err(e)

    def remove_asset_version(self, version_id: int, char_id: int) -> Dict[str, Any]:
        try:
            delete_asset_version(int(version_id))
            return _ok({"versions": [_hydrate_version(v) for v in list_asset_versions(int(char_id))]})
        except Exception as e:
            return _err(e)

    def ai_optimize_character(
        self,
        char_id: int,
        instruction: str,
        regenerate_portrait: bool = True,
        image_model: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        One-click AI-directed optimization from the expanded preview drawer:
        refines design & visual anchor via tt-6.3-astra, optionally regenerates portrait referencing
        the previous portrait for visual continuity, while preserving ALL old versions in asset_versions!
        """
        try:
            cid = int(char_id)
            char = get_character(cid)
            if not char:
                return _err("角色不存在")
            _check_unlocked(char)
            instr = (instruction or "").strip()
            if not instr:
                return _err("请输入你想优化或修改的具体方向")

            opt_res = optimize_character_design(char, instr)
            total_cost = float(opt_res.get("cost") or 0)
            design = opt_res["design"]
            new_anchor = (design.get("visual_anchor_en") or char.get("anchor_prompt_en") or "").strip()

            # Keep previous portrait as reference for targeted refinement!
            prev_remote = char.get("concept_remote_url") or ""
            prev_local = char.get("concept_rgba_path") or char.get("concept_raw_path") or ""

            char = update_character(
                cid,
                {
                    "design": design,
                    "anchor_prompt_en": new_anchor,
                },
            )

            if regenerate_portrait:
                prompt = build_portrait_prompt(char) + f" Apply targeted refinement: {instr}."
                char_dir = ASSETS_DIR / f"char_{cid}" / "portrait"
                raw_path = char_dir / "portrait_raw.png"
                rgba_path = char_dir / "portrait_rgba.png"

                gen = generate_image(
                    prompt=prompt,
                    save_path=raw_path,
                    model_name=image_model,
                    ref_image_urls=[prev_remote] if prev_remote else [],
                    ref_local_paths=[prev_local] if (not prev_remote and prev_local) else [],
                    aspect_ratio="1:1",
                    character_id=cid,
                    step_name=f"角色精修:按要求重绘定妆[{instr[:16]}]",
                )
                total_cost += float(gen.get("cost") or 0)
                cv_res = process_portrait_rgba(
                    raw_path=str(raw_path),
                    out_rgba_path=str(rgba_path),
                    frame_size=512,
                    pixel_mode=_is_pixel_style(char.get("style_id", "")),
                    contact_shadow=False,
                )
                arch = _copy_to_history(cid, "portrait_opt", {"raw": str(raw_path), "rgba": cv_res["rgba_path"]})
                ver_num = len(list_asset_versions(cid, "portrait")) + 1
                add_asset_version(
                    {
                        "character_id": cid,
                        "asset_type": "portrait",
                        "ref_key": "portrait",
                        "label": f"45°定妆 v{ver_num}（AI精修：{instr[:14]}）",
                        "model_name": gen["model"],
                        "prompt": prompt,
                        "raw_path": arch["raw"],
                        "rgba_path": arch["rgba"],
                        "preview_path": arch["rgba"],
                        "remote_url": gen.get("remote_url", ""),
                        "meta": {"frame_size": 512, "anchor_prompt_en": new_anchor, "optimization_note": instr},
                        "cost": gen["cost"],
                    }
                )
                update_character(
                    cid,
                    {
                        "concept_raw_path": str(raw_path),
                        "concept_rgba_path": cv_res["rgba_path"],
                        "concept_remote_url": gen.get("remote_url", ""),
                    },
                )

            detail = self.get_character_detail(cid)
            if detail["ok"]:
                detail["data"]["cost"] = round(total_cost, 6)
                detail["data"]["optimization_note"] = design.get("optimization_note") or instr
                detail["data"]["characters"] = self._build_char_summary_list()
                detail["data"]["settings"] = get_settings()
            return detail
        except Exception as e:
            return _err(e)

    # ---------------- Step 0: Game Conception & Batch Roster Planner ----------------

    def list_projects(self) -> Dict[str, Any]:
        try:
            return _ok([_hydrate_project(p) for p in list_game_projects()])
        except Exception as e:
            return _err(e)

    def save_project(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        try:
            saved = save_game_project(payload or {})
            return _ok({"project": _hydrate_project(saved), "projects": [_hydrate_project(p) for p in list_game_projects()]})
        except Exception as e:
            return _err(e)

    def delete_project(self, project_id: int) -> Dict[str, Any]:
        try:
            delete_game_project(int(project_id))
            return _ok({"projects": [_hydrate_project(p) for p in list_game_projects()]})
        except Exception as e:
            return _err(e)

    def ai_generate_project_plan(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        try:
            p = payload or {}
            res = generate_game_conception_and_roster(
                game_type=p.get("game_type") or "Q版萌系 RPG / 塔防",
                world_hint=p.get("world_setting") or "",
                style_id=p.get("style_id") or "q_cartoon",
                hero_count=int(p.get("hero_count") if p.get("hero_count") is not None else 1),
                npc_count=int(p.get("npc_count") if p.get("npc_count") is not None else 2),
                monster_types=p.get("monster_types") or DEFAULT_MONSTER_TYPES,
            )
            saved = save_game_project(
                {
                    "id": p.get("id"),
                    "title": p.get("title") if (p.get("title") and p.get("title") != "新游戏美术立项") else res["title"],
                    "game_type": p.get("game_type") or "Q版萌系 RPG / 塔防",
                    "style_id": p.get("style_id") or "q_cartoon",
                    "frame_size": int(p.get("frame_size") or 256),
                    "world_setting": res["world_setting"],
                    "hero_count": int(p.get("hero_count") if p.get("hero_count") is not None else 1),
                    "npc_count": int(p.get("npc_count") if p.get("npc_count") is not None else 2),
                    "monster_types": p.get("monster_types") or DEFAULT_MONSTER_TYPES,
                    "roster": res["roster"],
                }
            )
            return _ok(
                {
                    "project": _hydrate_project(saved),
                    "projects": [_hydrate_project(x) for x in list_game_projects()],
                    "cost": res["cost"],
                    "model": res["model"],
                    "cost_global": get_cost_summary(None),
                    "settings": get_settings(),
                }
            )
        except Exception as e:
            return _err(e)

    def batch_generate_roster_item(
        self,
        project_id: int,
        item_uid: str,
        image_model: Optional[str] = None,
        item_snapshot: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Execute 1 roster entry up to 'Bible + 45° Transparent Portrait' + archive version snapshot!"""
        try:
            proj = get_game_project(int(project_id))
            if not proj:
                return _err("游戏立项不存在")

            roster = list(proj.get("roster") or [])
            idx = next((i for i, r in enumerate(roster) if str(r.get("uid")) == str(item_uid)), -1)
            if idx < 0 and isinstance(item_snapshot, dict) and item_snapshot.get("name"):
                idx = next((i for i, r in enumerate(roster) if r.get("name") == item_snapshot.get("name")), -1)
                if idx < 0:
                    snap = dict(item_snapshot)
                    snap["uid"] = str(item_uid or uuid.uuid4().hex[:8])
                    roster.append(snap)
                    idx = len(roster) - 1
            if idx < 0:
                return _err("未找到该规划角色条目")
            entry = dict(roster[idx])

            role_cat = entry.get("role_category") or "hero"
            entity_type = "monster" if role_cat == "monster" else "character"
            existing_cid = entry.get("character_id")
            char = get_character(int(existing_cid)) if existing_cid else None

            if char and int(char.get("is_locked") or 0) == 1:
                return _ok(
                    {
                        "skipped_locked": True,
                        "project": _hydrate_project(proj),
                        "character": _hydrate_character(char),
                        "step_cost": 0.0,
                        "cost_global": get_cost_summary(None),
                        "settings": get_settings(),
                    }
                )

            if not char:
                char = create_character(
                    {
                        "project_id": proj["id"],
                        "role_category": role_cat,
                        "role_sub_type": entry.get("sub_type") or "",
                        "name": entry.get("name") or "未命名角色",
                        "entity_type": entity_type,
                        "style_id": proj.get("style_id") or "q_cartoon",
                        "frame_size": int(proj.get("frame_size") or 256),
                        "brief_input": entry.get("brief") or "",
                    }
                )
            else:
                char = update_character(
                    char["id"],
                    {
                        "name": entry.get("name") or char["name"],
                        "role_category": role_cat,
                        "role_sub_type": entry.get("sub_type") or "",
                        "style_id": proj.get("style_id") or char["style_id"],
                        "frame_size": int(proj.get("frame_size") or char["frame_size"]),
                        "brief_input": entry.get("brief") or char["brief_input"],
                    },
                )

            cid = char["id"]
            total_step_cost = 0.0

            world_ctx = f"游戏名《{proj['title']}》（{proj['game_type']}）：{proj.get('world_setting', '')}"
            bible_res = generate_character_bible(char, world_context=world_ctx)
            total_step_cost += float(bible_res.get("cost") or 0)
            design = bible_res["design"]
            new_anchor = (design.get("visual_anchor_en") or "").strip()
            char = update_character(cid, {"design": design, "anchor_prompt_en": new_anchor})

            prompt = build_portrait_prompt(char)
            char_dir = ASSETS_DIR / f"char_{cid}" / "portrait"
            raw_path = char_dir / "portrait_raw.png"
            rgba_path = char_dir / "portrait_rgba.png"

            img_res = generate_image(
                prompt=prompt,
                save_path=raw_path,
                model_name=image_model,
                aspect_ratio="1:1",
                character_id=cid,
                step_name=f"批量立项:绘制[{char['name']}]45°定妆图",
            )
            total_step_cost += float(img_res.get("cost") or 0)
            cv_res = process_portrait_rgba(
                raw_path=str(raw_path),
                out_rgba_path=str(rgba_path),
                frame_size=512,
                pixel_mode=_is_pixel_style(char.get("style_id", "")),
                contact_shadow=False,
            )

            # Archive immutable snapshot in version history!
            arch = _copy_to_history(cid, "portrait", {"raw": str(raw_path), "rgba": cv_res["rgba_path"]})
            ver_num = len(list_asset_versions(cid, "portrait")) + 1
            add_asset_version(
                {
                    "character_id": cid,
                    "asset_type": "portrait",
                    "ref_key": "portrait",
                    "label": f"45°定妆 v{ver_num} (批量立项)",
                    "model_name": img_res["model"],
                    "prompt": prompt,
                    "raw_path": arch["raw"],
                    "rgba_path": arch["rgba"],
                    "preview_path": arch["rgba"],
                    "remote_url": img_res.get("remote_url", ""),
                    "meta": {"frame_size": 512, "anchor_prompt_en": new_anchor},
                    "cost": img_res["cost"],
                }
            )

            char = update_character(
                cid,
                {
                    "concept_raw_path": str(raw_path),
                    "concept_rgba_path": cv_res["rgba_path"],
                    "concept_remote_url": img_res.get("remote_url", ""),
                    "concept_confirmed": 0,
                },
            )

            entry["character_id"] = cid
            entry["status"] = "done"
            entry["error"] = ""
            roster[idx] = entry
            saved_proj = save_game_project({**proj, "roster": roster})

            return _ok(
                {
                    "project": _hydrate_project(saved_proj),
                    "character": _hydrate_character(char),
                    "characters": self._build_char_summary_list(),
                    "step_cost": round(total_step_cost, 6),
                    "cost_global": get_cost_summary(None),
                    "settings": get_settings(),
                }
            )
        except Exception as e:
            return _err(e)

    # ---------------- Custom Actions Management ----------------

    def list_all_actions(self) -> Dict[str, Any]:
        try:
            return _ok(get_all_actions())
        except Exception as e:
            return _err(e)

    def create_custom_action(
        self,
        name: str,
        motion_desc_cn: str = "",
        default_frames: int = 8,
        default_fps: int = 12,
        use_ai_script: bool = True,
    ) -> Dict[str, Any]:
        try:
            clean_name = (name or "").strip()
            if not clean_name:
                return _err("请输入自定义动作名称")
            slug = f"custom_{_safe_slug(clean_name, 'act').lower()}_{uuid.uuid4().hex[:4]}"
            f_cnt = int(default_frames or 8)
            fps = max(4, min(24, int(default_fps or 12)))
            desc = (motion_desc_cn or clean_name).strip()

            cost = 0.0
            if use_ai_script:
                choreo = generate_custom_action_choreography(clean_name, desc, f_cnt)
                cost = float(choreo.get("cost") or 0)
                en_guide = choreo.get("en_pose_guide") or ""
                s8 = choreo.get("frame_script_8") or ""
                s12 = choreo.get("frame_script_12") or ""
            else:
                en_guide = f"smooth grounded sequential animation for {clean_name}: {desc}"
                s8 = f"Cells 1-2 anticipation; Cells 3-5 peak motion of {clean_name}; Cells 6-8 recovery back to grounded stance"
                s12 = f"Cells 1-3 anticipation; Cells 4-8 main motion of {clean_name}; Cells 9-12 grounded recovery"

            saved = upsert_custom_action(
                {
                    "id": slug,
                    "name": clean_name,
                    "default_frames": f_cnt,
                    "default_fps": fps,
                    "motion_desc_cn": desc,
                    "en_pose_guide": en_guide,
                    "frame_script_8": s8,
                    "frame_script_12": s12,
                }
            )
            return _ok(
                {
                    "action": saved,
                    "action_presets": get_all_actions(),
                    "cost": cost,
                    "cost_global": get_cost_summary(None),
                    "settings": get_settings(),
                }
            )
        except Exception as e:
            return _err(e)

    def remove_custom_action(self, action_id: str) -> Dict[str, Any]:
        try:
            delete_custom_action(action_id)
            return _ok({"action_presets": get_all_actions()})
        except Exception as e:
            return _err(e)

    # ---------------- Live Balance & Model Plaza ----------------

    def refresh_balance(self) -> Dict[str, Any]:
        try:
            res = fetch_live_balance()
            if not res.get("ok"):
                return _err(res.get("error") or "余额查询失败")
            return _ok(res)
        except Exception as e:
            return _err(e)

    def sync_model_plaza(self) -> Dict[str, Any]:
        try:
            res = sync_model_plaza()
            return _ok(
                {
                    "sync": res,
                    "model_catalog": list_model_catalog(),
                    "settings": get_settings(),
                }
            )
        except Exception as e:
            return _err(e)

    def diagnose_and_fix_models(self, error_context: str = "") -> Dict[str, Any]:
        try:
            res = ai_diagnose_and_fix_models(error_context or "")
            res["model_catalog"] = list_model_catalog()
            return _ok(res)
        except Exception as e:
            return _err(e)

    def apply_recommended_models(self, rec: Dict[str, Any]) -> Dict[str, Any]:
        try:
            allowed = {"fast_chat_model", "complex_chat_model", "image_model", "tts_model", "sfx_ai_model"}
            patch = {k: str(v).strip() for k, v in (rec or {}).items() if k in allowed and str(v).strip()}
            return _ok(update_settings(patch))
        except Exception as e:
            return _err(e)

    def get_cost_summary(self, char_id: Optional[int] = None) -> Dict[str, Any]:
        try:
            cid = int(char_id) if char_id is not None else None
            return _ok(
                {
                    "character_cost": get_cost_summary(cid) if cid is not None else None,
                    "global_cost": get_cost_summary(None),
                    "settings": get_settings(),
                }
            )
        except Exception as e:
            return _err(e)

    # ---------------- Character CRUD ----------------

    def create_character(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        try:
            c = create_character(payload or {})
            return self.get_character_detail(c["id"])
        except Exception as e:
            return _err(e)

    def get_character_detail(self, char_id: int) -> Dict[str, Any]:
        try:
            cid = int(char_id)
            char = get_character(cid)
            if not char:
                return _err("角色不存在")
            actions = list_action_sheets(cid)
            audios = list_audio_assets(cid)
            versions = [_hydrate_version(v) for v in list_asset_versions(cid)]
            cost_char = get_cost_summary(cid)
            cost_global = get_cost_summary(None)

            actions_view = [_hydrate_action(a, include_frames_b64=(idx == 0)) for idx, a in enumerate(actions)]
            return _ok(
                {
                    "character": _hydrate_character(char),
                    "action_sheets": actions_view,
                    "audio_assets": audios,
                    "asset_versions": versions,
                    "cost_character": cost_char,
                    "cost_global": cost_global,
                }
            )
        except Exception as e:
            return _err(e)

    def update_character(self, char_id: int, patch: Dict[str, Any]) -> Dict[str, Any]:
        try:
            char = get_character(int(char_id))
            if not char:
                return _err("角色不存在")
            # Allow toggling lock itself, guard other destructive writes
            p = patch or {}
            if set(p.keys()) - {"is_locked", "locked_at"}:
                _check_unlocked(char)
            c = update_character(int(char_id), p)
            return _ok(_hydrate_character(c))
        except Exception as e:
            return _err(e)

    def delete_character(self, char_id: int) -> Dict[str, Any]:
        try:
            char = get_character(int(char_id))
            if not char:
                return _err("角色不存在")
            _check_unlocked(char)
            return _ok({"deleted": delete_character(int(char_id))})
        except Exception as e:
            return _err(e)

    # ---------------- Step 1: AI Concept Bible & Fast Q&A ----------------

    def generate_bible(self, char_id: int, patch: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        try:
            cid = int(char_id)
            char = get_character(cid)
            if not char:
                return _err("角色不存在")
            _check_unlocked(char)
            if patch:
                update_character(cid, patch)
                char = get_character(cid)

            world_ctx = ""
            if char.get("project_id"):
                proj = get_game_project(int(char["project_id"]))
                if proj:
                    world_ctx = f"游戏《{proj['title']}》（{proj['game_type']}）：{proj.get('world_setting', '')}"

            res = generate_character_bible(char, world_context=world_ctx)
            design = res["design"]
            updated = update_character(
                cid,
                {
                    "design": design,
                    "anchor_prompt_en": (design.get("visual_anchor_en") or "").strip(),
                },
            )
            return _ok(
                {
                    "character": _hydrate_character(updated),
                    "cost": res["cost"],
                    "model": res["model"],
                    "cost_character": get_cost_summary(cid),
                    "cost_global": get_cost_summary(None),
                    "settings": get_settings(),
                }
            )
        except Exception as e:
            return _err(e)

    def fast_qa(self, question: str, char_id: Optional[int] = None) -> Dict[str, Any]:
        try:
            q = (question or "").strip()
            if not q:
                return _err("请输入问题内容")
            char = get_character(int(char_id)) if char_id else None
            res = ask_fast_qa(q, char=char)
            return _ok(
                {
                    "answer": res["content"],
                    "model": res["model"],
                    "cost": res["cost"],
                    "cost_character": get_cost_summary(int(char_id)) if char_id else None,
                    "cost_global": get_cost_summary(None),
                    "settings": get_settings(),
                }
            )
        except Exception as e:
            return _err(e)

    # ---------------- Step 2: 45° Top-Down Single Portrait (with Version Retention) ----------------

    def preview_portrait_prompt(self, char_id: int) -> Dict[str, Any]:
        try:
            char = get_character(int(char_id))
            if not char:
                return _err("角色不存在")
            return _ok({"prompt": build_portrait_prompt(char)})
        except Exception as e:
            return _err(e)

    def generate_portrait(
        self,
        char_id: int,
        image_model: Optional[str] = None,
        custom_prompt: str = "",
    ) -> Dict[str, Any]:
        try:
            cid = int(char_id)
            char = get_character(cid)
            if not char:
                return _err("角色不存在")
            _check_unlocked(char)

            prompt = (custom_prompt or "").strip() or build_portrait_prompt(char)
            char_dir = ASSETS_DIR / f"char_{cid}" / "portrait"
            raw_path = char_dir / "portrait_raw.png"
            rgba_path = char_dir / "portrait_rgba.png"

            gen = generate_image(
                prompt=prompt,
                save_path=raw_path,
                model_name=image_model,
                aspect_ratio="1:1",
                character_id=cid,
                step_name="步骤2:生成45°单张角色定妆图",
            )
            cv_res = process_portrait_rgba(
                raw_path=str(raw_path),
                out_rgba_path=str(rgba_path),
                frame_size=512,
                pixel_mode=_is_pixel_style(char.get("style_id", "")),
                contact_shadow=False,
            )

            # Archive version snapshot so previous portraits are NEVER lost!
            arch = _copy_to_history(cid, "portrait", {"raw": str(raw_path), "rgba": cv_res["rgba_path"]})
            ver_num = len(list_asset_versions(cid, "portrait")) + 1
            add_asset_version(
                {
                    "character_id": cid,
                    "asset_type": "portrait",
                    "ref_key": "portrait",
                    "label": f"45°定妆图 v{ver_num} ({gen['model']})",
                    "model_name": gen["model"],
                    "prompt": prompt,
                    "raw_path": arch["raw"],
                    "rgba_path": arch["rgba"],
                    "preview_path": arch["rgba"],
                    "remote_url": gen.get("remote_url", ""),
                    "meta": {"frame_size": 512, "anchor_prompt_en": char.get("anchor_prompt_en", "")},
                    "cost": gen["cost"],
                }
            )

            updated = update_character(
                cid,
                {
                    "concept_raw_path": str(raw_path),
                    "concept_rgba_path": cv_res["rgba_path"],
                    "concept_remote_url": gen.get("remote_url", ""),
                    "concept_confirmed": 0,
                },
            )
            return _ok(
                {
                    "character": _hydrate_character(updated),
                    "asset_versions": [_hydrate_version(v) for v in list_asset_versions(cid)],
                    "cost": gen["cost"],
                    "model": gen["model"],
                    "prompt_used": prompt,
                    "cost_character": get_cost_summary(cid),
                    "cost_global": get_cost_summary(None),
                    "settings": get_settings(),
                }
            )
        except Exception as e:
            return _err(e)

    def confirm_portrait(self, char_id: int, confirmed: bool = True) -> Dict[str, Any]:
        try:
            updated = update_character(int(char_id), {"concept_confirmed": 1 if confirmed else 0})
            if not updated:
                return _err("角色不存在")
            return _ok({"character": _hydrate_character(updated)})
        except Exception as e:
            return _err(e)

    def reprocess_portrait_rgba(self, char_id: int) -> Dict[str, Any]:
        try:
            cid = int(char_id)
            char = get_character(cid)
            if not char or not char.get("concept_raw_path") or not Path(char["concept_raw_path"]).exists():
                return _err("未找到原图，请先生成 45° 定妆图")
            rgba_path = ASSETS_DIR / f"char_{cid}" / "portrait" / "portrait_rgba.png"
            process_portrait_rgba(
                raw_path=char["concept_raw_path"],
                out_rgba_path=str(rgba_path),
                frame_size=512,
                pixel_mode=_is_pixel_style(char.get("style_id", "")),
                contact_shadow=False,
            )
            updated = update_character(cid, {"concept_rgba_path": str(rgba_path)})
            return _ok({"character": _hydrate_character(updated)})
        except Exception as e:
            return _err(e)

    # ---------------- Step 3: 8-Direction Sheet (with Local Base64 Fallback + Version Retention) ----------------

    def generate_8dir_sheet(
        self,
        char_id: int,
        image_model: Optional[str] = None,
        frame_size: Optional[int] = None,
        contact_shadow: bool = True,
    ) -> Dict[str, Any]:
        try:
            cid = int(char_id)
            char = get_character(cid)
            if not char:
                return _err("角色不存在")
            _check_unlocked(char)

            fsize = int(frame_size or char.get("frame_size") or 256)
            if fsize != int(char.get("frame_size") or 256):
                update_character(cid, {"frame_size": fsize})

            prompt = build_8dir_sheet_prompt(char)
            refs_url = [char["concept_remote_url"]] if char.get("concept_remote_url") else []
            local_portrait = char.get("concept_rgba_path") or char.get("concept_raw_path") or ""
            refs_local = [local_portrait] if (local_portrait and Path(local_portrait).exists() and not refs_url) else []
            fallback_local = [local_portrait] if (local_portrait and Path(local_portrait).exists()) else []

            out_dir = ASSETS_DIR / f"char_{cid}" / "dir8"
            raw_path = out_dir / "dir8_sheet_raw.png"

            gen = generate_image(
                prompt=prompt,
                save_path=raw_path,
                model_name=image_model,
                ref_image_urls=refs_url,
                ref_local_paths=refs_local if refs_local else (fallback_local if not refs_url else []),
                aspect_ratio="16:9",
                character_id=cid,
                step_name="步骤3:一键生成八方位整图(4×2省钱模式)",
            )

            cv_res = process_8dir_sheet(
                raw_sheet_path=str(raw_path),
                out_dir=out_dir,
                frame_size=fsize,
                pixel_mode=_is_pixel_style(char.get("style_id", "")),
                contact_shadow=bool(contact_shadow),
            )

            # Archive version snapshot!
            arch = _copy_to_history(cid, "dir8", {"raw": str(raw_path), "rgba": cv_res["rgba_sheet_path"]})
            ver_num = len(list_asset_versions(cid, "dir8")) + 1
            add_asset_version(
                {
                    "character_id": cid,
                    "asset_type": "dir8",
                    "ref_key": "dir8",
                    "label": f"八方位整图 v{ver_num} ({fsize}px · {gen['model']})",
                    "model_name": gen["model"],
                    "prompt": prompt,
                    "raw_path": arch["raw"],
                    "rgba_path": arch["rgba"],
                    "preview_path": arch["rgba"],
                    "remote_url": gen.get("remote_url", ""),
                    "meta": {"frame_size": fsize, "contact_shadow": bool(contact_shadow)},
                    "cost": gen["cost"],
                }
            )

            updated = update_character(
                cid,
                {
                    "concept_confirmed": 1,
                    "dir8_sheet_raw_path": str(raw_path),
                    "dir8_sheet_rgba_path": cv_res["rgba_sheet_path"],
                    "dir8_sheet_remote_url": gen.get("remote_url", ""),
                    "dir8_frames": cv_res["frames"],
                    "dir8_confirmed": 0,
                },
            )
            return _ok(
                {
                    "character": _hydrate_character(updated),
                    "asset_versions": [_hydrate_version(v) for v in list_asset_versions(cid)],
                    "cost": gen["cost"],
                    "model": gen["model"],
                    "cost_character": get_cost_summary(cid),
                    "cost_global": get_cost_summary(None),
                    "settings": get_settings(),
                }
            )
        except Exception as e:
            return _err(e)

    def reslice_8dir(self, char_id: int, frame_size: int, contact_shadow: bool = True) -> Dict[str, Any]:
        try:
            cid = int(char_id)
            char = get_character(cid)
            if not char or not char.get("dir8_sheet_raw_path") or not Path(char["dir8_sheet_raw_path"]).exists():
                return _err("尚未生成八方位原图，请先点击一键生成")
            fsize = int(frame_size or 256)
            out_dir = ASSETS_DIR / f"char_{cid}" / "dir8"
            cv_res = process_8dir_sheet(
                raw_sheet_path=char["dir8_sheet_raw_path"],
                out_dir=out_dir,
                frame_size=fsize,
                pixel_mode=_is_pixel_style(char.get("style_id", "")),
                contact_shadow=bool(contact_shadow),
            )
            updated = update_character(
                cid,
                {
                    "frame_size": fsize,
                    "dir8_sheet_rgba_path": cv_res["rgba_sheet_path"],
                    "dir8_frames": cv_res["frames"],
                },
            )
            return _ok({"character": _hydrate_character(updated)})
        except Exception as e:
            return _err(e)

    def confirm_8dir(self, char_id: int, confirmed: bool = True) -> Dict[str, Any]:
        try:
            updated = update_character(int(char_id), {"dir8_confirmed": 1 if confirmed else 0})
            if not updated:
                return _err("角色不存在")
            return _ok({"character": _hydrate_character(updated)})
        except Exception as e:
            return _err(e)

    # ---------------- Step 4: Action Sequence (Exact Direction Ref + Version Retention) ----------------

    def generate_action_sequence(
        self,
        char_id: int,
        direction_id: str,
        action_id: str,
        action_name: str = "",
        frame_count: int = 8,
        fps: int = 12,
        image_model: Optional[str] = None,
        custom_motion_desc: str = "",
        contact_shadow: bool = True,
    ) -> Dict[str, Any]:
        try:
            cid = int(char_id)
            char = get_character(cid)
            if not char:
                return _err("角色不存在")
            _check_unlocked(char)

            req_cnt = int(frame_count or 8)
            if req_cnt >= 12:
                fcount = 12
            elif req_cnt >= 8:
                fcount = 8
            elif req_cnt >= 6:
                fcount = 6
            else:
                fcount = 4
            spec = FRAME_GRID_SPECS[fcount]
            rows, cols, aspect = spec["rows"], spec["cols"], spec["aspect"]

            all_acts = get_all_actions()
            act_preset = next((a for a in all_acts if a["id"] == action_id), None)
            clean_aid = _safe_slug(action_id or "custom", "custom").lower()
            clean_aname = (action_name or (act_preset["name"] if act_preset else clean_aid)).strip()
            fsize = int(char.get("frame_size") or 256)
            eff_fps = max(2, min(30, int(fps or (act_preset["default_fps"] if act_preset else 12))))

            prompt = build_action_sheet_prompt(
                char=char,
                direction_id=direction_id,
                action_id=clean_aid,
                action_name=clean_aname,
                frame_count=fcount,
                rows=rows,
                cols=cols,
                custom_motion_desc=custom_motion_desc or "",
            )

            # High-precision reference strategy:
            # 1) Pass the EXACT cropped direction PNG from Step 2 as inline base64 so facing direction is 100% locked!
            # 2) Also pass the concept portrait URL (or local base64 fallback) for face/armor fidelity!
            ref_urls: List[str] = []
            ref_locals: List[str] = []
            dir_frame_info = (char.get("dir8_frames") or {}).get(direction_id)
            if isinstance(dir_frame_info, dict) and dir_frame_info.get("path") and Path(dir_frame_info["path"]).exists():
                ref_locals.append(dir_frame_info["path"])
            if char.get("concept_remote_url"):
                ref_urls.append(char["concept_remote_url"])
            elif char.get("concept_rgba_path") and Path(char["concept_rgba_path"]).exists():
                ref_locals.append(char["concept_rgba_path"])

            out_dir = ASSETS_DIR / f"char_{cid}" / "actions" / f"{clean_aid}_{direction_id}"
            raw_path = out_dir / "action_raw.png"

            gen = generate_image(
                prompt=prompt,
                save_path=raw_path,
                model_name=image_model,
                ref_image_urls=ref_urls,
                ref_local_paths=ref_locals,
                aspect_ratio=aspect,
                character_id=cid,
                step_name=f"步骤4:生成[{direction_id}]方向[{clean_aname}]{fcount}帧序列",
            )

            cv_res = process_action_spritesheet(
                raw_sheet_path=str(raw_path),
                out_dir=out_dir,
                rows=rows,
                cols=cols,
                frame_count=fcount,
                frame_size=fsize,
                fps=eff_fps,
                pixel_mode=_is_pixel_style(char.get("style_id", "")),
                contact_shadow=bool(contact_shadow),
            )

            # Archive version snapshot!
            arch = _copy_to_history(
                cid,
                f"act_{clean_aid}_{direction_id}",
                {"raw": str(raw_path), "rgba": cv_res["rgba_sheet_path"], "preview": cv_res["gif_path"]},
            )
            ver_num = len([x for x in list_asset_versions(cid, "action") if x.get("ref_key") == f"{clean_aid}_{direction_id}"]) + 1
            add_asset_version(
                {
                    "character_id": cid,
                    "asset_type": "action",
                    "ref_key": f"{clean_aid}_{direction_id}",
                    "label": f"[{direction_id}] {clean_aname} {fcount}帧 v{ver_num}",
                    "model_name": gen["model"],
                    "prompt": prompt,
                    "raw_path": arch["raw"],
                    "rgba_path": arch["rgba"],
                    "preview_path": arch["preview"] or arch["rgba"],
                    "remote_url": gen.get("remote_url", ""),
                    "meta": {
                        "direction_id": direction_id,
                        "action_id": clean_aid,
                        "action_name": clean_aname,
                        "frame_count": len(cv_res["frames"]),
                        "grid_rows": rows,
                        "grid_cols": cols,
                        "fps": eff_fps,
                        "frame_size": fsize,
                        "contact_shadow": bool(contact_shadow),
                    },
                    "cost": gen["cost"],
                }
            )

            sheet = upsert_action_sheet(
                {
                    "character_id": cid,
                    "direction_id": direction_id,
                    "action_id": clean_aid,
                    "action_name": clean_aname,
                    "frame_count": len(cv_res["frames"]),
                    "grid_rows": rows,
                    "grid_cols": cols,
                    "fps": eff_fps,
                    "frame_size": fsize,
                    "contact_shadow": bool(contact_shadow),
                    "anchor_mode": "core_ground",
                    "raw_sheet_path": str(raw_path),
                    "rgba_sheet_path": cv_res["rgba_sheet_path"],
                    "remote_url": gen.get("remote_url", ""),
                    "spritesheet_path": cv_res["spritesheet_path"],
                    "gif_path": cv_res["gif_path"],
                    "frames": cv_res["frames"],
                    "meta": cv_res["meta"],
                    "status": "ready",
                }
            )
            update_character(cid, {"dir8_confirmed": 1})

            return _ok(
                {
                    "sheet": _hydrate_action(sheet, include_frames_b64=True),
                    "action_sheets": [_hydrate_action(a, include_frames_b64=(a["id"] == sheet["id"])) for a in list_action_sheets(cid)],
                    "asset_versions": [_hydrate_version(v) for v in list_asset_versions(cid)],
                    "cost": gen["cost"],
                    "model": gen["model"],
                    "cost_character": get_cost_summary(cid),
                    "cost_global": get_cost_summary(None),
                    "settings": get_settings(),
                }
            )
        except Exception as e:
            return _err(e)

    def get_action_detail(self, sheet_id: int) -> Dict[str, Any]:
        try:
            act = get_action_sheet(int(sheet_id))
            if not act:
                return _err("动作序列不存在")
            return _ok(_hydrate_action(act, include_frames_b64=True))
        except Exception as e:
            return _err(e)

    def reslice_action(
        self,
        sheet_id: int,
        frame_size: int,
        fps: int,
        contact_shadow: bool = True,
    ) -> Dict[str, Any]:
        try:
            act = get_action_sheet(int(sheet_id))
            if not act or not act.get("raw_sheet_path") or not Path(act["raw_sheet_path"]).exists():
                return _err("未找到序列原图，无法重裁")
            char = get_character(act["character_id"])
            out_dir = Path(act["raw_sheet_path"]).parent
            fsize = int(frame_size or act.get("frame_size") or 256)
            eff_fps = max(2, min(30, int(fps or act.get("fps") or 12)))

            cv_res = process_action_spritesheet(
                raw_sheet_path=act["raw_sheet_path"],
                out_dir=out_dir,
                rows=int(act.get("grid_rows") or 2),
                cols=int(act.get("grid_cols") or 4),
                frame_count=int(act.get("frame_count") or 8),
                frame_size=fsize,
                fps=eff_fps,
                pixel_mode=_is_pixel_style(char.get("style_id", "") if char else ""),
                contact_shadow=bool(contact_shadow),
            )
            updated = upsert_action_sheet(
                {
                    **act,
                    "frame_size": fsize,
                    "fps": eff_fps,
                    "contact_shadow": bool(contact_shadow),
                    "anchor_mode": "core_ground",
                    "rgba_sheet_path": cv_res["rgba_sheet_path"],
                    "spritesheet_path": cv_res["spritesheet_path"],
                    "gif_path": cv_res["gif_path"],
                    "frames": cv_res["frames"],
                    "meta": cv_res["meta"],
                }
            )
            return _ok(_hydrate_action(updated, include_frames_b64=True))
        except Exception as e:
            return _err(e)

    def delete_action(self, sheet_id: int) -> Dict[str, Any]:
        try:
            act = get_action_sheet(int(sheet_id))
            if act:
                c = get_character(act["character_id"])
                if c:
                    _check_unlocked(c)
            return _ok({"deleted": delete_action_sheet(int(sheet_id))})
        except Exception as e:
            return _err(e)

    # ---------------- Step 5: Audio & Open-Source CC0 SFX ----------------

    def generate_voice_line(
        self,
        char_id: int,
        label: str,
        text: str,
        model_name: Optional[str] = None,
    ) -> Dict[str, Any]:
        try:
            cid = int(char_id)
            clean_text = (text or "").strip()
            if not clean_text:
                return _err("请输入角色台词文本")
            s = get_settings()
            model = (model_name or s.get("tts_model") or "doubao-seed-tts-3.0").strip()
            aud_dir = ASSETS_DIR / f"char_{cid}" / "audio"
            fname = f"voice_{_safe_slug(label, 'line')}_{int(os.urandom(2).hex(), 16)}.mp3"
            save_path = aud_dir / fname

            gen = generate_audio(
                prompt_or_text=clean_text,
                save_path=save_path,
                model_name=model,
                character_id=cid,
                step_name=f"步骤5:生成角色语音[{label or '台词'}]",
            )
            rec = add_audio_asset(
                {
                    "character_id": cid,
                    "kind": "voice",
                    "label": (label or "角色台词").strip(),
                    "model_or_source": model,
                    "prompt_or_text": clean_text,
                    "file_path": str(save_path),
                    "remote_url": gen.get("remote_url", ""),
                    "cost": gen["cost"],
                }
            )
            return _ok(
                {
                    "audio": rec,
                    "audio_b64": _audio_to_b64(str(save_path)),
                    "audio_assets": list_audio_assets(cid),
                    "cost": gen["cost"],
                    "cost_character": get_cost_summary(cid),
                    "cost_global": get_cost_summary(None),
                    "settings": get_settings(),
                }
            )
        except Exception as e:
            return _err(e)

    def generate_ai_sfx(
        self,
        char_id: int,
        label: str,
        prompt: str,
        model_name: Optional[str] = None,
    ) -> Dict[str, Any]:
        try:
            cid = int(char_id)
            clean_p = (prompt or "").strip()
            if not clean_p:
                return _err("请输入 AI 音效/配乐描述")
            s = get_settings()
            model = (model_name or s.get("sfx_ai_model") or "music-2.5+").strip()
            aud_dir = ASSETS_DIR / f"char_{cid}" / "audio"
            fname = f"aisfx_{_safe_slug(label, 'sfx')}_{int(os.urandom(2).hex(), 16)}.mp3"
            save_path = aud_dir / fname

            gen = generate_audio(
                prompt_or_text=clean_p,
                save_path=save_path,
                model_name=model,
                character_id=cid,
                step_name=f"步骤5:AI生成音效[{label or '音效'}]",
            )
            rec = add_audio_asset(
                {
                    "character_id": cid,
                    "kind": "ai_sfx",
                    "label": (label or "AI 音效").strip(),
                    "model_or_source": model,
                    "prompt_or_text": clean_p,
                    "file_path": str(save_path),
                    "remote_url": gen.get("remote_url", ""),
                    "cost": gen["cost"],
                }
            )
            return _ok(
                {
                    "audio": rec,
                    "audio_b64": _audio_to_b64(str(save_path)),
                    "audio_assets": list_audio_assets(cid),
                    "cost": gen["cost"],
                    "cost_character": get_cost_summary(cid),
                    "cost_global": get_cost_summary(None),
                    "settings": get_settings(),
                }
            )
        except Exception as e:
            return _err(e)

    def search_cc0_sfx(self, query: str = "", action_filter: str = "all") -> Dict[str, Any]:
        try:
            return _ok(scan_open_source_sfx(query=query or "", action_filter=action_filter or "all", limit=60))
        except Exception as e:
            return _err(e)

    def bind_cc0_sfx(self, char_id: int, label: str, sfx_path: str) -> Dict[str, Any]:
        try:
            cid = int(char_id)
            p = Path(sfx_path)
            if not p.exists():
                return _err("开源音效文件不存在")
            rec = add_audio_asset(
                {
                    "character_id": cid,
                    "kind": "cc0_sfx",
                    "label": (label or p.stem).strip(),
                    "model_or_source": f"开源CC0/{p.parent.name}",
                    "prompt_or_text": p.name,
                    "file_path": str(p),
                    "cost": 0.0,
                }
            )
            return _ok({"audio": rec, "audio_assets": list_audio_assets(cid)})
        except Exception as e:
            return _err(e)

    def delete_audio(self, audio_id: int, char_id: int) -> Dict[str, Any]:
        try:
            delete_audio_asset(int(audio_id))
            return _ok({"audio_assets": list_audio_assets(int(char_id))})
        except Exception as e:
            return _err(e)

    def get_audio_b64(self, file_path: str) -> Dict[str, Any]:
        try:
            b64 = _audio_to_b64(file_path)
            if not b64:
                return _err("音频文件不存在或无法读取")
            return _ok({"b64": b64})
        except Exception as e:
            return _err(e)

    # ---------------- Export & System Helpers ----------------

    def export_package(self, char_id: int, open_explorer: bool = True) -> Dict[str, Any]:
        try:
            cid = int(char_id)
            res = export_character_package(cid)
            update_character(cid, {"export_dir": res["export_dir"]})
            if open_explorer:
                self.open_folder(res["export_dir"])
            res["settings"] = get_settings()
            return _ok(res)
        except Exception as e:
            return _err(e)

    def open_folder(self, path_str: str) -> Dict[str, Any]:
        try:
            p = Path(path_str)
            if p.exists():
                os.startfile(str(p))
                return _ok({"opened": str(p)})
            return _err(f"路径不存在：{path_str}")
        except Exception as e:
            return _err(e)

    def open_external_url(self, url: str) -> Dict[str, Any]:
        try:
            if url and url.startswith(("http://", "https://")):
                webbrowser.open(url)
                return _ok({"opened": url})
            return _err("无效链接")
        except Exception as e:
            return _err(e)
