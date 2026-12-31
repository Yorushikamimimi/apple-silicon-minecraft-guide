# Apple Silicon Mac 玩 Minecraft Java 版实测调优指南

**BMC4 想保留清晰的界面，可以先试 GGTU 85%。** 已有适配补丁或愿意自己编译，想再多几帧，可以试 FSR 1 80%。喜欢原生的清晰度、现在玩着也顺，就保留原生。下面有同机位画面和 45 分钟长测，可先对照再决定。

本页实测机为插电的 16 英寸 MacBook Pro，M5 Pro、48 GB、macOS 27.2.1。其他芯片、16/24 GB 机型和无风扇 Air 的帧率、内存余量和长时间表现待测。**先选一个问题，改一项再复测。**

| 你遇到的问题 | 先试什么 | 代价或限制 |
|---|---|---|
| MC 26.4 想开光影 | Fabric + Pure Metal 中档，或单独用 Iris 搭配喜欢的光影 | 两套画面不同，分开装 |
| BMC4 开光影吃力 | 先试全屏 2560×1600 | 文字和远景也会变软 |
| 希望保留原生界面 | 先试免编译的 GGTU 空间超分，关闭插帧 | 世界画面按较低分辨率渲染，留意暗角、树叶和移动时的闪烁 |
| 帧率高但偶尔停住 | BMC4 先查地图配色，乌托邦先比第一次探索与原路返回 | 短测和平均帧率可能漏掉卡顿 |

## 先备份，再做只读检查

退出游戏，在启动器里确认当前实例的独立游戏目录。保留原实例和存档备份，记下 Java、内存、启动参数及环境变量，在**不共享存档、模组和配置的副本**里试。出问题就退出并切回原实例。若改过原配置，先移出新加入的模组，再恢复原文件、光影预设和启动设置。别用试验存档覆盖原档。

可选体检。在项目根目录打开终端，替换引号内的路径。先用 `--help` 核对版本。

```bash
python3 tools/mac_mc_doctor.py --help
# 单个实例目录、Modrinth .mrpack 或 CurseForge 整合包 ZIP
python3 tools/mac_mc_doctor.py "/path/to/instance" --md
# 单个光影 ZIP 或光影目录要加 --shaders-only。--cgl 在 Mac 上额外抽查编译
python3 tools/mac_mc_doctor.py --shaders-only "/path/to/shader.zip" --cgl
# 仅查已解包的单个实例，显式指定这次启动的完整日志
python3 tools/mac_mc_doctor.py "/path/to/instance" --log "/path/to/instance/logs/latest.log"
```

**分享前先检查。** 支持 `--local` 的新版默认脱敏，仍可能漏掉私人信息。旧版报告和 `--local` 本地诊断原文请勿转发。向他人或 AI 求助时，只摘录必要的机型、内存、版本、设置和检查结论，去掉用户名、路径、服务器地址、聊天、令牌和其他标识。不要上传账号文件、整份日志或实例。可附[技术指南](guide-v1-ai.md)，说清你想改善什么、哪些设置要保留。

## BMC4 的三种选择

打开[静态对照](https://yorushikamimimi.github.io/apple-silicon-minecraft-guide/#still)。先拖分界线看屋檐、黄叶和雪线，再去[动态盲测](https://yorushikamimimi.github.io/apple-silicon-minecraft-guide/#motion)看穿林和转头时叶片会不会闪。每个镜头独立换边，点「看原生」可以核对细节。压缩会影响观感，播放速度也不代表游戏帧率。

### 连续飞 45 分钟

2026 年 12 月 27–28 日，BMC4 1.20.1，原生输出 3456×2234，自带 Complementary Reimagined r5.8.1，MacBook Medium 预设。下表每档各一轮，包含第一圈探索和后五圈原路复飞。另有两轮遇到大量内存交换，在[长测曲线](https://yorushikamimimi.github.io/apple-silicon-minecraft-guide/#stability)里可单独查看。

| 设置 | 平均 FPS | 1% 低帧 | 超过 50 毫秒的帧 | 第 6 圈比第 2 圈 |
|---|---:|---:|---:|---:|
| GGTU 85% | 72.31 | 34.90 | 3 次 | −0.22 FPS |
| 补丁版 FSR 1 80% | 81.37 | 39.10 | 8 次 | +0.16 FPS |

**FSR 1 这一轮均帧快 12.5%，GGTU 这一轮超长帧更少。** 每次超过 50 毫秒都计一帧，连续几帧可能只感觉到一次卡顿。两轮估算整机功耗都约 85 瓦。不同渲染比例会改变工作量，一轮数据也不足以预测长时间生存体验。

在独立副本里二选一，别同时装两套。退出游戏后先备份配置，只改对应字段。

- **免编译**。本次使用 ForgeGGTU 1.2.5，在 `config/resolutionscaler.json` 选 `CUSTOM`，设置 `customRenderScale=0.85`、`upscaleMode=CLASSIC`、`frameGenMode=OFF`。
- **补丁版**。本次使用 RenderScale 2.0.0-beta.1 的 GL 4.1 补丁构建。在 `config/renderscale.json5` 把 `scale` 和 `irisScale` 都设为 `0.80`，关动态目标帧率，启用 FSR，关闭强制双线性。进入世界后按下方日志方法确认实际生效。

另一次 12 月 27 日短测只看首次探索的 210 秒。原生 63.84 FPS、GGTU 85% 为 74.03、FSR 1 80% 为 83.89。原生没有参加上表的 45 分钟长测。[七档短测明细](guide-v1-ai.md)包含相同比例下的比较。

### 两边都用 74% 时，差多少？

2026-12-22，Forge 1.20.1、Java 17、堆上限 12 GiB，原生输出 3456×2234，自带 Complementary Reimagined r5.8.1，MacBook Medium 预设，苹果 OpenGL 4.1。表中数对为**去程 / 回程**，各约 210 秒，不含转头。

| 方案 | 平均 FPS | 1% low（FPS） | 超过 1/30 秒的帧数 |
|---|---:|---:|---:|
| 原生渲染 | 67.74 / 69.33 | 31.99 / 32.46 | 37 / 27 |
| ForgeGGTU 1.2.5，74%，关插帧（诊断轮） | 94.01 / 96.06 | 46.13 / 47.46 | 2 / 0 |
| RenderScale，74%，GL 4.1 补丁，FSR 1 FP32 | 98.34 / 99.66 | 47.54 / 48.88 | 4 / 1 |

低帧按第 99 百分位帧时间的倒数计算，越高越好。旧表低帧口径不一致，本表已统一复算。按表中去程数字相减，47.54 − 46.13 = 1.41 FPS。各轮独立生成世界，GGTU 还自动关闭了暗角。表中测的是游戏提交帧的节奏，屏幕实际显示和手感另看。

- **省事**。不加超分模组，直接把全屏改成 2560×1600。另一轮同预设、12 GiB 堆的均帧为 116.19 / 118.90 FPS。确认实际像素，不能只看窗口大小。
- **保留原生大小的界面**。GGTU 选 `CLASSIC`、自定义 74%、`frameGenMode=OFF`。这里的 74% 是世界画面宽、高各取 74%。同存档另拍的静态画面中，两种超分都比原生略糊，FSR 1 的锐化感更明显。运动观感请在自己的副本里比较。
- **已经会编译或有对应修复版**。RenderScale 需匹配加载器的 Cloth Config API，所测 Fabric 1.20.1 版还需 Fabric Loader ≥ 0.19.2。核对[上游 PR #128](https://github.com/Zolo101/RenderScale/pull/128)的修复是否进入所用发行包。[本地补丁](../patches/renderscale-gl41.patch)用于源码，不能直接放进 mods。两种超分请分开试。

### 怎样确认这次真的用了超分

进测试世界，确认光影和预设，走动、转身后退出。下一次启动前，核对该实例的 `logs/latest.log`，从**最后一次加载或重载**看到结尾。体检器不会自动找日志。`--log` 需要普通、非链接的完整 UTF-8 `.log` 文件，最大 8 MiB。日志超过 24 小时、时间异常、早于有关改动、被截断或无法对应本轮，都按证据不足处理。

| 你看到的情况 | 怎么判断 |
|---|---|
| 先有 `FSR1: using FP32`，后有 `using the standard blit` | 已回退到普通缩放。历史未打补丁的一轮去程有 103.66 FPS，也不能计为 FSR 1 |
| 配置开启 FSR 且未强制双线性缩放，本轮目标光影加载成功，有 FP32，之后无编译失败、停用或回退 | 符合所测补丁版的生效条件，仍要看实际画面 |
| GGTU 的 `config/resolutionscaler.json` 里 `upscalingEnabled=false` | 配置关闭。版本正确、插帧关闭都不能证明超分已开 |
| GGTU 配置已开 | 所测 Forge 版的 `CLASSIC` 模式要查 `TemporalUpscaler: world target` 的尺寸和比例，以及随后的 `denoise`、`measu`、`mcas` 记录。只有配置或上次运行的日志，先别判成功 |

## MC 26.4 的光影与日常模组

新建 Fabric 0.20.1 实例，选 ARM64 Java 25，本机堆上限 6 GiB。用 Fabric API 和 Sodium 打底。**Pure Metal 与 Iris 分开装**。Pure Metal 1.3.0 在 `config/puremetal.properties` 设 `shaders=medium`、`renderScale=100`，视距与模拟距离均为 12，关垂直同步。日志可查 `Using graphics backend Metal`。

- 同为 3456×2234、帧率上限设 260，定点转圈三次取中位数。Iris + Complementary Reimagined 为 68.66 FPS，Pure Metal 中档为 175.27 FPS。光影效果和负载不同，无法把差值单独归功于渲染后端。
- 另用含 Pure Metal 在内的 12 个日常模组，限 120，三段 30 秒飞行平均 119.87–119.98 FPS，低帧约 90–93。约 21 分钟重复路线未见持续掉速，长期生存和多人待测。AppleSkin 3.0.10 与 JEI 32.5.0.12 的食物提示冲突，换回 32.5.0.10 后恢复。见[实测数据](bench/26.4-m5-pro/README.md)和[完整配置](bench/26.4-m5-pro/guide.md)。

## 大整合包的 Java、内存和限帧

先按整合包要求选 Java。BMC4 用 ARM64 Java 17，乌托邦 Fabric 1.20.1 另测过 Java 21。1.21.1 按包要求核对 Java 21 和模组兼容性。HMCL 3.17.3 自定义 Java 设置的 `javaType` 应为 `CUSTOM`，小写可能回到自动选择。启动后核对实际 Java 版本和架构。

- **BMC4**。2560×1600、8 GiB 堆，默认 G1 与成组调参后的去程均帧为 115.35 → 115.14，低帧 55.02 → 54.33。改善在去返长帧合计 17 → 3 次。各一轮，无法归功于某个参数。调优组启动即预分配 8 GiB，Java 常驻内存峰值约 12 GiB。内存紧张时保留原设置，别跳过整合包内存警告。
- **乌托邦**。2560×1600、Unbound r5.7.1 + Euphoria 1.8.1，Java 21、8 GiB 堆下，G1 换分代 ZGC，去程 124.59 → 125.49 FPS，Java 常驻内存峰值 8.83 → 12.10 GiB。最长回收暂停去返为 0.026 / 0.024 毫秒。均为诊断轮，内存紧时不宜为这点差距换回收器。
- **乌托邦的超分另测**。同款光影、3456×2234、Java 17、8 GiB 堆，每程仅 120 秒，原生和补丁版 FSR 1 去程 66.45 → 98.12 FPS，回程 53.86 → 79.16 FPS，回程长帧 332 → 3 次。另一轮 GGTU 用 Java 17、12 GiB 堆，每程 210 秒，94.54 / 76.04 FPS。这些诊断轮不能互相排名，也不能当作 Java 21 实玩成绩。
- **限帧**。BMC4 配 MakeUp、2560×1600 的短测中，限 120 或开垂直同步时约 109 FPS，关同步限 140 时约 130 FPS，整机估算功耗比限 120 高约 17.6 W。每档一轮。26.4 日常组限 120 能接近 120，先测自己的组合。

[技术指南](guide-v1-ai.md)保留了完整参数、各轮编号和其他整合包数据。一次只用一套回收器，避免和启动器重复设置堆大小。

## 按症状排查

| 症状 | 在副本里怎么试 |
|---|---|
| BMC4 探索一段时间后频繁卡住 | 备份正在用的 `config/xaero/world-map/profiles/default.cfg`，将 `block_colors = 0` 改为 `1`。地图颜色会变。无光影新地形 210 秒，超过 100 毫秒的长帧从 113 次降到 0 次，复测也为 0 次。旧版查 `config/xaeroworldmap.txt` 的 `colours:1`。检查 `defaultconfigs/`，别盲改所有默认值。另三包只查到相同设置，没测到同样的卡顿 |
| BMC4 开光影报 `shadowcolor0` 纹理单元不足 | 记录原值，试 `/flywheel backend off`，复查报错和机械渲染 |
| 乌托邦高速探索突然跳位 | 核对 Supplementaries 与 Moonlight Lib 兼容性。测试版 3.1.45 未再抓到旧路牌搜索，但复杂结构和地形生成仍可能阻塞。先重走同一路线。Chunky 预生成会占时间和磁盘，效果待测 |
| 逆转未来启动卡死 | 按 2.3.3 的说明检查 `config/fml.toml` 的 `maxThreads = 1`，该版可能已设。未单独复现 |

## 光影兼容与老版本

- 先看[光影兼容表](shader-compatibility-2026.md)。苹果 OpenGL 4.1 下，有些光影带计算着色器但会在 Mac 上跳过。A 级只代表候选，静态检查和 CGL 抽编都无法证明进游戏生效。BSL、Bliss 等先保持彩色方块光或 LPV 关闭。AstraLex V93.0 曾触发 CGL 编译崩溃，建议跳过。
- Derivative Main d24.4.14 可用 `tools/derivative_gl41.py` 从自备原件生成实验副本。GLA 1.3.0 含闭源原生库，与系统版本有关，默认跳过。本机搭配 `names:on` 曾连续崩溃。不要只为更高的跑分启用。
- 1.12.2 纯净 Cleanroom + Fugue + Scalar + ARM64 Java 25 能进世界。RLCraft 2.9.3 在同方案遇到 RecurrentComplex 错误。Rosetta 2 + x86_64 Java 8 + Forge 2860 默认窗口仅验证到主菜单，不能据此判断进图性能。避免添加 VanillaFix 或 BetterFPS。
- 1.16.5 的 ARM64 LWJGL 适配和 1.7.10 的 LWJGL3ify + Angelica 只作候选，未在本机实测。
