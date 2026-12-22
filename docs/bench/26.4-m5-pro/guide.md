# Mac 上的 Minecraft 26.4 光影配置指南

这套配置在 M5 Pro 上开中档光影，三段飞行平均约 120 帧。[看实测和限制](README.md)。如果只想要高帧率，先试下面的基础组，跳过光影和辅助模组。

## 1. 确认游戏目录

在 HMCL 中新建独立游戏目录，选择 Minecraft Java 26.4、Fabric Loader 0.20.1 和 ARM64 Java 25。测试使用 Temurin 25.0.5.1，最大堆 6 GiB。进入主菜单后退出。在启动器里打开这个实例的游戏目录，确认能看到 options.txt。

已有实例先备份 saves、mods、config 和 options.txt。未开启版本隔离时，多个版本可能共用 mods。不要把不同版本的模组混放。

## 2. 按需要把 Fabric 版 JAR 放入 mods

|用途|本次使用的版本|
|---|---|
|基础|Fabric API 0.169.5、Sodium 0.9.4|
|中档光影|[Pure Metal 1.3.0](https://github.com/imCinq/pure-metal/releases/tag/v1.3.0)，单独使用，不与 Iris 同装|
|地图与方块信息|[Xaero 小地图 26.6.4](https://modrinth.com/version/RtnsXSIr)、[世界地图 1.47.5](https://modrinth.com/version/b2k8JmOb)、[Jade 26.4.3](https://modrinth.com/version/cyoM09gp)|
|食物与配方|[AppleSkin 3.0.10](https://modrinth.com/version/isur8gjV)、[JEI 32.5.0.10](https://modrinth.com/version/XLNF54ot)、[MezzConfig 0.7.4](https://modrinth.com/version/rwxkWbVa)|
|其他优化|[Lithium 0.27.1](https://modrinth.com/version/8yeb3Imo)、[FerriteCore 9.0.0](https://modrinth.com/version/d5ddUdiB)、[EntityCulling 1.12.3](https://modrinth.com/version/kPeEL9g4)|

完整文件名和 SHA-256 见[实测清单](daily-120.json)。本次 JEI 32.5.0.12 与 AppleSkin 的食物提示发生冲突，换回 32.5.0.10 后恢复。升级时先在副本里验证。

## 3. 设置画面

全屏使用屏幕原生分辨率（本机 3456×2234），渲染后端选默认，视距和模拟距离都设 12，关闭改进透明度和垂直同步，帧率上限 120。测试时仅在最小化后限制帧率，日常离开电脑时建议最小化或退出。

使用 Pure Metal 时，退出游戏，在游戏目录下的 `config/puremetal.properties` 中更新以下两项，保留其他设置。

```properties
shaders=medium
renderScale=100
```

## 4. 确认效果和回退

新建临时世界，看方块阴影、转身和飞行是否流畅。装了食物与配方组时，在背包和 JEI 中分别悬停苹果，检查饥饿与饱和度图标。想确认后端，可在 logs/latest.log 搜索 `Using graphics backend Metal`。

如果画面异常或无法进世界，先退出游戏，移出最后一批新增的 JAR，再恢复原有配置。使用独立目录时直接切回原实例，保留存档。
