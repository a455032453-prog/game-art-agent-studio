<div align="center">

<p>
  <strong>🇨🇳 简体中文（默认）</strong> &nbsp;|&nbsp; <a href="./README_EN.md">🇺🇸 English</a>
</p>

# 🎮 AI 游戏角色美术 Agent 工作台 v4（Game Art Agent Studio）

**一句话游戏立项 → 45° 透明定妆 → 八方位激光自动切片 → 8/12 帧防漂浮动画 → 配音音效 → 一键拖入 Unity / Godot / Cocos 实机可玩**

[![License: MIT](https://img.shields.io/badge/License-MIT-2ee59d.svg)](./LICENSE)
[![Windows Zero-Port EXE](https://img.shields.io/badge/Windows-双击EXE免安装-00e5ff.svg)](#一安装质量保障与-30-秒快速启动)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776ab.svg)](#方式二从开源源码启动--自行打包)
[![Unity | Godot | Cocos](https://img.shields.io/badge/Engine-Unity%20%7C%20Godot%20%7C%20Cocos-ffd166.svg)](#五标准游戏引擎资产导出结构)
[![原文开发者网站](https://img.shields.io/badge/更多源码下载-www.jck123.cn-ff5a79.svg)](https://www.jck123.cn)
[![游戏Agent中转站](https://img.shields.io/badge/游戏Agent中转站-api.159p.vip-a855f7.svg)](https://api.159p.vip)

<br/>

<img src="./docs/assets/cover_hero_16x9.png" width="920" alt="AI游戏角色美术Agent工作台v4大字报主封面" />

<br/>

> **📺 45 秒全流程交互演示视频 & 动态实录**：
> 从「立项批量出图 → 创世全息加载 → 所选角色 360° 罗盘与残影充能 → 12 帧防漂浮动画 → 角色锁卡归档精修 → 2.5D 实机 BOSS 战」全程实拍，下方直接浏览 **5 组高帧率动态 GIF 实演**（完整 1080P 60 轨音效宣传片随发行包与 Releases 同步提供）。

<p align="center">
  <img src="./docs/assets/gif_03_actions_antifloat.gif" width="49%" alt="所选角色残影加载与12帧防漂浮动画演示GIF" />
  <img src="./docs/assets/gif_05_engine_export_play.gif" width="49%" alt="一键导出导入2.5D游戏引擎实机战斗演示GIF" />
</p>

</div>

---

## 📦 一、安装质量保障与 30 秒快速启动

> **安装质量说明（开箱即用 · 零依赖坑 · 零端口冲突）**：
> - ✅ **免配置零端口架构**：基于 `PyWebView (Edge WebView2)` 原生桌面 IPC + Base64 内存直传，**0 TCP 监听端口**，绝不与本地 3000/8080/8000 服务冲突，无防火墙拦截弹窗。
> - ✅ **官方默认 AI 接口已内置锁定**：代码与客户端已写死锁定高速稳定的默认统一 AI 网关（全面兼容 `tt-image-2.6` / `tt-image-2.5` / `banana-3` / `doubao-seedream-5-5-261028` / `tt-6.3-astra` / `gem-3.1-flash`），下载后**无需手动折腾反代或修改接口地址**。
> - ✅ **100% 隐私安全隔离**：公开发行包与本仓库不含任何个人数据库与私人密钥；首次双击启动自动初始化本地 SQLite 数据库，并通过界面醒目引导完成 API 密钥绑定。
> - 💻 **系统运行环境**：Windows 10 / 11（64 位，系统自带 WebView2 即可，**双击 `游戏角色美术工作台.exe` 秒开**）；源码运行支持 Python `3.10 ~ 3.12`。

### 方式一：Windows 双击 EXE 直接运行（最推荐，小白 10 秒上手）
1. 下载发行版压缩包（见 GitHub Releases 或原文站 [www.jck123.cn](https://www.jck123.cn)）并解压至任意无特殊符号路径。
2. 直接双击 **`游戏角色美术工作台.exe`** 即可启动原生桌面窗口。
3. **首次打开 AI 接口密钥配置引导**：
   - 首次启动检测到尚未填写密钥时，软件顶部会自动弹出醒目引导栏：**「🔑 首次使用提示：系统已内置锁定默认高速 AI 网关，只需前往 `ai.jck123.cn` 获取 API 密钥并填入即可一键出图！」**
   - 点击 **「🔑 获取 API 密钥 (`ai.jck123.cn`)」** 在浏览器注册/登录并复制你的 `sk-...` 密钥。
   - 点击左侧 **「⚙️ 接口与模型配置」** → 将密钥粘贴到 `API 秘钥` 输入框 → 点击 **「💾 保存配置并验证余额」**，看到实时算力余额刷新即配置完成！

<p align="center">
  <img src="./docs/assets/v4_10_settings.png" width="840" alt="内置锁定默认AI网关与ai.jck123.cn密钥一键配置引导界面" />
</p>

### 方式二：从开源源码启动 / 自行打包 EXE
```bash
# 1. 克隆本开源仓库
git clone https://github.com/a455032453-prog/game-art-agent-studio.git
cd game-art-agent-studio

# 2. 安装依赖（建议使用 Python 3.10 - 3.12）
pip install -r requirements.txt

# 3. 启动零端口桌面工作台
python main.py

# 4. （可选）一键重新打包为单文件免安装 Windows EXE
python build_exe.py
```

---

## ✨ 二、核心功能全景一览

| 功能模块 | 核心亮点 | 解决的游戏研发痛点 |
|---|---|---|
| **🗺️ Step 0 游戏立项与批量队列** | 输入游戏类型、主角 / NPC / 多分类怪物数量，AI 一键扩写统一世界观并产出完整角色清单，队列依次自动生图（支持费用预估与随时中止） | 1 次立项锁死全游戏画风，告别多角色风格割裂 |
| **🎨 Step 1 45° 定妆与像素硬边缘去背** | 内置 **Q版 2.5D / 暗黑写实 / 国风仙侠 / 像素复古 / 日系二次元** 5 大预设；像素风自动启用无抗锯齿硬边缘去背 | 杜绝绿幕残留与白边毛刺，直出 `512×512` 透明母图 |
| **🧭 Step 2 单图 4×2 八方位激光自动切片** | 远程直链 + 本地 Base64 双重参考，仅花 **1 次生图费用** 生成八方位整图并按 `128/256/512` 统一比例裁剪 | 成本直降 **87.5%**，8 视角五官服饰高度一致 |
| **⚡ Step 3 8/12 帧防漂浮动作 & 自定义动作** | 内置 7 套核心动作（待机/行走/奔跑/攻击/施法/受击/阵亡）+ 自定义动作 AI 逐格运动剧本；**躯干核心锁稳 + 全局等比缩放 + 2.5D 脚底接触阴影** | 彻底终结动作漂浮、抖动、刀光特效导致人物缩水 |
| **✨ 双模式高级全息 AI 加载动效** | 新建角色启用 **「创世铸造舱」** 三重星环扫描；角色生成后，八方位/动作/优化/配音自动切换 **「所选角色赋能模式」**（真实立绘居中 + 360°罗盘 / 双色残影 / 声波共振） | 可视化实时呈现生成阶段与帧槽进度，产品级交互体验 |
| **🔒 角色缩略图归档库 & 展开精修回滚** | 完整角色自动沉淀为缩略图卡片（带 4 方位微缩预览 + **悬停直接播放动作 GIF**），支持 **`🔒` 一键锁定定稿防误改**、**展开抽屉直接改设定 / 4 枚 AI 快捷精修**、以及 **永久版本快照免费回滚** | 历史生成永不丢失，放心反复迭代打磨 |
| **🎙️ 配音 + 320 个开源 CC0 音效 + 精确记账** | 集成 AI 角色台词配音、AI 技能音效与本地开源 48kHz CC0 音效库；每步自动对接平台真实扣费生成消费账单 | 美术 + 音频一站齐活，成本透明可控 |

---

## 🎬 三、全流程图文 + 动态 GIF 直观演示

> 以下全部演示素材均来自本工作台真实生成资产（以像素 RPG 角色 **`祝福织梦师·绵绵`** 及同世界观 6 角色实测为例）。

### 1. 立项批量规划 & 创世全息加载出 45° 透明定妆
点击「✨ 一键 AI 生成立项与全部角色清单」批量规划全员阵容；生成单张 45° 定妆时启动 **Mode A「创世角色铸造舱」**，激光扫过自动剥离绿幕并保存不可变快照。

<p align="center">
  <img src="./docs/assets/gif_01_genesis_portrait.gif" width="880" alt="创世全息加载与45度透明定妆生成演示GIF" />
</p>

<details>
<summary>📸 展开高清实拍原图：游戏立项批量队列 · 45°定妆台 · 创世全息加载舱</summary>
<br/>
<p align="center">
  <img src="./docs/assets/v4_01_project.png" width="48%" alt="游戏立项与批量队列" />
  <img src="./docs/assets/v4_02_concept.png" width="48%" alt="人设锚点与45度透明定妆" />
</p>
<p align="center">
  <img src="./docs/assets/v4_03_loader_genesis.png" width="76%" alt="创世全息加载动效" />
</p>
</details>

---

### 2. 所选角色 360° 罗盘加载 → 八方位 4×2 激光切片
角色定妆后，后续流程自动切换为 **Mode B「所选角色赋能加载」**：所选角色 **`祝福织梦师·绵绵`** 居中悬浮，8 个方位节点 `S → SE` 顺时针点亮充能，出图后自动 4×2 激光切片并提供 360° 实时转身质检。

<p align="center">
  <img src="./docs/assets/gif_02_dir8_slicer.gif" width="880" alt="所选角色360度罗盘加载与八方位激光切片演示GIF" />
</p>

<details>
<summary>📸 展开高清实拍原图：所选角色 360° 罗盘加载 · 八方位自动切片界面</summary>
<br/>
<p align="center">
  <img src="./docs/assets/v4_04_loader_dir8.png" width="48%" alt="所选角色八方位全息罗盘加载" />
  <img src="./docs/assets/v4_05_dir8.png" width="48%" alt="八方位自动透明切片结果" />
</p>
</details>

---

### 3. 所选角色残影充能 → 12 帧防漂浮动画一键出片
点击「⚡ 一键生成全部勾选动作」触发 **「所选角色双色能量残影 + F01..F12 帧槽充能」**，独创防漂浮算法将双脚牢牢锁定在 `PIVOT (0.50, 0.86)`，即使释放超大水晶光束特效，角色本体依然零缩水、零漂移！

<p align="center">
  <img src="./docs/assets/gif_03_actions_antifloat.gif" width="880" alt="12帧防漂浮动作序列生成与实时对比演示GIF" />
</p>

<details>
<summary>📸 展开高清实拍原图：所选角色残影加载 · 动作序列工坊界面</summary>
<br/>
<p align="center">
  <img src="./docs/assets/v4_06_loader_action.png" width="48%" alt="所选角色残影充能加载动效" />
  <img src="./docs/assets/v4_07_actions.png" width="48%" alt="12帧动作序列工坊" />
</p>
</details>

---

### 4. 缩略图归档库锁定保护 & 展开精修 / 历史版本回滚
在「🗂️ 角色归档缩略图库」中集中管理所有生成角色，点击 **`🔒`** 一键锁定定稿防误改，点击 **`🔍 展开预览 / 优化`** 直接编辑设定、用 4 枚一键 AI 优化预设微调或零费用回滚任意旧版本！

<p align="center">
  <img src="./docs/assets/gif_04_vault_lock_refine.gif" width="880" alt="角色缩略图归档库锁定与展开精修回滚演示GIF" />
</p>

<details>
<summary>📸 展开高清实拍原图：角色归档缩略图库 · 展开精修抽屉</summary>
<br/>
<p align="center">
  <img src="./docs/assets/v4_08_vault.png" width="48%" alt="角色归档缩略图库" />
  <img src="./docs/assets/v4_09_drawer.png" width="48%" alt="展开角色精修抽屉" />
</p>
</details>

---

### 5. 一键导出标准资产包 → 拖入 2.5D 游戏引擎实机战斗
点击「📦 导出资产包」自动输出透明单帧、横向 `SpriteSheet`、`frames.json` 与音效包，拖入 Unity / Godot / Cocos 即可 60 FPS 直接开战！

<p align="center">
  <img src="./docs/assets/gif_05_engine_export_play.gif" width="880" alt="一键导出资产包拖入2.5D游戏引擎实机演示GIF" />
</p>

---

## 📖 四、完整保姆级使用教程

1. **配置密钥（仅首次）**：双击打开 `游戏角色美术工作台.exe` → 点击「⚙️ 接口与模型配置」→ 点击「🔑 前往获取 API 密钥 (`ai.jck123.cn`)」→ 填入 `sk-...` 并点击「💾 保存配置并验证余额」。
2. **立项批量出图（Step 0）**：选择游戏类型（如 `Q版萌系 RPG / 塔防`）、设定主角/NPC/怪物数量 → 点「✨ 一键 AI 生成立项与全部角色清单」→ 勾选条目点「🚀 批量依次生成选中角色」。
3. **定妆与八方位（Step 1 → Step 2）**：挑选满意的角色进入「1. 人设与 45° 定妆」微调并锁定定妆 → 进入「2. 八方位自动切片」点「🧭 一键生成八方位并自动裁剪」，8 张统一比例透明图秒出。
4. **一键全动作序列（Step 3）**：选择方向，勾选需要生成的动作（默认 `8帧 4×2` 或 `12帧 4×3`），点击绿色「⚡ 一键生成全部勾选动作」；可随时在实时播放器检查 `2.5D 接地准星`，不满意还可点「✂️ 免费防抖重裁」。
5. **锁卡归档与精修（归档库）**：整套满意后点击「🔒 锁定定稿」防止误改；随时点「🔍 展开预览 / 优化」切换版本历史或一键 AI 定向微调。
6. **配音导出进引擎（Step 4 → 导出）**：按需绑定 AI 配音与开源 CC0 音效，点击左下角绿色「📦 导出资产 & 消费汇总」，直接将生成目录拖入你的 Unity / Godot / Cocos 工程！

---

## 📂 五、标准游戏引擎资产导出结构

```text
exports/<时间戳>-<角色名>/
├── 01_concept/portrait_rgba.png          # 512×512 透明 45° 定妆图
├── 02_directions_8/                      # 4×2 整图 + dir_S..SE.png（8张统一256px RGBA）
├── 03_animations/<动作名>/
│   ├── frames/frame_00..11.png           # 8/12 张防漂浮居中对齐透明单帧
│   ├── spritesheet.png                   # 横向合成标准 SpriteSheet
│   ├── frames.json                       # Pivot (0.50, 0.86) + FPS + 裁切元数据
│   └── preview.gif                       # 透明动态预览 GIF
├── 04_audio/                             # AI 角色台词配音 + 绑定开源 CC0 WAV 音效
├── character_bible.json                  # 中英文人设与视觉一致锚点
└── 本次工作流消费汇总.md                   # 模型调用消费明细账单
```

---

## 🌐 原文开发者与更多资源引流

本项目由 **JCK 源栈** 原创开源，持续更新更多 AI Agent 自动化工作台与独立游戏开发利器，欢迎访问官网并点亮右上角 **⭐ Star** 支持！

| 官方入口 | 直达链接 | 说明 |
|---|---|---|
| 🏠 **原文开发者网站 & 更多开源源码下载** | **[https://www.jck123.cn](https://www.jck123.cn)** | JCK 源栈官网 — 获取最新免安装整合包、实战教程与更多自研 Agent 开源源码 |
| ⚡ **AI 中转站 & 游戏 Agent 开发专用地址** | **[https://api.159p.vip](https://api.159p.vip)** | 稳定高速的多模态 AI API 中转站，专为游戏美术与 Agent 自动化开发深度优化 |
| 🔑 **API 密钥获取与模型广场实时定价** | **[https://ai.jck123.cn](https://ai.jck123.cn)** | 一键获取本工具即插即用的 `sk-...` API 密钥，透明查看最新模型算力单价 |

---

<p align="center">
  <sub>SEO Keywords: AI游戏角色美术生成 · AI游戏美术Agent工作台 · 2.5D Sprite Sheet Generator · 八方位角色图自动切片 · 游戏序列帧防漂浮裁剪 · Unity Godot Cocos 像素动画AI工具 · 独立游戏美术自动化 · www.jck123.cn</sub>
</p>
