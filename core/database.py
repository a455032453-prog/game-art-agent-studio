import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime
from typing import Any, Dict, List, Optional

from .config import (
    API_KEY_PORTAL_URL,
    DB_PATH,
    DEFAULT_MODEL_PRICES,
    DEFAULT_SETTINGS,
    LOCKED_API_BASE,
    PRICING_PORTAL_URL,
)


def now_iso() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


@contextmanager
def get_conn():
    conn = sqlite3.connect(str(DB_PATH), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def _parse_json(raw: Optional[str], fallback: Any):
    if not raw:
        return fallback
    try:
        return json.loads(raw)
    except Exception:
        return fallback


def _ensure_column(conn: sqlite3.Connection, table: str, col: str, col_def: str):
    cols = {r["name"] for r in conn.execute(f"PRAGMA table_info({table})").fetchall()}
    if col not in cols:
        conn.execute(f"ALTER TABLE {table} ADD COLUMN {col} {col_def}")


def init_db():
    with get_conn() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS game_projects (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                game_type TEXT DEFAULT 'Q版萌系 RPG / 塔防',
                style_id TEXT DEFAULT 'q_cartoon',
                frame_size INTEGER DEFAULT 256,
                world_setting TEXT DEFAULT '',
                hero_count INTEGER DEFAULT 1,
                npc_count INTEGER DEFAULT 2,
                monster_types_json TEXT DEFAULT '[]',
                roster_json TEXT DEFAULT '[]',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS custom_actions (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                default_frames INTEGER DEFAULT 8,
                default_fps INTEGER DEFAULT 12,
                motion_desc_cn TEXT DEFAULT '',
                en_pose_guide TEXT DEFAULT '',
                frame_script_8 TEXT DEFAULT '',
                frame_script_12 TEXT DEFAULT '',
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS characters (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                project_id INTEGER DEFAULT NULL,
                role_category TEXT DEFAULT 'hero',
                role_sub_type TEXT DEFAULT '',
                name TEXT NOT NULL,
                entity_type TEXT DEFAULT 'character',
                style_id TEXT DEFAULT 'q_cartoon',
                frame_size INTEGER DEFAULT 256,
                brief_input TEXT DEFAULT '',
                design_json TEXT DEFAULT '{}',
                anchor_prompt_en TEXT DEFAULT '',
                concept_raw_path TEXT DEFAULT '',
                concept_rgba_path TEXT DEFAULT '',
                concept_remote_url TEXT DEFAULT '',
                concept_confirmed INTEGER DEFAULT 0,
                dir8_sheet_raw_path TEXT DEFAULT '',
                dir8_sheet_rgba_path TEXT DEFAULT '',
                dir8_sheet_remote_url TEXT DEFAULT '',
                dir8_frames_json TEXT DEFAULT '{}',
                dir8_confirmed INTEGER DEFAULT 0,
                export_dir TEXT DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS action_sheets (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                character_id INTEGER NOT NULL,
                direction_id TEXT NOT NULL,
                action_id TEXT NOT NULL,
                action_name TEXT NOT NULL,
                frame_count INTEGER DEFAULT 8,
                grid_rows INTEGER DEFAULT 2,
                grid_cols INTEGER DEFAULT 4,
                fps INTEGER DEFAULT 12,
                frame_size INTEGER DEFAULT 256,
                contact_shadow INTEGER DEFAULT 1,
                anchor_mode TEXT DEFAULT 'core_ground',
                raw_sheet_path TEXT DEFAULT '',
                rgba_sheet_path TEXT DEFAULT '',
                remote_url TEXT DEFAULT '',
                spritesheet_path TEXT DEFAULT '',
                gif_path TEXT DEFAULT '',
                frames_json TEXT DEFAULT '[]',
                meta_json TEXT DEFAULT '{}',
                status TEXT DEFAULT 'ready',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS audio_assets (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                character_id INTEGER NOT NULL,
                kind TEXT NOT NULL,
                label TEXT NOT NULL,
                model_or_source TEXT DEFAULT '',
                prompt_or_text TEXT DEFAULT '',
                file_path TEXT NOT NULL,
                remote_url TEXT DEFAULT '',
                cost REAL DEFAULT 0,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS cost_ledger (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                character_id INTEGER DEFAULT NULL,
                workflow_step TEXT NOT NULL,
                category TEXT NOT NULL,
                model_name TEXT NOT NULL,
                input_tokens INTEGER DEFAULT 0,
                output_tokens INTEGER DEFAULT 0,
                units INTEGER DEFAULT 1,
                cost REAL DEFAULT 0,
                cost_source TEXT DEFAULT 'estimated',
                note TEXT DEFAULT '',
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS asset_versions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                character_id INTEGER NOT NULL,
                asset_type TEXT NOT NULL,
                ref_key TEXT DEFAULT '',
                label TEXT DEFAULT '',
                model_name TEXT DEFAULT '',
                prompt TEXT DEFAULT '',
                raw_path TEXT DEFAULT '',
                rgba_path TEXT DEFAULT '',
                preview_path TEXT DEFAULT '',
                remote_url TEXT DEFAULT '',
                meta_json TEXT DEFAULT '{}',
                cost REAL DEFAULT 0,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS model_catalog (
                model_name TEXT PRIMARY KEY,
                display_name TEXT DEFAULT '',
                model_type TEXT DEFAULT 'chat',
                description TEXT DEFAULT '',
                tags_json TEXT DEFAULT '[]',
                available INTEGER DEFAULT 1,
                billing_mode TEXT DEFAULT 'per_call',
                input_price REAL DEFAULT 0,
                output_price REAL DEFAULT 0,
                per_call_price REAL DEFAULT 0,
                observed_avg_cost REAL DEFAULT 0,
                updated_at TEXT NOT NULL
            );
            """
        )

        # Safe non-breaking migrations for existing databases
        _ensure_column(conn, "characters", "project_id", "INTEGER DEFAULT NULL")
        _ensure_column(conn, "characters", "role_category", "TEXT DEFAULT 'hero'")
        _ensure_column(conn, "characters", "role_sub_type", "TEXT DEFAULT ''")
        _ensure_column(conn, "characters", "is_locked", "INTEGER DEFAULT 0")
        _ensure_column(conn, "characters", "locked_at", "TEXT DEFAULT ''")
        _ensure_column(conn, "game_projects", "is_locked", "INTEGER DEFAULT 0")
        _ensure_column(conn, "action_sheets", "contact_shadow", "INTEGER DEFAULT 1")
        _ensure_column(conn, "action_sheets", "anchor_mode", "TEXT DEFAULT 'core_ground'")

        for k, v in DEFAULT_SETTINGS.items():
            conn.execute(
                "INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)",
                (k, str(v)),
            )

        ts = now_iso()
        for mname, info in DEFAULT_MODEL_PRICES.items():
            conn.execute(
                """
                INSERT OR IGNORE INTO model_catalog (
                    model_name, display_name, model_type, description, billing_mode,
                    input_price, output_price, per_call_price, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    mname,
                    mname,
                    info.get("type", "chat"),
                    info.get("note", ""),
                    info.get("billing", "per_call"),
                    float(info.get("input_price", 0)),
                    float(info.get("output_price", 0)),
                    float(info.get("per_call", 0)),
                    ts,
                ),
            )


def get_settings() -> Dict[str, str]:
    with get_conn() as conn:
        rows = conn.execute("SELECT key, value FROM settings").fetchall()
    out = dict(DEFAULT_SETTINGS)
    for r in rows:
        out[r["key"]] = r["value"]
    # Always enforce official locked gateway & key portal URL
    out["api_base"] = LOCKED_API_BASE
    out["api_key_portal_url"] = API_KEY_PORTAL_URL
    out["pricing_portal_url"] = PRICING_PORTAL_URL
    return out


def update_settings(updates: Dict[str, Any]) -> Dict[str, str]:
    safe_updates = dict(updates or {})
    # Prevent overriding the locked default AI gateway or portal URLs
    safe_updates["api_base"] = LOCKED_API_BASE
    safe_updates["api_key_portal_url"] = API_KEY_PORTAL_URL
    safe_updates["pricing_portal_url"] = PRICING_PORTAL_URL
    with get_conn() as conn:
        for k, v in safe_updates.items():
            conn.execute(
                "INSERT INTO settings (key, value) VALUES (?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                (k, "" if v is None else str(v)),
            )
    return get_settings()


# ---------------- Game Projects (Batch Conception & Roster Planner) ----------------

def row_to_project(row: sqlite3.Row) -> Dict[str, Any]:
    d = dict(row)
    d["monster_types"] = _parse_json(d.pop("monster_types_json", "[]"), [])
    d["roster"] = _parse_json(d.pop("roster_json", "[]"), [])
    return d


def list_game_projects() -> List[Dict[str, Any]]:
    with get_conn() as conn:
        rows = conn.execute("SELECT * FROM game_projects ORDER BY updated_at DESC, id DESC").fetchall()
    return [row_to_project(r) for r in rows]


def get_game_project(project_id: int) -> Optional[Dict[str, Any]]:
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM game_projects WHERE id = ?", (project_id,)).fetchone()
    return row_to_project(row) if row else None


def save_game_project(payload: Dict[str, Any]) -> Dict[str, Any]:
    ts = now_iso()
    pid = payload.get("id")
    m_json = json.dumps(payload.get("monster_types") or [], ensure_ascii=False)
    r_json = json.dumps(payload.get("roster") or [], ensure_ascii=False)
    with get_conn() as conn:
        if pid:
            conn.execute(
                """
                UPDATE game_projects SET
                    title = ?, game_type = ?, style_id = ?, frame_size = ?,
                    world_setting = ?, hero_count = ?, npc_count = ?,
                    monster_types_json = ?, roster_json = ?, updated_at = ?
                WHERE id = ?
                """,
                (
                    (payload.get("title") or "未命名游戏立项").strip(),
                    payload.get("game_type") or "Q版萌系 RPG / 塔防",
                    payload.get("style_id") or "q_cartoon",
                    int(payload.get("frame_size") or 256),
                    payload.get("world_setting") or "",
                    int(payload.get("hero_count") if payload.get("hero_count") is not None else 1),
                    int(payload.get("npc_count") if payload.get("npc_count") is not None else 2),
                    m_json,
                    r_json,
                    ts,
                    int(pid),
                ),
            )
            target_id = int(pid)
        else:
            cur = conn.execute(
                """
                INSERT INTO game_projects (
                    title, game_type, style_id, frame_size, world_setting,
                    hero_count, npc_count, monster_types_json, roster_json, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    (payload.get("title") or "新游戏美术立项").strip(),
                    payload.get("game_type") or "Q版萌系 RPG / 塔防",
                    payload.get("style_id") or "q_cartoon",
                    int(payload.get("frame_size") or 256),
                    payload.get("world_setting") or "",
                    int(payload.get("hero_count") if payload.get("hero_count") is not None else 1),
                    int(payload.get("npc_count") if payload.get("npc_count") is not None else 2),
                    m_json,
                    r_json,
                    ts,
                    ts,
                ),
            )
            target_id = cur.lastrowid
    return get_game_project(target_id)


def delete_game_project(project_id: int) -> bool:
    with get_conn() as conn:
        cur = conn.execute("DELETE FROM game_projects WHERE id = ?", (project_id,))
    return cur.rowcount > 0


# ---------------- Custom Actions CRUD ----------------

def list_custom_actions() -> List[Dict[str, Any]]:
    with get_conn() as conn:
        rows = conn.execute("SELECT * FROM custom_actions ORDER BY created_at DESC").fetchall()
    out = []
    for r in rows:
        d = dict(r)
        d["is_builtin"] = False
        d["sfx_tags"] = ["whooshes", "impacts", "foley"]
        out.append(d)
    return out


def upsert_custom_action(payload: Dict[str, Any]) -> Dict[str, Any]:
    ts = now_iso()
    aid = payload["id"]
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO custom_actions (
                id, name, default_frames, default_fps, motion_desc_cn,
                en_pose_guide, frame_script_8, frame_script_12, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                name = excluded.name,
                default_frames = excluded.default_frames,
                default_fps = excluded.default_fps,
                motion_desc_cn = excluded.motion_desc_cn,
                en_pose_guide = excluded.en_pose_guide,
                frame_script_8 = excluded.frame_script_8,
                frame_script_12 = excluded.frame_script_12
            """,
            (
                aid,
                payload["name"],
                int(payload.get("default_frames") or 8),
                int(payload.get("default_fps") or 12),
                payload.get("motion_desc_cn") or "",
                payload.get("en_pose_guide") or "",
                payload.get("frame_script_8") or "",
                payload.get("frame_script_12") or "",
                ts,
            ),
        )
        row = conn.execute("SELECT * FROM custom_actions WHERE id = ?", (aid,)).fetchone()
    d = dict(row)
    d["is_builtin"] = False
    d["sfx_tags"] = ["whooshes", "impacts", "foley"]
    return d


def delete_custom_action(action_id: str) -> bool:
    with get_conn() as conn:
        cur = conn.execute("DELETE FROM custom_actions WHERE id = ?", (action_id,))
    return cur.rowcount > 0


# ---------------- Characters CRUD ----------------

def row_to_character(row: sqlite3.Row) -> Dict[str, Any]:
    d = dict(row)
    d["design"] = _parse_json(d.pop("design_json", "{}"), {})
    d["dir8_frames"] = _parse_json(d.pop("dir8_frames_json", "{}"), {})
    return d


def list_characters() -> List[Dict[str, Any]]:
    with get_conn() as conn:
        rows = conn.execute("SELECT * FROM characters ORDER BY updated_at DESC, id DESC").fetchall()
    return [row_to_character(r) for r in rows]


def get_character(char_id: int) -> Optional[Dict[str, Any]]:
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM characters WHERE id = ?", (char_id,)).fetchone()
    return row_to_character(row) if row else None


def create_character(payload: Dict[str, Any]) -> Dict[str, Any]:
    ts = now_iso()
    role_cat = payload.get("role_category") or ("monster" if payload.get("entity_type") == "monster" else "hero")
    entity_type = payload.get("entity_type") or ("monster" if role_cat == "monster" else "character")
    with get_conn() as conn:
        cur = conn.execute(
            """
            INSERT INTO characters (
                project_id, role_category, role_sub_type,
                name, entity_type, style_id, frame_size, brief_input,
                design_json, anchor_prompt_en, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                payload.get("project_id"),
                role_cat,
                payload.get("role_sub_type") or "",
                (payload.get("name") or "未命名角色").strip(),
                entity_type,
                payload.get("style_id", "q_cartoon"),
                int(payload.get("frame_size") or 256),
                payload.get("brief_input", ""),
                json.dumps(payload.get("design") or {}, ensure_ascii=False),
                payload.get("anchor_prompt_en", ""),
                ts,
                ts,
            ),
        )
        cid = cur.lastrowid
    return get_character(cid)


def update_character(char_id: int, payload: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    existing = get_character(char_id)
    if not existing:
        return None
    direct = [
        "project_id", "role_category", "role_sub_type", "is_locked", "locked_at",
        "name", "entity_type", "style_id", "frame_size", "brief_input",
        "anchor_prompt_en", "concept_raw_path", "concept_rgba_path",
        "concept_remote_url", "concept_confirmed", "dir8_sheet_raw_path",
        "dir8_sheet_rgba_path", "dir8_sheet_remote_url", "dir8_confirmed", "export_dir",
    ]
    json_map = {"design": "design_json", "dir8_frames": "dir8_frames_json"}
    sets = []
    params: List[Any] = []
    for k in direct:
        if k in payload:
            sets.append(f"{k} = ?")
            params.append(payload[k])
    for k, col in json_map.items():
        if k in payload:
            sets.append(f"{col} = ?")
            params.append(json.dumps(payload[k], ensure_ascii=False))
    if not sets:
        return existing
    sets.append("updated_at = ?")
    params.append(now_iso())
    params.append(char_id)
    with get_conn() as conn:
        conn.execute(f"UPDATE characters SET {', '.join(sets)} WHERE id = ?", params)
    return get_character(char_id)


def delete_character(char_id: int) -> bool:
    with get_conn() as conn:
        conn.execute("DELETE FROM action_sheets WHERE character_id = ?", (char_id,))
        conn.execute("DELETE FROM audio_assets WHERE character_id = ?", (char_id,))
        conn.execute("DELETE FROM asset_versions WHERE character_id = ?", (char_id,))
        cur = conn.execute("DELETE FROM characters WHERE id = ?", (char_id,))
    return cur.rowcount > 0


# ---------------- Asset Version History (Immutable Generation Retention) ----------------

def add_asset_version(payload: Dict[str, Any]) -> Dict[str, Any]:
    ts = now_iso()
    with get_conn() as conn:
        cur = conn.execute(
            """
            INSERT INTO asset_versions (
                character_id, asset_type, ref_key, label, model_name, prompt,
                raw_path, rgba_path, preview_path, remote_url, meta_json, cost, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                int(payload["character_id"]),
                payload.get("asset_type", "portrait"),
                payload.get("ref_key", ""),
                payload.get("label", ""),
                payload.get("model_name", ""),
                (payload.get("prompt") or "")[:2000],
                payload.get("raw_path", ""),
                payload.get("rgba_path", ""),
                payload.get("preview_path", ""),
                payload.get("remote_url", ""),
                json.dumps(payload.get("meta") or {}, ensure_ascii=False),
                float(payload.get("cost") or 0),
                ts,
            ),
        )
        vid = cur.lastrowid
        row = conn.execute("SELECT * FROM asset_versions WHERE id = ?", (vid,)).fetchone()
    d = dict(row)
    d["meta"] = _parse_json(d.pop("meta_json", "{}"), {})
    return d


def list_asset_versions(char_id: int, asset_type: Optional[str] = None) -> List[Dict[str, Any]]:
    with get_conn() as conn:
        if asset_type and asset_type != "all":
            rows = conn.execute(
                "SELECT * FROM asset_versions WHERE character_id = ? AND asset_type = ? ORDER BY id DESC",
                (char_id, asset_type),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM asset_versions WHERE character_id = ? ORDER BY id DESC",
                (char_id,),
            ).fetchall()
    out = []
    for r in rows:
        d = dict(r)
        d["meta"] = _parse_json(d.pop("meta_json", "{}"), {})
        out.append(d)
    return out


def get_asset_version(version_id: int) -> Optional[Dict[str, Any]]:
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM asset_versions WHERE id = ?", (version_id,)).fetchone()
    if not row:
        return None
    d = dict(row)
    d["meta"] = _parse_json(d.pop("meta_json", "{}"), {})
    return d


def delete_asset_version(version_id: int) -> bool:
    with get_conn() as conn:
        cur = conn.execute("DELETE FROM asset_versions WHERE id = ?", (version_id,))
    return cur.rowcount > 0


def count_character_stats() -> Dict[int, Dict[str, int]]:
    """Fast summary counts (actions, audio, versions) per character_id for vault thumbnail cards."""
    stats: Dict[int, Dict[str, int]] = {}
    with get_conn() as conn:
        for table, key in [("action_sheets", "actions"), ("audio_assets", "audios"), ("asset_versions", "versions")]:
            for r in conn.execute(f"SELECT character_id, COUNT(*) AS cnt FROM {table} GROUP BY character_id").fetchall():
                cid = int(r["character_id"])
                stats.setdefault(cid, {"actions": 0, "audios": 0, "versions": 0, "cost": 0.0})
                stats[cid][key] = int(r["cnt"])
        for r in conn.execute("SELECT character_id, COALESCE(SUM(cost), 0) AS total FROM cost_ledger WHERE character_id IS NOT NULL GROUP BY character_id").fetchall():
            cid = int(r["character_id"])
            stats.setdefault(cid, {"actions": 0, "audios": 0, "versions": 0, "cost": 0.0})
            stats[cid]["cost"] = round(float(r["total"] or 0), 6)
    return stats


# ---------------- Action Sheets CRUD ----------------

def row_to_action(row: sqlite3.Row) -> Dict[str, Any]:
    d = dict(row)
    d["frames"] = _parse_json(d.pop("frames_json", "[]"), [])
    d["meta"] = _parse_json(d.pop("meta_json", "{}"), {})
    return d


def list_action_sheets(char_id: int) -> List[Dict[str, Any]]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM action_sheets WHERE character_id = ? ORDER BY updated_at DESC, id DESC",
            (char_id,),
        ).fetchall()
    return [row_to_action(r) for r in rows]


def get_action_sheet(sheet_id: int) -> Optional[Dict[str, Any]]:
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM action_sheets WHERE id = ?", (sheet_id,)).fetchone()
    return row_to_action(row) if row else None


def upsert_action_sheet(payload: Dict[str, Any]) -> Dict[str, Any]:
    ts = now_iso()
    char_id = int(payload["character_id"])
    direction_id = payload["direction_id"]
    action_id = payload["action_id"]
    c_shadow = 1 if payload.get("contact_shadow", True) else 0
    a_mode = payload.get("anchor_mode") or "core_ground"
    with get_conn() as conn:
        existing = conn.execute(
            "SELECT id FROM action_sheets WHERE character_id = ? AND direction_id = ? AND action_id = ?",
            (char_id, direction_id, action_id),
        ).fetchone()
        if existing:
            sid = existing["id"]
            conn.execute(
                """
                UPDATE action_sheets SET
                    action_name = ?, frame_count = ?, grid_rows = ?, grid_cols = ?,
                    fps = ?, frame_size = ?, contact_shadow = ?, anchor_mode = ?,
                    raw_sheet_path = ?, rgba_sheet_path = ?,
                    remote_url = ?, spritesheet_path = ?, gif_path = ?,
                    frames_json = ?, meta_json = ?, status = ?, updated_at = ?
                WHERE id = ?
                """,
                (
                    payload.get("action_name", action_id),
                    int(payload.get("frame_count") or 8),
                    int(payload.get("grid_rows") or 2),
                    int(payload.get("grid_cols") or 4),
                    int(payload.get("fps") or 12),
                    int(payload.get("frame_size") or 256),
                    c_shadow,
                    a_mode,
                    payload.get("raw_sheet_path", ""),
                    payload.get("rgba_sheet_path", ""),
                    payload.get("remote_url", ""),
                    payload.get("spritesheet_path", ""),
                    payload.get("gif_path", ""),
                    json.dumps(payload.get("frames") or [], ensure_ascii=False),
                    json.dumps(payload.get("meta") or {}, ensure_ascii=False),
                    payload.get("status", "ready"),
                    ts,
                    sid,
                ),
            )
        else:
            cur = conn.execute(
                """
                INSERT INTO action_sheets (
                    character_id, direction_id, action_id, action_name, frame_count,
                    grid_rows, grid_cols, fps, frame_size, contact_shadow, anchor_mode,
                    raw_sheet_path, rgba_sheet_path,
                    remote_url, spritesheet_path, gif_path, frames_json, meta_json,
                    status, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    char_id,
                    direction_id,
                    action_id,
                    payload.get("action_name", action_id),
                    int(payload.get("frame_count") or 8),
                    int(payload.get("grid_rows") or 2),
                    int(payload.get("grid_cols") or 4),
                    int(payload.get("fps") or 12),
                    int(payload.get("frame_size") or 256),
                    c_shadow,
                    a_mode,
                    payload.get("raw_sheet_path", ""),
                    payload.get("rgba_sheet_path", ""),
                    payload.get("remote_url", ""),
                    payload.get("spritesheet_path", ""),
                    payload.get("gif_path", ""),
                    json.dumps(payload.get("frames") or [], ensure_ascii=False),
                    json.dumps(payload.get("meta") or {}, ensure_ascii=False),
                    payload.get("status", "ready"),
                    ts,
                    ts,
                ),
            )
            sid = cur.lastrowid
    return get_action_sheet(sid)


def delete_action_sheet(sheet_id: int) -> bool:
    with get_conn() as conn:
        cur = conn.execute("DELETE FROM action_sheets WHERE id = ?", (sheet_id,))
    return cur.rowcount > 0


# ---------------- Audio Assets ----------------

def add_audio_asset(payload: Dict[str, Any]) -> Dict[str, Any]:
    ts = now_iso()
    with get_conn() as conn:
        cur = conn.execute(
            """
            INSERT INTO audio_assets (
                character_id, kind, label, model_or_source, prompt_or_text,
                file_path, remote_url, cost, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                int(payload["character_id"]),
                payload.get("kind", "voice"),
                payload.get("label", "音频素材"),
                payload.get("model_or_source", ""),
                payload.get("prompt_or_text", ""),
                payload.get("file_path", ""),
                payload.get("remote_url", ""),
                float(payload.get("cost") or 0),
                ts,
            ),
        )
        aid = cur.lastrowid
        row = conn.execute("SELECT * FROM audio_assets WHERE id = ?", (aid,)).fetchone()
    return dict(row)


def list_audio_assets(char_id: int) -> List[Dict[str, Any]]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM audio_assets WHERE character_id = ? ORDER BY id DESC", (char_id,)
        ).fetchall()
    return [dict(r) for r in rows]


def delete_audio_asset(audio_id: int) -> bool:
    with get_conn() as conn:
        cur = conn.execute("DELETE FROM audio_assets WHERE id = ?", (audio_id,))
    return cur.rowcount > 0


# ---------------- Cost Ledger & Model Pricing Catalog ----------------

def log_cost(
    character_id: Optional[int],
    workflow_step: str,
    category: str,
    model_name: str,
    cost: float,
    input_tokens: int = 0,
    output_tokens: int = 0,
    units: int = 1,
    cost_source: str = "platform_exact",
    note: str = "",
) -> Dict[str, Any]:
    ts = now_iso()
    c_val = round(max(0.0, float(cost or 0)), 6)
    with get_conn() as conn:
        cur = conn.execute(
            """
            INSERT INTO cost_ledger (
                character_id, workflow_step, category, model_name,
                input_tokens, output_tokens, units, cost, cost_source, note, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                character_id,
                workflow_step,
                category,
                model_name,
                int(input_tokens or 0),
                int(output_tokens or 0),
                int(units or 1),
                c_val,
                cost_source,
                note[:200],
                ts,
            ),
        )
        if c_val > 0 and cost_source == "platform_exact":
            conn.execute(
                """
                UPDATE model_catalog
                SET observed_avg_cost = CASE WHEN observed_avg_cost > 0 THEN ROUND((observed_avg_cost + ?) / 2.0, 6) ELSE ? END,
                    per_call_price = CASE WHEN billing_mode = 'per_call' THEN ? ELSE per_call_price END,
                    updated_at = ?
                WHERE model_name = ?
                """,
                (c_val, c_val, c_val, ts, model_name),
            )
        row = conn.execute("SELECT * FROM cost_ledger WHERE id = ?", (cur.lastrowid,)).fetchone()
    return dict(row)


def get_cost_summary(character_id: Optional[int] = None) -> Dict[str, Any]:
    with get_conn() as conn:
        if character_id is not None:
            rows = conn.execute(
                "SELECT * FROM cost_ledger WHERE character_id = ? ORDER BY id DESC", (character_id,)
            ).fetchall()
        else:
            rows = conn.execute("SELECT * FROM cost_ledger ORDER BY id DESC LIMIT 300").fetchall()
        global_total = conn.execute("SELECT COALESCE(SUM(cost), 0) FROM cost_ledger").fetchone()[0]

    items = [dict(r) for r in rows]
    by_category = {"chat": 0.0, "image": 0.0, "audio": 0.0}
    by_model: Dict[str, Dict[str, Any]] = {}
    total = 0.0

    for it in items:
        c = float(it.get("cost") or 0)
        total += c
        cat = it.get("category") or "chat"
        by_category[cat] = round(by_category.get(cat, 0.0) + c, 6)
        mn = it.get("model_name") or "unknown"
        if mn not in by_model:
            by_model[mn] = {"model": mn, "category": cat, "calls": 0, "tokens": 0, "cost": 0.0}
        by_model[mn]["calls"] += int(it.get("units") or 1)
        by_model[mn]["tokens"] += int(it.get("input_tokens") or 0) + int(it.get("output_tokens") or 0)
        by_model[mn]["cost"] = round(by_model[mn]["cost"] + c, 6)

    return {
        "character_id": character_id,
        "total_cost": round(total, 6),
        "global_total_cost": round(float(global_total or 0), 6),
        "call_count": len(items),
        "by_category": {k: round(v, 6) for k, v in by_category.items()},
        "by_model": sorted(by_model.values(), key=lambda x: -x["cost"]),
        "recent_items": items[:50],
    }


def upsert_model_catalog(models: List[Dict[str, Any]]) -> int:
    ts = now_iso()
    cnt = 0
    with get_conn() as conn:
        for m in models:
            mname = (m.get("name") or m.get("model_name") or "").strip()
            if not mname:
                continue
            default_info = DEFAULT_MODEL_PRICES.get(mname, {})
            mtype = m.get("type") or m.get("model_type") or default_info.get("type") or "chat"
            conn.execute(
                """
                INSERT INTO model_catalog (
                    model_name, display_name, model_type, description, tags_json,
                    available, billing_mode, input_price, output_price, per_call_price, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(model_name) DO UPDATE SET
                    display_name = excluded.display_name,
                    model_type = excluded.model_type,
                    description = CASE WHEN excluded.description != '' THEN excluded.description ELSE model_catalog.description END,
                    tags_json = excluded.tags_json,
                    available = excluded.available,
                    updated_at = excluded.updated_at
                """,
                (
                    mname,
                    m.get("display_name") or mname,
                    mtype,
                    (m.get("description") or "")[:300],
                    json.dumps(m.get("tags") or [], ensure_ascii=False),
                    1 if m.get("available_for_this_key", True) else 0,
                    default_info.get("billing", "per_call" if mtype in ("image", "audio") else "per_1m_tokens"),
                    float(default_info.get("input_price", 0)),
                    float(default_info.get("output_price", 0)),
                    float(default_info.get("per_call", 0)),
                    ts,
                ),
            )
            cnt += 1
    return cnt


def list_model_catalog(model_type: Optional[str] = None) -> List[Dict[str, Any]]:
    with get_conn() as conn:
        if model_type and model_type != "all":
            rows = conn.execute(
                "SELECT * FROM model_catalog WHERE model_type = ? ORDER BY available DESC, observed_avg_cost DESC, model_name ASC",
                (model_type,),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM model_catalog ORDER BY available DESC, model_type ASC, model_name ASC"
            ).fetchall()
    out = []
    for r in rows:
        d = dict(r)
        d["tags"] = _parse_json(d.pop("tags_json", "[]"), [])
        out.append(d)
    return out
