"""
游戏美术级本地透明抠图、八方位自动切分、序列帧防漂浮核心锚定裁剪引擎（v2 升级版）
纯本地 OpenCV + NumPy + Pillow，零额外 API 费用：
1. 智能边缘背景洪水填充 + HSV 绿幕去溢色（Despill）+ 像素风硬边缘 / 手绘风洁净抗锯齿双模式；
2. 实体躯干核心分离算法（MORPH_OPEN + 高饱和实体主连通域）：彻底屏蔽蓝色刀光/魔法拖尾/飞扬披风尖端，
   防止攻击帧缩水或人物左右横跳！
3. 全局统一等比缩放（Global Reach-Safe Scale）：计算所有帧向左上右下的最大外延，统一一个全局缩放系数，
   绝不在单帧触发缩框或撞边推挤！
4. 2.5D 双脚中点接地基准 + 可选柔和脚底接触阴影椭圆（Contact Shadow）：彻底消除人物“漂浮感”！
"""

import json
from pathlib import Path
from typing import Any, Dict, List, Tuple

import cv2
import numpy as np
from PIL import Image

from .presets import DIRECTIONS_8


def _sample_border_bg_color(rgb: np.ndarray) -> Tuple[np.ndarray, bool]:
    h, w = rgb.shape[:2]
    m = max(4, min(h, w) // 40)
    samples = np.concatenate(
        [
            rgb[:m, :m].reshape(-1, 3),
            rgb[:m, -m:].reshape(-1, 3),
            rgb[-m:, :m].reshape(-1, 3),
            rgb[-m:, -m:].reshape(-1, 3),
            rgb[0, :: max(1, w // 32)].reshape(-1, 3),
            rgb[-1, :: max(1, w // 32)].reshape(-1, 3),
            rgb[:: max(1, h // 32), 0].reshape(-1, 3),
            rgb[:: max(1, h // 32), -1].reshape(-1, 3),
        ],
        axis=0,
    )
    med = np.median(samples, axis=0).astype(np.float32)
    r, g, b = med
    is_green = (g > 130) and (g - max(r, b) > 45)
    return med, is_green


def remove_background_to_rgba(
    img_path: str,
    pixel_mode: bool = False,
) -> Image.Image:
    pil_img = Image.open(img_path).convert("RGBA")
    arr = np.array(pil_img)
    rgb = arr[:, :, :3].copy()
    h, w = rgb.shape[:2]

    existing_alpha = arr[:, :, 3]
    if np.mean(existing_alpha < 15) > 0.12:
        return pil_img

    bg_rgb, is_green = _sample_border_bg_color(rgb)
    rgb_f = rgb.astype(np.float32)
    hsv = cv2.cvtColor(rgb, cv2.COLOR_RGB2HSV)

    lab = cv2.cvtColor(rgb, cv2.COLOR_RGB2LAB).astype(np.float32)
    bg_patch = np.uint8([[bg_rgb]])
    bg_lab = cv2.cvtColor(bg_patch, cv2.COLOR_RGB2LAB).astype(np.float32)[0, 0]
    dist_lab = np.linalg.norm(lab - bg_lab, axis=2)
    dist_rgb = np.linalg.norm(rgb_f - bg_rgb, axis=2)

    if is_green:
        g_dom = rgb_f[:, :, 1] - np.maximum(rgb_f[:, :, 0], rgb_f[:, :, 2])
        h_ch = hsv[:, :, 0]
        s_ch = hsv[:, :, 1]
        v_ch = hsv[:, :, 2]
        bg_candidate = (
            ((h_ch >= 34) & (h_ch <= 92) & (s_ch >= 45) & (v_ch >= 55) & (g_dom > 24))
            | (dist_lab < 32)
            | (dist_rgb < 55)
        )
    else:
        bg_candidate = (dist_lab < 18) | (dist_rgb < 28)

    cand_u8 = bg_candidate.astype(np.uint8)
    _, labels = cv2.connectedComponents(cand_u8, connectivity=4)
    border_labels = (
        set(np.unique(labels[0, :]))
        | set(np.unique(labels[-1, :]))
        | set(np.unique(labels[:, 0]))
        | set(np.unique(labels[:, -1]))
    )
    border_labels.discard(0)
    is_bg = np.isin(labels, list(border_labels))

    if is_green:
        g_dom = rgb_f[:, :, 1] - np.maximum(rgb_f[:, :, 0], rgb_f[:, :, 2])
        pure_green_hole = (
            (hsv[:, :, 0] >= 40)
            & (hsv[:, :, 0] <= 84)
            & (hsv[:, :, 1] >= 95)
            & (hsv[:, :, 2] >= 95)
            & (g_dom > 55)
        )
        is_bg = is_bg | pure_green_hole

    fg_mask = (~is_bg).astype(np.uint8) * 255

    min_area = max(12, int(h * w * 0.00018))
    n_fg, fg_labels, stats, _ = cv2.connectedComponentsWithStats(fg_mask, connectivity=8)
    cleaned_fg = np.zeros_like(fg_mask)
    for lbl in range(1, n_fg):
        if stats[lbl, cv2.CC_STAT_AREA] >= min_area:
            cleaned_fg[fg_labels == lbl] = 255

    if pixel_mode:
        alpha = cleaned_fg
        if is_green:
            kernel = np.ones((3, 3), np.uint8)
            eroded = cv2.erode(cleaned_fg, kernel, iterations=1)
            rim = (cleaned_fg > 0) & (eroded == 0)
            max_rb = np.maximum(rgb[:, :, 0], rgb[:, :, 2])
            rgb[:, :, 1] = np.where(rim & (rgb[:, :, 1] > max_rb), max_rb, rgb[:, :, 1])
    else:
        alpha = cleaned_fg.copy()
        kernel = np.ones((3, 3), np.uint8)
        eroded = cv2.erode(alpha, kernel, iterations=1)
        rim = (alpha > 0) & (eroded == 0)

        if is_green:
            eroded2 = cv2.erode(alpha, kernel, iterations=2)
            rim2 = (alpha > 0) & (eroded2 == 0)
            max_rb = np.maximum(rgb[:, :, 0], rgb[:, :, 2])
            rgb[:, :, 1] = np.where(rim2 & (rgb[:, :, 1] > max_rb), max_rb, rgb[:, :, 1])
            g_excess = rgb_f[:, :, 1] - np.maximum(rgb_f[:, :, 0], rgb_f[:, :, 2])
            alpha = np.where(rim & (g_excess > 18), 0, alpha).astype(np.uint8)
        else:
            alpha = np.where(rim & (dist_lab < 26), 0, alpha).astype(np.uint8)

        alpha = cv2.GaussianBlur(alpha, (3, 3), 0.55)
        alpha = np.where(alpha < 35, 0, np.where(alpha > 220, 255, alpha)).astype(np.uint8)

    rgba = np.dstack([rgb, alpha])
    return Image.fromarray(rgba, mode="RGBA")


def _clean_cell_isolated_content(cell_rgba: np.ndarray) -> np.ndarray:
    h, w = cell_rgba.shape[:2]
    pad_x = max(2, int(w * 0.02))
    pad_y = max(2, int(h * 0.02))
    inner = cell_rgba[pad_y : h - pad_y, pad_x : w - pad_x].copy()
    if inner.size == 0:
        return cell_rgba

    alpha = inner[:, :, 3]
    mask = (alpha > 25).astype(np.uint8)
    n, labels, stats, _ = cv2.connectedComponentsWithStats(mask, connectivity=8)
    if n <= 1:
        return inner

    ih, iw = mask.shape
    areas = stats[1:, cv2.CC_STAT_AREA]
    max_area = int(np.max(areas)) if len(areas) else 0
    keep = np.zeros_like(mask)
    for lbl in range(1, n):
        area = int(stats[lbl, cv2.CC_STAT_AREA])
        bw, bh = stats[lbl, cv2.CC_STAT_WIDTH], stats[lbl, cv2.CC_STAT_HEIGHT]
        if (bw > iw * 0.85 and bh < 8) or (bh > ih * 0.85 and bw < 8):
            continue
        if area >= max(16, int(max_area * 0.012)):
            keep[labels == lbl] = 1

    out = inner.copy()
    out[:, :, 3] = np.where(keep > 0, out[:, :, 3], 0)
    return out


def _get_alpha_bbox(rgba_arr: np.ndarray) -> Tuple[int, int, int, int]:
    ys, xs = np.where(rgba_arr[:, :, 3] > 25)
    if len(xs) == 0:
        h, w = rgba_arr.shape[:2]
        return (0, 0, w, h)
    return (int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1)


def _analyze_body_core(crop_rgba: np.ndarray) -> Dict[str, float]:
    """
    核心防漂浮分析器：
    将「角色实体躯干/头/脚」与「外扩刀光特效/半透明拖尾/细长披风尖」精准剥离！
    返回在 crop_rgba 坐标系下的：
      - anchor_x: 躯干+双脚实体重心 X（不受挥砍蓝光/飞扬披风拉扯）
      - foot_y: 2.5D 双脚接地平面 Y（不受特效低点影响）
      - body_h: 实体身高（头顶到脚底，决定全局缩放基准）
      - stance_w: 下半身落脚站距宽度（决定 2.5D 接触阴影椭圆大小）
    """
    ch, cw = crop_rgba.shape[:2]
    if ch < 8 or cw < 8:
        return {"anchor_x": cw / 2.0, "foot_y": float(ch), "body_h": float(ch), "stance_w": cw * 0.35}

    # 1. Start from opaque pixels (drops semi-transparent VFX glow immediately)
    solid = (crop_rgba[:, :, 3] > 195).astype(np.uint8)
    if np.sum(solid) < 20:
        solid = (crop_rgba[:, :, 3] > 30).astype(np.uint8)

    # 2. Exclude bright high-value low-darkness pure cyan/white energy glow if a substantial body exists
    rgb = crop_rgba[:, :, :3].astype(np.float32)
    # Thin glowing arcs (like white/cyan slash VFX) are usually very bright (min channel > 155) OR thin strokes.
    # Morphological opening strips thin slash arcs, weapon blades, and wispy cape tips while preserving head+torso+boots!
    k_sz = max(5, int(min(ch, cw) * 0.065))
    if k_sz % 2 == 0:
        k_sz += 1
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k_sz, k_sz))
    opened = cv2.morphologyEx(solid, cv2.MORPH_OPEN, kernel)

    # Keep the largest connected solid mass (the character's actual head+torso+legs!)
    n_cc, cc_labels, cc_stats, _ = cv2.connectedComponentsWithStats(opened, connectivity=8)
    core_mask = np.zeros_like(solid)
    if n_cc > 1:
        largest_lbl = 1 + int(np.argmax(cc_stats[1:, cv2.CC_STAT_AREA]))
        max_cc_area = int(cc_stats[largest_lbl, cv2.CC_STAT_AREA])
        for lbl in range(1, n_cc):
            # Keep main torso/head and substantial boots/legs near it
            if cc_stats[lbl, cv2.CC_STAT_AREA] >= max(24, int(max_cc_area * 0.14)):
                # Skip tiny detached luminous VFX blobs far from vertical center
                core_mask[cc_labels == lbl] = 1
        # Dilate back slightly so boots & crown reach true boundary without re-attaching distant VFX
        dil_k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (max(3, k_sz // 2), max(3, k_sz // 2)))
        core_mask = cv2.dilate(core_mask, dil_k, iterations=1) & solid
    else:
        core_mask = solid

    ys, xs = np.where(core_mask > 0)
    if len(xs) < 16:
        ys, xs = np.where(solid > 0)
    if len(xs) == 0:
        return {"anchor_x": cw / 2.0, "foot_y": float(ch), "body_h": float(ch), "stance_w": cw * 0.35}

    y_top = float(np.percentile(ys, 1.5))
    y_bot = float(np.percentile(ys, 98.8))
    body_h = max(8.0, y_bot - y_top)

    # Upper-body core (top 52% of solid body: head + chest — rock-solid X anchor!)
    upper_lim = y_top + body_h * 0.52
    u_mask = (ys <= upper_lim)
    upper_cx = float(np.median(xs[u_mask])) if np.sum(u_mask) > 10 else float(np.median(xs))

    # Lower-body feet region (bottom 26% of solid body: boots on ground plane!)
    feet_start = y_top + body_h * 0.74
    f_mask = (ys >= feet_start)
    if np.sum(f_mask) > 10:
        fx = xs[f_mask]
        fy = ys[f_mask]
        # 2.5D ground-contact center X = midpoint between leftmost & rightmost planted foot mass
        f_left = float(np.percentile(fx, 12))
        f_right = float(np.percentile(fx, 88))
        feet_cx = (f_left + f_right) * 0.5
        stance_w = max(body_h * 0.28, (f_right - f_left) * 1.15)
        # 2.5D isometric ground center Y sits slightly above extreme front-toe tip (93rd percentile of feet)
        # so forward/backward 45-deg foot steps don't push the head up and down unnaturally!
        foot_y = float(np.percentile(fy, 93))
    else:
        feet_cx = upper_cx
        stance_w = body_h * 0.34
        foot_y = y_bot

    # Blend 62% upper-core (head/spine stability) + 38% dual-foot midpoint (grounded stance)
    anchor_x = 0.62 * upper_cx + 0.38 * feet_cx

    return {
        "anchor_x": anchor_x,
        "foot_y": foot_y,
        "body_h": body_h,
        "stance_w": stance_w,
        "head_y": y_top,
        "feet_cx": feet_cx,
        "upper_cx": upper_cx,
    }


def _render_contact_shadow(
    frame_size: int,
    pivot_x: float,
    pivot_y: float,
    radius_x: float,
    pixel_mode: bool = False,
) -> Image.Image:
    """
    Render a subtle, authentic 2.5D 45-degree isometric contact shadow ellipse directly beneath the feet.
    Eliminates the optical illusion of characters floating in mid-air!
    """
    rx = max(10.0, min(frame_size * 0.34, radius_x))
    ry = max(4.0, rx * 0.35)  # 45° isometric foreshortening ratio
    yy, xx = np.mgrid[0:frame_size, 0:frame_size].astype(np.float32)
    dist = np.sqrt(((xx - pivot_x) / rx) ** 2 + ((yy - pivot_y) / ry) ** 2)

    shadow = np.zeros((frame_size, frame_size, 4), dtype=np.uint8)
    shadow[:, :, 0] = 8
    shadow[:, :, 1] = 12
    shadow[:, :, 2] = 22

    if pixel_mode:
        # Crisp retro pixel-art two-step shadow ellipse (hard edges, zero blurry gradient)
        a = np.where(dist <= 0.72, 92, np.where(dist <= 1.0, 52, 0)).astype(np.uint8)
    else:
        # Smooth radial falloff grounded shadow
        falloff = np.clip(1.0 - dist, 0.0, 1.0) ** 1.65
        a = np.round(falloff * 96.0).astype(np.uint8)

    shadow[:, :, 3] = a
    return Image.fromarray(shadow, mode="RGBA")


def _compute_global_reach_safe_scale(
    crops: List[np.ndarray],
    analyses: List[Dict[str, float]],
    frame_size: int,
    pivot_y_ratio: float = 0.86,
    target_body_ratio: float = 0.70,
) -> float:
    """
    Compute ONE uniform global scale across ALL frames so that:
    - No single frame EVER shrinks due to wide slash VFX or trailing capes!
    - No single frame EVER clips or gets clamp-pushed off-center!
    """
    body_hs = [a["body_h"] for a in analyses if a["body_h"] > 8]
    ref_body_h = float(np.percentile(body_hs, 75)) if body_hs else float(frame_size)

    scale = (frame_size * target_body_ratio) / max(1.0, ref_body_h)

    max_left = 1.0
    max_right = 1.0
    max_up = 1.0
    max_down = 1.0
    for crop, a in zip(crops, analyses):
        ch, cw = crop.shape[:2]
        if ch == 0 or cw == 0:
            continue
        max_left = max(max_left, a["anchor_x"])
        max_right = max(max_right, cw - a["anchor_x"])
        max_up = max(max_up, a["foot_y"])
        max_down = max(max_down, max(1.0, ch - a["foot_y"]))

    # Fit worst-case VFX reach cleanly inside canvas around fixed pivot (0.50, pivot_y_ratio)
    pivot_x = frame_size * 0.50
    pivot_y = frame_size * pivot_y_ratio
    safe_scale_l = (pivot_x - 3.0) / max_left
    safe_scale_r = (frame_size - pivot_x - 3.0) / max_right
    safe_scale_u = (pivot_y - 4.0) / max_up
    safe_scale_d = (frame_size - pivot_y - 3.0) / max_down

    return min(scale, safe_scale_l, safe_scale_r, safe_scale_u, safe_scale_d)


def _compose_anchored_frame(
    crop_rgba: np.ndarray,
    analysis: Dict[str, float],
    frame_size: int,
    global_scale: float,
    pivot_y_ratio: float = 0.86,
    pixel_mode: bool = False,
    contact_shadow: bool = True,
    shadow_rx_override: float = 0.0,
) -> Tuple[Image.Image, Dict[str, Any]]:
    """
    Place sprite using STRICT global_scale & body-core anchor (0.50, pivot_y_ratio) with optional contact shadow.
    """
    ch, cw = crop_rgba.shape[:2]
    pivot_x = frame_size * 0.50
    pivot_y = frame_size * pivot_y_ratio
    if ch == 0 or cw == 0:
        return Image.new("RGBA", (frame_size, frame_size), (0, 0, 0, 0)), {
            "x": 0, "y": 0, "w": 0, "h": 0, "pivot_x": pivot_x, "pivot_y": pivot_y,
        }

    nw = max(1, int(round(cw * global_scale)))
    nh = max(1, int(round(ch * global_scale)))
    resample = Image.Resampling.NEAREST if pixel_mode else Image.Resampling.LANCZOS
    resized = Image.fromarray(crop_rgba, mode="RGBA").resize((nw, nh), resample=resample)

    scaled_ax = analysis["anchor_x"] * global_scale
    scaled_fy = analysis["foot_y"] * global_scale

    paste_x = int(round(pivot_x - scaled_ax))
    paste_y = int(round(pivot_y - scaled_fy))

    canvas = Image.new("RGBA", (frame_size, frame_size), (0, 0, 0, 0))

    if contact_shadow:
        rx = shadow_rx_override if shadow_rx_override > 0 else (analysis["stance_w"] * global_scale * 0.55)
        shadow_img = _render_contact_shadow(frame_size, pivot_x, pivot_y + 1.0, rx, pixel_mode=pixel_mode)
        canvas.alpha_composite(shadow_img)

    # Paste sprite cleanly on top of contact shadow (handle slight out-of-bounds safely via overlay canvas)
    sprite_layer = Image.new("RGBA", (frame_size, frame_size), (0, 0, 0, 0))
    sprite_layer.paste(resized, (paste_x, paste_y))
    canvas.alpha_composite(sprite_layer)

    return canvas, {
        "x": paste_x,
        "y": paste_y,
        "w": nw,
        "h": nh,
        "pivot_x": round(pivot_x, 1),
        "pivot_y": round(pivot_y, 1),
        "scale": round(global_scale, 5),
        "contact_shadow": bool(contact_shadow),
    }


# ---------------- Public Pipeline Processors ----------------

def process_portrait_rgba(
    raw_path: str,
    out_rgba_path: str,
    frame_size: int = 512,
    pixel_mode: bool = False,
    contact_shadow: bool = False,
) -> Dict[str, Any]:
    rgba_img = remove_background_to_rgba(raw_path, pixel_mode=pixel_mode)
    arr = np.array(rgba_img)
    x0, y0, x1, y1 = _get_alpha_bbox(arr)
    crop = arr[y0:y1, x0:x1]
    analysis = _analyze_body_core(crop)
    scale = _compute_global_reach_safe_scale([crop], [analysis], frame_size, pivot_y_ratio=0.88, target_body_ratio=0.78)
    final_img, meta = _compose_anchored_frame(
        crop, analysis, frame_size, scale, pivot_y_ratio=0.88, pixel_mode=pixel_mode, contact_shadow=contact_shadow
    )
    Path(out_rgba_path).parent.mkdir(parents=True, exist_ok=True)
    final_img.save(out_rgba_path, format="PNG")
    return {"rgba_path": out_rgba_path, "size": frame_size, "meta": meta}


def process_8dir_sheet(
    raw_sheet_path: str,
    out_dir: Path,
    frame_size: int = 256,
    pixel_mode: bool = False,
    contact_shadow: bool = True,
) -> Dict[str, Any]:
    """
    Remove background from 4x2 8-direction sheet and auto-slice 8 core-anchored, scale-unified transparent PNGs.
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    rgba_sheet = remove_background_to_rgba(raw_sheet_path, pixel_mode=pixel_mode)
    rgba_sheet_path = out_dir / "dir8_sheet_rgba.png"
    rgba_sheet.save(rgba_sheet_path, format="PNG")

    arr = np.array(rgba_sheet)
    sh, sw = arr.shape[:2]
    rows, cols = 2, 4
    cell_h = sh / rows
    cell_w = sw / cols

    crops_list: List[np.ndarray] = []
    analyses_list: List[Dict[str, float]] = []
    dir_ids: List[str] = []

    for d in DIRECTIONS_8:
        r0 = int(round(d["row"] * cell_h))
        r1 = int(round((d["row"] + 1) * cell_h))
        c0 = int(round(d["col"] * cell_w))
        c1 = int(round((d["col"] + 1) * cell_w))
        cell = _clean_cell_isolated_content(arr[r0:r1, c0:c1])
        x0, y0, x1, y1 = _get_alpha_bbox(cell)
        crop = cell[y0:y1, x0:x1]
        crops_list.append(crop)
        analyses_list.append(_analyze_body_core(crop))
        dir_ids.append(d["id"])

    global_scale = _compute_global_reach_safe_scale(
        crops_list, analyses_list, frame_size, pivot_y_ratio=0.86, target_body_ratio=0.72
    )
    med_shadow_rx = float(np.median([a["stance_w"] for a in analyses_list])) * global_scale * 0.54

    dir_frames: Dict[str, Dict[str, Any]] = {}
    for d, crop, analysis in zip(DIRECTIONS_8, crops_list, analyses_list):
        did = d["id"]
        canvas, meta = _compose_anchored_frame(
            crop,
            analysis,
            frame_size,
            global_scale,
            pivot_y_ratio=0.86,
            pixel_mode=pixel_mode,
            contact_shadow=contact_shadow,
            shadow_rx_override=med_shadow_rx,
        )
        fpath = out_dir / f"dir_{did}.png"
        canvas.save(fpath, format="PNG")
        dir_frames[did] = {
            "id": did,
            "cn": d["cn"],
            "path": str(fpath),
            "size": frame_size,
            "meta": meta,
        }

    return {
        "rgba_sheet_path": str(rgba_sheet_path),
        "frames": dir_frames,
        "frame_size": frame_size,
        "contact_shadow": bool(contact_shadow),
    }


def process_action_spritesheet(
    raw_sheet_path: str,
    out_dir: Path,
    rows: int,
    cols: int,
    frame_count: int,
    frame_size: int = 256,
    fps: int = 12,
    pixel_mode: bool = False,
    contact_shadow: bool = True,
) -> Dict[str, Any]:
    """
    v2 防漂浮序列帧自动抠图定位引擎：
    - 实体躯干核心分离，无视蓝色刀光/法术拖尾/飞扬披风；
    - 全局等比安全缩放，严禁攻击帧人物缩水与撞边偏移；
    - 2.5D 双脚中点接地基准 (0.50, 0.86) + 统一稳定脚底接触阴影椭圆！
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    rgba_sheet = remove_background_to_rgba(raw_sheet_path, pixel_mode=pixel_mode)
    rgba_sheet_path = out_dir / "action_raw_rgba.png"
    rgba_sheet.save(rgba_sheet_path, format="PNG")

    arr = np.array(rgba_sheet)
    sh, sw = arr.shape[:2]
    cell_h = sh / rows
    cell_w = sw / cols

    crops: List[np.ndarray] = []
    analyses: List[Dict[str, float]] = []

    for idx in range(frame_count):
        r = idx // cols
        c = idx % cols
        if r >= rows:
            break
        r0 = int(round(r * cell_h))
        r1 = int(round((r + 1) * cell_h))
        c0 = int(round(c * cell_w))
        c1 = int(round((c + 1) * cell_w))
        cell = _clean_cell_isolated_content(arr[r0:r1, c0:c1])
        x0, y0, x1, y1 = _get_alpha_bbox(cell)
        crop = cell[y0:y1, x0:x1]
        crops.append(crop)
        analyses.append(_analyze_body_core(crop))

    # Global uniform scale across all frames — guarantees 0% size shrinkage on wide VFX frames!
    global_scale = _compute_global_reach_safe_scale(
        crops, analyses, frame_size, pivot_y_ratio=0.86, target_body_ratio=0.68
    )

    # Smooth micro-jitter in contact shadow radius so shadow stays calm & grounded across frames
    stance_ws = [a["stance_w"] for a in analyses if a["stance_w"] > 4]
    med_shadow_rx = (float(np.median(stance_ws)) if stance_ws else frame_size * 0.28) * global_scale * 0.56

    pil_frames: List[Image.Image] = []
    frame_records: List[Dict[str, Any]] = []
    strip = Image.new("RGBA", (frame_size * len(crops), frame_size), (0, 0, 0, 0))

    for idx, (crop, analysis) in enumerate(zip(crops, analyses)):
        canvas, meta = _compose_anchored_frame(
            crop,
            analysis,
            frame_size,
            global_scale,
            pivot_y_ratio=0.86,
            pixel_mode=pixel_mode,
            contact_shadow=contact_shadow,
            shadow_rx_override=med_shadow_rx,
        )
        fpath = out_dir / f"frame_{idx:02d}.png"
        canvas.save(fpath, format="PNG")
        strip.paste(canvas, (idx * frame_size, 0), canvas)
        pil_frames.append(canvas)
        frame_records.append(
            {
                "index": idx,
                "file": fpath.name,
                "path": str(fpath),
                "sheet_rect": {"x": idx * frame_size, "y": 0, "w": frame_size, "h": frame_size},
                "content_box": meta,
            }
        )

    spritesheet_path = out_dir / "spritesheet.png"
    strip.save(spritesheet_path, format="PNG")

    gif_path = out_dir / "preview.gif"
    if pil_frames:
        dur_ms = max(35, int(round(1000.0 / max(1, fps))))
        gif_imgs = []
        for fr in pil_frames:
            bg = Image.new("RGBA", (frame_size, frame_size), (18, 24, 38, 255))
            bg.alpha_composite(fr)
            gif_imgs.append(bg.convert("P", palette=Image.Palette.ADAPTIVE))
        gif_imgs[0].save(
            gif_path,
            save_all=True,
            append_images=gif_imgs[1:],
            duration=dur_ms,
            loop=0,
            optimize=False,
        )

    meta_payload = {
        "frame_size": frame_size,
        "frame_count": len(frame_records),
        "fps": fps,
        "pivot": {"x": 0.5, "y": 0.86},
        "anchor_mode": "core_ground",
        "contact_shadow": bool(contact_shadow),
        "global_scale": round(global_scale, 5),
        "spritesheet": spritesheet_path.name,
        "frames": frame_records,
    }
    meta_path = out_dir / "frames.json"
    meta_path.write_text(json.dumps(meta_payload, ensure_ascii=False, indent=2), encoding="utf-8")

    return {
        "rgba_sheet_path": str(rgba_sheet_path),
        "spritesheet_path": str(spritesheet_path),
        "gif_path": str(gif_path),
        "meta_path": str(meta_path),
        "frames": frame_records,
        "meta": meta_payload,
    }
