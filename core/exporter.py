"""
游戏引擎标准资产包导出器 + 本次工作流总消费账单汇总报告（JSON + Markdown）
"""

import json
import re
import shutil
from datetime import datetime
from pathlib import Path
from typing import Any, Dict

from .config import EXPORTS_DIR
from .database import (
    get_character,
    get_cost_summary,
    get_settings,
    list_action_sheets,
    list_audio_assets,
)


def _safe_name(name: str) -> str:
    s = re.sub(r'[<>:"/\\|?*\r\n]+', "", (name or "character").strip())
    return s[:36] or "character"


def export_character_package(char_id: int) -> Dict[str, Any]:
    char = get_character(char_id)
    if not char:
        raise ValueError("角色不存在")

    actions = list_action_sheets(char_id)
    audios = list_audio_assets(char_id)
    cost_sum = get_cost_summary(char_id)
    unit = get_settings().get("last_balance_unit") or "算力"

    folder_name = f"{datetime.now().strftime('%m%d_%H%M')}-{_safe_name(char['name'])}"
    root = EXPORTS_DIR / folder_name
    (root / "01_concept").mkdir(parents=True, exist_ok=True)
    (root / "02_directions_8").mkdir(parents=True, exist_ok=True)
    (root / "03_animations").mkdir(parents=True, exist_ok=True)
    (root / "04_audio").mkdir(parents=True, exist_ok=True)

    exported_files = []

    def _copy_if_exists(src: str, dst: Path):
        if src and Path(src).exists():
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
            exported_files.append(str(dst.relative_to(root)))

    # 1. Concept Portrait
    _copy_if_exists(char.get("concept_rgba_path", ""), root / "01_concept" / "portrait_45deg_transparent.png")
    _copy_if_exists(char.get("concept_raw_path", ""), root / "01_concept" / "portrait_45deg_raw.png")

    # 2. 8 Directions
    _copy_if_exists(char.get("dir8_sheet_rgba_path", ""), root / "02_directions_8" / "dir8_sheet_transparent.png")
    for did, info in (char.get("dir8_frames") or {}).items():
        if isinstance(info, dict) and info.get("path"):
            _copy_if_exists(info["path"], root / "02_directions_8" / f"dir_{did}.png")

    # 3. Action Sprite Sheets & Frames
    for act in actions:
        sub = root / "03_animations" / f"{act['action_id']}_{act['direction_id']}"
        sub.mkdir(parents=True, exist_ok=True)
        _copy_if_exists(act.get("spritesheet_path", ""), sub / "spritesheet.png")
        _copy_if_exists(act.get("gif_path", ""), sub / "preview.gif")
        _copy_if_exists(act.get("rgba_sheet_path", ""), sub / "raw_rgba_sheet.png")
        for fr in act.get("frames") or []:
            if isinstance(fr, dict) and fr.get("path"):
                _copy_if_exists(fr["path"], sub / "frames" / (fr.get("file") or Path(fr["path"]).name))
        (sub / "frames.json").write_text(json.dumps(act.get("meta") or {}, ensure_ascii=False, indent=2), encoding="utf-8")

    # 4. Audio (AI Voices + Open-Source CC0 SFX)
    for idx, au in enumerate(audios, start=1):
        src_p = Path(au.get("file_path") or "")
        if src_p.exists():
            ext = src_p.suffix or ".mp3"
            _copy_if_exists(str(src_p), root / "04_audio" / f"{idx:02d}_{au['kind']}_{_safe_name(au['label'])}{ext}")

    # 5. Character Bible JSON
    (root / "character_bible.json").write_text(
        json.dumps(
            {
                "name": char["name"],
                "entity_type": char["entity_type"],
                "style_id": char["style_id"],
                "frame_size": char["frame_size"],
                "design": char["design"],
                "anchor_prompt_en": char["anchor_prompt_en"],
                "actions_count": len(actions),
                "audio_count": len(audios),
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    # 6. Workflow Cost Summary Receipt (JSON + Markdown)
    (root / "cost_receipt.json").write_text(json.dumps(cost_sum, ensure_ascii=False, indent=2), encoding="utf-8")
    md_lines = [
        f"# 角色资产消费汇总账单 — {char['name']}",
        f"- 导出时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        f"- **本角色全流程总消费**：**{cost_sum['total_cost']:.4f} {unit}**（共 {cost_sum['call_count']} 次大模型调用）",
        f"- 分项明细：对话文本 `{cost_sum['by_category'].get('chat', 0):.4f}` ｜ 生图 `{cost_sum['by_category'].get('image', 0):.4f}` ｜ 音频 `{cost_sum['by_category'].get('audio', 0):.4f}`（开源 CC0 音效免费）",
        "",
        "## 按模型消费统计",
        "| 模型名称 | 类型 | 调用次数 | Tokens | 消费金额 |",
        "| :--- | :--- | :---: | :---: | :---: |",
    ]
    for bm in cost_sum["by_model"]:
        md_lines.append(f"| `{bm['model']}` | {bm['category']} | {bm['calls']} | {bm['tokens']} | {bm['cost']:.4f} {unit} |")
    md_lines.extend(["", "## 每次调用明细", "| 时间 | 工序 | 模型 | 消费 | 来源 |", "| :--- | :--- | :--- | :---: | :--- |"])
    for it in cost_sum["recent_items"]:
        md_lines.append(f"| {it['created_at']} | {it['workflow_step']} | `{it['model_name']}` | {it['cost']:.4f} {unit} | {it['cost_source']} |")

    (root / "本次工作流消费汇总.md").write_text("\n".join(md_lines), encoding="utf-8")

    return {
        "export_dir": str(root),
        "file_count": len(exported_files),
        "cost_summary": cost_sum,
    }
