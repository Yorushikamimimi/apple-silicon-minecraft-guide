# Apple Silicon Mac 光影兼容表

2026 年 12 月 25 日的 Modrinth 下载量快照。下表记录 30 个版本在苹果原生 OpenGL 4.1 下的离线检查，供 Minecraft 1.20.1 / 1.21.1 玩家选包时参考。下载量只表示当时的热度。

[体检器](../tools/mac_mc_doctor.py)按 `MC_OS_MAC=1` 解析条件分支，在适用时用无窗口 CGL 抽取一对入口编译和链接。未覆盖全部着色器、加载器和画面。**表中等级均为预筛，另外列出的进图记录仅适用于注明的版本。**

| 等级 | 数量 | 怎么用 |
|---|---:|---|
| A | 20 | 默认分支未发现硬依赖，可先试。打开彩色方块光或 LPV 后要重新检查 |
| B | 2 | GLSL 版本头超过 410，需进一步核实，改小版本号也可能失败 |
| C | 7 | 默认路径依赖计算着色器、SSBO 等功能，建议换包 |
| U | 1 | 未能完成检查。本批 AstraLex 的隔离编译进程异常退出，不能由此估计游戏崩溃概率 |

## 30 款光影

| # | 光影名称与版本 | 下载量 | 等级 | 预筛依据 | 使用提示 |
|---:|---|---:|:---:|---|---|
| 1 | **Complementary Reimagined** (`r5.10.1`) | 7716 万 | **A** | `MC_OS_MAC` 回退＋CGL 通过 | 另有 r5.8.1 和 r5.10.1 进图记录。BMC4 实测使用 r5.8.1 |
| 2 | **Complementary Unbound** (`r5.10.1`) | 5055 万 | **A** | `MC_OS_MAC` 回退＋CGL 通过 | 另有 r5.7.1 进图记录。表中 r5.10.1 仍需实测 |
| 3 | **BSL Shaders** (`10.1.10`) | 3376 万 | **A** | `MULTICOLORED_BLOCKLIGHT` 默认关＋CGL 通过 | **保持关闭多色方块光（MCBL）**，否则触发 Compute |
| 4 | **Photon Shaders** (`v1.4`) | 3073 万 | **C** | 默认 `#define SH_SKYLIGHT` 启用 `deferred4_a.csh`＋`imageStore` | 旧版进图曾报错。v1.4 默认启用 SH_SKYLIGHT，关闭后的整条路径未验证 |
| 5 | **Solas Shader** (`V3.10`) | 1991 万 | **A** | V3.10 新增 `!defined MC_OS_MAC` 关 `shadowcomp.csh`＋CGL 通过 | V3.10 默认路径通过预筛，进图待验 |
| 6 | **Bliss Shaders** (`v2.1.2`) | 1667 万 | **A** | `LPV_ENABLED` 默认关＋CGL 通过 | 另测过 v2.1.1。v2.1.2 保持 LPV 关闭 |
| 7 | **MakeUp - Ultra Fast** (`9.6b`) | 1536 万 | **A** | 最高 `#version 120`＋CGL 通过 | 9.6b 有进图记录，可试轻量预设 |
| 8 | **Rethinking Voxels** (`r0.1-beta9`) | 1420 万 | **C** | `iris.features.required=CUSTOM_IMAGES SSBO COMPUTE_SHADERS`（31 个 `.csh`） | 体素光追硬依赖 Compute＋SSBO，纯苹果 GL 4.1 不可用 |
| 9 | **Mellow** (`v3.5.1`) | 898 万 | **A** | `COLORED_LIGHTS 0` 默认关＋CGL 通过 | **保持彩色光照=0**，避免开启体素洪泛光 |
| 10 | **Super Duper Vanilla** (`1.3.9.h2`) | 878 万 | **A** | 最高 `#version 330`＋CGL 通过 | 原版风格候选（自带 1 个 Colorwheel 专用 `.csh` 不影响常规管线） |
| 11 | **Insanity Shader** (`v1.650`) | 847 万 | **A** | 最高 `#version 120`＋CGL 通过 | 恐怖/暗黑向整合包常见，默认设置候选 |
| 12 | **AstraLex Shaders** (`V93.0`) | 608 万 | **U** | **`CGL SIGSEGV (-11)`** 苹果 GL 编译器在 `world0/final` 直接段错误 | 这次抽编发生一次段错误，建议暂时跳过 |
| 13 | **Miniature Shader** (`2.19`) | 554 万 | **A** | 最高 `#version 120`＋CGL 通过 | 极简轻量候选 |
| 14 | **Pastel Shaders** (`v1.200`) | 533 万 | **A** | 最高 `#version 120`＋CGL 通过 | 柔彩风格，默认设置候选 |
| 15 | **Nostalgia Shader** (`v5.1`) | 475 万 | **B** | 0 Compute/SSBO，18 个文件 `#version 430 compatibility` | 先核对原生 4.1 支持，未实测修改版本头的效果 |
| 16 | **Hysteria Shaders** (`v1.2.1`) | 387 万 | **A** | `COLORED_LIGHTS` 默认关＋CGL 通过 | **保持关闭彩色光照** |
| 17 | **Potato Shaders** (`v1.0d`) | 361 万 | **A** | 最高 `#version 400`＋CGL 通过 | 低配友好，默认设置候选 |
| 18 | **Kappa Shader** (`v5.3`) | 359 万 | **B** | 0 Compute/SSBO，273 个 `#version 430`＋1 个 `450` | 默认版本头超限，未验证改写方案 |
| 19 | **Spooklementary** (`v2.0.4`) | 354 万 | **A** | 继承 Complementary 的 `MC_OS_MAC` 回退＋CGL 通过 | 恐怖主题候选 |
| 20 | **VanillAA** (`1.3`) | 348 万 | **A** | 最高 `#version 130`＋CGL 通过 | 轻量原版抗锯齿，默认设置候选 |
| 21 | **I Like Vanilla** (`v1.5.0b`) | 330 万 | **A** | `COLORED_LIGHTING_ENABLED 0` 默认关＋CGL 通过（`composite1`） | **保持关闭彩色光照** |
| 22 | **Vanilla Plus Shader** (`v3.3`) | 302 万 | **A** | 最高 `#version 400`＋CGL 通过 | 轻量原版增强，默认设置候选 |
| 23 | **Visual Vibrance** (`v0.3.5a`) | 281 万 | **C** | `iris.features.required=CUSTOM_IMAGES SSBO`（10 个 `.csh`） | 硬依赖 SSBO 与 Compute，纯苹果 GL 4.1 不可用 |
| 24 | **Noble Shaders** (`v1.9.9`) | 259 万 | **C** | `iris.features.required=SSBO COMPUTE_SHADERS`（8 个 `.csh`） | 硬依赖 SSBO 与 Compute，纯苹果 GL 4.1 不可用 |
| 25 | **BSL Shaders - Classic** (`v10.0`) | 256 万 | **A** | `MULTICOLORED_BLOCKLIGHT` 默认关＋CGL 通过 | 保持多色方块光关闭 |
| 26 | **Shrimple** (`v0.12`) | 229 万 | **C** | `iris.features.required=COMPUTE_SHADERS CUSTOM_IMAGES`（83 个 `.csh`） | 重度计算着色器管线，纯苹果 GL 4.1 不可用 |
| 27 | **Bloop Shaders** (`1.8.0-Alpha-3`) | 205 万 | **A** | `LPV_ENABLED` 默认关（连带关 `world1/shadow`）＋CGL 通过 | **保持关闭 LPV**（且仍为 Alpha 版） |
| 28 | **FastPBR** (`v2.0`) | 202 万 | **C** | `iris.features.required=SSBO COMPUTE_SHADERS CUSTOM_IMAGES`（26 个 `.csh`） | 硬依赖 SSBO 与 Compute，纯苹果 GL 4.1 不可用 |
| 29 | **E-LITE shaders** (`5.1.5`) | 189 万 | **A** | 最高 `#version 130`＋CGL 通过（MakeUp 改版） | 低负载轻光影候选 |
| 30 | **Clarity** (`1.1.4`) | 159 万 | **C** | `iris.features.required=CUSTOM_IMAGES COMPUTE_SHADERS`（6 个 `.csh`，最高 `#version 460`） | 虽名字轻量但后处理强依赖 Compute，纯苹果 GL 4.1 不可用 |

## 其他已有记录

- Sildur's Vibrant Shaders v1.50 High、Helian-MMCO v0.6.12 通过静态检查和抽编，未单独跑长测。
- Derivative Main d24.4.14 原包存在 GL 4.1 不支持的依赖。实验性的[转换工具](../tools/derivative_gl41.py)会写出新文件。转换版的测试不能替原包背书。

## 检查自己的版本

```bash
python3 tools/mac_mc_doctor.py --shaders-only "/path/to/shader.zip" --cgl
python3 tools/mac_mc_doctor.py --shaders-only "/path/to/shaderpacks" --cgl --md
```

如果旁边有同名 `.zip.txt`，检查时会考虑其中的选项。批量报告默认以编号区分各包。要在本机定位文件，可加 `--local`，请勿转发详情。只有在 macOS 上才能执行 CGL 抽编。实际画面和性能仍需在游戏里确认。

[返回玩家指南](guide-v1-human.md) · [查看技术说明](guide-v1-ai.md)
