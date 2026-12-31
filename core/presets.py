"""
游戏角色/怪物美术预设库（v2 升级版）：
- 游戏类型预设（用于开头「游戏立项与批量规划」一键生成世界观与全角色清单）
- 5 大画风预设（含像素风硬边缘与手绘风柔边缘差异化去背策略）
- 标准 2.5D 俯视 45° 八方位定义（4列×2行整图排版）
- 标准游戏动作预设：升级至 8 帧（4×2 对称循环）与 12 帧（4×3 高密丝滑）并内置逐格生物力学运动规律剧本！
"""

GAME_TYPE_PRESETS = [
    {"id": "dark_arpg", "name": "暗黑刷宝 ARPG", "default_style": "dark_realistic", "hint": "地牢探险、装备构筑、爽快技能割草与精英BOSS战"},
    {"id": "guofeng_roguelike", "name": "国风仙侠肉鸽", "default_style": "guofeng", "hint": "御剑修仙、灵兽妖魔、五行法宝与秘境闯关"},
    {"id": "q_tower_rpg", "name": "Q版萌系 RPG / 塔防", "default_style": "q_cartoon", "hint": "轻松奇幻冒险、职业小队协作、可爱怪物军团与领主挑战"},
    {"id": "pixel_dungeon", "name": "复古像素地牢冒险", "default_style": "pixel", "hint": "经典像素风动作冒险、机关地城、高辨识度角色与像素魔物"},
    {"id": "anime_srpg", "name": "日系二次元战棋 / ARPG", "default_style": "anime", "hint": "异世界羁绊小队、华丽职业技能、城邦NPC与魔族军团"},
    {"id": "survival_craft", "name": "俯视角生存建造", "default_style": "q_cartoon", "hint": "荒野探索、营地建设、采集交易NPC与夜间袭击魔物"},
]

DEFAULT_MONSTER_TYPES = [
    {"type_name": "普通小怪", "count": 2},
    {"type_name": "精英怪", "count": 1},
    {"type_name": "关底BOSS", "count": 1},
]

ART_STYLES = [
    {
        "id": "q_cartoon",
        "name": "Q版卡通 2.5D",
        "desc": "2~3头身萌系比例、明快配色、清晰轮廓线，适配休闲/RPG/肉鸽游戏",
        "prompt_en": (
            "2.5D isometric top-down 45-degree game character sprite, cute chibi Q-version proportions (2.5 heads tall), "
            "vibrant cel-shaded hand-painted cartoon game art, crisp dark outlines, clean readable silhouette, stylized RPG asset"
        ),
        "pixel_mode": False,
    },
    {
        "id": "dark_realistic",
        "name": "暗黑写实 / 史诗魔幻",
        "desc": "类似暗黑/传奇/魔幻 ARPG 质感，厚涂金属皮革材质、强明暗立体感",
        "prompt_en": (
            "2.5D isometric top-down 45-degree dark fantasy ARPG game character sprite, semi-realistic hand-painted concept art, "
            "detailed armor and weathered textures, dramatic directional studio lighting, Diablo-inspired clean silhouette"
        ),
        "pixel_mode": False,
    },
    {
        "id": "guofeng",
        "name": "国风仙侠 / 东方幻想",
        "desc": "东方服饰纹样、飘逸衣袂、青绿金红国潮配色，适配仙侠/回合制手游",
        "prompt_en": (
            "2.5D isometric top-down 45-degree Chinese Xianxia fantasy game character sprite, ornate Eastern robes and jade accessories, "
            "refined digital painting, crisp silhouette, high-craft mobile MMORPG game art style"
        ),
        "pixel_mode": False,
    },
    {
        "id": "pixel",
        "name": "像素复古 Pixel Art",
        "desc": "清晰像素颗粒、硬边缘无抗锯齿、高对比色板，自动启用硬边缘无毛边去背",
        "prompt_en": (
            "2.5D isometric top-down 45-degree 32-bit retro pixel art game sprite, crisp pixel clusters, sharp hard pixel edges, "
            "no anti-aliasing, limited cohesive color palette, classic indie RPG sprite sheet quality"
        ),
        "pixel_mode": True,
    },
    {
        "id": "anime",
        "name": "日系二次元 / 赛璐璐",
        "desc": "精致日系立绘质感、清爽高饱和赛璐璐上色、流畅发丝与武器造型",
        "prompt_en": (
            "2.5D isometric top-down 45-degree Japanese anime JRPG game character sprite, crisp cel shading, expressive costume design, "
            "clean line art, bright polished mobile game character asset"
        ),
        "pixel_mode": False,
    },
]

IMAGE_MODELS = [
    {"id": "tt-image-2.6", "name": "tt-image-2.6（推荐·综合最强）", "desc": "细节与多图一致性极佳，按次计费约 0.0185 算力"},
    {"id": "tt-image-2.5", "name": "tt-image-2.5（高性价比）", "desc": "出图快、支持多图参考融合，成本更低"},
    {"id": "banana-3", "name": "banana-3（纳米香蕉3·超高清）", "desc": "支持多图参考与高密12帧清晰细节"},
    {"id": "doubao-seedream-5-5-261028", "name": "doubao-seedream-5-5-261028（即梦5.5）", "desc": "画面质感与中文语义理解出色"},
]

AUDIO_MODELS = [
    {"id": "doubao-seed-tts-3.0", "name": "doubao-seed-tts-3.0（豆包3.0角色配音·推荐）", "kind": "tts"},
    {"id": "doubao-tts-2.0", "name": "doubao-tts-2.0（豆包2.0轻量配音）", "kind": "tts"},
    {"id": "speech-2.8", "name": "speech-2.8（MiniMax海螺2.8配音）", "kind": "tts"},
    {"id": "music-2.5+", "name": "music-2.5+（AI动作音效/氛围BGM）", "kind": "sfx"},
]

FRAME_SIZES = [128, 256, 512]

# Grid layout mapping for 4 / 6 / 8 / 12 frames (all aspect ratios universally accepted by all 4 image models!)
FRAME_GRID_SPECS = {
    4: {"rows": 1, "cols": 4, "aspect": "16:9", "label": "4 帧 (1×4 轻量)"},
    6: {"rows": 2, "cols": 3, "aspect": "4:3", "label": "6 帧 (2×3 精简)"},
    8: {"rows": 2, "cols": 4, "aspect": "16:9", "label": "8 帧 (4×2 推荐·对称流畅)"},
    12: {"rows": 3, "cols": 4, "aspect": "4:3", "label": "12 帧 (4×3 高密·超丝滑)"},
}

# Standard 8 directions laid out in a clean 4 columns x 2 rows grid
DIRECTIONS_8 = [
    {"id": "S",  "row": 0, "col": 0, "cn": "正下 (南)",  "en": "front-facing directly toward viewer (South, 0 deg)"},
    {"id": "SW", "row": 0, "col": 1, "cn": "左下 (西南)", "en": "front-left 3/4 view facing bottom-left (South-West, 45 deg)"},
    {"id": "W",  "row": 0, "col": 2, "cn": "正左 (西)",  "en": "left side profile facing directly left (West, 90 deg)"},
    {"id": "NW", "row": 0, "col": 3, "cn": "左上 (西北)", "en": "back-left 3/4 view facing top-left (North-West, 135 deg)"},
    {"id": "N",  "row": 1, "col": 0, "cn": "正上 (北)",  "en": "rear view facing directly away from viewer (North, 180 deg)"},
    {"id": "NE", "row": 1, "col": 1, "cn": "右上 (东北)", "en": "back-right 3/4 view facing top-right (North-East, 225 deg)"},
    {"id": "E",  "row": 1, "col": 2, "cn": "正右 (东)",  "en": "right side profile facing directly right (East, 270 deg)"},
    {"id": "SE", "row": 1, "col": 3, "cn": "右下 (东南)", "en": "front-right 3/4 view facing bottom-right (South-East, 315 deg)"},
]

# Built-in actions with explicit per-cell biomechanical motion choreography (8-frame & 12-frame!)
ACTION_PRESETS = [
    {
        "id": "idle",
        "name": "待机 (Idle)",
        "is_builtin": True,
        "default_frames": 8,
        "default_fps": 10,
        "motion_desc_cn": "原地平稳呼吸起伏、重心微沉与回升、披风与武器轻摆，双脚牢牢踩在地面同一位置",
        "en_pose_guide": "smooth grounded breathing idle loop: feet firmly planted on the exact same ground spot in every cell, gentle torso inhale/exhale wave and secondary cape/hair sway",
        "frame_script_8": (
            "Cell 1: neutral balanced stance, feet planted firmly; "
            "Cell 2: beginning inhale, chest expands slightly, shoulders lift subtly; "
            "Cell 3: peak inhale, torso slightly taller, cape drifts gently outward; "
            "Cell 4: holding breath softly, hair/weapon settles at apex; "
            "Cell 5: beginning exhale, knees soften slightly, shoulders relax down; "
            "Cell 6: deep relaxed exhale, slight downward squash on torso, cape swings back; "
            "Cell 7: rebounding smoothly upward toward neutral posture; "
            "Cell 8: returning cleanly to neutral stance seamlessly looping back into Cell 1"
        ),
        "frame_script_12": (
            "Cells 1-4: gradual smooth inhale rising from neutral stance to chest apex with subtle weapon/cape drift; "
            "Cells 5-6: soft hold and secondary follow-through on hair and cloak; "
            "Cells 7-10: gradual smooth exhale relaxing knees slightly down to low weight settle; "
            "Cells 11-12: gentle recovery rising seamlessly back to Cell 1 neutral stance, feet planted immobile throughout"
        ),
        "sfx_tags": ["foley", "appear-and-vanish", "mechanical"],
    },
    {
        "id": "walk",
        "name": "行走 (Walk)",
        "is_builtin": True,
        "default_frames": 8,
        "default_fps": 12,
        "motion_desc_cn": "完整对称双步循环（左脚迈出→承重下沉→右脚交错→高点→右脚迈出→承重下沉→左脚交错→回位），严禁单脚重复",
        "en_pose_guide": "strictly symmetrical full TWO-STEP walk cycle in place (LEFT step in first half, RIGHT step in second half) following classic 2D animation contact-down-passing-up mechanics",
        "frame_script_8": (
            "CRITICAL SYMMETRICAL 2-STEP GAIT (DO NOT REPEAT ONE LEG): "
            "Cell 1 (Left Contact): LEFT foot extended forward touching ground, RIGHT leg stretched back, RIGHT arm forward; "
            "Cell 2 (Left Down): body weight drops onto bent LEFT knee (lowest torso height), RIGHT foot lifts behind; "
            "Cell 3 (Left Passing): LEFT leg straight supporting weight, RIGHT knee swings forward passing LEFT leg, arms near torso; "
            "Cell 4 (Left Up/High): RIGHT leg extends forward reaching for step, LEFT toe pushes off behind (highest torso height); "
            "Cell 5 (Right Contact - exact opposite of Cell 1): RIGHT foot extended forward touching ground, LEFT leg stretched back, LEFT arm forward; "
            "Cell 6 (Right Down): body weight drops onto bent RIGHT knee, LEFT foot lifts behind; "
            "Cell 7 (Right Passing): RIGHT leg straight supporting weight, LEFT knee swings forward passing RIGHT leg; "
            "Cell 8 (Right Up/High): LEFT leg reaches forward, RIGHT toe pushes off behind, looping seamlessly to Cell 1"
        ),
        "frame_script_12": (
            "STRICT SYMMETRICAL 12-FRAME WALK (6 frames LEFT stride + 6 frames RIGHT stride): "
            "Cell 1: Left heel contact forward, right arm forward; Cell 2: Left weight transfer squash; Cell 3: Left mid-stance low; "
            "Cell 4: Right leg passing forward; Cell 5: High push-off from left toe; Cell 6: Right leg reaching forward; "
            "Cell 7: Right heel contact forward, left arm forward (mirror of Cell 1); Cell 8: Right weight transfer squash; Cell 9: Right mid-stance low; "
            "Cell 10: Left leg passing forward; Cell 11: High push-off from right toe; Cell 12: Left leg reaching forward seamlessly into Cell 1"
        ),
        "sfx_tags": ["foley", "everyday-props", "mechanical"],
    },
    {
        "id": "run",
        "name": "奔跑 (Run)",
        "is_builtin": True,
        "default_frames": 8,
        "default_fps": 14,
        "motion_desc_cn": "前倾疾跑完整双步循环：左脚蹬地腾跃→右脚落地缓冲→右脚蹬地腾跃→左脚落地，披风向后飘扬",
        "en_pose_guide": "energetic forward-leaning symmetrical TWO-STEP sprint cycle in place with clear pumping arms, bent knees, and trailing cape",
        "frame_script_8": (
            "SYMMETRICAL SPRINT CYCLE: "
            "Cell 1: LEFT foot lands forward absorbing impact, torso leaned forward, RIGHT arm pumped high forward; "
            "Cell 2: LEFT leg compresses low under weight, RIGHT knee driving forward; "
            "Cell 3: LEFT leg pushes explosively backward, body springs slightly up, RIGHT knee lifted high; "
            "Cell 4: peak forward drive transitioning weight toward RIGHT leg; "
            "Cell 5: RIGHT foot lands forward absorbing impact, LEFT arm pumped high forward (mirror of Cell 1); "
            "Cell 6: RIGHT leg compresses low under weight, LEFT knee driving forward; "
            "Cell 7: RIGHT leg pushes explosively backward, LEFT knee lifted high; "
            "Cell 8: peak forward drive transitioning cleanly back into Cell 1"
        ),
        "frame_script_12": (
            "12-FRAME SYMMETRICAL SPRINT: Cells 1-6 execute full LEFT foot landing -> compression -> explosive push-off -> airborne transition; "
            "Cells 7-12 execute exact mirrored RIGHT foot landing -> compression -> explosive push-off -> seamless transition back to Cell 1, cape streaming back"
        ),
        "sfx_tags": ["whooshes", "foley", "impacts"],
    },
    {
        "id": "attack",
        "name": "普通攻击 (Attack)",
        "is_builtin": True,
        "default_frames": 8,
        "default_fps": 14,
        "motion_desc_cn": "起手蓄力→拧腰发力→高速挥砍斩击弧光→命中顿帧→惯性收势→稳步回正（双脚牢牢抓地防漂移）",
        "en_pose_guide": "grounded crisp melee combat strike with clear anticipation, rapid smear arc, peak impact extension, follow-through, and balanced recovery, keeping feet anchored on ground",
        "frame_script_8": (
            "BIOMECHANICAL ATTACK SEQUENCE (FEET PLANTED ON GROUND, KEEP BODY CORE CENTERED): "
            "Cell 1: compact ready combat stance; "
            "Cell 2: anticipation wind-up, torso twists back, weapon/fist pulled back loading power; "
            "Cell 3: peak wind-up coil, front knee bent firmly on ground ready to explode; "
            "Cell 4: explosive launch, torso whips forward initiating strike motion; "
            "Cell 5: full extension strike apex with crisp compact energy slash arc right in front of character; "
            "Cell 6: impact follow-through, slash fading, cape trailing forward momentum; "
            "Cell 7: decelerating recoil, pulling weapon/arm back toward body center; "
            "Cell 8: smooth recovery settling back into Cell 1 combat stance"
        ),
        "frame_script_12": (
            "12-FRAME CINEMATIC ATTACK: Cells 1-3 smooth anticipation coil and weight load; "
            "Cells 4-5 rapid acceleration launch; Cells 6-7 peak strike extension with crisp slash arc and impact hold; "
            "Cells 8-9 heavy follow-through dissipation; Cells 10-12 balanced retraction back to Cell 1 ready stance, feet firmly grounded"
        ),
        "sfx_tags": ["whooshes", "impacts", "cinematic-hits"],
    },
    {
        "id": "cast",
        "name": "释放技能 (Cast / Skill)",
        "is_builtin": True,
        "default_frames": 8,
        "default_fps": 12,
        "motion_desc_cn": "聚能蓄力→双臂/武器能量亮起→前推爆发释放→余波消散回位，重心稳扎地面",
        "en_pose_guide": "grounded skill casting sequence: gathering energy -> glowing charge apex -> unleashing burst forward -> smooth stance recovery",
        "frame_script_8": (
            "Cell 1: ready stance initiating cast; "
            "Cell 2: knees bend slightly, arms draw inward gathering glowing energy; "
            "Cell 3: energy aura intensifies around hands/weapon, cape lifts from power; "
            "Cell 4: charge apex, bright compact energy core before release; "
            "Cell 5: decisive forward thrust unleashing spell burst outward; "
            "Cell 6: spell burst peak with glowing ring/sparks fading outward; "
            "Cell 7: arms lower as magic glow subsides, cape falls back naturally; "
            "Cell 8: calm recovery back to Cell 1 neutral stance"
        ),
        "frame_script_12": (
            "Cells 1-4 progressive energy gathering and charging glow; Cells 5-6 apex tension lift; "
            "Cells 7-8 explosive forward spell release; Cells 9-12 energy dissipation and smooth return to grounded idle stance"
        ),
        "sfx_tags": ["shimmers", "booms-and-bass", "appear-and-vanish", "digital"],
    },
    {
        "id": "hit",
        "name": "受击硬直 (Hit / Hurt)",
        "is_builtin": True,
        "default_frames": 6,
        "default_fps": 12,
        "motion_desc_cn": "受击瞬间后仰硬直→重心踉跄稳住→快速重新架起防御",
        "en_pose_guide": "clear grounded damage recoil sequence: impact flinch leaning back -> foot bracing to catch balance -> quick recovery to guard",
        "frame_script_8": (
            "Cell 1: alert guard stance; Cell 2: sudden impact flinch snapping head/torso back; "
            "Cell 3: maximum backward recoil, arms flung slightly out while feet stay planted; "
            "Cell 4: weight caught on bent back leg bracing firmly; "
            "Cell 5: pushing forward regaining balance; Cell 6: torso upright stabilizing; "
            "Cell 7: raising guard back up; Cell 8: steady combat stance"
        ),
        "frame_script_12": (
            "Cells 1-3 sharp impact recoil; Cells 4-6 grounded stagger and weight catch; "
            "Cells 7-12 steady recovery back into combat guard"
        ),
        "sfx_tags": ["impacts", "booms-and-bass", "pops"],
    },
    {
        "id": "death",
        "name": "阵亡倒地 (Death)",
        "is_builtin": True,
        "default_frames": 8,
        "default_fps": 10,
        "motion_desc_cn": "致命重创踉跄→单膝跪地→武器脱手→身体重重倒平在地面并静止（绝不悬空）",
        "en_pose_guide": "dramatic grounded defeat sequence collapsing onto the ground plane and resting motionless flat on the floor in the final frames",
        "frame_script_8": (
            "Cell 1: fatal impact shock, torso jolts back; "
            "Cell 2: losing strength, knees buckling downward; "
            "Cell 3: dropping onto one knee, head drooping low; "
            "Cell 4: tilting sideways losing all balance; "
            "Cell 5: falling swiftly toward the ground; "
            "Cell 6: body hits ground with slight bounce, cape sprawling; "
            "Cell 7: limbs and cloak settling completely flat onto ground; "
            "Cell 8: lying motionless flat on the ground floor"
        ),
        "frame_script_12": (
            "Cells 1-3 fatal stagger; Cells 4-6 collapsing to knees; Cells 7-9 toppling onto ground; "
            "Cells 10-12 settling completely flat and motionless on the floor"
        ),
        "sfx_tags": ["booms-and-bass", "cinematic-hits", "impacts"],
    },
]
