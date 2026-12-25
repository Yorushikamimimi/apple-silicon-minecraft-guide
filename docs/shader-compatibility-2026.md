# 2026 Apple Silicon Mac 热门光影红黑榜（OpenGL 4.1 兼容预筛）

快照截面：**`2026-12-25`**｜适用场景：Apple Silicon Mac（M1–M5）原生 **OpenGL 4.1 Core** 下通过 Iris / Oculus / Mekalus 加载 1.20.1 / 1.21.1 光影（不装闭源 `GLA`）。

> [!IMPORTANT]
> **证据口径声明（必读）**：下表除明确标注 **「实机已验」**（M5 Pro 真实进图录帧）的 **6 款**外，其余 **24 款**均为本仓只读体检器 [`tools/mac_mc_doctor.py`](../tools/mac_mc_doctor.py) 的 **「`MC_OS_MAC=1` 条件分支预处理 ＋ 无窗 Apple CGL 4.1 单对编译链接预筛」**（`static_cgl_preflight_not_live_verified`）。预筛用于在下载或进图前快速排除 90%+ 的 OpenGL 4.1 硬伤与驱动段错误，**不等同于 30 款全部实机进图零画面瑕疵**。

---

## 一、先看 3 条最值钱的 Mac 专属结论

1. **Modrinth 全球下载 Top 30 实扫分布**：**20 款 `A`（原生绿灯候选）** / **2 款 `B`（仅版本头超 410）** / **7 款 `C`（原生 GL 4.1 硬伤）** / **1 款 `U`（触发苹果 CGL 编译器段错误崩溃）**。
2. **绿灯里暗藏 7 个“手痒开关雷”**：`BSL`、`BSL Classic`、`Bliss`、`Mellow`、`Hysteria`、`I Like Vanilla`、`Bloop` **仅在默认关闭“彩色方块光 / LPV / 体素洪泛光”时是绿灯**；一旦在光影选项里打开对应开关，就会激活 Compute Shader，在原生 Mac 驱动下报错。
3. **两条最新变化**：
   - **`Solas Shader` 升到 `V3.10` 后已官方修复 Mac 兼容**：相比老版本（V2.3 仅版本头超限），新版已显式加入 `!defined MC_OS_MAC` 保护，默认转为原生绿灯候选。
   - **`AstraLex V93.0` 触发苹果 CGL 编译器 `SIGSEGV (-11)`**：哪怕没有 Compute Shader，它也会在 `world0/final` 直接把苹果底层 OpenGL 编译器打崩，建议 Mac 玩家避开。

---

## 二、分级口径说明

| 等级 | 含义 | 给玩家的直白建议 |
|:---:|---|---|
| **A** | 默认配置在 `MC_OS_MAC=1` 下无激活 Compute / SSBO / `#version > 410`，且 Apple CGL 4.1 抽对编译链接通过 | **原生绿灯候选**，可直接试装（留意备注里禁止开启的 LPV / 彩色光照开关） |
| **B** | 无 Compute / SSBO / `imageStore` 硬伤，仅图形阶段声明 `#version 430 / 450 compatibility` | **黄灯**：纯苹果驱动下易被拒，具备小改版本头至 `410` 的潜力，或走进阶 `GLA` |
| **C** | 默认启用 `.csh/.comp` 计算着色器、`imageStore`、SSBO 或 `iris.features.required` 硬依赖 | **红灯**：纯苹果 OpenGL 4.1 无法开箱直跑（需换光影，或知情选用闭源 `GLA`） |
| **U** | Apple CGL 4.1 编译器发生异常或段错误（`SIGSEGV`） | **高危警告**：极易触发 macOS 驱动闪退，建议直接避开 |

---

## 三、Modrinth 历史总下载 Top 30 全量扫描榜（截面 `2026-12-25`）

| # | 光影名称与实扫版本 | 下载量 | 等级 | 静态＋CGL 关键依据 | 给 Mac 玩家的一句话提示 |
|---:|---|---:|:---:|---|---|
| 1 | **Complementary Reimagined** (`r5.10.1`) | 7716 万 | **A** | `MC_OS_MAC` 官方回退＋CGL 通过 | **实机已验（r5.8.1 / r5.10.1）**，Mac 首选稳健主力 |
| 2 | **Complementary Unbound** (`r5.10.1`) | 5055 万 | **A** | `MC_OS_MAC` 官方回退＋CGL 通过 | **实机已验（r5.7.1）**，写实向 Mac 主力 |
| 3 | **BSL Shaders** (`10.1.10`) | 3376 万 | **A** | `MULTICOLORED_BLOCKLIGHT` 默认关＋CGL 通过 | 默认绿灯；**切勿开启多色方块光（MCBL）**，否则触发 Compute |
| 4 | **Photon Shaders** (`v1.4`) | 3073 万 | **C** | 默认 `#define SH_SKYLIGHT` 启用 `deferred4_a.csh`＋`imageStore` | **实机已验旧版报错**；新版默认仍红灯，关 `SH_SKYLIGHT` 后仅剩 Photonics `*_voxels` 的 `#version 430`（普通 Iris 是否忽略待实机验） |
| 5 | **Solas Shader** (`V3.10`) | 1991 万 | **A** | V3.10 新增 `!defined MC_OS_MAC` 关 `shadowcomp.csh`＋CGL 通过 | 相比老版 V2.3（B）已大幅修复 Mac 兼容，原生绿灯候选 |
| 6 | **Bliss Shaders** (`v2.1.2`) | 1667 万 | **A** | `LPV_ENABLED` 默认关＋CGL 通过 | **实机已验（v2.1.1）**；默认绿灯，**切勿开 LPV 彩色光照** |
| 7 | **MakeUp - Ultra Fast** (`9.6b`) | 1536 万 | **A** | 最高 `#version 120`＋CGL 通过 | **实机已验**，低负载轻光影，高帧最稳 |
| 8 | **Rethinking Voxels** (`r0.1-beta9`) | 1420 万 | **C** | `iris.features.required=CUSTOM_IMAGES SSBO COMPUTE_SHADERS`（31 个 `.csh`） | 体素光追硬依赖 Compute＋SSBO，纯苹果 GL 4.1 不可用 |
| 9 | **Mellow** (`v3.5.1`) | 898 万 | **A** | `COLORED_LIGHTS 0` 默认关＋CGL 通过 | 默认绿灯；**保持彩色光照=0**，切勿开体素洪泛光 |
| 10 | **Super Duper Vanilla** (`1.3.9.h2`) | 878 万 | **A** | 最高 `#version 330`＋CGL 通过 | 原版风格绿灯候选（自带 1 个 Colorwheel 专用 `.csh` 不影响常规管线） |
| 11 | **Insanity Shader** (`v1.650`) | 847 万 | **A** | 最高 `#version 120`＋CGL 通过 | 恐怖/暗黑向整合包常见，纯 GL 4.1 友好 |
| 12 | **AstraLex Shaders** (`V93.0`) | 608 万 | **U** | **`CGL SIGSEGV (-11)`** 苹果 GL 编译器在 `world0/final` 直接段错误 | **高危警告**：极易触发 macOS 驱动崩溃，建议在 Mac 上避开 |
| 13 | **Miniature Shader** (`2.19`) | 554 万 | **A** | 最高 `#version 120`＋CGL 通过 | 极简轻量绿灯候选 |
| 14 | **Pastel Shaders** (`v1.200`) | 533 万 | **A** | 最高 `#version 120`＋CGL 通过 | 柔彩风格，纯 GL 4.1 友好 |
| 15 | **Nostalgia Shader** (`v5.1`) | 475 万 | **B** | 0 Compute/SSBO，18 个文件 `#version 430 compatibility` | 仅版本头超 410，纯 Mac 直接开易被拒，具备小改 410 潜力（待实机验） |
| 16 | **Hysteria Shaders** (`v1.2.1`) | 387 万 | **A** | `COLORED_LIGHTS` 默认关＋CGL 通过 | 默认绿灯；**切勿开启彩色光照** |
| 17 | **Potato Shaders** (`v1.0d`) | 361 万 | **A** | 最高 `#version 400`＋CGL 通过 | 低配友好，纯 GL 4.1 绿灯 |
| 18 | **Kappa Shader** (`v5.3`) | 359 万 | **B** | 0 Compute/SSBO，273 个 `#version 430`＋1 个 `450` | 全包版本头写 430/450，纯 Mac 直接开易被拒（需改写或 GLA） |
| 19 | **Spooklementary** (`v2.0.4`) | 354 万 | **A** | 继承 Complementary 的 `MC_OS_MAC` 回退＋CGL 通过 | 恐怖主题绿灯候选 |
| 20 | **VanillAA** (`1.3`) | 348 万 | **A** | 最高 `#version 130`＋CGL 通过 | 轻量原版抗锯齿，纯 GL 4.1 绿灯 |
| 21 | **I Like Vanilla** (`v1.5.0b`) | 330 万 | **A** | `COLORED_LIGHTING_ENABLED 0` 默认关＋CGL 通过（`composite1`） | 默认绿灯；**切勿开启彩色光照** |
| 22 | **Vanilla Plus Shader** (`v3.3`) | 302 万 | **A** | 最高 `#version 400`＋CGL 通过 | 轻量原版增强，纯 GL 4.1 绿灯 |
| 23 | **Visual Vibrance** (`v0.3.5a`) | 281 万 | **C** | `iris.features.required=CUSTOM_IMAGES SSBO`（10 个 `.csh`） | 硬依赖 SSBO 与 Compute，纯苹果 GL 4.1 不可用 |
| 24 | **Noble Shaders** (`v1.9.9`) | 259 万 | **C** | `iris.features.required=SSBO COMPUTE_SHADERS`（8 个 `.csh`） | 硬依赖 SSBO 与 Compute，纯苹果 GL 4.1 不可用 |
| 25 | **BSL Shaders - Classic** (`v10.0`) | 256 万 | **A** | `MULTICOLORED_BLOCKLIGHT` 默认关＋CGL 通过 | 同 BSL，默认绿灯，**别开多色方块光** |
| 26 | **Shrimple** (`v0.12`) | 229 万 | **C** | `iris.features.required=COMPUTE_SHADERS CUSTOM_IMAGES`（83 个 `.csh`） | 重度计算着色器管线，纯苹果 GL 4.1 不可用 |
| 27 | **Bloop Shaders** (`1.8.0-Alpha-3`) | 205 万 | **A** | `LPV_ENABLED` 默认关（连带关 `world1/shadow`）＋CGL 通过 | 默认绿灯；**切勿开启 LPV**（且仍为 Alpha 版） |
| 28 | **FastPBR** (`v2.0`) | 202 万 | **C** | `iris.features.required=SSBO COMPUTE_SHADERS CUSTOM_IMAGES`（26 个 `.csh`） | 硬依赖 SSBO 与 Compute，纯苹果 GL 4.1 不可用 |
| 29 | **E-LITE shaders** (`5.1.5`) | 189 万 | **A** | 最高 `#version 130`＋CGL 通过（MakeUp 改版） | 低负载轻光影绿灯候选 |
| 30 | **Clarity** (`1.1.4`) | 159 万 | **C** | `iris.features.required=CUSTOM_IMAGES COMPUTE_SHADERS`（6 个 `.csh`，最高 `#version 460`） | 虽名字轻量但后处理强依赖 Compute，纯苹果 GL 4.1 不可用 |

---

## 四、中文社区常见光影补充速查

| 光影名称 | 状态与说明 | 等级 / 结论 |
|---|---|---|
| **Sildur's Vibrant Shaders v1.50 High** | 常见整合包自带已扫 | **A**（静态＋CGL 通过，未单独跑长途帧测） |
| **Helian-MMCO v0.6.12 (Sundial-lite edit)** | 中文社区常见款已扫 | **A**（静态＋CGL 通过，未单独跑长途帧测） |
| **Derivative Main d24.4.14 / d24.4.4** | 国内热门整合包高频自带 | **C**（`#version 450`＋SSBO/Compute，纯 Mac 直接报错；可用本仓 [`tools/derivative_gl41.py`](../tools/derivative_gl41.py) 对自备原包做本地兼容转换，已通过 Iris/Oculus/Mekalus 实机验证） |
| **其他未上架 Modrinth 的免费/自购光影**（如 `iterationT`、`Revelation`、`SEUS PTGI GFME` 等） | 尊重原作者分发渠道与付费墙，本仓不搬运也不爬取 | 玩家自备本地 `.zip` 后，用下方命令 3 秒离线自查 |

---

## 五、3 秒自查任意新光影（或更新榜单）

光影更新很快，或者你下载了榜单之外的冷门/国产光影？**不用启动游戏**，直接在终端跑本仓自带的零依赖只读体检器（不修改任何文件，也不需要安装 Xcode 命令行工具）：

```bash
# 查单个光影包（含苹果原生 CGL 4.1 无窗试编）
python3 tools/mac_mc_doctor.py --shaders-only --cgl /path/to/shader.zip

# 批量查整个 shaderpacks 目录，并输出 Markdown 表格
python3 tools/mac_mc_doctor.py --shaders-only --cgl --md /path/to/shaderpacks
```

如果该光影旁放有你的自定义配置（`光影文件名.zip.txt`），脚本会自动读取开关覆盖值——比如你手动把 `BSL` 的 `MULTICOLORED_BLOCKLIGHT` 改成了 `true`，脚本会立刻把它从 `A` 标红成 `C`，提前替你踩雷。

> 所有光影版权归各自原作者所有，本仓库不分发任何第三方光影文件。
