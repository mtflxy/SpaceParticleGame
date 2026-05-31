# 星河双手 — 太空粒子双手控制游戏

> Stellar Hands · Space Particle Combat
>
> 用双手在摄像头前操控飞船：左手摇杆移动、右手摇杆瞄准。配合握拳、张开、食指、捏合、双拳合击释放 5 种技能，对抗陨石与三阶段 BOSS。基于 MediaPipe 21 关键点手部追踪 + Pygame 粒子系统。

![Python](https://img.shields.io/badge/python-3.11-blue) ![License](https://img.shields.io/badge/license-MIT-green) ![Platform](https://img.shields.io/badge/platform-Windows-lightgrey)

---

## ✨ 核心特点

- **双手摇杆 + 自动校准**：游戏开始时双手摆个舒服的姿势，30 帧（约 0.5 秒）后自动锁定为中性位，之后只需轻微偏移就能控制方向
- **MediaPipe 21 关键点**：精准识别握拳 / 张开 / 食指 / 捏合 / 双拳，不依赖肤色，不会把人脸误识别为手
- **5 种主动技能**：重力波、能量护盾、激光束、追踪导弹、黑洞（含时停效果）
- **三阶段 BOSS 战**：每 3 关刷一次，护盾 + 8/16 路弹幕 + 狂怒模式 + 召唤陨石
- **完整 RPG 系统**：HP 条 / 能量条 / 连击 / 等级 / 自动射击 / 收集星星回血回能
- **太空美术风格**：渐变深空背景、漂浮行星、视差星空、流星划过、辉光描边字体
- **打包为 exe**：229MB 单文件 exe，无需安装 Python 即可运行

---

## 🖼️ 游戏概览

```
┌───────────────────────────────────────────────────────────┐
│ 分数 12,340       连击 ×5         第 6 关         生命 ███ │
│                                                能量 ████   │
│                                                            │
│        BOSS Lv.6  第二阶段        生命 240/950             │
│        ━━━━━━━━━━━━━━━━━━━━━━━━━━                          │
│                                                            │
│                       👾 BOSS                               │
│                       ╱│╲                                  │
│                      ╱ │ ╲   ⚡ 弹幕                       │
│                                                            │
│                  ★ 能量星                                   │
│                                                            │
│              🚀 飞船 (你)                                   │
│                                                            │
│                                  💎 陨石                    │
│                                                            │
│  ╭─────╮                                  ╭─────╮          │
│  │左摇杆│ 移动                            │右摇杆│ 瞄准    │
│  ╰─────╯                                  ╰─────╯          │
│  [左拳][左张][右指][右捏][双拳]              [摄像头预览]    │
└───────────────────────────────────────────────────────────┘
```

---

## 🎮 操作

### 双手控制布局

| 手 | 作用 | 校准位置 |
|----|------|---------|
| **左手** | 移动飞船（摇杆） | 任意舒服位置，自动校准 |
| **右手** | 瞄准 + 自动射击（摇杆） | 任意舒服位置，自动校准 |

### 技能表

| 触发 | 技能 | 效果 | 消耗 | 冷却 |
|------|------|------|------|------|
| 左手握拳 | 重力波 | 范围内陨石伤害 + 吸引能量星 | 10 能量 | 0.4 秒 |
| 左手张开 | 能量护盾 | 3 秒免伤、格挡所有伤害 | 20 能量 | 4 秒 |
| 右手食指 | 激光束 | 持续高伤穿透、瞄准方向 | 持续耗能 | – |
| 右手捏合（拇+食指） | 追踪导弹 | 三连发自动锁定最近敌人 | 15 能量 | 1.5 秒 |
| **双手同时握拳** | 黑洞（终极） | 范围吸入 + 持续伤害 + 1.5 秒时停 | 60 能量 | 6 秒 |

### 键盘

| 键 | 功能 |
|----|------|
| `空格` | 主菜单确认开始 |
| `C` | 重新校准双手 |
| `R` | 重置游戏 |
| `ESC` | 退出 |

---

## 🚀 快速开始

### 方式 A：直接运行 exe（推荐）

进入 [Releases](#) 下载 `SpaceParticleGame.exe`，双击运行。无需安装任何环境。

**首次启动须知：**
1. 系统会提示授权摄像头使用权限
2. 进入主菜单后双手伸出到摄像头前
3. 看到"双手就位！"后按空格进入游戏
4. 游戏开始时双手摆个舒服姿势保持 ~0.5 秒，等待自动校准完成
5. 校准完成后只需轻微偏离中心位置即可操控

### 方式 B：从源码运行

```bash
# 1. 克隆
git clone https://github.com/<your-repo>/stellar-hands.git
cd stellar-hands/particle_game

# 2. 创建虚拟环境
python -m venv venv
# Windows
venv\Scripts\activate
# macOS/Linux
source venv/bin/activate

# 3. 安装依赖
pip install pygame opencv-python numpy "mediapipe==0.10.9" "protobuf<5" absl-py attrs flatbuffers

# 4. 运行
python space_hand_game.py
```

### 方式 C：自行打包为 exe

需要 Windows + Python 3.11 + Anaconda 环境（用于 DLL 依赖）。

```bash
# 创建独立打包环境
python -m venv build_env
build_env\Scripts\pip install pygame opencv-python numpy "mediapipe==0.10.9" "protobuf<5" absl-py attrs flatbuffers pyinstaller

# 用 spec 文件打包
build_env\Scripts\python -m PyInstaller SpaceParticleGame.spec --clean --noconfirm
```

打包完成后 `dist/SpaceParticleGame.exe` 即为单文件可执行程序（约 229MB）。

> **关于体积**：MediaPipe 自身约 100MB（含 TFLite 模型），OpenCV 约 50MB，pygame + numpy + Python 运行时约 80MB。这是手部识别+游戏引擎+完整 Python 运行时的最小体积。

---

## 📋 系统要求

- **操作系统**：Windows 10/11（exe 仅支持 Windows；源码跨平台）
- **摄像头**：内置或 USB 摄像头，建议 720p 以上
- **CPU**：支持 SSE3 / AVX，i5 或同等水平及以上
- **内存**：至少 4GB
- **Python**（仅源码方式）：3.11.x（mediapipe 0.10.9 兼容性最好）

---

## 🎯 游戏机制

### 等级与 BOSS

- 每次得分到 `当前等级 × 250` 自动升级
- 每 3 关（第 3、6、9、12 关...）刷一次 BOSS
- BOSS 三阶段：
  - **第一阶段**（HP 100%-60%）：螺旋弹幕 + 三连瞄准
  - **第二阶段**（HP 60%-30%）：开启护盾，16 路弹幕，召唤大陨石
  - **第三阶段**（HP < 30%）：狂怒模式，密集双层弹幕，速度翻倍

### HP / 能量

- 飞船 HP 上限 100，受伤后短暂无敌
- 能量上限 100，每秒缓慢恢复 0.25
- 收集能量星：+ 6 HP、+ 15 能量、+ 10×连击 分数
- 击败 BOSS：+ 60 HP、能量充满、+ 300×等级 分数

### 伤害

| 来源 | 伤害 |
|------|------|
| BOSS 子弹 | 12 |
| 普通陨石 | 18 |
| BOSS 撞击 | 25 |
| 飞船子弹（基础） | 12 |
| 重力波 | 20（陨石）/ 15（BOSS） |
| 激光 | 2/帧（约 120 DPS） |
| 追踪导弹 | 25 |
| 黑洞 | 持续 ~10 DPS + 拉拽 |

---

## 📁 项目结构

```
particle_game/
├── space_hand_game.py        # 主游戏（约 1700 行）
├── SpaceParticleGame.spec    # PyInstaller 打包配置
├── hook-mediapipe.py         # PyInstaller 钩子（已并入 spec）
├── README.md                 # 本文档
├── particle_game.py          # 历史版本：单手鼠标控制（参考）
├── run_game.py               # 启动脚本（启动 exe 的封装）
├── run_game.ps1              # PowerShell 启动脚本
├── hand_landmarker.task      # MediaPipe 模型（运行时自动下载）
└── dist/
    └── SpaceParticleGame.exe # 打包好的 exe（构建后生成）
```

---

## 🛠️ 技术细节

### 手部追踪管线

```
摄像头 (640×480)
   ↓ cv2.flip 镜像
   ↓ cv2.cvtColor BGR→RGB
   ↓
MediaPipe Hands (max=2, complexity=1)
   ↓ 21 关键点 × 2 手
   ↓
_analyze_hand():
   ├─ 手掌中心 = (lm[0] + lm[9]) / 2
   ├─ 各手指伸展度 = ‖tip-wrist‖ vs ‖pip-wrist‖
   ├─ 拇指食指捏合 = ‖lm[4]-lm[8]‖
   ├─ 手势分类: fist / open / point / pinch
   └─ 手部朝向 = atan2(lm[9].y-lm[0].y, lm[9].x-lm[0].x)
   ↓
左/右手分流（基于 MediaPipe handedness）
   ↓
中值滤波（窗口 5 帧）→ 指数平滑（α=0.4）
   ↓
游戏主线程读取
```

### 校准摇杆

```python
# 启动 / 重置 / 按 C 时
center = None
calib_buf = []

# 每帧
if center is None:
    calib_buf.append(hand_pos)
    if len(calib_buf) >= 30:  # ~0.5 秒
        center = mean(calib_buf)  # 锁定为中性位
else:
    offset = (hand_pos - center) * sensitivity  # 灵敏度 5-6×
    if |offset| > deadzone:  # 0.5%
        # 应用偏移控制
```

### 渲染层

- **三层视差星**：远（180颗）+ 中（80颗）+ 近（30颗），近层带十字光
- **行星**：渐变球面 + 大气层，独立 Surface 缓存
- **星云**：带透明度的径向渐变 Surface
- **流星**：随机生成，8 帧拖尾
- **粒子**：单一 Particle 基类 + 子类（CometTrail/Spark/Explosion），最大 1200 个

### 打包关键点

- 使用 `mediapipe==0.10.9`（保留 `solutions` API）
- `SpaceParticleGame.spec` 显式收集：
  - mediapipe 数据文件、动态库、子模块
  - anaconda 的 `ffi.dll`、`liblzma.dll`、`libbz2.dll`（修复 `_ctypes` 加载失败）
- 排除 `tkinter`、`IPython`、`torch`、`tensorflow` 等无用大包

---

## 🐛 已知问题与排查

### 摄像头画面卡死

进程权限或被其他应用占用。关掉腾讯会议、QQ、Zoom、OBS 后重启游戏。

### `_ctypes` DLL 加载失败

打包用的 Anaconda 路径不对。编辑 `SpaceParticleGame.spec` 顶部 `candidates` 列表，加入你的 anaconda 路径，确保里面有 `Library\bin\ffi.dll`。

### `mediapipe` 没有 `solutions` 属性

```bash
pip install "mediapipe==0.10.9" --force-reinstall
```

mediapipe 0.10.10+ 移除了经典 `solutions` API，本项目仅支持 0.10.9 及更早版本。

### 校准位置太奇怪

按 `C` 重新校准，把双手移到舒服的姿势再保持 0.5 秒。

### FPS 低 / 卡顿

游戏右下角 FPS 低于 30 通常是 MediaPipe 推理瓶颈。在 `HandTracker.start()` 中把 `model_complexity=1` 改为 `0` 可以提速。

---

## 🤝 贡献

欢迎 PR！主要可改进方向：

- [ ] 多人本地对战（分屏、双玩家共享摄像头）
- [ ] 更多 BOSS 类型 / 更多技能
- [ ] 排行榜 / 存档系统
- [ ] Linux / macOS 打包支持
- [ ] 自适应难度（基于玩家表现动态调整）
- [ ] 摄像头校准 UI（让用户拖拽中性位）
- [ ] 音效与背景音乐

---

## 📜 许可

MIT License — 自由使用、修改、分发。

---

## 🙏 致谢

- [Pygame](https://www.pygame.org/) — 游戏引擎与渲染
- [MediaPipe](https://mediapipe.dev/) — 手部 21 关键点追踪
- [OpenCV](https://opencv.org/) — 摄像头采集与图像处理
- [PyInstaller](https://pyinstaller.org/) — Python 打包

---

## 📸 截图

> 提交 PR 时欢迎附上你的游戏截图，会被加入这里！

```
[ 主菜单 ]   双手就位检测 + 操作说明
[ 游戏内 ]   双摇杆 + 飞船 + 子弹 + 粒子
[ BOSS战 ]   三阶段血条 + 弹幕 + 狂怒模式
[ 黑洞 ]     双拳合击的终极视觉效果
```

---

## 🚀 享受游戏！

腕部稍微动一下就能在太空中翱翔。Have fun! 🌌
