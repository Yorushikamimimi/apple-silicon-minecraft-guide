# Apple Silicon Mac Minecraft Java 实测调优指南

面向 Apple Silicon Mac（M1–M5）玩家的 Minecraft Java 版实测调优指南与配套只读体检工具，覆盖 **MC 26.4+ 原生 Metal**、**1.20.1 / 1.21.1 各类热门整合包**（已深度实测 BMC4、乌托邦探险之旅、落幕曲、愚者、逆转未来，并完成 7 套跨版本全新整合包闭卷盲测）与 **2026 热门光影 OpenGL 4.1 兼容预筛**。

所有核心建议均基于固定飞行路线、逐帧纳秒间隔、GC 日志与 JFR 采样实测，目标是在**尽量不降光影特效、保持 UI 100% 原生清晰**的前提下提升真实流畅度，并避开照抄 Windows 教程导致的 Mac 专属坑。

---

## 先选你的阅读入口

- **普通玩家（3 分钟照抄作业）** → [**人看大白话版指南 (`docs/guide-v1-human.md`)**](docs/guide-v1-human.md)
- **3 秒自查任意整合包 / 光影（零依赖、纯只读）** → 直接跑 [`tools/mac_mc_doctor.py`](tools/mac_mc_doctor.py)：
  ```bash
  # 体检任意启动器实例（HMCL / Prism / Modrinth App）或 .mrpack / CurseForge 整合包
  python3 tools/mac_mc_doctor.py /path/to/instance_or_pack --cgl

  # 单独排查光影包（不启动游戏，3 秒分级 A/B/C/U，含苹果原生 CGL 4.1 试编）
  python3 tools/mac_mc_doctor.py --shaders-only --cgl --md /path/to/shaderpacks
  ```
  自动揪出 x86 转译 Java、HMCL 小写 `javaType: "custom"` 静默回退、GC 坑、Xaero 世界地图 `block_colors=0` / `colours:0`（含 `defaultconfigs/`）、旧版 `Supplementaries`、未打补丁的 `RenderScale`、误开插帧的 `GGTU` 与光影 OpenGL 4.1 硬伤；**绝不修改文件，硬编码拒绝读取 `accounts.json`**。
- **2026 热门光影 Mac 红黑榜（Modrinth Top 30）** → [**`docs/shader-compatibility-2026.md`**](docs/shader-compatibility-2026.md)  
  20 款原生绿灯候选（含 7 款“切勿手痒开彩色光照/LPV”专属排雷）、2 款仅版本头超限、7 款 GL 4.1 硬伤红灯、1 款苹果驱动段错误高危（`AstraLex V93.0`）。
- **交给 AI 帮你一对一配参数** → [**AI 投喂完整数据版 (`docs/guide-v1-ai.md`)**](docs/guide-v1-ai.md)  
  推荐先跑 `python3 tools/mac_mc_doctor.py <路径> --json`，把体检 JSON 连同这份指南一起交给 ChatGPT / Gemini / Claude，内置了“防 AI 推荐 Windows 毒参数”的实测黑名单。
- **MC 26.4+ 原生 Metal 横评与原始帧时间** → [**26.4 M5 Pro 实测报告**](docs/bench/26.4-m5-pro/README.md)（[English](docs/bench/26.4-m5-pro/en.md) · [配置指南](docs/bench/26.4-m5-pro/guide.md)）

---

## 实测核心成果一览（M5 Pro 48 GB 参考）

| 场景 | 优化前（默认） | 优化后（不降光影特效） | 核心手段 |
|---|---:|---:|---|
| **MC 26.4 原生 3.5K + 中档光影** | Iris 68.7 FPS | **120.0 FPS**（1% Low 90–93，~64 W） | `Pure Metal 1.3.0` 原生 Metal + 12 个日常模组 |
| **BMC4 1.20.1 原生 3.5K + 自带光影（零闭源）** | 68.5 FPS（1% Low 32，长帧 64 次） | **98.3–99.7 FPS**（+45%，1% Low 48–49，>50ms 0 次） | 开源 `RenderScale` 9 行 Mac GL 4.1 补丁（Forge 实测，74% 真 FSR1，UI 100% 原生） |
| **乌托邦 Fabric 1.20.1 原生 3.5K + 重光影（零闭源）** | 66.5 / 53.9 FPS（回程长帧 332 次） | **98.1 / 79.2 FPS**（+47%，1% Low +54%，回程长帧 **-99%**） | 同上开源 `RenderScale` GL 4.1 补丁（**Fabric 实测通过**，`FSR1: using FP32` 零报错） |
| **BMC4 1.20.1 原生 3.5K（零闭源免打补丁）** | 68.5 FPS | **94.0–96.1 FPS**（+40%，长帧 -97%） | `GGTU` 空间超分 `MEASU+MCAS`（关闭插帧） |
| **BMC4 1.20.1 2K + 8 GB 内存（主流 16/24 GB 档）** | 8G 默认 G1 长帧 17 次 | **115.6 FPS，长帧降为 3 次（-82%）** | 8 GB 调优 G1 参数（效果追平 12 GB 堆） |
| **乌托邦 Fabric 1.20.1（8 GB 内存）** | J17 G1 最长 GC 35.5 ms | **125.5 FPS，最长 GC `0.0 ms`** | ARM64 Java 21 + 分代 ZGC（8 GB） |
| **BMC4 Xaero 世界地图大卡顿** | >100 ms 卡顿 113 次 | **0 次**（30 分钟连飞验证） | 世界地图 `block_colors = 1` |
| **1.12.2 纯净 Cleanroom vs 重度老包 RLCraft 2.9.3** | 老版 LWJGL 2.9.2 易丢 GL 上下文 | 纯净 1.12.2 **`Cleanroom` 10.35s 进世界、2560×1440 340.8 FPS（37.5 W）** | 实测查明 RLCraft 卡死在 `RecurrentComplex` Java 25 `ClassFormatError`，老魔改包仍建议走 Rosetta Java 8 |
| **进阶可选：`GLA 1.3.0`（含闭源底层库）** | 68.5 FPS | 单开 **82 FPS**（锯齿 -94%）/ 叠 `RenderScale` **117–118 FPS**；免改直跑原版 `Derivative` & `Photon` | 需知情接受闭源 `libgla.dylib` 与系统版本耦合，见指南第六节 |

---

## 仓库自带的开源小工具与补丁

本仓库**不分发**任何游戏本体、整合包、第三方模组 JAR 或光影 ZIP，仅提供自研只读脚本、源码补丁与脱敏帧数据：

- [**`tools/mac_mc_doctor.py`**](tools/mac_mc_doctor.py)（附纯合成单元测试 [**`tools/test_mac_mc_doctor.py`**](tools/test_mac_mc_doctor.py)）：零外部依赖、纯只读的 Apple Silicon 整合包与光影体检器。支持 HMCL / Prism / MultiMC / Modrinth App / `.mrpack` / CurseForge `.zip` / 光影目录，输出人类可读文本、`--md` 表格或 `--json`（可直接喂给 AI），内置 `MC_OS_MAC=1` 预处理与隔离进程 Apple CGL 4.1 试编（不需 Xcode 命令行工具，防驱动段错误拖崩主进程）。
- [**`patches/renderscale-gl41.patch`**](patches/renderscale-gl41.patch)：给 MIT 开源模组 `RenderScale` 的 9 行 OpenGL 4.1 修复补丁，已向上游提交 PR（[Zolo101/RenderScale#128](https://github.com/Zolo101/RenderScale/pull/128)），让 macOS 原生驱动可编译并运行 FP32 FSR1 而非退回模糊双线性拉伸。
- [**`tools/shader_audit.py`**](tools/shader_audit.py)：V1 早期轻量光影巡检脚本（保留兼容；新用户请直接使用更准确、支持 `MC_OS_MAC` 条件分支且免 `clang` 的 `tools/mac_mc_doctor.py --shaders-only --cgl`）。
- [**`tools/derivative_gl41.py`**](tools/derivative_gl41.py)：在本地将国创光影 `Derivative Main d24.4.14` 转为苹果原生 GL 4.1 可运行版本（需玩家自行提供原光影 ZIP，已通过 Iris / Oculus / Mekalus 三端实测）。
- [**`docs/bench/26.4-m5-pro/replay.py`**](docs/bench/26.4-m5-pro/replay.py)：复算 `frames.csv.gz` 与 `endurance.csv.gz` 原始帧时间统计的校验脚本。

---

## 当前边界与限制

- **单机实测边界**：全部实测数据来自一台 **MacBook Pro 16" M5 Pro（48 GB 统一内存，macOS 27.2.1，接电前台）**。16/24 GB 机型、M1–M4 基础款及无风扇 MacBook Air 的绝对帧率与温控降频会低于参考值，但避坑清单、8 GB 调优参数、超分提速比例与 120 Hz 限帧规律具有跨机型参考价值。
- **尚未实机验证的部分**：
  - [**2026 热门光影红黑榜**](docs/shader-compatibility-2026.md)（截面 `2026-12-25`）中 6 款已标注「实机已验」，其余 24 款为 `MC_OS_MAC=1` 静态条件预处理 ＋ 无窗 Apple CGL 4.1 单对编译预筛（`static_cgl_preflight_not_live_verified`），不等同于全部实机进图零画面瑕疵。
  - `tools/mac_mc_doctor.py` 刻意保持**严格只读**（只报诊断与目标值，不自动改写玩家实例文件），避免误覆写自定义配置；其 7 套陌生整合包闭卷盲测与 Top 30 光影预筛均已通过验证，但离线模式对仅含数字 `projectID` 的 CurseForge 清单无法补查模组详情。
  - 1.12.2 尚未测得 Rosetta Java 8 与 Cleanroom 同世界游戏内帧率直接差值（受 macOS 27 下原版 `lwjgl-2.9.2` 非默认窗口/全屏丢 OpenGL 上下文限制）；1.16.5（`GGTU` + ARM64 LWJGL 3.3）与 1.7.10（`Angelica`）整理自上游一手源码核查，尚未在本机实机跑帧。`RenderScale` GL 4.1 补丁现已在 **Forge + Fabric 1.20.1 双端实机验通**。

## 许可证

本仓库原创代码、补丁与文档采用 [MIT License](LICENSE) 开源。所提及的第三方游戏、模组与光影版权归各自原作者所有。
