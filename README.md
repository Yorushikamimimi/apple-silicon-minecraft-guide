# Apple Silicon Mac 的 Minecraft Java 调优指南

**[进入交互体验](https://yorushikamimimi.github.io/apple-silicon-minecraft-guide/)**　·　[下载离线完整版](https://github.com/Yorushikamimimi/apple-silicon-minecraft-guide/releases/download/v2026.12.31/mc-apple-silicon-2026.12.31.zip)　·　[版本与校验值](https://github.com/Yorushikamimimi/apple-silicon-minecraft-guide/releases/tag/v2026.12.31)

开光影以后想保留清晰的文字，先看 BMC4 的超分对照。飞过新地形时突然卡住，先比较去程和回程。测试机是接电的 16 英寸 MacBook Pro，M5 Pro、48 GB。其他芯片、内存和散热条件下的帧率需要另测。

[玩家指南](docs/guide-v1-human.md) · [技术参数与逐轮数据](docs/guide-v1-ai.md) · [30 款光影兼容预筛](docs/shader-compatibility-2026.md) · [26.4 实测与原始记录](docs/bench/26.4-m5-pro/README.md)

[![同一机位的林地木屋，拖动分界线比较 GGTU 85% 和 FSR 1 80%。右侧为 210 秒探索段的帧率。](docs/bench/bmc4-preview/compare.webp)](https://yorushikamimimi.github.io/apple-silicon-minecraft-guide/#still)

## BMC4 飞 45 分钟，画面和帧率怎么选？

[![BMC4 六圈实测。FSR 1 80% 均帧 81.37，GGTU 85% 均帧 72.31。超过 50 毫秒的帧分别有 8 次和 3 次。](docs/bench/bmc4-preview/summary.svg)](https://yorushikamimimi.github.io/apple-silicon-minecraft-guide/#stability)

**想要更高的平均帧率，且能自行编译补丁，可以先试 FSR 1 80%。** 想省去编译，GGTU 85% 是另一个选择。这次 GGTU 超过 50 毫秒的帧少了 5 次。四轮里有两轮遇到大量内存交换，剩下每档仅一轮，无法判断哪套长期更稳。

**自己看画面**　点击上方实拍图可直接对照。若网络较慢，下载[离线完整版](https://github.com/Yorushikamimimi/apple-silicon-minecraft-guide/releases/download/v2026.12.31/mc-apple-silicon-2026.12.31.zip)，完整解压后双击 `index.html`。无需启动游戏。网页文件也可在 [gh-pages 分支](https://github.com/Yorushikamimimi/apple-silicon-minecraft-guide/tree/gh-pages)查看。

- [静态对照](https://yorushikamimimi.github.io/apple-silicon-minecraft-guide/#still)可以拖动分界线看木屋和黄叶，也可以对比相同比例的两个方案。
- [动态盲测](https://yorushikamimimi.github.io/apple-silicon-minecraft-guide/#motion)把五段实拍逐帧对齐，左右位置逐镜随机。先选自己喜欢的一侧，再揭晓。压缩回放仅供观察。
- [长测曲线](https://yorushikamimimi.github.io/apple-silicon-minecraft-guide/#stability)默认展示可比的两轮。勾选受干扰记录可以看另外两轮。附[数字样本](docs/bench/bmc4-preview/samples.json.gz)和[离线复算脚本](docs/bench/bmc4-preview/replay.py)。

## 第一次飞过新地形时，超分能快多少？

2026 年 12 月 27 日，输出 3456×2234，Complementary Reimagined r5.8.1 的 MacBook Medium 预设。每档只跑一轮。下表节选同一批次的 210 秒探索段。

| 世界渲染 | 平均 FPS | 1% 低帧 | 超过 50 ms |
|---|---:|---:|---:|
| 原生 100% | 63.84 | 29.57 | 3 帧 |
| GGTU Classic 85% | 74.03 | 35.15 | 1 帧 |
| FSR 1 80%（RenderScale GL 4.1 补丁） | 83.89 | 39.47 | 1 帧 |

这两档都保留原生界面。GGTU 85% 的内部画面更大，FSR 1 80% 这轮更快。两边渲染比例不同，不能据此比较算法本身或判断长时间稳定性。低帧统一用 1000 除以第 99 百分位帧间隔（毫秒）。

**已经用上 GGTU 的玩家**可以先保留现有设置。12 月 22 日的另一批同为 74% 的对照中，补丁版去程低帧 47.54，GGTU 诊断轮 46.13，按显示值相差 1.41 FPS。未打补丁的一轮均帧虽有 103.66，实际退回普通缩放。

## 从哪里开始

- **游戏卡顿**。按[玩家指南](docs/guide-v1-human.md)在独立副本里排查地图配色、区块生成、Java 和内存。保留原实例与存档，结果不好就切回去。
- **原版 26.4**。先看[日用设置](docs/bench/26.4-m5-pro/guide.md)或[英文报告](docs/bench/26.4-m5-pro/en.md)。Iris 与 Pure Metal 的画面和负载不同，限 120 的日用飞行也不能与上限 260 的定点转视角直接比较。
- **光影加载失败**。先查[对应版本的兼容表](docs/shader-compatibility-2026.md)。预筛通过后还要确认游戏中确实加载了目标光影。

## 在本地体检

用 Python 3 在仓库根目录运行[只读体检器](tools/mac_mc_doctor.py)。实例、整合包归档和独立光影 ZIP 的检查方式不同。

```bash
python3 tools/mac_mc_doctor.py "/path/to/instance" --md
python3 tools/mac_mc_doctor.py "/path/to/pack.mrpack" --json
python3 tools/mac_mc_doctor.py --shaders-only "/path/to/shader.zip" --cgl
python3 tools/mac_mc_doctor.py "/path/to/instance" --log "/path/to/instance/logs/latest.log"
```

默认不读日志。最后一条命令额外检查 GGTU Classic 和 FSR 1 的运行记录。只选该实例刚结束的一次完整日志。若有回退、配置关闭或证据不足，先排查原因。检查结果无法代替实际画面。

文本、Markdown 和 JSON 默认隐藏本机路径及文件名。自行核对后只摘录必要字段。`--local` 会保留本机细节，请勿转发。不要上传账号文件、原始日志或整合包。

## 工具和边界

- [体检器合成测试](tools/test_mac_mc_doctor.py)不依赖个人实例。[光影源码检查](tools/shader_audit.py)用于进一步排查。
- [RenderScale 补丁](patches/renderscale-gl41.patch)供源码构建使用。核对实际安装包是否包含[对应修复](https://github.com/Zolo101/RenderScale/pull/128)。
- [Derivative 转换工具](tools/derivative_gl41.py)会写出新的 ZIP。请先读[版本和使用限制](docs/guide-v1-ai.md)，仅处理有权使用的本地文件。

本项目原创代码、补丁和文档按 MIT 许可提供。实测画面用于展示设置和性能差异。游戏、模组、光影及画面中的第三方内容归各自权利人所有。仓库不含游戏本体、模组安装包、光影包或存档。

NOT AN OFFICIAL MINECRAFT PRODUCT. NOT APPROVED BY OR ASSOCIATED WITH MOJANG OR MICROSOFT.
