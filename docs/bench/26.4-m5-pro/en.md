# Minecraft 26.4 on an M5 Pro with shaders at 120 FPS

[中文](README.md) · December 18, 2026

**Pure Metal on Medium at native resolution averaged 119.87–119.98 FPS in three capped flights.** The 1% lows fell to 90–93 FPS. This is a short single-player result on one Mac. Extended survival sessions, multiplayer and other chips remain untested.

## Choosing a shader configuration

Each setup used Fabric API 0.169.5 and Sodium 0.9.4. After a 50-second warm-up, the camera rotated 360° in 30 seconds three times in one session, with about four seconds between runs. Each column shows the median of three runs. The game stored maxFps as 260 and recorded rates above that value.

|Configuration|Mean FPS|1% low|0.1% low|Java RSS (GiB)|
|---|---:|---:|---:|---:|
|Vulkan without shaders|669.19|386.37|178.97|2.38|
|Iris 1.12.5 + Complementary Reimagined r5.10.1|68.66|62.72|60.24|2.76|
|Pure Metal 1.3.0 Medium, native|175.27|137.66|130.88|2.11|
|Pure Metal 1.3.0 Medium, MetalFX Temporal at 75%|147.07|127.11|121.56|2.08|

Native Medium ran about 19% faster than the 75% configuration here. For players who prefer Complementary, 60 FPS looks like a reasonable starting target. The shader effects differ, so the comparison cannot isolate the cost of the rendering backend.

## Flying with the full setup

With the [12-mod loadout](daily-120.json) and a 120 FPS cap, each segment ran once for 30 seconds. The camera returned to the start for about ten seconds between segments. Spectator flight covered 20 blocks per second. The last eight chunks east had no entries in the starting save.

|Segment|Mean FPS|1% low|Longest interval (ms)|
|---|---:|---:|---:|
|Stationary rotation|120.00|105.06|11.04|
|600 blocks south|119.87|90.36|29.66|
|600 blocks east|119.87|91.70|29.76|
|Repeat east|119.98|92.87|14.40|

Two of 14,410 intervals exceeded 16.67 ms. None exceeded 33.33 ms. The repeat flight had a shorter worst interval, but a single pass cannot establish why.

## Sustained flight

One AC-powered session lasted about 21 minutes including warm-up. The same 12 mods ran with a stored fov of 0.35. We sampled one rotation, one southbound flight and 28 eastbound flights for 30 seconds each, with ten-second gaps. That gives about 15 minutes of [frame samples](endurance.csv.gz).

Segment means ranged from 119.76 to 119.99 FPS. Comparing repeated eastbound flights in rounds 4–12 and 22–30, median FPS held at 119.88 and 119.91, with median 1% lows of 91.92 and 92.17. Six of 108,004 intervals exceeded 16.67 ms, all on the first southbound and eastbound flights. The longest reached 21.07 ms. Repeated flights cannot predict continuous exploration of new terrain.

Peak Java RSS reached 3.30 GiB. All 619 thermal state samples were nominal. We did not measure chip temperature. The change in accumulated system load divided by the change in sample count suggests roughly 63.6 W over 19 minutes, including pauses and other system activity. This estimate lacks external meter calibration.

## Reproducing the numbers

- Apple M5 Pro, 48 GiB, macOS 27.2.1, AC power, Automatic mode. ARM64 Temurin 25.0.5.1, 6 GiB maximum heap, Fabric Loader 0.20.1. Fullscreen 3456×2234, render and simulation distances 12, short-run fov 0.0, VSync and improved transparency off.
- Each launch used a fresh copy of the same world, seed `-4953692208966999560`, clear weather, fixed noon, start (0.5, 140, 0.5), facing south at 15° pitch. Previously generated chunks affect results. We excluded all 12 initial runs affected by idle throttling.
- Run `python3 replay.py` here with Python 3.9+ to recompute 109,895 intervals across 16 short segments and 108,004 across 30 endurance segments. Each row of [frames.csv.gz](frames.csv.gz) contains a group, a round number and all Fabric END_MAIN timestamps in nanoseconds relative to that round’s start. Groups follow table order (vulkan, iris, pm, pmfx), then daily.
- Mean FPS divides the interval count by elapsed seconds. Lows are reciprocals of nearest-rank P99 and P99.9 frame times. Render callbacks measure engine throughput. The display may show fewer frames.
- Java RSS was sampled every two seconds and summarized by the median of run medians. Repeated and inconsistent short-run system power readings preclude a power ranking. The frame archive contains no memory or temperature samples.
