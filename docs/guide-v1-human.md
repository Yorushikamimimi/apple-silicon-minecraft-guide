# Apple Silicon Mac 玩《我的世界》实测调优指南（人看大白话版）

> **懒人快捷通道**：
> 1. **3 秒先体检再动手**：拿到任意整合包（HMCL / Prism / Modrinth App 实例或 `.mrpack` / CurseForge `.zip`）或光影包，先在终端跑一行纯只读体检（绝不改文件、绝不碰账号）：
>    ```bash
>    python3 tools/mac_mc_doctor.py /path/to/你的实例或整合包 --cgl
>    ```
> 2. **交给 AI 一对一配参数**：把体检结果（加 `--json` 或 `--md`）连同同目录的 [**AI 投喂完整数据版 (`guide-v1-ai.md`)**](guide-v1-ai.md) 一起丢给 ChatGPT / Gemini / Claude，告诉它你的 **Mac 型号、内存大小、玩的整合包和想不想开光影**，让它直接给你开专属配置单（里面已经写死了“防 AI 乱抄 Windows 毒教程”的黑名单）。

---

## 一、为什么 Mac 玩 MC 整合包老是又卡又掉帧？

很多 M1–M5 Mac 玩家照着网上的 Windows 教程折腾半天，结果帧率没涨反跌，甚至直接崩溃。问题不是你的电脑性能不行，而是 **Mac 有三个 Windows 没有的死穴**：

1. **屏幕像素量太恐怖**：16 寸 MacBook Pro 原生分辨率是 `3456×2234`（772 万像素，是 1080p 的 **3.7 倍**）。开光影后显卡要算的像素直接暴涨，很多人看着帧率不低但画面“一顿一顿”，其实是老驱动在高分辨率下剧烈抖动。
2. **苹果把老版图形接口（OpenGL）永久锁死在 4.1**：很多热门光影（比如国创 `Derivative`、`Photon`）和超分模组一上 Mac 就报错黑屏，或者悄悄失效退化成模糊拉伸。
3. **120 Hz 屏幕的“限帧 120”是个坑**：在 MacBook Pro 的 120 Hz 屏幕上，你在游戏里设“限帧 120”或开“垂直同步”，实测会被压死在 **~109 帧**，根本跑不满 120 Hz。

下面这份指南里每一条建议，都是我们在一台 **MacBook Pro M5 Pro（48 GB）** 上用固定飞行路线、逐帧实测几十轮、连同卡顿诊断工具一起校对出来的结果。核心原则只有一条：**尽量不阉割光影特效、不把游戏界面文字弄糊，把真实流畅度拉到最高。**

---

## 二、30 秒对号入座：你直接抄哪套作业？

| 你现在玩什么 | 推荐直接照抄这套 | 大致效果（M5 Pro 实测参考） |
|---|---|---|
| **MC 26.4+（新版本原版/轻模组）** | 直接看「第三节」：装原生 Metal 光影 `Pure Metal 1.3.0` | 原生 3.5K 开中档光影，稳锁 **120 帧** |
| **1.20.1 大整合包（16 / 24 GB 内存，求稳省事）** | 全屏改 **2K (`2560×1600`)** + **8 GB 科学内存参数** + 改掉地图卡顿坑 | BMC4 自带光影 **116–119 帧**，卡顿几乎清零 |
| **1.20.1 大整合包（想要原生 3.5K 清晰度，不碰任何闭源插件）** | 保持 **3.5K** + 开源 **`RenderScale`（Mac GL 4.1 补丁版）** 或 **`GGTU`（只开空间超分、关假帧插帧）** | BMC4 自带光影从 68 帧飙到 **95–99 帧（+45%）**，文字/背包 100% 3.5K 锐利 |
| **1.20.1 大整合包（发烧友冲极限帧率 / 免改直跑 `Photon` & `Derivative`）** | 进阶可选（见「第六节」风险提示）：**`GLA 1.3.0`** + `RenderScale` | BMC4 原生 3.5K 飙到 **117–118 帧（+72%）**，接近跑满 120 Hz 屏 |
| **1.12.2 / 1.16.5 / 1.7.10 老整合包** | 看「第七节」（含 1.12.2 `Cleanroom` & `RLCraft` 本机实测排雷 + 1.16.5 上游核查） | 纯净 1.12.2 `Cleanroom` 2560×1440 **340 帧**；避开 RLCraft 5 重闪退坑与 macOS 27 `LWJGL 2` 黑屏坑 |

> **先说老实话（硬件边界）**：实测机是 48 GB M5 Pro。如果你是 **16/24 GB 内存、M1–M4 基础款，或无风扇 MacBook Air**，绝对帧率会按显卡算力打折，Air 长玩还会发热降频；但下面这些**避坑项、8 GB 内存参数、超分提速比例和 120 Hz 限帧规律**所有苹果芯片 Mac 通用。

---

## 三、新版本（MC 26.4+）：别用 OpenGL，直接上原生 Metal

新版本已经有针对苹果芯片重写的原生 Metal 渲染模组，性能比老架构高出一大截：

1. **装对版本**：用启动器新建独立实例，选 **MC 26.4 + Fabric + 苹果芯片原生（ARM64）Java 25**，内存给 **6 GB** 就够。
2. **装对核心模组**：`Fabric API` + `Sodium` + **`Pure Metal 1.3.0`**（它自带 Metal 光影，**千万别和 Iris 一起装，装了会冲突**）。
3. **常用辅助模组实测避坑**：`Lithium`、`FerriteCore`、`EntityCulling`、`Xaero 大小地图`、`Jade`、`AppleSkin`、`JEI` 都能一起跑。注意 **JEI 用 `32.5.0.10`**（升级到 `32.5.0.12` 会把 AppleSkin 食物饥饿提示搞报错）。
4. **画面设置**：原生全屏、视距 12、关垂直同步，在 `config/puremetal.properties` 里选 `shaders=medium`、`renderScale=100`。实测连续飞 21 分钟稳稳 **120 帧**，整机功耗才约 64 W。

---

## 四、主力大整合包（1.20.1 / 1.21.1）：4 步起飞

### 第 1 步：换对 Java 和内存参数（16/24 GB 玩家必看）

- **第一条铁律：一定要用 ARM64（Apple Silicon 原生）版 Java**，千万别用 x86（Intel 转译）版，否则白丢一大截性能。
- **第二条铁律：Java 17 千万别盲开 ZGC！** 网上很多人吹 ZGC 不卡顿，但我们在 1.20.1（Java 17）实测打开 `-XX:+UseZGC` 后，内存暴涨到近 **26 GB**，大卡顿反而翻倍。
- **16 / 24 GB 通用稳妥方案（8 GB 堆科学调优 G1）**：
  很多人只改 `-Xmx8G`，结果大整合包每分钟照样卡好几次——因为默认起步内存太小、分区太碎。把下面这一整行原样贴进启动器的 **JVM 参数**里（**适用于 1.20.1 Forge / 通用大包**）：
  ```text
  -Xms8G -Xmx8G -XX:+UseG1GC -XX:+DisableExplicitGC -XX:+AlwaysPreTouch -XX:+ParallelRefProcEnabled -XX:G1HeapRegionSize=8M -XX:+UnlockExperimentalVMOptions -XX:G1NewSizePercent=30 -XX:G1MaxNewSizePercent=40 -XX:G1ReservePercent=15 -XX:G1MixedGCCountTarget=8 -XX:InitiatingHeapOccupancyPercent=20 -XX:MaxGCPauseMillis=30
  ```
  - **实测效果**：BMC4 里 >33 毫秒的大卡顿从 **17 次暴降到 3 次（-82%）**，效果直接追平分 12 GB 内存，还不额外多吃内存。（小提醒：16 GB 机器开游戏前关掉不用的 Chrome 标签，避免系统内存吃紧。）
- **Fabric 整合包专属福利（Java 21 + 分代 ZGC，8 GB）**：
  如果你玩的是 **1.20.1 Fabric 整合包**（比如《乌托邦探险之旅》），可以换用 **ARM64 Java 21**，参数直接精简成这一行：
  ```text
  -Xms8G -Xmx8G -XX:+UseZGC -XX:+ZGenerational
  ```
  - **实测效果**：乌托邦均帧涨近 **7%**，**内存回收卡顿直接降到 `0.0 ms`**，总内存占用约 12.1 GB（比 Java 17 ZGC 省一半），实玩体感极其丝滑。
  - **别乱套 Forge**：大型 1.20.1 Forge 包（尤其像 BMC4 这种带跨端桥接 `Sinytra Connector` 的）换 Java 21 容易启动报错，老实用上面的 Java 17 + 8 GB 调优 G1 就行。

### 第 2 步：解开 120 Hz 限帧锁，选好“清晰度 vs 帧率”路线

先改一个设置：**关闭垂直同步（VSync）**。如果你想要真正跑满 120 Hz 的跟手手感，把游戏内**最大帧率拉到 140 或无上限**；如果你想让风扇更安静、省电约 17 W，再设回 120（实际跑 ~109 帧）。

接着，**在不阉割光影特效的前提下**，按你的喜好二选一（以下均为 BMC4 自带 `Complementary r5.8.1 · MacBook Medium` 实测）：

1. **图省事零折腾 → 全屏分辨率选 `2560×1600`（2K）**
   - 直接从 68 帧飙到 **116–119 帧**，大卡顿几乎清零。唯一小代价是文字和远景比原生 3.5K 稍微柔和一点。
2. **既要原生 3.5K 锐利文字、又不想碰闭源插件 → 保持 3.5K 全屏 + 真超分模组**
   - 原理很简单：让游戏世界画面按 **74%** 渲染，再用真正的边缘锐化超分算法（AMD FSR1 / MEASU+MCAS）拉回 3.5K，同时**背包、血条、文字全程保持 100% 原生 3.5K 像素**。
   - **实测两条纯开源/零闭源路线**：
     - **路线 ①：`GGTU`（`ForgeGGTU 1.2.5` / Fabric `GGTU 5.2.5`，下载即用、零编译门槛）**（纯 Java + GLSL，零原生闭源库）
       - 配置要点：选 **空间超分 `CLASSIC`（`MEASU+MCAS`）**，缩放设 **74%**，**一定把假帧插帧关掉（`frameGenMode = OFF`）**。
       - 实测均帧 **94.0 / 96.1 FPS（+40%）**，大卡顿减少 **97%**，乌托邦 3.5K 实玩同样非常顺滑。
     - **路线 ②：开源 `RenderScale` + 纯 Mac GL 4.1 补丁（9 行修复，Forge + Fabric 双端实测通过，帧率更高）**（已给上游提 PR：[Zolo101/RenderScale#128](https://github.com/Zolo101/RenderScale/pull/128)，补丁见本仓 [renderscale-gl41.patch](../patches/renderscale-gl41.patch)）
       - **Forge 端实测（BMC4 3.5K + Complementary）**：均帧 **98.3 / 99.7 FPS（+44.5%）**，1% 最低帧 **47.5 / 48.9（+49.5%）**，大长帧仅 1–4 次（>50ms 为 **0 次**）。
       - **Fabric 端实测（乌托邦 3.5K + Unbound & Euphoria 重光影）**：去程 **66.5 → 98.1 FPS（+47.6%）**、回程 **53.9 → 79.2 FPS（+47.0%）**、转头 **55.1 → 82.1 FPS（+49.1%）**，回程 >33ms 长帧从 **332 次骤降到 3 次（-99.1%）**！1:1 像素核验画面锐利、文字/HUD 100% 原生 3.5K。
       - *(前置与现状提醒：需要同时装前置模组 **`Cloth Config API`**，Fabric 1.20.1 需加载器 `>= 0.19.2`。原版 `2.0.0-beta.1/beta.2` 在 Mac 原生驱动下会报错退回模糊拉伸，等上游合并 PR #128 发新版后即可直下；不想自己编译的普通玩家先用上面的路线 ① `GGTU`。)*

### 第 3 步：Mac 选光影 3 秒排雷（不进游戏就知道能不能跑）

苹果原生 OpenGL 4.1 不支持计算着色器（`.csh`）和 4.3+ 版本写法；而且有些光影里虽藏着 `.csh`，但作者已经写了 `MC_OS_MAC` 自动回退，光看文件列表容易误杀。直接看榜单或跑本仓的只读体检脚本最稳：

- **直接查现成榜** → [**《2026 Apple Silicon 热门光影红黑榜（Modrinth Top 30）》**](shader-compatibility-2026.md)（快照 `2026-12-25`，**20 绿灯 / 2 仅版本头 / 7 红灯 / 1 驱动崩溃**）：
  - **实测稳跑的主力光影**：`Complementary Reimagined`（最稳首选）、`Complementary Unbound`（较吃显卡）、`Bliss`（默认关 LPV）、`MakeUp - UltraFast 9.6b`（轻快百帧）；另外老版曾报错的 **`Solas` 升到 `V3.10` 后官方已经修好 Mac 兼容**。
  - **7 款默认绿灯但千万别手痒的开关**：`BSL`、`BSL Classic`、`Bliss`、`Mellow`、`Hysteria`、`I Like Vanilla`、`Bloop` 只有**关着“彩色方块光 / LPV / 体素洪泛光”**才是绿灯，一开就会触发 Compute 报错。
  - **高危避雷**：`AstraLex V93.0` 会直接把苹果 CGL 编译器打成段错误（`SIGSEGV`），建议避开；`Photon`、`Rethinking Voxels`、`Visual Vibrance`、`Noble`、`Shrimple`、`FastPBR`、`Clarity` 在纯苹果 GL 4.1 下默认均为红灯硬伤。
- **任意新光影 3 秒自查（不启动游戏、无需装 Xcode）**：
  ```bash
  python3 tools/mac_mc_doctor.py --shaders-only --cgl /path/to/你的光影包.zip
  ```
- **国创 `Derivative` 光影（乌托邦等国内大包自带）**：原版因写了 `#version 450` 在 Mac 必报错；不想装闭源驱动的话，可用本仓的 `tools/derivative_gl41.py` 对自备原包一键生成兼容版本（已在 Iris / Oculus / Mekalus 三端实测全通，86–103 帧）。

### 第 4 步：必改的 4 个整合包真卡顿 + 千万别白装的黑名单

#### 先治这 4 个一针见血的真坑
1. **Xaero 世界地图百毫秒大卡顿（跨版本通病）**：在地图设置或 `config/xaero/world-map/profiles/default.cfg` 里把 **`block_colors` 改成 `1`**（老版配置文件在 `config/xaeroworldmap.txt`，对应 `colours:1`；若整合包里还有 `defaultconfigs/` 同名文件也要同步改）。BMC4 实测把 >100 毫秒的卡顿从 **113 次直接清零到 0 次**！我们随机盲测 7 套跨 `1.20.1 / 1.21.1`（Fabric / Forge / NeoForge）热门新包，凡带 Xaero 的 **100% 默认都踩了这个雷**。
2. **BMC4 开光影后台疯狂报错**：游戏里输入 `/flywheel backend off` 关掉 Flywheel 后端，解决 Mac 纹理单元不够用的报错。
3. **《乌托邦》/《BMC4》长途飞图突然大瞬移**：这两个整合包自带的旧版 `Supplementaries 3.1.43` 有路牌同步加载区块卡死 Bug。升级到 **`Supplementaries 3.1.45+`** 后，JFR 实测路牌卡死直接归零。
   - *补充破案*：乌托邦升级后若开创造/鞘翅高速狂飞新图，偶尔还会有一次短瞬移——JFR 已抓到真凶，是 **`Repurposed Structures` / `Lithostitched` 生成超大建筑时撞上 `Tectonic` 复杂地形计算**（单块耗时 3–7 秒），**不是 Mac 特有 Bug**。正常走路骑马遇不到；爱狂飞新图的话，装个 `Chunky` 挂机提前把周围区块生好就彻底没了。
4. **《逆转未来》卡加载进不去**：按官方 2.3.3 排坑说明，把 `config/fml.toml` 里的 `maxThreads` 从 `-1` 改成 **`1`**。

#### 实测避雷黑名单（别浪费时间装）
- **`PureScale 1.4.0`**：反编译+实测实锤，只要一开光影就是**假超分**（先全屏算完再缩糊再放大），白忙活。
- **`Slipstream 0.3.1`（1.20.1）**：Forge 默认版起不来；强开 `direct` 模式会让大卡顿暴涨 **7–20 倍**（64 次 → 453~1307 次），现阶段别碰。
- **`ScalableLux`**：只支持 MC 1.21+，**没有 1.20.1 版**。
- **开着 3.5K 光影显卡 100% 满载时盲装 `ImmediatelyFast` / `EntityCulling`**：实测帧率涨幅 **不到 0.5%**（它们救的是实体爆棚的 CPU 卡顿，救不了 3.5K 光影显卡瓶颈）。
- **盲改 `cpu_render_ahead_limit`（3→1）**：实测对 3.5K 锯齿和最低帧毫无改善。

---

## 五、五大 1.20.1 热门整合包实测参考表

> 均为 M5 Pro（48 GB）插电固定长途飞行实测；标注 `*` 为早期 120 限帧下测得（不限帧会更高）。

| 整合包 | 光影与核心方案 | 分辨率 | 平均帧 | 1% 最低帧 | 体验点评 |
|---|---|---|---:|---:|---|
| **Better MC [BMC4]** | 自带 `Complementary r5.8.1` | 2560×1600 | **116–119** | 56–58 | 8G 调优 G1 大长帧仅 3 次，最省心 |
| **Better MC [BMC4]** | 同上 + **开源 `RenderScale` GL4.1 补丁** | **3456×2234** | **98–100** | **48–49** | **纯开源零闭源首选**，3.5K 锐利近百帧 |
| **Better MC [BMC4]** | 同上 + **`GGTU` 空间超分（关插帧）** | **3456×2234** | **94–96** | 42–44 | 零闭源、免打补丁即用 |
| **Better MC [BMC4]** | 同上 + 进阶 **`GLA` + `RenderScale`** | **3456×2234** | **117–118** | **57–62** | 进阶极限档，近满 120 Hz |
| **乌托邦探险之旅** | 自带 `Unbound + Euphoria` + **开源 `RenderScale` Fabric GL4.1 补丁** | **3456×2234** | **98 / 79** | **48 / 40** | 零闭源纯 GL4.1，均帧 +47%，回程长帧 **-99%** |
| **乌托邦探险之旅** | `Derivative-MacGL41` + `GGTU` + Java 21 分代 ZGC 8G | **3456×2234** | **95 / 76** | 40 / 35 | 纯原生实玩验收通过，GC 卡顿 0 ms |
| **乌托邦探险之旅** | 进阶 `GLA` 直跑原版 `Derivative` / `Photon 1.2a` | 2560×1600 | **116 / 108** | 51 / 47 | 免改光影百帧直跑 |
| **落幕曲** | 自带 `Reimagined r2.0.3` | 2K / 3.5K | **111*** / 74 | 75 / 37 | 2K 极顺，3.5K 建议配超分 |
| **愚者** | 自带 `SuperDuperVanilla`（POTATO） | 3.5K / 2K | **108*** / 107* | 76 / 81 | 2K 整机功耗低至 **37.6 W**，极其凉快 |
| **逆转未来** | 自带 `Unbound r5.7.1`（HIGH） / `MakeUp` | 2560×1600 | 80 / **110*** | 40 / 66 | 自带 HIGH 很吃显卡，建议降一档预设或开超分 |

---

## 六、进阶可选：`GLA 1.3.0`（发烧友破墙，风险务必先看清）

如果你不满足于 99 帧、或者就是想**一字不改直接跑 `Photon` / 原版 `Derivative` 这类高版本光影**，目前有一个叫 **`GLA`（1.3.0）** 的模组能绕开苹果 OpenGL 4.1 限制：

- **实测有多猛**：BMC4 原生 3.5K 单开 `GLA` 就能把帧率从 68 帧拉到 **82 帧（+20%）、锯齿抖动直降 94%**；叠加 `RenderScale` 直接解锁半精度 FP16 FSR1，飙到 **117–118 帧**；在乌托邦上零修改百帧直跑 `Photon 1.2a` 和原版 `Derivative`。
- **你必须接受的 3 个风险（所以不把它当默认方案）**：
  1. **核心底层库是闭源的**：虽然经过 Modrinth 官方团队审过源码才上架，但 `libgla.dylib` 对玩家不公开源码。在意安全或只用纯开源软件的玩家，请直接跳过它，用上面「第四节」的纯开源方案。
  2. **绑定 macOS 系统版本**：系统大升级后可能需要等作者更新；在 macOS 27.2.1 上必须配环境变量 `GLA_FEATURES=force:on` 才会启用。
  3. **严禁加 `names:on`**：实测一旦加上 `GLA_FEATURES=force:on,names:on`，会触发苹果底层驱动递归锁，直接被系统强杀闪退。

---

## 七、老版本整合包（1.12.2 实测排雷 + 1.16.5 / 1.7.10 上游核查）

- **1.12.2【本机 M5 Pro 已实测】**：
  - **纯净 / 现代兼容 1.12.2 → 直接用 `Cleanroom 0.7.21-alpha` + `Fugue` + `Scalar` + 原生 ARM64 Java 25**：实测 **10.35 秒**冷启动直接进世界，原生 Retina 2x 渲染（`2560×1440`）无光影稳态 **340.8 FPS**（1% Low **174.9 FPS**，长帧 0 次），整机功耗仅 **37.5 W**，彻底告别 Rosetta 2 与老驱动闪退。（注：`Celeritas` 作者不发官方预编译 JAR，`GGTU`/`RenderScale`/`GLA` 三大超分均不支持 1.12.2。）
  - **重度老魔改包（如 `RLCraft 2.9.3` 187 模组）→ 别瞎折腾 `Cleanroom`，稳妥走 Rosetta 2 Java 8**：
    - 实测在 `Cleanroom 0.7.21-alpha + Java 25` 下连闯 4 关（补 `Scalar`、老 `Forgelin` 换 `Forgelin-Continuous`、排 `Bloodmoon` / `Fugue #138`、排 `Phosphor`）后，最终卡死在核心建筑模组 `RecurrentComplex` 的 Java 25 字节码校验崩溃（`ClassFormatError`），无法原汁原味运行。
    - 走 **Rosetta 2 + x86_64 Java 8 + Forge 2860** 可 0 改模组一次启通 187 模组至主菜单（58.9 秒）；**但注意两个必看避坑**：① RLCraft 官方明确**严禁装 `VanillaFix` 和 `BetterFPS`**（网传二手教程常误推）；② 原版古老 `lwjgl-2.9.2` 在 macOS 27 上若启动时直接设非默认窗口或强制全屏，极易丢 OpenGL 上下文报 `glGenLists returned 0` 崩，建议用带社区修补 LWJGL 2 的 **Prism Launcher**，或默认窗口进游戏后再调。*(注：受 `lwjgl-2.9.2` 窗口上下文崩溃限制，暂未测得 Rosetta 与 Cleanroom 的同世界游戏内帧率直接差值。)*
- **1.16.5【上游一手核查，待本机实测】**：用支持自动替换 ARM64 LWJGL 3.3 的启动器（Prism / 新版 HMCL）+ 原生 **ARM64 Java 8/11** 摆脱 Rosetta；Forge 用 `Embeddium + Oculus + ModernFix + FerriteCore`，Fabric 用 `Sodium + Iris + Lithium + FerriteCore`，且 **`GGTU` 官方原生支持 1.16.5**（可跑 3.5K 真超分）；**别装 OptiFine**。
- **1.7.10（如 GTNH）【上游一手核查，待本机实测】**：用 **`LWJGL3ify`** + ARM64 Java 17/21 + **`Angelica`**（已合并 SDL GPU / KosmicKrisp macOS Vulkan 支持）。

---

## 附：怎么让 AI 帮你直接出专属方案？

先用本仓体检器给你的实例打一份只读报告（可选，但准确率翻倍）：
```bash
python3 tools/mac_mc_doctor.py /path/to/你的实例或整合包 --cgl --md
```
然后把这份体检输出连同同目录下的 [**`guide-v1-ai.md`**](guide-v1-ai.md) 一起上传或粘贴给你的 AI 助手，只发一句话：
> “请严格按这份 Mac 实测指南和我的体检报告，帮我配一份最稳的优化方案。我的电脑是【M? 芯片 / ? GB 内存 / 屏幕尺寸】，我玩的是【MC 版本 + 整合包名 + 加载器】，我的偏好是【要原生清晰度 / 要省电安静 / 不碰闭源插件】。”
