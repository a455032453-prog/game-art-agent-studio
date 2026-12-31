"""
统一 AI 网关与实时消费记账引擎（v2 升级版）：
- 新增：一键 AI 生成「游戏立项文案 + 全套主角/NPC/各类型怪物角色规划清单」(tt-6.3-astra)
- 新增：新建自定义动作时 AI 自动生成 8 帧 / 12 帧逐格运动规律英文剧本 (gem-3.1-flash)
- 升级：动作序列生图提示词强制注入 8 帧 / 12 帧逐格生物力学关键帧剧本 + 双脚稳扎地面约束，彻底告别卡顿与漂浮
"""

import base64
import io
import json
import re
import time
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional

import httpx
from PIL import Image

from .config import API_KEY_PORTAL_URL, DEFAULT_MODEL_PRICES, LOCKED_API_BASE
from .database import (
    get_settings,
    list_custom_actions,
    list_model_catalog,
    log_cost,
    now_iso,
    update_settings,
    upsert_model_catalog,
)
from .presets import ACTION_PRESETS, ART_STYLES, DIRECTIONS_8


def _base_url() -> str:
    # Hardcoded official AI gateway (locked so downloaded builds always use the default endpoint)
    return LOCKED_API_BASE


def _headers(json_ct: bool = False) -> Dict[str, str]:
    key = (get_settings().get("api_key") or "").strip()
    if not key:
        raise RuntimeError(
            f"尚未填入 API 密钥！请点击左侧「⚙️ 接口与模型配置」→「🔑 前往获取 API 密钥 ({API_KEY_PORTAL_URL})」获取密钥并保存后即可一键生成。"
        )
    h = {"Authorization": f"Bearer {key}", "User-Agent": "GameArtAgentStudio/4.0"}
    if json_ct:
        h["Content-Type"] = "application/json"
    return h


def extract_json_block(text: str) -> Any:
    text = (text or "").strip()
    m = re.search(r"```(?:json)?\s*([\s\S]*?)```", text)
    if m:
        text = m.group(1).strip()
    try:
        return json.loads(text)
    except Exception:
        for sc, ec in [("{", "}"), ("[", "]")]:
            i = text.find(sc)
            j = text.rfind(ec)
            if i != -1 and j > i:
                try:
                    return json.loads(text[i : j + 1])
                except Exception:
                    continue
    return None


def get_all_actions() -> List[Dict[str, Any]]:
    """Merge built-in 7 actions with user-created persistent custom actions."""
    return list(ACTION_PRESETS) + list_custom_actions()


# ---------------- Live Balance & Model Plaza Sync ----------------

def fetch_live_balance() -> Dict[str, Any]:
    url = f"{_base_url()}/skills/balance"
    try:
        with httpx.Client(timeout=10, follow_redirects=True) as client:
            r = client.get(url, headers=_headers())
            if r.status_code == 200:
                d = r.json()
                bal = float(d.get("balance") or 0)
                used = float((d.get("api_key_quota") or {}).get("used") or 0)
                unit = d.get("unit") or "算力"
                update_settings({"last_balance": f"{bal:.4f}", "last_balance_unit": unit})
                return {"ok": True, "balance": bal, "key_used": used, "unit": unit, "raw": d}
            return {"ok": False, "error": f"HTTP {r.status_code}: {r.text[:160]}"}
    except Exception as e:
        return {"ok": False, "error": str(e)}


def sync_model_plaza() -> Dict[str, Any]:
    url = f"{_base_url()}/skills/models"
    with httpx.Client(timeout=20, follow_redirects=True) as client:
        r = client.get(url, headers=_headers())
        if r.status_code != 200:
            raise RuntimeError(f"同步模型广场失败 (HTTP {r.status_code}): {r.text[:200]}")
        models = r.json().get("models") or []
    cnt = upsert_model_catalog(models)
    bal = fetch_live_balance()
    update_settings({"last_catalog_sync": now_iso()})
    return {
        "synced_count": cnt,
        "balance": bal if bal.get("ok") else None,
        "synced_at": now_iso(),
    }


def ai_diagnose_and_fix_models(error_context: str = "") -> Dict[str, Any]:
    sync_res = sync_model_plaza()
    catalog = list_model_catalog()
    avail_chat = [m["model_name"] for m in catalog if m["model_type"] == "chat" and m["available"]][:25]
    avail_img = [m["model_name"] for m in catalog if m["model_type"] == "image" and m["available"]][:20]
    avail_aud = [m["model_name"] for m in catalog if m["model_type"] == "audio" and m["available"]][:15]
    s = get_settings()

    all_avail = {m["model_name"] for m in catalog if m["available"]}
    cur_map = {
        "fast_chat_model": s.get("fast_chat_model", ""),
        "complex_chat_model": s.get("complex_chat_model", ""),
        "image_model": s.get("image_model", ""),
        "tts_model": s.get("tts_model", ""),
        "sfx_ai_model": s.get("sfx_ai_model", ""),
    }
    issues = {k: v for k, v in cur_map.items() if v and v not in all_avail}

    sys_prompt = (
        "你是 AI 模型网关运维专家。请根据最新的模型广场可用列表和当前配置/报错信息，给出模型健康诊断和替代建议。\n"
        "重要规则：如果「不可用项」为空且没有明确模型报错，说明当前配置的所有主力模型全部在线健康，请返回 status=\"healthy\" 并保持 recommended 与当前配置完全一致，切勿随意更换用户指定的模型；仅当某项在不可用项中或明确报错时，才从最新可用列表中挑选最合适的同类型替代模型。\n"
        "严格只返回 JSON：\n"
        '{"status": "healthy 或 needs_update", "summary": "2句话说明当前模型状态与建议", '
        '"recommended": {"fast_chat_model": "...", "complex_chat_model": "...", "image_model": "...", "tts_model": "...", "sfx_ai_model": "..."}}'
    )
    user_msg = (
        f"当前配置：{json.dumps(cur_map, ensure_ascii=False)}\n"
        f"不可用项：{json.dumps(issues, ensure_ascii=False)}\n"
        f"报错上下文：{error_context or '用户手动巡检'}\n"
        f"最新可用对话模型：{avail_chat}\n"
        f"最新可用生图模型：{avail_img}\n"
        f"最新可用音频模型：{avail_aud}"
    )

    try:
        res = call_chat(
            [{"role": "system", "content": sys_prompt}, {"role": "user", "content": user_msg}],
            mode="fast",
            step_name="模型广场自检更新",
        )
        parsed = extract_json_block(res["content"])
        if isinstance(parsed, dict) and parsed.get("recommended"):
            return {"sync": sync_res, "issues": issues, "diagnosis": parsed}
    except Exception:
        pass

    return {
        "sync": sync_res,
        "issues": issues,
        "diagnosis": {
            "status": "healthy" if not issues else "needs_update",
            "summary": "当前配置的全部主力模型均在线健康可用。" if not issues else f"检测到以下模型不在最新可用列表：{list(issues.values())}，建议替换。",
            "recommended": {
                "fast_chat_model": cur_map["fast_chat_model"] if cur_map["fast_chat_model"] in all_avail else (avail_chat[0] if avail_chat else "gem-3.1-flash"),
                "complex_chat_model": cur_map["complex_chat_model"] if cur_map["complex_chat_model"] in all_avail else (avail_chat[0] if avail_chat else "tt-6.3-astra"),
                "image_model": cur_map["image_model"] if cur_map["image_model"] in all_avail else (avail_img[0] if avail_img else "tt-image-2.6"),
                "tts_model": cur_map["tts_model"] if cur_map["tts_model"] in all_avail else (avail_aud[0] if avail_aud else "doubao-seed-tts-3.0"),
                "sfx_ai_model": cur_map["sfx_ai_model"] if cur_map["sfx_ai_model"] in all_avail else (avail_aud[0] if avail_aud else "music-2.5+"),
            },
        },
    }


# ---------------- Chat Completions ----------------

def _estimate_token_cost(model_name: str, in_tok: int, out_tok: int) -> float:
    info = DEFAULT_MODEL_PRICES.get(model_name, {})
    in_p = float(info.get("input_price", 0.5))
    out_p = float(info.get("output_price", 1.5))
    return round((in_tok / 1_000_000.0) * in_p + (out_tok / 1_000_000.0) * out_p, 6)


def call_chat(
    messages: List[Dict[str, str]],
    mode: str = "fast",
    character_id: Optional[int] = None,
    step_name: str = "AI对话",
    temperature: float = 0.65,
    max_tokens: int = 2800,
    timeout: int = 120,
) -> Dict[str, Any]:
    s = get_settings()
    model = (s.get("fast_chat_model") if mode == "fast" else s.get("complex_chat_model")) or (
        "gem-3.1-flash" if mode == "fast" else "tt-6.3-astra"
    )
    bal_before = fetch_live_balance()

    with httpx.Client(timeout=timeout, follow_redirects=True) as client:
        r = client.post(
            f"{_base_url()}/chat/completions",
            headers=_headers(json_ct=True),
            json={
                "model": model,
                "temperature": temperature,
                "max_tokens": max_tokens,
                "messages": messages,
            },
        )
        if r.status_code != 200:
            raise RuntimeError(f"对话模型 {model} 调用失败 (HTTP {r.status_code}): {r.text[:260]}")
        data = r.json()

    content = ((data.get("choices") or [{}])[0].get("message") or {}).get("content") or ""
    usage = data.get("usage") or {}
    in_tok = int(usage.get("prompt_tokens") or 0)
    out_tok = int(usage.get("completion_tokens") or 0)

    bal_after = fetch_live_balance()
    cost = 0.0
    cost_source = "estimated"
    if bal_before.get("ok") and bal_after.get("ok"):
        delta = round(bal_after["key_used"] - bal_before["key_used"], 6)
        if delta > 0:
            cost = delta
            cost_source = "platform_exact"
    if cost <= 0:
        cost = _estimate_token_cost(model, in_tok, out_tok)

    ledger = log_cost(
        character_id=character_id,
        workflow_step=step_name,
        category="chat",
        model_name=model,
        cost=cost,
        input_tokens=in_tok,
        output_tokens=out_tok,
        cost_source=cost_source,
        note=f"{in_tok}+{out_tok} tokens",
    )
    return {
        "content": content.strip(),
        "model": model,
        "input_tokens": in_tok,
        "output_tokens": out_tok,
        "cost": cost,
        "cost_source": cost_source,
        "ledger": ledger,
    }


# ---------------- Step 0: One-Click Game Conception & Batch Roster Planner ----------------

def generate_game_conception_and_roster(
    game_type: str,
    world_hint: str,
    style_id: str,
    hero_count: int,
    npc_count: int,
    monster_types: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """
    One-click AI game director: generates cohesive game title, world setting, and exact counts of
    Heroes + NPCs + Monsters (broken down by each user-specified monster type & count)!
    """
    hero_n = max(0, min(12, int(hero_count or 0)))
    npc_n = max(0, min(16, int(npc_count or 0)))
    clean_monsters = []
    for mt in (monster_types or []):
        tn = (mt.get("type_name") or "").strip()
        cnt = max(0, min(12, int(mt.get("count") or 0)))
        if tn and cnt > 0:
            clean_monsters.append({"type_name": tn, "count": cnt})
    total_monsters = sum(x["count"] for x in clean_monsters)
    total_chars = hero_n + npc_n + total_monsters
    if total_chars == 0:
        hero_n = 1
        total_chars = 1

    style = next((st for st in ART_STYLES if st["id"] == style_id), ART_STYLES[0])
    monster_desc = "、".join([f"{m['type_name']} {m['count']}只" for m in clean_monsters]) or "无"

    sys_prompt = (
        "你是资深游戏策划总监兼2.5D主美。请根据用户的游戏类型、初步想法与角色数量需求，一键策划完整的游戏世界观文案以及全套美术风格高度统一的角色/NPC/怪物立项清单。\n"
        "关键要求：\n"
        "1. 必须严格按照用户指定的数量生成每一个实体（主角、NPC、每类怪物各多少个，一个都不能少、不能多）！\n"
        "2. 每个角色的 `brief`（初步外貌与装备设定，55~95字中文）必须有极高辨识度（独特剪影、明确主副配色、手持武器或身体特征），且全员共享同一世界观美术语言。\n"
        "3. 严格只返回 JSON 对象：\n"
        "{\n"
        '  "title": "响亮有记忆点的游戏项目名称",\n'
        '  "world_setting": "完整的游戏核心玩法、世界观背景与统一美术视觉基调（140~240字）",\n'
        '  "roster": [\n'
        '    {"role_category": "hero 或 npc 或 monster", "sub_type": "主角 / 功能NPC / 普通小怪 / 精英怪 / 关底BOSS等", "name": "角色名称", "brief": "详细外貌、服装/甲壳、配色、标志武器与剪影特征"}\n'
        "  ]\n"
        "}"
    )

    user_msg = (
        f"游戏类型：{game_type or 'Q版奇幻冒险 RPG'}\n"
        f"目标画风：{style['name']}（{style['desc']}）\n"
        f"用户游戏内容/灵感补充：{world_hint or '请自由发挥一个极具爆款潜质的完整世界观与玩法设定'}\n"
        f"严格数量要求（总计 {total_chars} 个）：\n"
        f"- 主角 (role_category='hero')：{hero_n} 个\n"
        f"- NPC (role_category='npc')：{npc_n} 个\n"
        f"- 怪物 (role_category='monster')：{monster_desc}（共 {total_monsters} 个）\n"
    )

    res = call_chat(
        [{"role": "system", "content": sys_prompt}, {"role": "user", "content": user_msg}],
        mode="complex",
        character_id=None,
        step_name=f"步骤0:一键生成游戏立项与{total_chars}个角色清单",
        temperature=0.72,
        max_tokens=3200,
    )
    parsed = extract_json_block(res["content"]) or {}
    roster_raw = parsed.get("roster") if isinstance(parsed, dict) else []
    if not isinstance(roster_raw, list):
        roster_raw = []

    roster: List[Dict[str, Any]] = []
    for item in roster_raw:
        if not isinstance(item, dict) or not item.get("name"):
            continue
        rc = item.get("role_category") or "hero"
        if rc not in ("hero", "npc", "monster"):
            rc = "monster" if "怪" in str(item.get("sub_type", "")) or "BOSS" in str(item.get("sub_type", "")).upper() else "hero"
        roster.append(
            {
                "uid": uuid.uuid4().hex[:8],
                "role_category": rc,
                "sub_type": (item.get("sub_type") or ("主角" if rc == "hero" else ("NPC" if rc == "npc" else "怪物"))).strip(),
                "name": str(item.get("name")).strip(),
                "brief": str(item.get("brief") or "").strip(),
                "status": "pending",
                "character_id": None,
                "thumb_b64": "",
            }
        )

    return {
        "title": (parsed.get("title") or f"{game_type}新作").strip() if isinstance(parsed, dict) else f"{game_type}新作",
        "world_setting": (parsed.get("world_setting") or world_hint or "").strip() if isinstance(parsed, dict) else (world_hint or ""),
        "roster": roster,
        "cost": res["cost"],
        "model": res["model"],
    }


def generate_custom_action_choreography(
    action_name: str,
    motion_desc_cn: str,
    default_frames: int = 8,
) -> Dict[str, Any]:
    """Use gem-3.1-flash to generate professional English per-frame biomechanical choreography for a user's custom action."""
    sys_prompt = (
        "你是资深 2.5D 游戏动画总监。请将用户的自定义游戏动作转化为高一致性的英文动作指引与逐帧生物力学剧本（保证脚底接地不漂浮、动作连贯自然）。\n"
        "严格只返回 JSON：\n"
        '{"en_pose_guide": "35字内英文核心动作规律说明", '
        '"frame_script_8": "Cell 1..Cell 8 explicit sequential biomechanical poses keeping feet grounded and body centered", '
        '"frame_script_12": "Cells 1-12 explicit smooth biomechanical progression"}'
    )
    user_msg = f"动作名称：{action_name}\n动作描述：{motion_desc_cn or action_name}\n推荐帧数：{default_frames}"
    res = call_chat(
        [{"role": "system", "content": sys_prompt}, {"role": "user", "content": user_msg}],
        mode="fast",
        step_name=f"新建动作[{action_name}]运动规律编排",
        max_tokens=900,
    )
    parsed = extract_json_block(res["content"])
    if not isinstance(parsed, dict) or not parsed.get("frame_script_8"):
        parsed = {
            "en_pose_guide": f"smooth grounded sequential 2.5D game animation for {action_name}: {motion_desc_cn}",
            "frame_script_8": f"Cells 1-2 anticipation wind-up for {action_name}; Cells 3-5 peak expressive motion keeping body core centered and feet grounded; Cells 6-8 smooth follow-through returning to balanced stance",
            "frame_script_12": f"Cells 1-3 anticipation; Cells 4-8 fluid main action progression for {action_name}; Cells 9-12 grounded follow-through recovery",
        }
    parsed["cost"] = res["cost"]
    return parsed


# ---------------- Step 1: Character / Monster Concept Bible ----------------

def generate_character_bible(char: Dict[str, Any], world_context: str = "") -> Dict[str, Any]:
    style = next((st for st in ART_STYLES if st["id"] == char.get("style_id")), ART_STYLES[0])
    rc = char.get("role_category") or ("monster" if char.get("entity_type") == "monster" else "hero")
    entity_cn = (
        f"游戏怪物 / {char.get('role_sub_type') or 'BOSS'}"
        if rc == "monster"
        else (f"游戏 NPC / {char.get('role_sub_type') or '功能角色'}" if rc == "npc" else f"游戏主角 / {char.get('role_sub_type') or '英雄'}")
    )

    sys_prompt = (
        "你是顶级 2.5D 俯视视角游戏主美兼概念设计师（精通暗黑、梦幻、哈迪斯等 45° 等距视角角色资产设计）。\n"
        "请根据用户的初步信息，生成一份高度一致、可直接用于后续「45°单张定妆 → 八方位图 → 8/12帧丝滑动作序列 → 角色配音与音效」全流程的角色设计档案。\n"
        "关键要求：\n"
        "1. `visual_anchor_en` 必须用精准的英文视觉描述，锁定体型、服饰/鳞甲、主副配色、发型/角饰、武器/双脚鞋履细节，让后续所有方向和动作都牢牢保持同一张脸与同一套装备！\n"
        "2. 严格只返回 JSON 对象：\n"
        "{\n"
        '  "role_title": "角色称号（如：赤焰剑客 / 腐毒沼泽巨魔）",\n'
        '  "archetype": "定位职业（如：近战刺客 / 城镇铁匠NPC / 精英Boss）",\n'
        '  "appearance_cn": "详细的中文外貌、身材比例、服装/鳞甲材质、配色方案、武器与标志性剪影特征（140~220字）",\n'
        '  "color_palette": ["#主色HEX", "#副色HEX", "#点缀色HEX"],\n'
        '  "personality_cn": "性格气质与背景一句话（50字内）",\n'
        '  "visual_anchor_en": "Detailed English visual identity description focusing ONLY on character body, outfit, footwear/legs, armor, colors, weapon, distinctive silhouette (no background, no camera angle, 60-95 words)",\n'
        '  "voice_lines": [\n'
        '    {"label": "出场宣言", "text": "霸气/贴合人设的简短中文台词（10-18字）"},\n'
        '    {"label": "释放技能", "text": "技能释放喊招台词（6-12字）"},\n'
        '    {"label": "受击语音", "text": "短促受击台词（4-10字）"}\n'
        "  ],\n"
        '  "sfx_keywords": ["weapon", "impact", "whoosh"]\n'
        "}"
    )

    world_line = f"所属游戏世界观与统一美术基调：{world_context[:400]}\n" if world_context else ""
    user_msg = (
        f"{world_line}"
        f"角色名称：{char.get('name')}\n"
        f"实体定位：{entity_cn}\n"
        f"目标画风：{style['name']}（{style['desc']}）\n"
        f"用户初步设定与想法：\n{char.get('brief_input') or '请帮我设计一个极具辨识度的经典角色'}\n"
    )

    res = call_chat(
        [{"role": "system", "content": sys_prompt}, {"role": "user", "content": user_msg}],
        mode="complex",
        character_id=char["id"],
        step_name="步骤1:生成角色人设与视觉锚点",
        temperature=0.7,
        max_tokens=1800,
    )
    parsed = extract_json_block(res["content"])
    if not isinstance(parsed, dict) or not parsed.get("visual_anchor_en"):
        parsed = {
            "role_title": char.get("name"),
            "archetype": entity_cn,
            "appearance_cn": res["content"][:400],
            "color_palette": ["#00E5FF", "#FFB703", "#1E293B"],
            "personality_cn": "个性鲜明的2.5D游戏角色",
            "visual_anchor_en": f"distinctive fantasy game {char.get('entity_type', 'character')} named {char.get('name')}, detailed armor, sturdy boots, clear silhouette, vibrant colors",
            "voice_lines": [
                {"label": "出场宣言", "text": "战斗才刚刚开始！"},
                {"label": "释放技能", "text": "接我这一招！"},
            ],
            "sfx_keywords": ["whoosh", "impact"],
        }
    return {"design": parsed, "cost": res["cost"], "model": res["model"]}


def optimize_character_design(char: Dict[str, Any], user_instruction: str) -> Dict[str, Any]:
    """
    AI-directed character refinement: keeps core character identity intact while applying
    the user's specific optimization tweak (e.g. armor color, weapon swap, expression, proportions).
    """
    style = next((st for st in ART_STYLES if st["id"] == char.get("style_id")), ART_STYLES[0])
    cur_design = char.get("design") or {}
    cur_anchor = char.get("anchor_prompt_en") or cur_design.get("visual_anchor_en") or ""

    sys_prompt = (
        "你是资深 2.5D 游戏主美。用户已经生成了一版角色，现在提出了一句定向优化/修改意见。\n"
        "请在不破坏角色核心辨识度的前提下，精准融合用户的修改要求，输出更新后的完整 JSON 档案（尤其更新 `appearance_cn`、`color_palette` 与 `visual_anchor_en`）：\n"
        "{\n"
        '  "role_title": "角色称号",\n'
        '  "archetype": "定位职业",\n'
        '  "appearance_cn": "融合优化意见后的完整中文外貌设定（140~220字）",\n'
        '  "color_palette": ["#主色HEX", "#副色HEX", "#点缀色HEX"],\n'
        '  "personality_cn": "性格气质一句话",\n'
        '  "visual_anchor_en": "Updated cohesive English visual identity description incorporating the requested edits cleanly (60-95 words, no background, no camera angle)",\n'
        '  "voice_lines": [{"label": "出场宣言", "text": "..."}, {"label": "释放技能", "text": "..."}],\n'
        '  "sfx_keywords": ["weapon", "impact", "whoosh"],\n'
        '  "optimization_note": "一句话总结本次优化改动了什么"\n'
        "}"
    )
    user_msg = (
        f"角色名称：{char.get('name')}\n"
        f"目标画风：{style['name']}\n"
        f"当前设定 JSON：{json.dumps(cur_design, ensure_ascii=False)[:1200]}\n"
        f"当前英文锚点：{cur_anchor}\n"
        f"用户的定向优化要求：{user_instruction.strip()}\n"
    )
    res = call_chat(
        [{"role": "system", "content": sys_prompt}, {"role": "user", "content": user_msg}],
        mode="complex",
        character_id=char["id"],
        step_name="角色精修:AI定向优化人设锚点",
        temperature=0.6,
        max_tokens=1800,
    )
    parsed = extract_json_block(res["content"])
    if not isinstance(parsed, dict) or not parsed.get("visual_anchor_en"):
        parsed = dict(cur_design)
        parsed["appearance_cn"] = (cur_design.get("appearance_cn") or "") + f"（优化：{user_instruction.strip()}）"
        parsed["visual_anchor_en"] = (cur_anchor + f", updated with {user_instruction.strip()}").strip(", ")
        parsed["optimization_note"] = user_instruction.strip()
    return {"design": parsed, "cost": res["cost"], "model": res["model"]}


def ask_fast_qa(question: str, char: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    ctx = ""
    if char:
        ctx = f"当前角色：{char.get('name')}（{char.get('entity_type')}，画风 {char.get('style_id')}）\n设定：{json.dumps(char.get('design') or {}, ensure_ascii=False)[:800]}\n\n"
    res = call_chat(
        [
            {"role": "system", "content": "你是高效的游戏美术创作助手，用简洁、专业、可直接落地的中文回答用户问题（120字以内）。"},
            {"role": "user", "content": ctx + question},
        ],
        mode="fast",
        character_id=char["id"] if char else None,
        step_name="快捷AI问答(gem-3.1-flash)",
        max_tokens=600,
    )
    return res


# ---------------- Async Media Engine (/v1/media/generate + /v1/media/status) ----------------

def _encode_ref_image_data_url(img_path: str, max_dim: int = 768) -> str:
    """
    Encode a local sprite PNG/JPG onto a clean neutral white canvas as compact JPEG/PNG base64 data URL
    (supported natively by /v1/media/generate `images` array up to 10MB!).
    """
    p = Path(img_path or "")
    if not p.exists():
        return ""
    try:
        with Image.open(p) as im:
            im = im.convert("RGBA")
            if max(im.width, im.height) > max_dim:
                im.thumbnail((max_dim, max_dim), Image.Resampling.LANCZOS)
            # Composite transparent sprites onto crisp pure white so image models read silhouette & colors cleanly
            bg = Image.new("RGB", im.size, (255, 255, 255))
            bg.paste(im, mask=im.split()[3])
            buf = io.BytesIO()
            bg.save(buf, format="JPEG", quality=90)
            return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode("ascii")
    except Exception:
        return ""


def _build_media_image_payload(
    model: str,
    prompt: str,
    aspect_ratio: str,
    ref_images: List[str],
    is_grid: bool = False,
) -> Dict[str, Any]:
    """
    Model-exact payload builder verified against live /v1/skills/models/<model> channel constraints:
    - tt-image-2.6 / tt-image-2.5: aspect_ratio + version="flare"
    - banana-3: aspectRatio (camelCase!) + imageSize="2K"
    - doubao-seedream-*: aspect_ratio (only 1:1 / 4:3 / 3:4 / 16:9 / 9:16) + size="2K"
    """
    ml = model.lower()
    eff_ratio = aspect_ratio
    if "seedream" in ml and eff_ratio not in ("1:1", "4:3", "3:4", "16:9", "9:16"):
        eff_ratio = "4:3"

    payload: Dict[str, Any] = {
        "model": model,
        "prompt": prompt,
    }
    if ref_images:
        payload["images"] = ref_images[:6]

    if "banana" in ml:
        payload["aspectRatio"] = eff_ratio
        payload["imageSize"] = "2K"
    elif "seedream" in ml:
        payload["aspect_ratio"] = eff_ratio
        payload["size"] = "2K"
    elif ml.startswith("tt-image"):
        payload["aspect_ratio"] = eff_ratio
        payload["version"] = "flare"
    else:
        payload["aspect_ratio"] = eff_ratio

    return payload


def _submit_and_poll_media(
    payload: Dict[str, Any],
    timeout_sec: int = 190,
    retries: int = 1,
) -> Dict[str, Any]:
    last_err: Optional[Exception] = None
    for attempt in range(retries + 1):
        try:
            with httpx.Client(timeout=45, follow_redirects=True) as client:
                r = client.post(
                    f"{_base_url()}/media/generate",
                    headers=_headers(json_ct=True),
                    json=payload,
                )
                if r.status_code >= 500 and attempt < retries:
                    time.sleep(2.0)
                    continue
                if r.status_code != 200:
                    raise RuntimeError(f"媒体任务提交失败 (HTTP {r.status_code}): {r.text[:280]}")
                body = r.json()
                data_obj = body.get("data") or body
                task_id = data_obj.get("task_id") or (data_obj.get("task_ids") or [None])[0]
                if not task_id:
                    raise RuntimeError(f"未获取到异步任务 task_id: {json.dumps(body, ensure_ascii=False)[:260]}")

                deadline = time.time() + timeout_sec
                last_status = {}
                while time.time() < deadline:
                    time.sleep(2.2)
                    try:
                        sr = client.get(
                            f"{_base_url()}/media/status",
                            params={"task_id": task_id},
                            headers=_headers(),
                        )
                    except httpx.HTTPError:
                        continue
                    if sr.status_code != 200:
                        continue
                    st = sr.json()
                    last_status = st
                    state = (st.get("state") or "").lower()
                    if st.get("is_final") or state in ("success", "failed", "error", "canceled"):
                        if state in ("failed", "error", "canceled") or (not st.get("result_url") and not st.get("result_urls")):
                            raise RuntimeError(f"生成失败：{st.get('error') or st.get('status') or '未知错误'}")
                        url = st.get("result_url") or (st.get("result_urls") or [""])[0]
                        return {
                            "task_id": task_id,
                            "result_url": url,
                            "cost": float(st.get("cost") or 0),
                            "input_tokens": int(st.get("input_tokens") or 0),
                            "output_tokens": int(st.get("output_tokens") or 0),
                            "raw": st,
                        }
                raise RuntimeError(f"任务 {task_id} 等待超时（最后状态：{last_status.get('status') or '处理中'}）")
        except httpx.HTTPError as net_err:
            last_err = net_err
            if attempt < retries:
                time.sleep(2.0)
                continue
            raise RuntimeError(f"网络请求失败：{net_err}")
        except Exception as err:
            last_err = err
            # Don't retry client 4xx parameter errors
            if "HTTP 4" in str(err) or attempt >= retries:
                raise
            time.sleep(2.0)
    raise RuntimeError(str(last_err or "媒体生成失败"))


def _download_file(url: str, dest: Path) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    with httpx.Client(timeout=45, follow_redirects=True) as client:
        r = client.get(url, headers={"User-Agent": "GameArtAgentStudio/2.0"})
        r.raise_for_status()
        dest.write_bytes(r.content)
    return dest


def generate_image(
    prompt: str,
    save_path: Path,
    model_name: Optional[str] = None,
    ref_image_urls: Optional[List[str]] = None,
    ref_local_paths: Optional[List[str]] = None,
    aspect_ratio: str = "1:1",
    character_id: Optional[int] = None,
    step_name: str = "生图",
) -> Dict[str, Any]:
    s = get_settings()
    model = (model_name or s.get("image_model") or "tt-image-2.6").strip()

    # Build reference images list: support both HTTPS CDN URLs AND reliable inline base64 from local PNGs!
    clean_refs: List[str] = []
    for u in (ref_image_urls or []):
        if u and (u.startswith("http") or u.startswith("data:image/")):
            clean_refs.append(u)
    for lp in (ref_local_paths or []):
        if lp and Path(lp).exists():
            data_url = _encode_ref_image_data_url(lp, max_dim=768)
            if data_url:
                clean_refs.append(data_url)

    payload = _build_media_image_payload(
        model=model,
        prompt=prompt,
        aspect_ratio=aspect_ratio,
        ref_images=clean_refs,
        is_grid=(aspect_ratio != "1:1"),
    )

    try:
        res = _submit_and_poll_media(payload, timeout_sec=190, retries=1)
        _download_file(res["result_url"], save_path)
        cost = float(res["cost"] or 0)
        c_src = "platform_exact" if cost > 0 else "estimated"
        if cost <= 0:
            cost = float(DEFAULT_MODEL_PRICES.get(model, {}).get("per_call", 0.0185))
        ledger = log_cost(
            character_id=character_id,
            workflow_step=step_name,
            category="image",
            model_name=model,
            cost=cost,
            cost_source=c_src,
            note=f"aspect={aspect_ratio} refs={len(clean_refs)}",
        )
        fetch_live_balance()
        return {
            "local_path": str(save_path),
            "remote_url": res["result_url"],
            "cost": cost,
            "model": model,
            "task_id": res["task_id"],
            "ledger": ledger,
        }
    except Exception as media_err:
        # Clean fallback: if remote URL failed, retry once using pure local base64 refs if available
        if ref_local_paths and ref_image_urls:
            b64_only = [_encode_ref_image_data_url(lp, max_dim=768) for lp in ref_local_paths if lp and Path(lp).exists()]
            b64_only = [x for x in b64_only if x]
            if b64_only:
                try:
                    retry_payload = _build_media_image_payload(model, prompt, aspect_ratio, b64_only, is_grid=(aspect_ratio != "1:1"))
                    res = _submit_and_poll_media(retry_payload, timeout_sec=190, retries=0)
                    _download_file(res["result_url"], save_path)
                    cost = float(res["cost"] or DEFAULT_MODEL_PRICES.get(model, {}).get("per_call", 0.0185))
                    ledger = log_cost(
                        character_id=character_id,
                        workflow_step=step_name,
                        category="image",
                        model_name=model,
                        cost=cost,
                        cost_source="platform_exact" if res["cost"] else "estimated",
                        note=f"aspect={aspect_ratio} local_b64_refs={len(b64_only)}",
                    )
                    fetch_live_balance()
                    return {
                        "local_path": str(save_path),
                        "remote_url": res["result_url"],
                        "cost": cost,
                        "model": model,
                        "task_id": res["task_id"],
                        "ledger": ledger,
                    }
                except Exception:
                    pass
        if clean_refs:
            raise RuntimeError(f"图生图模型 {model} 调用失败：{media_err}")
        size_map = {"1:1": "1024x1024", "16:9": "1344x768", "4:3": "1280x960", "3:2": "1248x832"}
        bal_b = fetch_live_balance()
        with httpx.Client(timeout=120, follow_redirects=True) as client:
            r = client.post(
                f"{_base_url()}/images/generations",
                headers=_headers(json_ct=True),
                json={"model": model, "prompt": prompt, "size": size_map.get(aspect_ratio, "1024x1024"), "n": 1},
            )
            if r.status_code != 200:
                raise RuntimeError(f"生图模型 {model} 失败：{media_err} | 兜底也失败: HTTP {r.status_code}")
            item = (r.json().get("data") or [{}])[0]
            save_path.parent.mkdir(parents=True, exist_ok=True)
            remote_url = item.get("url") or ""
            if item.get("b64_json"):
                save_path.write_bytes(base64.b64decode(item["b64_json"]))
            elif remote_url:
                _download_file(remote_url, save_path)
            else:
                raise RuntimeError("生图接口未返回有效图片数据")
        bal_a = fetch_live_balance()
        cost = round(max(0.0, bal_a.get("key_used", 0) - bal_b.get("key_used", 0)), 6) if (bal_b.get("ok") and bal_a.get("ok")) else 0.0
        c_src = "platform_exact" if cost > 0 else "estimated"
        if cost <= 0:
            cost = float(DEFAULT_MODEL_PRICES.get(model, {}).get("per_call", 0.0185))
        ledger = log_cost(
            character_id=character_id,
            workflow_step=step_name,
            category="image",
            model_name=model,
            cost=cost,
            cost_source=c_src,
            note="fallback:/images/generations",
        )
        return {
            "local_path": str(save_path),
            "remote_url": remote_url,
            "cost": cost,
            "model": model,
            "ledger": ledger,
        }


def generate_audio(
    prompt_or_text: str,
    save_path: Path,
    model_name: Optional[str] = None,
    character_id: Optional[int] = None,
    step_name: str = "音频生成",
) -> Dict[str, Any]:
    s = get_settings()
    model = (model_name or s.get("tts_model") or "doubao-seed-tts-3.0").strip()
    res = _submit_and_poll_media({"model": model, "prompt": prompt_or_text}, timeout_sec=120)
    _download_file(res["result_url"], save_path)
    cost = float(res["cost"] or 0)
    c_src = "platform_exact" if cost > 0 else "estimated"
    if cost <= 0:
        cost = float(DEFAULT_MODEL_PRICES.get(model, {}).get("per_call", 0.002))
    ledger = log_cost(
        character_id=character_id,
        workflow_step=step_name,
        category="audio",
        model_name=model,
        cost=cost,
        input_tokens=res.get("input_tokens", 0),
        cost_source=c_src,
        note=prompt_or_text[:60],
    )
    fetch_live_balance()
    return {
        "local_path": str(save_path),
        "remote_url": res["result_url"],
        "cost": cost,
        "model": model,
        "ledger": ledger,
    }


# ---------------- Prompt Builders (v2 Biomechanical Choreography + Grounded Baseline) ----------------

def build_portrait_prompt(char: Dict[str, Any]) -> str:
    style = next((st for st in ART_STYLES if st["id"] == char.get("style_id")), ART_STYLES[0])
    anchor = (char.get("anchor_prompt_en") or (char.get("design") or {}).get("visual_anchor_en") or char.get("name") or "").strip()
    return (
        f"{style['prompt_en']}. "
        f"Single full-body standing character centered in frame, isometric 45-degree top-down camera angle, facing front-right (South-East 3/4 view), "
        f"entire body from head to feet completely visible with generous margin around edges, grounded neutral idle ready stance with both feet resting firmly on an invisible flat floor. "
        f"Character design: {anchor}. "
        "CRITICAL BACKGROUND RULE: isolated on a completely flat uniform solid bright chroma key green background (#00FF00), "
        "NO ground shadow, NO cast shadow, NO floor tiles, NO pedestal, NO text, NO watermark, NO props around the character."
    )


def build_8dir_sheet_prompt(char: Dict[str, Any]) -> str:
    style = next((st for st in ART_STYLES if st["id"] == char.get("style_id")), ART_STYLES[0])
    anchor = (char.get("anchor_prompt_en") or (char.get("design") or {}).get("visual_anchor_en") or char.get("name") or "").strip()
    return (
        f"{style['prompt_en']}. "
        "STRICT 8-DIRECTIONAL GAME SPRITE TURNAROUND SHEET arranged in an exact, evenly spaced 4-columns by 2-rows grid (8 total poses of the EXACT SAME character from the reference image). "
        "Consistent 45-degree top-down isometric game camera angle, identical character height, identical proportions, identical outfit, colors, and weapon across all 8 cells, all feet planted on the exact same horizontal ground plane per row. "
        "Top row (left to right, 4 cells): "
        "Cell 1 = facing straight front/down (South); "
        "Cell 2 = facing front-left 3/4 (South-West); "
        "Cell 3 = facing pure left profile (West); "
        "Cell 4 = facing back-left 3/4 (North-West). "
        "Bottom row (left to right, 4 cells): "
        "Cell 5 = facing straight back/up (North); "
        "Cell 6 = facing back-right 3/4 (North-East); "
        "Cell 7 = facing pure right profile (East); "
        "Cell 8 = facing front-right 3/4 (South-East). "
        f"Character design: {anchor}. "
        "CRITICAL LAYOUT & BACKGROUND RULES: Every single character must stay centered inside its own invisible equal grid cell with wide empty padding between poses, NO overlapping limbs between cells, NO grid border lines, NO numbers, NO text labels, NO ground shadow, NO floor. "
        "Isolated on a completely flat uniform solid bright chroma key green background (#00FF00)."
    )


def build_action_sheet_prompt(
    char: Dict[str, Any],
    direction_id: str,
    action_id: str,
    action_name: str,
    frame_count: int,
    rows: int,
    cols: int,
    custom_motion_desc: str = "",
) -> str:
    style = next((st for st in ART_STYLES if st["id"] == char.get("style_id")), ART_STYLES[0])
    anchor = (char.get("anchor_prompt_en") or (char.get("design") or {}).get("visual_anchor_en") or char.get("name") or "").strip()
    dir_obj = next((d for d in DIRECTIONS_8 if d["id"] == direction_id), DIRECTIONS_8[0])

    all_acts = get_all_actions()
    act_obj = next((a for a in all_acts if a["id"] == action_id), None)

    # Select explicit per-cell biomechanical script matching frame_count!
    pose_guide = ""
    frame_script = ""
    if act_obj:
        pose_guide = act_obj.get("en_pose_guide") or ""
        if frame_count >= 12 and act_obj.get("frame_script_12"):
            frame_script = act_obj["frame_script_12"]
        elif act_obj.get("frame_script_8"):
            frame_script = act_obj["frame_script_8"]

    if custom_motion_desc.strip():
        pose_guide = f"{pose_guide}. Additional director note: {custom_motion_desc.strip()}".strip(". ")

    if not pose_guide:
        pose_guide = f"smooth, physically grounded sequential game animation for {action_name}"

    layout_desc = (
        f"1 single horizontal row of {cols} evenly spaced sequential frames (left to right)"
        if rows == 1
        else f"exact {cols}-columns by {rows}-rows evenly spaced matrix ({frame_count} sequential frames ordered strictly left-to-right, top-to-bottom)"
    )

    script_block = f"EXACT FRAME-BY-FRAME MOTION CHOREOGRAPHY: {frame_script}. " if frame_script else ""

    return (
        f"{style['prompt_en']}. "
        f"GAME CHARACTER ANIMATION SPRITE SHEET of the EXACT SAME character from the reference image, arranged in {layout_desc}. "
        f"FIXED CAMERA & DIRECTION: EVERY SINGLE CELL must keep the exact same 45-degree top-down isometric angle AND face {dir_obj['en']} (NEVER rotate or flip facing direction!). "
        f"ANIMATION LAW ({action_name}): {pose_guide}. "
        f"{script_block}"
        "STRICT ANTI-FLOATING & CONSISTENCY RULES: Keep identical character scale, identical head size, identical outfit/colors across ALL cells; "
        "every single cell MUST have the character's weight grounded firmly on the EXACT SAME horizontal baseline and horizontal cell center (NO floating, NO zooming in/out, NO jumping outside cell padding, keep any weapon slash effects compact within the cell!). "
        f"Character design: {anchor}. "
        "CRITICAL BACKGROUND RULES: Generous empty chroma-green padding inside every invisible equal grid cell, NO overlapping between cells, NO drawn grid lines, NO numbers, NO labels, NO drawn floor shadows, NO floor tiles. "
        "Isolated on a completely flat uniform solid bright chroma key green background (#00FF00)."
    )
