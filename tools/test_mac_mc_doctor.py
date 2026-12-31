"""Synthetic tests for tools/mac_mc_doctor.py."""
from __future__ import annotations

import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch
import zipfile

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools import mac_mc_doctor as doc


def make_jar(path: Path, entries: dict[str, bytes | str]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w") as z:
        for name, body in entries.items():
            z.writestr(name, body.encode("utf-8") if isinstance(body, str) else body)
    return path


def make_macho(path: Path, cpu_type: int) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    # 64-bit little-endian Mach-O header (magic 0xfeedfacf + cputype)
    path.write_bytes(struct.pack("<II", 0xFEEDFACF, cpu_type) + b"\x00" * 64)
    return path


def find_findings(report: dict, *, module: str | None = None, key: str | None = None, level: str | None = None):
    out = []
    for f in report.get("findings", []):
        if module and f["module"] != module:
            continue
        if key and f["key"] != key:
            continue
        if level and f["level"] != level:
            continue
        out.append(f)
    return out


class SyntheticDoctorTests(unittest.TestCase):
    def test_refuses_accounts_json_direct_and_zip(self):
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            acc = d / "accounts.json"
            acc.write_text('{"secret": true}', encoding="utf-8")
            with self.assertRaises(ValueError):
                doc.inspect_path(acc)

            uacc = d / "user-accounts.json"
            uacc.write_text('{"secret": true}', encoding="utf-8")
            with self.assertRaises(ValueError):
                doc.read(uacc)

            zpath = d / "bad.zip"
            with zipfile.ZipFile(zpath, "w") as z:
                z.writestr("accounts.json", '{"secret": true}')
            with zipfile.ZipFile(zpath) as z:
                with self.assertRaises(ValueError):
                    doc.member(z, "accounts.json")

    def test_hmcl_custom_casing_and_arch_and_memory(self):
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            arm_java = make_macho(d / "jdk21/bin/java", 0x0100000C)
            (d / "jdk21/release").write_text('JAVA_VERSION="21.0.5"\n', encoding="utf-8")
            x86_java = make_macho(d / "jdk17_x86/bin/java", 0x01000007)
            (d / "jdk17_x86/release").write_text('JAVA_VERSION="17.0.12"\n', encoding="utf-8")

            # Case 1: lowercase "custom" + x86_64 Java -> FAIL on both
            inst_bad = d / "BadHMCL"
            (inst_bad / ".hmcl/config").mkdir(parents=True)
            (inst_bad / "BadHMCL.json").write_text(
                json.dumps({"id": "BadHMCL", "inheritsFrom": "1.20.1", "libraries": [{"name": "net.fabricmc:fabric-loader:0.18.4"}]}),
                encoding="utf-8",
            )
            (inst_bad / ".hmcl/config/instance-game-settings.json").write_text(
                json.dumps(
                    {
                        "overrideProperties": ["runningDirectory", "javaType", "customJavaPath"],
                        "javaType": "custom",
                        "customJavaPath": str(x86_java),
                        "autoMemory": True,
                        "minMemory": 1024,
                        "maxMemory": 12288,
                        "noOptimizingJVMOptions": False,
                        "jvmOptions": "",
                    }
                ),
                encoding="utf-8",
            )
            make_jar(
                inst_bad / "mods/renderscale-2.0.0-beta.1-fabric+1.20.1.jar",
                {
                    "fabric.mod.json": json.dumps({"id": "renderscale", "version": "2.0.0-beta.1"}),
                    "assets/renderscale/shaders/include/ffx_a.glsl": "#version 420 core\n",
                },
            )
            rep_bad = doc.inspect_path(inst_bad, ram=16)
            self.assertEqual(rep_bad["launcher"], "HMCL")
            self.assertEqual(rep_bad["minecraft"], "1.20.1")
            self.assertEqual(rep_bad["loader"], "fabric")
            self.assertTrue(find_findings(rep_bad, module="A", key="javaType", level="FAIL"))
            self.assertTrue(find_findings(rep_bad, module="A", key="JavaPath", level="FAIL"))
            self.assertTrue(find_findings(rep_bad, module="A", key="Xms/Xmx MiB", level="WARN"))
            self.assertTrue(find_findings(rep_bad, module="B", key="Fabric Loader", level="FAIL"))
            self.assertTrue(find_findings(rep_bad, module="B", key="RenderScale #version 410", level="WARN"))

            # Case 2: uppercase "CUSTOM" + arm64 Java 21 + ZGC + patched RenderScale + loader 0.20.1 -> PASS
            inst_ok = d / "GoodHMCL"
            (inst_ok / ".hmcl/config").mkdir(parents=True)
            (inst_ok / "GoodHMCL.json").write_text(
                json.dumps({"id": "GoodHMCL", "inheritsFrom": "1.20.1", "libraries": [{"name": "net.fabricmc:fabric-loader:0.20.1"}]}),
                encoding="utf-8",
            )
            (inst_ok / ".hmcl/config/instance-game-settings.json").write_text(
                json.dumps(
                    {
                        "overrideProperties": ["runningDirectory", "javaType", "customJavaPath"],
                        "javaType": "CUSTOM",
                        "customJavaPath": str(arm_java),
                        "autoMemory": False,
                        "minMemory": 8192,
                        "maxMemory": 8192,
                        "noOptimizingJVMOptions": True,
                        "jvmOptions": "-XX:+UseZGC -XX:+ZGenerational",
                    }
                ),
                encoding="utf-8",
            )
            make_jar(
                inst_ok / "mods/renderscale-2.0.0-beta.1-fabric+1.20.1-gl41.jar",
                {
                    "fabric.mod.json": json.dumps({"id": "renderscale", "version": "2.0.0-beta.1"}),
                    "assets/renderscale/shaders/include/ffx_a.glsl": "#version 410 core\n",
                },
            )
            rep_ok = doc.inspect_path(inst_ok, ram=48)
            self.assertTrue(find_findings(rep_ok, module="A", key="javaType", level="PASS"))
            self.assertTrue(find_findings(rep_ok, module="A", key="JavaPath", level="PASS"))
            self.assertTrue(find_findings(rep_ok, module="A", key="GC", level="PASS"))
            self.assertTrue(find_findings(rep_ok, module="B", key="Fabric Loader", level="PASS"))
            self.assertTrue(find_findings(rep_ok, module="B", key="RenderScale #version 410", level="PASS"))

    def test_prism_and_modrinth_app_and_defaultconfigs_shadowing(self):
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            arm_java = make_macho(d / "jdk17/bin/java", 0x0100000C)
            (d / "jdk17/release").write_text('JAVA_VERSION="17.0.21"\n', encoding="utf-8")

            # Prism instance with config OK but defaultconfigs still bad
            prism = d / "PrismPack"
            (prism / ".minecraft/config/xaero/world-map/profiles").mkdir(parents=True)
            (prism / ".minecraft/defaultconfigs/xaero/world-map/profiles").mkdir(parents=True)
            (prism / "instance.cfg").write_text(
                f"JavaPath={arm_java}\nMinMemAlloc=8192\nMaxMemAlloc=8192\n"
                "JvmArgs=-XX:+UseG1GC -XX:G1HeapRegionSize=8M -XX:MaxGCPauseMillis=30\n",
                encoding="utf-8",
            )
            (prism / "mmc-pack.json").write_text(
                json.dumps(
                    {
                        "components": [
                            {"uid": "net.minecraft", "version": "1.20.1"},
                            {"uid": "net.minecraftforge", "version": "47.4.0"},
                        ]
                    }
                ),
                encoding="utf-8",
            )
            (prism / ".minecraft/config/xaero/world-map/profiles/default.cfg").write_text("block_colors = 1\n", encoding="utf-8")
            (prism / ".minecraft/defaultconfigs/xaero/world-map/profiles/default.cfg").write_text("block_colors = 0\n", encoding="utf-8")
            (prism / ".minecraft/config/ggtu.json").write_text('{"frameGenMode": "2X"}\n', encoding="utf-8")
            (prism / ".minecraft/options.txt").write_text("enableVsync:true\nmaxFps:120\n", encoding="utf-8")
            make_jar(
                prism / ".minecraft/mods/supplementaries-1.20-3.1.43-forge.jar",
                {"META-INF/mods.toml": '[[mods]]\nmodId="supplementaries"\nversion="3.1.43"\n'},
            )
            make_jar(
                prism / ".minecraft/mods/slipstream-0.3.1.jar",
                {"META-INF/mods.toml": '[[mods]]\nmodId="slipstream"\nversion="0.3.1"\n'},
            )
            make_jar(
                prism / ".minecraft/mods/gla-1.3.0.jar",
                {"META-INF/mods.toml": '[[mods]]\nmodId="gla"\nversion="1.3.0"\n'},
            )

            rep = doc.inspect_path(prism, ram=24)
            self.assertEqual(rep["launcher"], "Prism/MultiMC")
            self.assertTrue(find_findings(rep, module="A", key="GC", level="PASS"))
            self.assertTrue(find_findings(rep, module="B", key="Supplementaries", level="FAIL"))
            self.assertTrue(find_findings(rep, module="B", key="slipstream", level="WARN"))
            self.assertTrue(find_findings(rep, module="B", key="gla", level="WARN"))
            self.assertTrue(find_findings(rep, module="C", key="enableVsync", level="WARN"))
            self.assertTrue(find_findings(rep, module="C", key="maxFps", level="WARN"))
            self.assertTrue(find_findings(rep, module="C", key="frameGenMode", level="WARN"))
            xaero_hits = find_findings(rep, module="C", key="block_colors")
            self.assertEqual({f["level"] for f in xaero_hits}, {"PASS", "FAIL"})

            # Modrinth App profile.json (1.21.1 NeoForge)
            mr_app = d / "MRApp"
            mr_app.mkdir()
            (mr_app / "profile.json").write_text(
                json.dumps(
                    {
                        "game_version": "1.21.1",
                        "loader": "neoforge",
                        "loader_version": "21.1.90",
                        "memory": {"minimum": 8192, "maximum": 8192},
                        "java": {"extra_arguments": "-XX:+UseZGC -XX:+ZGenerational"},
                    }
                ),
                encoding="utf-8",
            )
            rep_mr = doc.inspect_path(mr_app, ram=32)
            self.assertEqual(rep_mr["launcher"], "Modrinth App")
            self.assertEqual(rep_mr["minecraft"], "1.21.1")
            self.assertEqual(rep_mr["loader"], "neoforge")
            self.assertEqual(rep_mr["java_target"], 21)
            self.assertTrue(find_findings(rep_mr, module="A", key="GC", level="PASS"))

    def test_mrpack_and_curseforge_zip_and_1122_cleanroom(self):
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            # Modrinth .mrpack
            mrpack = d / "sample.mrpack"
            with zipfile.ZipFile(mrpack, "w") as z:
                z.writestr(
                    "modrinth.index.json",
                    json.dumps(
                        {
                            "dependencies": {"minecraft": "1.21.1", "fabric-loader": "0.16.10"},
                            "files": [
                                {"path": "mods/sodium-fabric-0.6.13+mc1.21.1.jar"},
                                {"path": "mods/iris-fabric-1.8.8+mc1.21.1.jar"},
                                {"path": "mods/tectonic-3.0.12-fabric.jar"},
                                {"path": "mods/repurposed_structures-7.5.0.jar"},
                            ],
                        }
                    ),
                )
                z.writestr("overrides/config/xaeroworldmap.txt", "colours:0\n")
            rep_mr = doc.inspect_path(mrpack, ram=24)
            self.assertEqual(rep_mr["launcher"], "Modrinth Pack")
            self.assertEqual(rep_mr["minecraft"], "1.21.1")
            self.assertEqual(rep_mr["loader"], "fabric")
            self.assertTrue(find_findings(rep_mr, module="B", key="tectonic", level="WARN"))
            self.assertTrue(find_findings(rep_mr, module="C", key="colours", level="FAIL"))

            # CurseForge zip
            cfzip = d / "cfpack.zip"
            with zipfile.ZipFile(cfzip, "w") as z:
                z.writestr(
                    "manifest.json",
                    json.dumps(
                        {
                            "minecraft": {"version": "1.12.2", "modLoaders": [{"id": "cleanroom-0.7.21", "primary": True}]},
                            "overrides": "overrides",
                            "files": [{"projectID": 12345, "fileID": 67890}],
                        }
                    ),
                )
                z.writestr("overrides/mods/RecurrentComplex-1.4.8.5.jar", b"not-a-zip")
            rep_cf = doc.inspect_path(cfzip, ram=24)
            self.assertEqual(rep_cf["launcher"], "CurseForge")
            self.assertEqual(rep_cf["minecraft"], "1.12.2")
            self.assertEqual(rep_cf["loader"], "cleanroom")
            self.assertEqual(rep_cf["java_target"], 25)
            self.assertTrue(find_findings(rep_cf, module="B", key="projectID", level="INFO"))
            self.assertTrue(find_findings(rep_cf, module="B", key="recurrentcomplex", level="WARN"))

    def test_shader_preflight_mac_branches_and_compute_detection(self):
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            # A: Compute shader disabled on MC_OS_MAC -> A
            s_a = d / "mac_safe.zip"
            with zipfile.ZipFile(s_a, "w") as z:
                z.writestr(
                    "shaders/shaders.properties",
                    "#if !defined(MC_OS_MAC) && defined(IRIS_FEATURE_CUSTOM_IMAGES)\n"
                    "program.world0/deferred1.enabled = true\n"
                    "#else\n"
                    "program.world0/deferred1.enabled = false\n"
                    "#endif\n",
                )
                z.writestr("shaders/world0/deferred1.csh", "#version 430 core\nvoid main() { imageStore(img, ivec2(0), vec4(1.0)); }\n")
                z.writestr("shaders/world0/final.vsh", "#version 330 compatibility\nvoid main() { gl_Position = vec4(0.0); }\n")
                z.writestr("shaders/world0/final.fsh", "#version 330 compatibility\nvoid main() { gl_FragColor = vec4(1.0); }\n")
            res_a = doc.shader(s_a, cgl=False)
            self.assertEqual(res_a["grade"], "A")
            self.assertEqual(res_a["evidence_scope"], doc.SCOPE)
            self.assertIn("world0/deferred1.csh", res_a["disabled"])

            # B: No compute, only #version 430 -> B
            s_b = d / "ver430.zip"
            with zipfile.ZipFile(s_b, "w") as z:
                z.writestr("shaders/shadow.vsh", "#version 430 compatibility\nvoid main() { gl_Position = vec4(0.0); }\n")
                z.writestr("shaders/shadow.fsh", "#version 430 compatibility\nvoid main() { gl_FragColor = vec4(1.0); }\n")
            res_b = doc.shader(s_b, cgl=False)
            self.assertEqual(res_b["grade"], "B")

            # C: Default enabled compute shader (like Photon SH_SKYLIGHT) even when final.fsh is 330 -> C
            s_c = d / "compute_active.zip"
            with zipfile.ZipFile(s_c, "w") as z:
                z.writestr("shaders/lib/settings.glsl", "#define SH_SKYLIGHT\n")
                z.writestr("shaders/shaders.properties", "program.world0/deferred4_a.enabled = SH_SKYLIGHT\n")
                z.writestr("shaders/world0/deferred4_a.csh", "#version 430 core\nvoid main() { imageStore(colorimg4, ivec2(0), vec4(1.0)); }\n")
                z.writestr("shaders/world0/final.vsh", "#version 330 compatibility\nvoid main() { gl_Position = vec4(0.0); }\n")
                z.writestr("shaders/world0/final.fsh", "#version 330 compatibility\nvoid main() { gl_FragColor = vec4(1.0); }\n")
            res_c = doc.shader(s_c, cgl=False)
            self.assertEqual(res_c["grade"], "C")
            self.assertTrue(any("SH_SKYLIGHT" in r for r in res_c["reasons"]))

    def test_phase2_blind_fixes_backslash_canary_malformed_prop_texelfetch_and_dh_pair(self):
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            # 1. Windows backslash paths in .mrpack + Canary as Forge Lithium alias
            mr = d / "win_forge.mrpack"
            with zipfile.ZipFile(mr, "w") as z:
                z.writestr(
                    "modrinth.index.json",
                    json.dumps(
                        {
                            "dependencies": {"minecraft": "1.20.1", "forge": "47.2.17"},
                            "files": [
                                {"path": "mods\\embeddium-0.3.7+mc1.20.1.jar"},
                                {"path": "mods\\oculus-mc1.20.1-1.6.15a.jar"},
                                {"path": "mods\\canary-mc1.20.1-0.3.3.jar"},
                                {"path": "mods\\ferritecore-6.0.1-forge.jar"},
                                {"path": "mods\\modernfix-forge-5.14.0+mc1.20.1.jar"},
                                {"path": "mods\\ImmediatelyFast-Forge-1.2.10.jar"},
                                {"path": "mods\\entityculling-forge-1.6.2.jar"},
                            ],
                        }
                    ),
                )
            rep = doc.inspect_path(mr, ram=24)
            self.assertEqual(rep["jar_count"], 7)
            self.assertTrue(find_findings(rep, module="B", key="缺少优化候选", level="PASS"))

            # 2. Malformed #if in shaders.properties must not hide iris.features.required -> C
            s_mal = d / "malformed_prop.zip"
            with zipfile.ZipFile(s_mal, "w") as z:
                z.writestr(
                    "shaders/shaders.properties",
                    "iris.features.required = CUSTOM_IMAGES SSBO\n"
                    "#if BLOOM_QUALITY 0.75\n"
                    "size.buffer.colortex2 = 0.75 0.75\n"
                    "#elif BLOOM_QUALITY = 0.25\n"
                    "size.buffer.colortex2 = 0.25 0.25\n"
                    "#endif\n",
                )
                z.writestr("shaders/world0/final.vsh", "#version 330 compatibility\nvoid main() { gl_Position = vec4(0.0); }\n")
                z.writestr("shaders/world0/final.fsh", '#include "/inc.glsl"\nvoid main() { gl_FragColor = vec4(1.0); }\n')
                z.writestr("shaders/inc.glsl", "#version 430 compatibility\n")
            res_mal = doc.shader(s_mal, cgl=True)
            self.assertEqual(res_mal["grade"], "C")
            self.assertEqual(res_mal.get("cgl"), "版本超限，未送编译")

            # 3. Shader with no final.vsh/fsh (only dh_water + composite99) + texelFetch2D + legacy uniform sampler2D texture -> A with CGL
            s_nodh = d / "no_final_texelfetch.zip"
            with zipfile.ZipFile(s_nodh, "w") as z:
                z.writestr("shaders/basics/setting_defines.glsl", "#define COLORED_LIGHTING_ENABLED 0\n")
                z.writestr(
                    "shaders/shaders.properties",
                    "program.world0/shadowcomp.enabled = COLORED_LIGHTING_ENABLED\n",
                )
                z.writestr("shaders/world0/shadowcomp.csh", "#version 430 core\nvoid main() { imageStore(img, ivec2(0), vec4(1.0)); }\n")
                z.writestr("shaders/world0/dh_water.vsh", "#version 330 compatibility\nvoid main() { gl_Position = vec4(dhMaterialId); }\n")
                z.writestr("shaders/world0/dh_water.fsh", "#version 330 compatibility\nvoid main() { gl_FragColor = vec4(DH_BLOCK_WATER); }\n")
                z.writestr("shaders/world0/composite99.vsh", "#version 330 compatibility\nvoid main() { gl_Position = vec4(0.0); }\n")
                z.writestr(
                    "shaders/world0/composite99.fsh",
                    "#version 330 compatibility\nuniform sampler2D texture, colortex0;\n"
                    "void main() { gl_FragColor = texture2D(texture, vec2(0.0)) + texelFetch2D(colortex0, ivec2(0), 0); }\n",
                )
            res_nodh = doc.shader(s_nodh, cgl=True)
            self.assertEqual(res_nodh["grade"], "A")
            self.assertIn("world0/composite99.vsh/fsh 编译链接通过", res_nodh.get("cgl", ""))

    def test_cli_json_and_md_output_and_no_write_primitives(self):
        src = (ROOT / "tools/mac_mc_doctor.py").read_text(encoding="utf-8")
        # Guardrail: mac_mc_doctor.py must stay strictly read-only
        self.assertNotIn('.open("w"', src)
        self.assertNotIn(".open('w'", src)
        self.assertNotIn("write_text(", src)
        self.assertNotIn("write_bytes(", src)
        self.assertNotIn(".unlink(", src)

        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            (d / "options.txt").write_text("maxFps:120\n", encoding="utf-8")
            p_json = subprocess.run(
                [sys.executable, "-B", str(ROOT / "tools/mac_mc_doctor.py"), str(d), "--json"],
                capture_output=True,
                text=True,
                check=True,
            )
            payload = json.loads(p_json.stdout)
            self.assertEqual(payload["privacy"], "redacted")
            self.assertNotIn(str(d), p_json.stdout)
            self.assertTrue(find_findings(payload, module="C", key="maxFps", level="WARN"))

            p_md = subprocess.run(
                [sys.executable, "-B", str(ROOT / "tools/mac_mc_doctor.py"), str(d), "--md"],
                capture_output=True,
                text=True,
                check=True,
            )
            self.assertIn("# Mac MC 只读体检", p_md.stdout)
            self.assertIn("## 黄灯建议", p_md.stdout)


class SyntheticReportTests(unittest.TestCase):
    FP = "[15:35:11.636] [Render thread/INFO] [RenderScale/]: FSR1: using FP32\n"
    FALLBACK = "[Render thread/ERROR] [RenderScale/]: FSR1/grid downsampling/sharpening unavailable; using the standard blit\n"
    LOAD = "[Render thread/INFO] [net.minecraft.server.packs.resources.ReloadableResourceManager/]: Reloading ResourceManager: vanilla\n"
    TARGET = "[16:05:42.902] [Render thread/INFO] [TemporalUpscaler/]: TemporalUpscaler: world target 2938x1899 (scale=0.85)\n"
    STAGES = "".join("[Render thread/INFO] [TemporalUpscaler/]: TemporalUpscaler: собран проход "
                     + stage + " (GL-программа 502)\n" for stage in ("denoise","measu","mcas"))

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "PRIVATEplayer"
        self.config = self.root / "config"
        self.config.mkdir(parents=True)
        self.log = self.root / "logs/PRIVATElog.log"
        self.log.parent.mkdir()
        self.g = self.config / "resolutionscaler.json"
        self.f = self.config / "renderscale.json5"
        self.g.write_text('{"configVersion":1,"upscalingEnabled":true,"upscaleMode":"CLASSIC","frameGenMode":"OFF"}')
        self.f.write_text('{// test\n fsr: true, forceBilinear: false, irisScale: 0.8, scale: 0.8,}')
        make_jar(self.root / "mods/ForgeGGTU-1.2.5.jar", {})
        make_jar(self.root / "mods/renderscale-2.jar", {})

    def run_cli(self,*args,ok=True):
        res = subprocess.run([sys.executable,"-B",str(ROOT/"tools/mac_mc_doctor.py"),"--ram-gb","16",
                              *map(str,args)], capture_output=True,text=True,timeout=10)
        self.assertEqual(res.returncode,0 if ok else 2,res.stderr)
        return res.stdout + res.stderr

    def runtime(self,text,which="fsr1"):
        self.log.write_text(text,encoding="utf-8")
        return doc.inspect_path(self.root,log=self.log)["upscaling"][which]

    def test_no_auto_log_and_disabled_setting(self):
        self.g.write_text('{"upscalingEnabled": false, "frameGenMode":"OFF","configVersion":1}')
        self.log.write_text(self.FP)
        with patch.object(doc,"read_log",side_effect=AssertionError("unexpected log access")):
            rows = doc.inspect_path(self.root)["upscaling"]
        self.assertEqual(rows["fsr1"]["setting"],"enabled")
        self.assertEqual(rows["fsr1"]["runtime"],"unknown")
        self.assertEqual(rows["ggtu"]["setting"],"disabled")
        self.assertEqual(self.runtime(self.TARGET+self.STAGES,"ggtu")["runtime"],"unknown")
        self.assertIn("配置已关闭",self.run_cli(self.root))
        self.f.write_text('{"fsr": false, "forceBilinear":false}')
        self.assertEqual(self.runtime(self.FP)["setting"],"disabled")
        self.assertEqual(self.runtime(self.FP)["runtime"],"unknown")

    def test_last_fsr_load_only_and_fallback_wins(self):
        for text,expected in [
            (self.FP,"matched"), (self.FP.replace("FP32","FP16"),"matched"),
            (self.FP+self.FALLBACK,"fallback"), (self.FALLBACK+self.FP,"fallback"),
            (self.FP+"using the standard blit\n","fallback"),
            (self.FP+self.LOAD,"unknown"), (self.FALLBACK+self.LOAD+self.FP,"matched"),
            (self.FP+"Loading Minecraft 1.20.1\n","unknown"),
            ("[Render thread/INFO]: [CHAT] FSR1: using FP32\n","unknown"),
            (self.FP+self.TARGET,"unknown"), ("","unknown")]:
            with self.subTest(text=text):
                self.assertEqual(self.runtime(text)["runtime"],expected)
        self.f.write_text('{"fsr":true, "forceBilinear":true}')
        self.assertEqual(self.runtime(self.FP)["runtime"],"unknown")
        self.f.write_text('{"fsr":true, "forceBilinear":false,"scale":1.0}')
        self.assertEqual(self.runtime(self.FP)["runtime"],"unknown")
        self.f.write_text('{"fsr":"true", "forceBilinear":false}')
        self.assertEqual(self.runtime(self.FP)["setting"],"unknown")

    def test_ggtu_target_stages_failures_and_other_paths(self):
        success = self.TARGET+self.STAGES
        for text,expected in [(success,"matched"), (self.TARGET,"unknown"), (self.STAGES,"unknown"),
                              (success+self.LOAD+self.STAGES,"unknown"),(success+self.TARGET,"unknown"),
                              (success.replace("0.85","1.0"),"unknown"),(success.replace("measu","taau"),"unknown"),
                              (success+"TemporalUpscaler: сбой на пути кадра\n","failed")]:
            with self.subTest(text=text):
                self.assertEqual(self.runtime(text,"ggtu")["runtime"],expected)
        self.g.write_text('{"configVersion":1,"upscalingEnabled":true,"upscaleMode":"TAAU"}')
        self.assertEqual(self.runtime(success,"ggtu")["runtime"],"unknown")
        self.g.rename(self.config/"ggtu.json")
        (self.config/"ggtu.toml").write_text('upscalingEnabled = false')
        self.assertEqual(self.runtime(success,"ggtu")["setting"],"unknown")
        (self.config/"ggtu.json").rename(self.root/"unused")
        self.assertEqual(self.runtime(success,"ggtu")["setting"],"disabled")
        (self.config/"ggtu.toml").rename(self.root/"unused2")
        (self.root/"defaultconfigs").mkdir()
        (self.root/"defaultconfigs/ggtu.json5").write_text('{upscalingEnabled:true}')
        self.assertEqual(self.runtime(success,"ggtu")["setting"],"unknown")

    def test_stale_or_wrong_instance_not_matched(self):
        for old in ("2712月2000","2000-12-27"):
            copied = self.FP.replace("[15:", "["+old+" 15:")
            self.assertEqual(self.runtime(copied)["runtime"],"stale")
            self.assertEqual(self.runtime(copied+self.LOAD+self.FP)["runtime"],"matched")
        recent = self.FP.replace("15:35:11",time.strftime("%d%m月%Y %H:%M:%S"))
        self.assertEqual(self.runtime(recent)["runtime"],"matched")
        self.log.write_text(self.FP)
        for dt in (-86401,-30,120):
            when = time.time()+dt
            os.utime(self.log,(when,when))
            self.assertEqual(doc.inspect_path(self.root,log=self.log)["upscaling"]["fsr1"]["runtime"],"stale")
        (self.root/"mods").rename(self.root/"old")
        self.assertEqual(self.runtime(self.FP)["runtime"],"unknown")

    def test_instance_and_scale_must_agree(self):
        unrelated = self.root.parent/"B"/"logs"/"latest.log"
        unrelated.parent.mkdir(parents=True)
        unrelated.write_text(self.FP)
        with patch.object(doc,"read_log",side_effect=AssertionError("wrong instance")):
            self.assertEqual(doc.inspect_path(self.root,log=unrelated)["upscaling"]["fsr1"]["runtime"],"unknown")
        self.f.write_text('{"fsr":true, "forceBilinear":false}')
        self.assertEqual(self.runtime(self.FP)["runtime"],"unknown")
        settings = json.loads(self.g.read_text())
        for scale,expected in [(.80,"unknown"),(.85,"matched")]:
            self.g.write_text(json.dumps(dict(settings,preset="CUSTOM",customRenderScale=scale)))
            self.assertEqual(self.runtime(self.TARGET+self.STAGES,"ggtu")["runtime"],expected)

    def test_legacy_java_and_modern_renderer_conflict(self):
        java = make_macho(self.root/"PRIVATEruntime/bin/java",0x1000007)
        profile = self.root/"profile.json"
        profile.write_text(json.dumps(dict(game_version="1.12.2",loader="forge",java={"java_path":str(java)})))
        self.assertTrue(find_findings(doc.inspect_path(self.root),key="JavaPath",level="INFO"))
        profile.write_text(json.dumps(dict(game_version="26.4",loader="fabric")))
        for mod in ("puremetal","iris"):
            make_jar(self.root/f"mods/{mod}-1.jar",{"fabric.mod.json":json.dumps(dict(id=mod,version="1.0"))})
        self.assertTrue(find_findings(doc.inspect_path(self.root),key="渲染路线",level="WARN"))

    def test_read_log_guards_and_errors_never_echo_inputs(self):
        self.log.write_text(self.FP)
        alias = self.root/"PRIVATEalias.log"
        alias.symlink_to(self.log)
        hard = self.root/"PRIVATEhard.log"
        os.link(self.log,hard)
        large = self.root/"PRIVATElarge.log"
        with large.open("wb") as stream:
            stream.truncate((8 << 20) + 1)
        pack = make_jar(self.root/"PRIVATE.zip",{})
        for args in [(self.root,"--log",p) for p in [alias,hard,large,"accounts.json",pack,self.root/"PRIVATEmissing.log"]] + [
            (self.root, self.root,"--log",self.log), (self.root,"--log",self.log,"--shaders-only"),
            (self.root,"--log",self.log,"--log",self.log),
            (pack,"--log",self.log), (self.root,"--PRIVATEbad-option"), (self.root,"--ram-gb","PRIVATEINVALID"),
            (self.root/"PRIVATEunreadable","--json")]:
            out = self.run_cli(*args,ok=False)
            self.assertNotIn("PRIVATE",out)
            self.assertNotIn(str(self.root.parent),out)
            self.assertNotIn("Traceback",out)

    def test_private_nested_values_and_local_opt_in(self):
        (self.root/"instance-game-settings.json").write_text(json.dumps({
            "javaType":{"key":"PRIVATEuser"},"customJavaPath":"/PRIVATEjdk/bin/java","autoMemory":["PRIVATE"]}))
        make_jar(self.root/"mods/PRIVATEfile.jar",{
            "fabric.mod.json":json.dumps({"id":"PRIVATEid", "version":"PRIVATEversion"})})
        (self.config/"iris.properties").write_text("shaderPack=PRIVATEshader.zip\nenableShaders=true\n")
        (self.root/"options.txt").write_text("maxFps:PRIVATEoption\n")
        self.g.write_text('{"PRIVATEframegen":"PRIVATEoption"}')
        pack = make_jar(self.root/"shaderpacks/PRIVATEshader.zip",{
            "shaders/worldPRIVATE/final.csh":"#version 430 core\nvoid main() {}"})
        self.log.write_text(self.FP+"PRIVATElogdata\n"+self.FALLBACK)
        for mode in [(),("--md",),("--json",)]:
            out = self.run_cli(self.root,*mode,"--log",self.log)
            self.assertIn("standard_blit",out)
            for text in [out,self.run_cli(pack,*mode,"--shaders-only")]:
                self.assertNotIn("private",text.lower())
                self.assertNotIn(str(self.root.parent),text)
                self.assertNotIn(".jar",text)
                self.assertNotIn(".zip",text)
        share = json.loads(self.run_cli(self.root,"--json"))
        self.assertEqual(share["shaders"][0]["grade"],"C")
        self.assertNotIn("mod_ids",share)
        local = self.run_cli(self.root,"--json","--local","--log",self.log)
        self.assertEqual(json.loads(local)["path"],str(self.root))
        self.assertIn("PRIVATEshader.zip",local)
        self.assertNotIn("PRIVATElogdata",local)

    def test_manifest_multi_pack_and_error_redaction(self):
        pack = make_jar(self.root/"SECRET.zip",{"manifest.json": json.dumps({
            "minecraft":{"version":"1.20.1-SECRET","modLoaders":[{"id":"SECRET-SECRET"}]},
            "files":[{"projectID":"SECRET","fileID":{"SECRET":"SECRET"}}]})})
        broken = make_jar(self.root/"SECRETbad.zip",{"shaders/final.fsh":'#version 430\n#include "SECRET.glsl"\n'})
        out = self.run_cli(pack,self.root,"--json")
        self.assertNotIn("SECRET",out)
        self.assertEqual(json.loads(out)[0]["unresolved_count"],1)
        out = self.run_cli(broken,"--shaders-only","--json")
        self.assertNotIn("SECRET",out)
        self.assertEqual(json.loads(out)["shaders"][0]["grade"],"U")




if __name__ == "__main__":
    unittest.main()
