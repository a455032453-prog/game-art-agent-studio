"""
开源 CC0 游戏音效库集成（直接并入 Wyzowl SFX Kit 320 个 48kHz 24-bit CC0 无损 WAV 音效）
零费用、可商用、按游戏动作（攻击/挥砍/施法/受击/阵亡/脚步/UI）智能分类检索。
"""

from pathlib import Path
from typing import Any, Dict, List

from .database import get_settings

GAME_SFX_CATEGORY_MAP = {
    "whooshes": {"cn": "挥砍 / 闪避 / 疾风", "actions": ["attack", "run"]},
    "reverse-whooshes": {"cn": "蓄力 / 聚能吸气", "actions": ["cast", "attack"]},
    "impacts": {"cn": "击中 / 物理碰撞 / 受击", "actions": ["attack", "hit"]},
    "booms-and-bass": {"cn": "重击 / BOSS 震地 / 阵亡", "actions": ["cast", "death", "hit"]},
    "cinematic-hits": {"cn": "暴击 / 必杀大招", "actions": ["attack", "cast", "death"]},
    "shimmers": {"cn": "魔法闪烁 / 治疗 / 增益", "actions": ["cast", "idle"]},
    "appear-and-vanish": {"cn": "瞬移 / 召唤 / 现身消失", "actions": ["cast", "idle"]},
    "foley": {"cn": "脚步 / 装备摩擦 / 环境写实", "actions": ["walk", "run", "idle"]},
    "mechanical": {"cn": "机甲 / 机关 / 武器上膛", "actions": ["walk", "attack", "idle"]},
    "pops": {"cn": "Q版轻击 / 弹跳 / 气泡", "actions": ["hit", "walk"]},
    "digital": {"cn": "赛博 / 激光 / 科幻技能", "actions": ["cast", "attack"]},
    "interface": {"cn": "游戏 UI 点击 / 确认", "actions": ["idle"]},
}


def scan_open_source_sfx(query: str = "", action_filter: str = "all", limit: int = 60) -> Dict[str, Any]:
    sfx_root = Path(get_settings().get("sfx_kit_dir") or "")
    if not sfx_root.exists():
        return {
            "available": False,
            "root": str(sfx_root),
            "total": 0,
            "items": [],
            "categories": [],
        }

    q = (query or "").strip().lower()
    all_wavs = sorted(sfx_root.rglob("*.wav"))
    items: List[Dict[str, Any]] = []
    cat_counts: Dict[str, int] = {}

    for p in all_wavs:
        cat = p.parent.name
        cat_meta = GAME_SFX_CATEGORY_MAP.get(cat, {"cn": cat, "actions": []})
        cat_counts[cat] = cat_counts.get(cat, 0) + 1

        if action_filter and action_filter != "all":
            if action_filter != cat and action_filter not in cat_meta["actions"]:
                continue
        if q:
            hay = f"{p.stem} {cat} {cat_meta['cn']}".lower()
            if q not in hay:
                continue

        items.append(
            {
                "name": p.stem,
                "category": cat,
                "category_cn": cat_meta["cn"],
                "actions": cat_meta["actions"],
                "path": str(p),
                "size_kb": round(p.stat().st_size / 1024.0, 1),
                "license": "CC0 开源可商用",
            }
        )

    cats = [
        {
            "id": cid,
            "cn": GAME_SFX_CATEGORY_MAP.get(cid, {}).get("cn", cid),
            "count": cnt,
        }
        for cid, cnt in sorted(cat_counts.items(), key=lambda x: (0 if x[0] in GAME_SFX_CATEGORY_MAP else 1, -x[1]))
    ]
    return {
        "available": True,
        "root": str(sfx_root),
        "total": len(all_wavs),
        "matched": len(items),
        "items": items[:limit],
        "categories": cats,
    }
