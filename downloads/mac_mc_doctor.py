"""Apple Silicon Minecraft 只读体检。所有输出走 stdout，不运行 Java 或模组。"""
import argparse
import ast
from collections import Counter
import ctypes as ct
from datetime import datetime
from functools import lru_cache
import hashlib
import io
import json
import os
from pathlib import Path
import posixpath
import re
import stat
import struct
import subprocess
import sys
import time
import warnings
import zipfile

SCOPE = "static_cgl_preflight_not_live_verified"
PRIVATE = {"accounts.json", "user-accounts.json"}
ERRORS = (ValueError, OSError, KeyError, TypeError, RuntimeError, zipfile.BadZipFile,
          IndexError, AttributeError, EOFError, OverflowError)


def safe(p):
    if p.name.lower() in PRIVATE or p.resolve().name.lower() in PRIVATE:
        raise ValueError("拒绝读取账户文件")
    return p


def read(p, limit=8 << 20):
    with safe(p).open("rb") as f:
        data = f.read(limit + 1)
    if len(data) > limit:
        raise ValueError("文件超出读取上限 " + p.name)
    return data


def member(z, n, limit=8 << 20):
    if Path(n).name.lower() in PRIVATE or z.getinfo(n).file_size > limit:
        raise ValueError("拒绝读取成员 " + n)
    return z.read(n)


def decode(b):
    return b.decode("utf-8-sig", "replace")


def numbers(s):
    return tuple(map(int, re.findall(r'\d+', str(s))[:3]))


def fields(s):
    return {k: v.strip().strip('"\'') for k, v in re.findall(
        r'''(?m)(?:^|[,{])\s*["']?([\w./-]+)["']?\s*[:=]\s*([^,}\n#]*)''',
        re.sub(r'//[^\n]*|/\*.*?\*/', '', s, flags=re.S))}


def ram_size():
    try:
        return int(subprocess.check_output(['/usr/sbin/sysctl', '-n', 'hw.memsize'],
                                           stderr=subprocess.DEVNULL)) >> 30
    except (OSError, ValueError, subprocess.SubprocessError):
        return None


def architecture(p):
    with safe(p).open("rb") as f:
        b = f.read(4096)
    magic = b[:4]
    cpus = []
    for order in ('>', '<'):
        if magic in (struct.pack(order+'I', 0xfeedfacf), struct.pack(order+'I', 0xfeedface)):
            cpus.append(int.from_bytes(b[4:8], 'little' if order == '<' else 'big'))
        for fat, size in ((0xcafebabe, 20), (0xcafebabf, 32)):
            if magic == struct.pack(order+'I', fat) and len(b) >= 8:
                count = struct.unpack_from(order+'I', b, 4)[0]
                for i in range(min(count, (len(b)-8)//size)):
                    cpus.append(struct.unpack_from(order+'I', b, 8+i*size)[0])
    return 'arm64' if 0x100000c in cpus else 'x86_64/Rosetta' if 0x1000007 in cpus else 'unknown'


def java_target(mc, loader):
    if mc.startswith('26.') or (mc == '1.12.2' and loader == 'cleanroom'):
        return 25
    if mc == '1.12.2':
        return 8
    if mc.startswith('1.21.') or (mc == '1.20.1' and loader == 'fabric'):
        return 21
    if mc == '1.20.1' and loader == 'forge':
        return 17


def jvm(report, cfg, src, add):
    target = report['java_target']
    ram = report['ram_gb']
    def check(key, value, goal, level):
        add('A', level, src, key, value, goal)
    if not cfg:
        check('JVM', 'N/A', '无实例设置，需从启动器确认 Java 和堆', 'INFO')
        return
    if report['launcher'] == 'HMCL':
        t = cfg.get('javaType')
        check('javaType', t, 'CUSTOM，小写 custom 会静默退回 AUTO',
              'PASS' if t == 'CUSTOM' else 'FAIL' if str(t).lower() == 'custom' else 'WARN')
        for k, v in [('autoMemory', False), ('noOptimizingJVMOptions', True)]:
            check(k, cfg.get(k), v, 'PASS' if cfg.get(k) is v else 'WARN')
    java = cfg.get('customJavaPath') or cfg.get('JavaPath') or cfg.get('java_path')
    if java:
        p = Path(java).expanduser()
        if not p.is_absolute():
            p = Path(src).parent / p
        if p.is_dir():
            p /= 'bin/java'
        arch = architecture(p) if p.is_file() else 'missing'
        legacy = target == 8 and arch == 'x86_64/Rosetta'
        check('JavaPath', str(p)+' '+arch,
              '1.12.2 旧版可使用 Rosetta 与 x86_64 Java 8，需核对整合包' if legacy else '存在且为 ARM64 Mach-O',
              'INFO' if legacy else {'arm64':'PASS', 'unknown':'WARN'}.get(arch, 'FAIL'))
        release = p.resolve().parent.parent / 'release'
        if p.is_file() and release.is_file():
            version = fields(decode(read(release))).get('JAVA_VERSION', '')
            major = numbers(version.replace('1.8.', '8.'))[:1]
            check('JAVA_VERSION', version, target, 'INFO' if not target or not major else
                  'PASS' if major[0] == target else 'WARN')
    elif cfg.get('javaType') == 'CUSTOM':
        check('customJavaPath', None, '填写 ARM64 Java 路径', 'FAIL')
    opts = str(cfg.get('jvmOptions') or cfg.get('JvmArgs') or cfg.get('extra_arguments') or '')
    def heap(key, prism, flag):
        m = re.search(r'-Xm'+flag+r'(\d+)([gGmM])', opts)
        if m:
            return int(m[1]) * (1024 if m[2].lower() == 'g' else 1)
        return int(cfg.get(key) or cfg.get(prism) or 0)
    lo, hi = heap('minMemory','MinMemAlloc','s'), heap('maxMemory','MaxMemAlloc','x')
    if hi:
        upper = min(8192 if ram and ram <= 24 else 12288, ram*512 if ram else 12288)
        check('Xms/Xmx MiB', [lo,hi], '按包要求和交换压力复核，上限参考 %d MiB，不必强制等堆' % upper,
              'WARN' if hi > upper or lo > hi or (report['jar_count'] >= 150 and hi < 6144) else 'PASS')
        if ram and ram <= 16 and 'AlwaysPreTouch' in opts:
            check('AlwaysPreTouch', True, '留意交换压力，必要时降 Xms 并去掉预触页', 'INFO')
    if target in (17,21):
        g1 = '+UseG1GC' in opts and 'G1HeapRegionSize=' in opts and 'MaxGCPauseMillis=' in opts
        zgc = '+UseZGC' in opts and '+ZGenerational' in opts
        check('GC', '调优 G1' if g1 else '分代 ZGC' if zgc else '未确认',
              '调优 G1' + (' 或分代 ZGC' if target == 21 else ''),
              'PASS' if g1 or (target == 21 and zgc) else 'WARN')


def normalized(name):
    return re.sub('[^a-z0-9]', '', name.lower())


def filename_id(name):
    stem = re.sub(r'^.*[】\]]\s*', '', Path(name).stem)
    return normalized(re.split(r'[-_+ .](?:mc)?(?:v?\d|forge|fabric|neoforge|universal)', stem, flags=re.I)[0])


def parse_properties(s):
    out = {}
    for line in s.replace('\r\n', '\n').replace('\r', '\n').splitlines():
        raw = line.lstrip()
        if not raw or raw.startswith(('#', '!')):
            continue
        m = re.match(r'^((?:\\.|[^=:\s])+)\s*[=:]?\s*(.*)$', raw)
        if not m:
            continue
        k = re.sub(r'\\(.)', r'\1', m[1])
        v = re.sub(r'\\u([0-9a-fA-F]{4})', lambda u: chr(int(u[1], 16)), m[2].strip())
        v = re.sub(r'\\([ :=!#\\])', r'\1', v)
        out[k] = v
    return out


def parse_json_lenient(s):
    try:
        return json.loads(s, strict=False)
    except json.JSONDecodeError:
        cleaned = re.sub(r',(\s*[}\]])', r'\1', re.sub(r'(?m)^\s*//[^\n]*', '', s))
        return json.loads(cleaned, strict=False)


def jar_info(z):
    ids, kinds = {}, set()
    manifest_ver = ''
    if 'META-INF/MANIFEST.MF' in z.NameToInfo:
        m = re.search(r'(?m)^Implementation-Version:\s*([^\r\n]+)', decode(member(z, 'META-INF/MANIFEST.MF')))
        if m:
            manifest_ver = m[1].strip()
    for n, kind in [('fabric.mod.json','fabric'), ('META-INF/neoforge.mods.toml','neoforge'),
                    ('META-INF/mods.toml','forge'), ('mcmod.info','forge')]:
        if n not in z.NameToInfo:
            continue
        s = decode(member(z,n))
        kinds.add(kind)
        if n.endswith('toml'):
            rows = [fields(t.split('[[')[0]) for t in re.split(r'\[\[\s*mods\s*\]\]',s)[1:]]
            if not rows:
                rows = [fields(s)]
        else:
            rows = parse_json_lenient(s)
            if isinstance(rows,dict):
                rows = rows.get('modList', [rows])
        for row in rows:
            key = row.get('id') or row.get('modId') or row.get('modid')
            if key:
                ver = str(row.get('version',''))
                if ver.startswith('${') and manifest_ver:
                    ver = manifest_ver
                ids[normalized(key)] = ver
    if any(re.search(r'(^|/)flywheel[-_].*\.jar$', n, re.I) for n in z.NameToInfo):
        ids['flywheel'] = 'embedded'
    return ids, kinds


def scan_mods(files, opener, add):
    mods, votes, games = {}, Counter(), Counter()
    for path in files:
        ids, patch = {}, None
        name = Path(path).name
        for mc in set(re.findall(r'(?<!\d)(?:1\.20\.1|1\.21\.1|1\.12\.2|26\.\d+)(?!\d)', name)):
            games[mc] += 1
        if opener:
            try:
                with zipfile.ZipFile(opener(path)) as z:
                    ids, kinds = jar_info(z)
                    votes.update(kinds)
                    if 'renderscale' in ids or filename_id(name) == 'renderscale':
                        patch = any(b'#version 410' in member(z,n) for n in z.NameToInfo
                                    if n.endswith(('ffx_a.glsl','LegacyFsrRenderer.class')))
            except ERRORS:
                add('B','INFO',path,'metadata','无法解析','仅据文件名推断')
        fallback = filename_id(name)
        if not ids or fallback in ('renderscale','forgeggtu','ggtu','puremetal','gla','recurrentcomplex'):
            ids.setdefault(fallback,'')
        for key, version in ids.items():
            mods[key] = (path,version,patch)
        for kind in re.findall(r'neoforge|fabric|forge', name.lower()):
            votes[kind] += 1
    return mods, games, votes


def ecosystem(r, mods, add, incomplete):
    mc, loader, lv = r['minecraft'], r['loader'], r['loader_version']
    def hit(key, status, field, value, goal):
        add('B',status,mods[key][0],field,value,goal)
    if mc.startswith('26.'):
        if {'puremetal','iris'} <= mods.keys():
            add('B','WARN','mods','渲染路线','Pure Metal + Iris','两条光影路线分开试，用独立副本核对实际后端')
        else:
            add('B','INFO','mods','渲染路线','Pure Metal' if 'puremetal' in mods else '未见 Pure Metal',
                '从当次启动记录核对实际图形后端')
        return
    groups = []
    if mc in ('1.20.1','1.21.1') and loader in ('fabric','forge','neoforge'):
        groups = ['embeddium/xenon','oculus/mekalus','radium/lithium/canary'] if loader=='forge' else ['sodium','iris','lithium']
        groups += ['ferritecore','modernfix','immediatelyfast','entityculling']
    if mc == '1.12.2' and loader == 'cleanroom':
        groups = ['fugue','scalar']
    if incomplete:
        add('B','INFO','manifest.json','projectID','仅有数字 ID','离线无法确定缺漏，核对导出清单')
    elif groups:
        missing = [g for g in groups if not set(g.split('/')).intersection(mods)]
        add('B','WARN' if missing else 'PASS','mods','缺少优化候选',missing,'按版本核对兼容性，避免重复安装')
    if 'supplementaries' in mods:
        path, v, _ = mods['supplementaries']
        found = re.findall(r'\d+\.\d+\.\d+',v) or re.findall(r'\d+\.\d+\.\d+',Path(path).name)
        ver = found[-1] if found else None
        hit('supplementaries','INFO' if not ver else 'FAIL' if numbers(ver)<(3,1,45) else 'PASS',
            'Supplementaries',ver,'≥3.1.45，避免路牌同步取块卡死')
    if 'renderscale' in mods:
        patch = mods['renderscale'][2]
        hit('renderscale','INFO' if patch is None else 'PASS' if patch else 'WARN',
            'RenderScale #version 410',patch,'确认 GL4.1 补丁，否则 FSR 可能退回双线性')
        if loader == 'fabric':
            hit('renderscale','INFO' if not lv else 'FAIL' if numbers(lv)<(0,19,2) else 'PASS',
                'Fabric Loader',lv,'RenderScale 需 ≥0.19.2')
    for key, goal in [('ggtu','关闭插帧'),('forgeggtu','关闭插帧'),('gla','闭源风险，禁用 names:on'),
                      ('create','搭配 Iris/Oculus 请关闭 Flywheel 后端，检查水车'),
                      ('slipstream','1.20.1 direct 可能加剧卡顿'),
                      ('recurrentcomplex','J25 可能因旧字节码崩溃，核对 J8 旧版路线'),
                      ('tectonic','与 Repurposed Structures 同装，高速飞行可能阻塞区块生成')]:
        if key not in mods or (key=='tectonic' and 'repurposedstructures' not in mods):
            continue
        if (key=='slipstream' and mc!='1.20.1') or (key=='recurrentcomplex' and mc!='1.12.2'):
            continue
        hit(key,'INFO' if key in ('create','ggtu','forgeggtu') else 'WARN',key,mods[key][1],goal)


GGTU_CONFIGS = ('resolutionscaler.json', 'ggtu.json', 'ggtu.json5', 'ggtu.toml')
FSR_CONFIG = 'renderscale.json5'


def configs(r, mods, get, add, scaler_configs):
    current = None
    modern = r['minecraft'].startswith('26.')
    fly = bool({'create','flywheel'} & mods.keys() and {'oculus','iris','mekalus'} & mods.keys())
    for k,v in fields(get('options.txt')).items():
        if k not in ('maxFps','enableVsync','renderDistance','fullscreen'):
            continue
        wall = not modern and (k,v) in [('maxFps','120'),('enableVsync','true')]
        add('C','WARN' if wall else 'INFO','options.txt',k,v,
            '压测关垂直同步、限帧调至 260，避开 109.3 帧墙' if wall else
            {'renderDistance':'大包可从 8–12 区块试起','fullscreen':'核对实际渲染像素'}.get(k,'按需限帧'))
    for folder in ('config','defaultconfigs'):
        has_new_xaero = not modern and bool(get(folder+'/xaero/world-map/profiles/default.cfg'))
        for name in ('xaero/world-map/profiles/default.cfg','xaeroworldmap.txt','flywheel-client.toml','fml.toml',
                     FSR_CONFIG,*GGTU_CONFIGS,
                     'iris.properties','oculus.properties'):
            if modern and name not in (*GGTU_CONFIGS, FSR_CONFIG):
                continue
            if name == 'xaeroworldmap.txt' and has_new_xaero:
                continue
            src = folder+'/'+name
            raw_text = get(src)
            if not raw_text:
                continue
            data = parse_properties(raw_text) if name.endswith('.properties') else fields(raw_text)
            if name in (*GGTU_CONFIGS, FSR_CONFIG):
                parsed = scaler_fields(name, raw_text)
                if folder == 'config':
                    scaler_configs[name] = parsed
                for k in ('fsr','forceBilinear','upscalingEnabled'):
                    if k in data and type(parsed.get(k)) is not bool:
                        data[k] = 'unknown'
            if not data:
                continue
            def check(k, goal, ok, bad='WARN'):
                add('C','PASS' if ok else bad,src,k,data.get(k),goal)
            if name.endswith('default.cfg'):
                check('block_colors','1',data.get('block_colors')=='1','FAIL')
            elif name=='xaeroworldmap.txt' and 'colours' in data:
                check('colours','1',data.get('colours')=='1','FAIL')
            elif name.startswith('flywheel'):
                if fly:
                    check('backend','flywheel:off',data.get('backend')=='flywheel:off','FAIL')
                else:
                    add('C','INFO',src,'backend',data.get('backend'),'未确认冲突组合，不据配置残留判错')
            elif name=='fml.toml' and r['loader']=='forge' and r['jar_count']>=150:
                add('C','INFO',src,'maxThreads',data.get('maxThreads'),'启动卡住时对照单线程排查')
            elif name==FSR_CONFIG:
                for k,goal in [('fsr','true'),('forceBilinear','false')]:
                    check(k,goal+'（配置项）',data.get(k)==goal)
                try:
                    scale = float(data.get('irisScale',0))
                except ValueError:
                    scale = 0
                check('irisScale','0–1 之间，参考 0.74',0<scale<1)
            elif name in GGTU_CONFIGS:
                k = next((k for k in data if re.search('framegen|interpolation',k,re.I) and 'hud' not in k.lower()),'frameGenMode')
                add('C', 'PASS' if data.get(k,'').lower() in ('off','false','0','disabled') else 'WARN',
                    src, 'frameGenMode', data.get(k), 'OFF')
                check('upscalingEnabled','true（配置项）',data.get('upscalingEnabled')=='true','INFO')
                if name=='resolutionscaler.json':
                    check('configVersion','1',data.get('configVersion')=='1')
            elif name.endswith('.properties') and folder=='config':
                pack = data.get('shaderPack','')
                if pack and data.get('enableShaders','true')=='true':
                    current = pack
                add('C','INFO',src,'shaderPack',pack,'启用' if current and current==pack else '未启用')
    return current


def scaler_fields(name, text):
    """Read actual scalar types. A comment, nested value or quoted 'true' isn't an on switch."""
    if name.endswith('.toml'):
        try:
            import tomllib
            return tomllib.loads(text)
        except ImportError:  # Python < 3.11: only simple top-level boolean assignments.
            return {k: v == 'true' for k,v in re.findall(
                r'(?m)^\s*(upscalingEnabled)\s*=\s*(true|false)\s*(?:#.*)?$', text.split('[')[0])}
        except ValueError:
            return {}
    if name.endswith('.json5'):
        # Only the subset used by the mod. Leave unrecognised syntax unconfirmed.
        text = re.sub(r'"(?:\\.|[^"\\])*"|//[^\n]*|/\*.*?\*/',
                      lambda m: m[0] if m[0].startswith('"') else ' ', text, flags=re.S)
        text = re.sub(r'([,{]\s*)(\w+)\s*:', r'\1"\2":', text)
        text = re.sub(r',\s*}', '}', text)
    try:
        data = json.loads(text)
        return data if isinstance(data,dict) else {}
    except ValueError:
        return {}


class LogError(ValueError):
    """Fixed user-facing messages without input data."""


def read_log(path):
    p = safe(Path(path).expanduser())
    limit = 8 << 20
    if p.suffix.lower() != '.log' or not stat.S_ISREG(p.lstat().st_mode):
        raise LogError('请指定普通 .log 文件，不接受符号链接或压缩包')
    # Don't follow a substituted symlink or block on a FIFO between check and open.
    with os.fdopen(os.open(p, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), 'rb') as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
            raise LogError('日志必须是普通独立文件')
        data = stream.read(limit + 1)
        if len(data) > limit:
            raise LogError('日志超过 8 MiB，未截断判断')
        if info.st_size != len(data) or os.fstat(stream.fileno()).st_mtime_ns != info.st_mtime_ns:
            raise LogError('日志在读取时发生变化，请稍后再试')
    if b'\0' in data:
        raise LogError('日志必须是 UTF-8 文本')
    return data.decode('utf-8-sig'), info.st_mtime_ns


LOG_PREFIX = re.compile(r'^(?:\[[^\]\n]{1,200}\]\s*){1,4}:?\s*')
SESSION = re.compile(r'^(?:ModLauncher running|Loading Minecraft |Setting user:|Starting Minecraft|'
                     r'Reloading ResourceManager:|Using shaderpack:|Disabling shaders|Failed to compile shader)', re.I)
WORLD_TARGET = re.compile(r'TemporalUpscaler: world target ([1-9]\d{0,4}x[1-9]\d{0,4}) \(scale=(\d+(?:\.\d+)?)\)')
STAGE = re.compile(r'(?:TemporalUpscaler: )?собран проход (\w+)\b', re.I)
LOG_TIME = re.compile(r'^\[(\d{4}-\d{2}-\d{2}|\d{3,4}月\d{4})[ T](\d\d:\d\d:\d\d)')


def stale_line(raw,now):
    """Copying yesterday's log can refresh mtime. Check explicit Forge/ISO dates when present."""
    stamp = LOG_TIME.match(raw)
    if not stamp:
        return False  # Fabric time-only logs still rely on the file timestamp.
    fmt = '%d%m月%Y' if '月' in stamp[1] else '%Y-%m-%d'
    try:
        dt = datetime.strptime(stamp[1]+' '+stamp[2],fmt+' %H:%M:%S')
        return not 0 <= now - dt.timestamp() <= 86400
    except ValueError:
        return True


def last_load(text,now):
    """Don't combine successes from different launches, resource reloads or render targets."""
    passes = set()
    target = fp = None
    failed = blit = stale = False
    for raw in text.splitlines():
        if '[CHAT]' in raw or '[Not Secure]' in raw:
            continue
        line = LOG_PREFIX.sub('', raw.strip(), count=1)
        if SESSION.match(line):
            target = fp = None
            failed = blit = stale = False
            passes.clear()
            continue
        if 'standard blit' in line.lower():
            blit = True
            stale |= stale_line(raw,now)
        precision = re.fullmatch(r'FSR1: using (FP32|FP16)', line)
        if precision:
            fp = precision[1]
            stale |= stale_line(raw,now)
        if line.startswith('TemporalUpscaler: world target'):
            target = WORLD_TARGET.fullmatch(line)
            stale |= stale_line(raw,now)
            passes.clear()
        stage = STAGE.match(line)
        if target and stage:
            passes.add(stage[1].lower())
            stale |= stale_line(raw,now)
        if 'сбой на пути кадра' in line.lower():
            failed = True
            stale |= stale_line(raw,now)
    return fp, blit, target, passes, failed, stale


def upscaling(config, root, mods, log):
    """Only emit fixed labels. No log excerpt, filenames or unvalidated values."""
    ggtu = [config[n] for n in GGTU_CONFIGS if n in config]
    g = ggtu[0] if len(ggtu) == 1 else {}
    f = config.get(FSR_CONFIG, {})
    def result(value):
        setting = 'enabled' if value is True else 'disabled' if value is False else 'unknown'
        return dict(setting=setting, runtime='unknown', evidence=[], reason='未指定 --log，未读取运行日志')
    rows = dict(ggtu=result(g.get('upscalingEnabled')), fsr1=result(f.get('fsr')))
    if log is None:
        return rows
    location = Path(log).expanduser().parent
    if location.name == 'logs' and location.resolve() != (root/'logs').resolve():
        for row in rows.values():
            row['reason'] = '日志目录与实例不符，未读取'
        return rows
    text, timestamp = read_log(log)
    now = time.time_ns()
    fp, blit, target, passes, failed, stale = last_load(text,now/10**9)
    for name, row in rows.items():
        is_ggtu = name == 'ggtu'
        files = [root/'config'/n for n in config if (n in GGTU_CONFIGS) == is_ggtu]
        ids = ('forgeggtu','ggtu','neoggtu','resolutionscaler') if is_ggtu else ('renderscale',)
        jars = [root/mods[key][0] for key in ids if key in mods]
        if stale or not 0 <= now-timestamp <= 86400 * 10**9 or any(p.stat().st_mtime_ns > timestamp for p in files+jars):
            row.update(runtime='stale', reason='日志早于配置或模组、超过 24 小时或时间异常，请重测')
            continue
        if is_ggtu:
            if failed:
                row.update(runtime='failed', evidence=['frame_path_error'], reason='GGTU 报告帧路径故障')
                continue
            if target and 0 < float(target[2]) < 1:
                row['evidence'].append('world_target_below_native')
            stages = {'denoise','measu','mcas'}
            row['evidence'].extend(sorted(stages & passes))
            ready = len(row['evidence']) == 4 and not passes.intersection({'taau','accumulate'})
        else:
            if fp:
                row['evidence'].append(fp)
            if blit:
                row['evidence'].append('standard_blit')
                row.update(runtime='fallback', reason='本轮出现普通缩放回退，不能认定 FSR1 生效')
                continue
            ready = bool(fp)
        if row['setting'] == 'disabled':
            row['reason'] = '配置已关闭，日志不能证明当前开启'
        elif row['setting'] == 'unknown':
            row['reason'] = '配置缺失、无法解析或存在多份，无法确认开关'
        elif not ready:
            row['reason'] = ('末轮缺少缩小的世界目标或完整 CLASSIC 三个通道，其他路径未核验'
                             if is_ggtu else '末轮未见 FSR1 FP32 或 FP16 记录')
        elif is_ggtu and (g.get('upscaleMode') != 'CLASSIC' or ('resolutionscaler.json' in config and
                         (type(g.get('configVersion')) is not int or g.get('configVersion') != 1))):
            row['reason'] = '仅核验 CLASSIC，需确认模式和配置版本'
        elif is_ggtu and g.get('preset') == 'CUSTOM' and (
                type(g.get('customRenderScale')) not in (float,int) or
                abs(g['customRenderScale'] - float(target[2])) > 1e-5):
            row['reason'] = '自定义比例缺失或与日志中的渲染比例不符'
        elif not is_ggtu and f.get('forceBilinear') is not False:
            row['reason'] = '需确认 forceBilinear 已关闭'
        elif not is_ggtu and any(type(f.get(k)) not in (int,float) or not 0 < f[k] < 1
                                 for k in ('scale','irisScale')):
            row['reason'] = '渲染比例缺失、未缩小或无效，无法确认超分'
        elif not jars:
            row['reason'] = '未在实例中识别对应模组，不能确认日志归属'
        elif target and fp:
            row['reason'] = '两条超分路径同时有记录，无法确认最终采用哪条'
        else:
            row.update(runtime='matched', reason='所给日志末轮符合生效条件，未验证逐帧输出或画质')
    return rows


# Shader pack preprocessing. Only numeric expressions are interpreted, never source code.
@lru_cache(8192)
def numeric(expr):
    def calc(node):
        if isinstance(node, ast.Constant) and type(node.value) in (int,float):
            return node.value
        if isinstance(node, ast.BoolOp):
            return (all if isinstance(node.op,ast.And) else any)(calc(x) for x in node.values)
        if isinstance(node, ast.UnaryOp):
            x = calc(node.operand)
            return {ast.Not:not x,ast.USub:-x,ast.UAdd:x,ast.Invert:~int(x)}[type(node.op)]
        if isinstance(node, (ast.BinOp,ast.Compare)):
            a = calc(node.left)
            op, right = (node.ops[0],node.comparators[0]) if isinstance(node,ast.Compare) else (node.op,node.right)
            b = calc(right)
            if max(abs(a),abs(b)) > 2**63:
                raise ValueError('宏数值过大')
            return {ast.Eq:lambda:a==b, ast.NotEq:lambda:a!=b, ast.Lt:lambda:a<b,
                    ast.Gt:lambda:a>b, ast.LtE:lambda:a<=b, ast.GtE:lambda:a>=b,
                    ast.Add:lambda:a+b, ast.Sub:lambda:a-b, ast.Mult:lambda:a*b,
                    ast.Div:lambda:a/b, ast.Mod:lambda:a%b, ast.BitAnd:lambda:a&b,
                    ast.BitOr:lambda:a|b}[type(op)]()
        raise ValueError('不支持的宏表达式')
    return bool(calc(ast.parse(expr.strip(),mode='eval').body))


def condition(s, env):
    s = re.sub(r'\bdefined\s*(?:\((\w+)\)|(\w+))',
               lambda m: str(int((m[1] or m[2]) in env)),s)
    for _ in range(6):
        if len(s)>4096:
            raise ValueError('宏过长')
        t = re.sub(r'\b[A-Za-z_]\w*',lambda m: str(env.get(m[0],0)),s)
        if s == t:
            break
        s = t
    try:
        return numeric(re.sub('!(?!=)',' not ',s.replace('&&',' and ').replace('||',' or ')))
    except (KeyError,SyntaxError,ArithmeticError,TypeError) as exc:
        raise ValueError('无法解析条件 '+s[:80]) from exc


ENTRY = re.compile(r'(?:(?:world[^/]+)/)?(?:setup|begin|shadow|prepare|gbuffers|deferred|composite|final|dh_|terrain|water|hand|basic|textured|sky|entities)\w*\.(?:[fvgt]sh|csh|comp|tesc|tese)$')
HARD = re.compile(r'\b(?:imageLoad|imageStore|imageAtomic\w*|std430|buffer\s+\w+\s*\{|atomicCounter\w*)')
INC = re.compile(r'^\s*#\s*include\s+["<]?([^"<>\s]+)')
DIRECTIVE = re.compile(r'^\s*#\s*(ifdef|ifndef|if|elif|else|endif|define|undef|include|version)\b\s*(.*)')


def shader_sources(p):
    data = {}
    total = 0
    def take(n, fetch):
        nonlocal total
        if '__MACOSX' in n or not re.search(r'(^|/)shaders/',n):
            return
        key = n.split('shaders/',1)[1]
        if not key.endswith(('.glsl','.inc','.fsh','.vsh','.gsh','.csh','.comp','.frag','.vert',
                             '.tesc','.tese','.properties','.h','.glslh','.lib','.fs','.vs','.settings')):
            return
        b = fetch()
        total += len(b)
        if total > 64<<20:
            raise ValueError('源码总量超限')
        data[key] = re.sub(r'/\*.*?\*/|//[^\n]*','',decode(b).replace('\r\n','\n').replace('\r','\n').replace('\\\n',''),flags=re.S)
    if p.is_dir():
        for f in (p/'shaders').rglob('*'):
            if f.is_file():
                take(f.relative_to(p).as_posix(),lambda:read(f))
    else:
        with zipfile.ZipFile(safe(p)) as z:
            for n in z.namelist():
                take(n,lambda:member(z,n))
    return data


def include_path(n, path):
    return posixpath.normpath(posixpath.join(posixpath.dirname(n),path)).lstrip('/')


class Preflight:
    def __init__(self, data, overrides, mc, iris):
        self.data = data
        self.base = dict(MC_OS_MAC=1, MC_GL_VENDOR_APPLE=1, IS_IRIS=1,
                         MC_VERSION=mc, IRIS_VERSION=iris, true=1, false=0)
        self.overrides = overrides
        self.soft, self.hard, self.disabled = set(), set(), []
        self.steps = 0
        self.actions = {}
        self.interesting = set()
        edges = {}
        for n,s in data.items():
            actions = []
            for i,line in enumerate(s.splitlines(),1):
                m = DIRECTIVE.match(line)
                if m:
                    op, arg = m[1], m[2].strip()
                    if op=='include':
                        inc = INC.match(line)
                        if inc:
                            edges.setdefault(n,set()).add(include_path(n,inc[1]))
                        if not arg.startswith(('"','<')):
                            self.soft.add('%s:%s include 缺引号'%(n,i))
                    if op=='version' and numbers(arg) > (410,):
                        self.interesting.add(n)
                    actions.append((op,arg,i))
                elif n.endswith('.properties') and '=' in line and not line.lstrip().startswith('#'):
                    actions.append(('property',line,i))
                elif HARD.search(line):
                    actions.append(('hard',HARD.search(line)[0],i))
                    self.interesting.add(n)
            self.actions[n] = actions
        # Only skip expansion if no reachable file contains a GL risk.
        while True:
            more = {n for n,deps in edges.items() if deps & self.interesting} - self.interesting
            if not more:
                break
            self.interesting.update(more)

    def run(self,n,env,props,stack=(),collect=True):
        if n in stack or len(stack)>60:
            raise ValueError('include 循环 '+n)
        active, levels = True, []
        for op,arg,i in self.actions[n]:
            self.steps += 1
            if self.steps > 6000000:
                raise ValueError('预处理超限')
            if op in ('if','ifdef','ifndef','elif'):
                if op=='elif':
                    parent, taken = levels.pop()
                else:
                    parent, taken = active, False
                if parent and not taken:
                    if op=='ifdef':
                        cond_ok = arg in env
                    elif op=='ifndef':
                        cond_ok = arg not in env
                    else:
                        try:
                            cond_ok = condition(arg,env)
                        except ValueError:
                            if not n.endswith('.properties'):
                                raise
                            cond_ok = False
                else:
                    cond_ok = False
                active = cond_ok
                levels.append((parent,taken or active))
            elif op=='else':
                parent,taken = levels[-1]
                active = parent and not taken
                levels[-1] = parent,True
            elif op=='endif':
                active = levels.pop()[0]
            elif not active:
                continue
            elif op=='define':
                parts = arg.split(None,1)
                key = parts[0]
                if '(' not in key:
                    val = self.overrides.get(key,parts[1] if len(parts)>1 else '1')
                    if val!='false':
                        env[key] = '1' if val=='true' else val
            elif op=='undef':
                env.pop(arg,None)
            elif op=='include':
                child = include_path(n,arg.strip('"<>').split()[0])
                self.run(child,env,props,stack+(n,),collect)
            elif op=='property':
                k,v = arg.split('=',1)
                props[k.strip()] = v.strip()
            elif collect and op=='hard':
                self.hard.add('%s:%s %s'%(n,i,arg))
            elif collect and op=='version' and numbers(arg) > (410,):
                self.soft.add('%s:%s #version %s，核对 410 兼容改写'%(n,i,arg))
        if levels:
            raise ValueError('未闭合条件 '+n)

    def classify(self):
        env, props = self.base.copy(), {}
        for k,v in self.overrides.items():
            if v!='false':
                env[k] = '1' if v=='true' else v
        setting_names = {'settings.glsl','common.glsl','config.glsl','setting_defines.glsl','globalsettings.glsl'}
        for n in sorted(self.data, key=lambda x: (x.count('/'), x)):
            parts = n.lower().split('/')
            if parts[-1] in setting_names and len(parts) <= 3:
                try:
                    self.run(n,env,props,collect=False)
                except ValueError:
                    pass
        for n in self.data:
            if n.split('/')[-1]=='shaders.properties':
                self.run(n,env,props,collect=False)
        for feature in props.get('iris.features.required','').split():
            if feature in ('CUSTOM_IMAGES','SSBO','COMPUTE_SHADERS'):
                self.hard.add('shaders.properties 必需 '+feature)
        entries = []
        for n in sorted(self.data):
            if not ENTRY.fullmatch(n):
                continue
            stem = n.rsplit('.',1)[0]
            names = [stem]
            if '/' not in stem:
                names.append('world0/'+stem)
            else:
                names.append(stem.split('/')[-1])
            gate = next((props['program.'+x+'.enabled'] for x in names
                         if 'program.'+x+'.enabled' in props),'true')
            if not condition(gate,env):
                self.disabled.append(n)
                continue
            entries.append(n)
            if n.endswith(('.csh','.comp')):
                self.hard.add(n+' Compute，开关 '+gate)
            if n in self.interesting:
                self.run(n,env.copy(),{})
        if not entries and not self.disabled:
            raise ValueError('没有可识别的光影入口')
        return entries, ('C' if self.hard else 'B' if self.soft else 'A'), sorted(self.hard,key=lambda x:('Compute' not in x,x))+sorted(self.soft)


def cgl_worker():
    """One disposable process per pack. No file access via GLSL includes."""
    import resource
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    pair = json.load(sys.stdin)
    gl = ct.CDLL('/System/Library/Frameworks/OpenGL.framework/OpenGL')
    fmt, ctx, count = ct.c_void_p(), ct.c_void_p(), ct.c_int()
    if (gl.CGLChoosePixelFormat((ct.c_int*5)(99,0x4100,96,73,0),ct.byref(fmt),ct.byref(count))
            or not count.value or gl.CGLCreateContext(fmt,None,ct.byref(ctx))
            or gl.CGLSetCurrentContext(ctx)):
        raise RuntimeError('CGL 4.1 不可用')
    program = gl.glCreateProgram()
    def check(obj, link=False):
        status = ct.c_int()
        query = gl.glGetProgramiv if link else gl.glGetShaderiv
        query(obj,0x8B82 if link else 0x8B81,ct.byref(status))
        if not status.value:
            buf = ct.create_string_buffer(512)
            log = gl.glGetProgramInfoLog if link else gl.glGetShaderInfoLog
            log(obj,len(buf),None,buf)
            raise ValueError(decode(buf.value))
    for src,stage in zip(pair,(0x8B31,0x8B30)):
        ptr = ct.c_char_p(src.encode())
        shader = gl.glCreateShader(stage)
        gl.glShaderSource(shader,1,ct.byref(ptr),None)
        gl.glCompileShader(shader)
        check(shader)
        gl.glAttachShader(program,shader)
    gl.glLinkProgram(program)
    check(program,True)


def cgl_source(a,n):
    budget = 8<<20
    def expand(key,stack=()):
        nonlocal budget
        budget -= len(a.data[key])
        if budget<0 or key in stack or len(stack)>60:
            raise ValueError('include 超限')
        return re.sub(r'(?m)^[ \t]*#\s*include\s+["<]?([^"<>\s]+).*?$',
                      lambda m:expand(include_path(key,m[1]),stack+(key,)),a.data[key])
    s = expand(n)
    if re.search(r'(?m)^\s*#\s*version\s+4[2-9]0',s):
        raise ValueError('入口版本高于 410')
    s = re.sub(r'(?m)^\s*#\s*(?:version|extension)\b.*','',s)
    vertex = n.endswith('.vsh')
    pre = '#version 410 core\n'
    for k,v in dict(a.base,MC_HAND_DEPTH=0.125,MC_RENDER_QUALITY=1,MC_SHADOW_QUALITY=1).items():
        if k not in ('true','false'):
            pre += '#define %s %s\n'%(k,v)
    for k,v in a.overrides.items():
        if re.fullmatch(r'\w+',k) and re.fullmatch(r'[\w.+-]+',v):
            directive = '' if v=='false' else '#define '+k+' '+('1' if v=='true' else v)
            pattern = r'(?m)^[ \t]*#\s*define\s+'+k+r'\b.*'
            s,count = re.subn(pattern,directive,s)
            if not count and v=='true':
                pre += directive+'\n'
            s = re.sub(r'(\bconst\s+(?:int|float|bool)\s+'+k+r'\s*=\s*)[^;]+;',
                       lambda m:m[1]+v+';',s)
    pre += 'uniform mat4 mcModelViewMatrix,mcProjectionMatrix,mcModelViewProjectionMatrix,mcTextureMatrix[8]; uniform mat3 mcNormalMatrix;\n'
    pre += ('in vec4 mcVertex,mcColor,mcMultiTexCoord0,mcMultiTexCoord1; in vec3 mcNormal;\n'
            if vertex else 'out vec4 mcFragData[8];\n')
    s = re.sub(r'\bgl_(Vertex|Color|MultiTexCoord[01]|Normal|ModelViewProjectionMatrix|ProjectionMatrix|ModelViewMatrix|NormalMatrix|TextureMatrix|FragData)\b',r'mc\1',s)
    s = re.sub(r'\battribute\b','in',s)
    s = re.sub(r'\bvarying\b','out' if vertex else 'in',s)
    s = re.sub(r'\btexture\b(?!\s*\()','mcTexture',s)
    s = re.sub(r'\btexture[23]D(Lod)?\s*\(',r'texture\1(',s)
    s = re.sub(r'\btexelFetch[23]D\s*\(','texelFetch(',s)
    full = pre+s.replace('gl_FragColor','mcFragData[0]').replace('ftransform()','(mcModelViewProjectionMatrix*mcVertex)')
    # Simulate Iris JCPP: undefined macros in #if/#elif evaluate to 0 (Apple GLSL 4.10 rejects them).
    defined_names = set(re.findall(r'(?m)^[ \t]*#\s*define\s+([A-Za-z_]\w*)', full))
    defined_names.update(('defined', 'true', 'false', '__LINE__', '__FILE__', '__VERSION__', 'GL_core_profile', 'GL_es_profile', 'GL_compatibility_profile'))
    def fix_if_line(m):
        head, expr = m[1], m[2]
        out, pos = [], 0
        for tok in re.finditer(r'\bdefined\s*\(\s*[A-Za-z_]\w*\s*\)|\bdefined\s+[A-Za-z_]\w*|\b[A-Za-z_]\w*\b', expr):
            out.append(expr[pos:tok.start()])
            word = tok[0]
            out.append(word if (word.startswith('defined') or word in defined_names) else '0')
            pos = tok.end()
        out.append(expr[pos:])
        return head + ''.join(out)
    return re.sub(r'(?m)^([ \t]*#\s*(?:if|elif)\b)([^\n]*)', fix_if_line, full)


def probe(a,entries):
    pairs = [n[:-3] for n in entries if n.endswith('.fsh') and n[:-3]+'vsh' in entries]
    if not pairs:
        raise ValueError('无可探测的顶点/片元对')
    def pair_rank(x):
        leaf = x.split('/')[-1]
        special = leaf.startswith(('dh_','clrwl_','voxy_')) or 'voxels' in leaf
        return (special, leaf!='final.', not leaf.startswith('composite'),
                not leaf.startswith('deferred'), not x.startswith('world0/'), len(x), x)
    base = min(pairs,key=pair_rank)
    result = subprocess.run([sys.executable,'-I','-B',str(Path(__file__).resolve()),'--cgl-worker'],
                            input=json.dumps([cgl_source(a,base+ext) for ext in ('vsh','fsh')]),
                            capture_output=True,text=True,timeout=15,cwd='/')
    if result.returncode in (-11,139):
        raise ValueError('CGL SIGSEGV (%s) %s'%(result.returncode,base))
    if result.returncode:
        raise ValueError('CGL %s 退出 %s %s'%(base,result.returncode,result.stderr.strip()[-180:]))
    return base+'vsh/fsh 编译链接通过（仅此对）'


def shader(p,cgl=False,mc=12001,iris=10706):
    out = dict(path=str(p),name=p.name,evidence_scope=SCOPE,grade='U',mc_version=mc,iris_version=iris)
    try:
        if p.is_file():
            out['sha256'] = hashlib.sha256(read(p,256<<20)).hexdigest()
        side = p.with_name(p.name+'.txt')
        overrides = fields(decode(read(side))) if side.is_file() else {}
        a = Preflight(shader_sources(p),overrides,mc,iris)
        entries,grade,reasons = a.classify()
        out.update(grade=grade,reasons=reasons,enabled=entries,disabled=a.disabled,
                   overrides=str(side) if overrides else None)
        if cgl:
            if any('#version' in msg and '/final.' in msg for msg in reasons):
                out['cgl'] = '版本超限，未送编译'
            else:
                try:
                    out['cgl'] = probe(a,entries)
                except ValueError as pexc:
                    if grade == 'C':
                        out['cgl'] = '版本超限，未送编译' if '版本高于 410' in str(pexc) else str(pexc)
                    else:
                        raise
    except Exception as exc:  # A malformed third-party pack must not abort the batch.
        out['grade'] = 'U'
        out.setdefault('reasons',[]).insert(0,str(exc) or type(exc).__name__)
    return out


def targets(p):
    if p.is_file() or (p/'shaders').is_dir():
        yield p
    else:
        for child in sorted(p.iterdir()):
            if child.suffix.lower()=='.zip' or (child/'shaders').is_dir():
                yield child


def version_info(doc):
    game = doc.get('inheritsFrom') or doc.get('jar') or doc.get('id','')
    loader, lv = '', ''
    for part in doc.get('components',[])+doc.get('patches',[]):
        uid = part.get('uid',part.get('id','')).split('.')[-1]
        if uid in ('minecraft','game'):
            game = part.get('version','')
        elif uid in ('fabric-loader','fabric','forge','neoforge','cleanroom'):
            loader,lv = uid.split('-')[0],part.get('version','')
    for lib in doc.get('libraries',[]):
        match = re.search(r':(fabric-loader|forge|neoforge|cleanroom):([^:]+)',lib.get('name',''))
        if match:
            loader,lv = match[1].split('-')[0],match[2]
            if '-' in lv and lv.startswith('1.'):
                game,lv = lv.split('-',1)
    args = doc.get('arguments',{}).get('game',[])
    for flag,kind in [('--fml.mcVersion',None),('--fml.forgeVersion','forge'),('--fml.neoForgeVersion','neoforge')]:
        if flag in args:
            value = args[args.index(flag)+1]
            if kind:
                loader,lv = kind,value
            else:
                game = value
    m = re.search(r'1\.\d+\.\d+|26\.\d+',game)
    return m[0] if m else '',loader,lv


def instance(p,ram,cgl,z=None,log=None):
    root = p
    launcher, cfg, src = '裸实例', {}, ''
    mc = loader = lv = ''
    incomplete = False
    r = dict(path=str(p),ram_gb=ram,findings=[],shaders=[])
    def add(module,level,path,key,value,target):
        if not str(path).startswith('/'):
            path = str(p)+'!/'+path if z else str(root/path)
        r['findings'].append(dict(module=module,level=level,path=str(path),key=key,
                                  current=value,target=target,evidence='guide-v1-ai'))
    def local(name):
        f = root/name
        return decode(read(f)) if f.is_file() else ''
    if z:
        prefix = 'overrides/'
        names = z.NameToInfo
        if 'modrinth.index.json' in names:
            launcher = 'Modrinth Pack'
            doc = json.loads(member(z,'modrinth.index.json'))
            deps = doc['dependencies']
            mc = deps.get('minecraft','')
            for key in ('fabric-loader','neoforge','forge','cleanroom'):
                if key in deps:
                    loader, lv = key.split('-')[0],deps[key]
            files = [f['path'].replace('\\','/') for f in doc['files'] if f.get('env',{}).get('client')!='unsupported']
        else:
            launcher = 'CurseForge'
            doc = json.loads(member(z,'manifest.json'))
            mc = doc['minecraft']['version']
            for item in doc['minecraft'].get('modLoaders',[]):
                if item.get('primary',True):
                    loader,_,lv = item['id'].replace('fabric-loader-','fabric-').partition('-')
                    break
            prefix = doc.get('overrides','overrides').replace('\\','/').rstrip('/')+'/'
            files = []
            for f in doc.get('files',[]):
                name = (f.get('fileName') or f.get('path') or '').replace('\\','/')
                if name:
                    files.append(name if '/' in name else 'mods/'+name)
                else:
                    incomplete = True
                    r.setdefault('unresolved',[]).append([f.get('projectID'),f.get('fileID')])
        paths = {n.replace('\\','/')[len(pre):]:n for pre in (prefix,'client-overrides/') for n in names if n.replace('\\','/').startswith(pre)}
        def get(name):
            return decode(member(z,paths[name])) if name in paths else ''
        listed = sorted(set(files+list(paths)))
        files = [n for n in listed if re.fullmatch(r'mods/[^/]+\.jar',n,re.I)]
        mods,games,votes = scan_mods([n for n in files if n not in paths],None,add)
        embedded,eg,ev = scan_mods([paths[n] for n in files if n in paths],
                                    lambda n:io.BytesIO(member(z,n,64<<20)),add)
        mods.update(embedded)
        games.update(eg)
        votes.update(ev)
    else:
        if p.is_file():
            root = p.parent
            src = str(p)
            launcher,cfg = 'HMCL',json.loads(read(p))
        elif (p/'instance.cfg').is_file():
            launcher,src = 'Prism/MultiMC',str(p/'instance.cfg')
            cfg = fields(local('instance.cfg'))
            mc,loader,lv = version_info(json.loads(local('mmc-pack.json') or '{}'))
            root = next((p/n for n in ('.minecraft','minecraft') if (p/n).is_dir()),p)
        elif (p/'profile.json').is_file():
            launcher,src = 'Modrinth App',str(p/'profile.json')
            doc = json.loads(local('profile.json'))
            meta = doc.get('metadata',doc)
            mc = meta.get('game_version') or meta.get('gameVersion','')
            loader = meta.get('loader','')
            lv = meta.get('loader_version') or ''
            if isinstance(lv,dict):
                lv = lv.get('id','')
            cfg = dict(doc.get('java') or {})
            mem = doc.get('memory') or {}
            cfg.update(minMemory=mem.get('minimum'),maxMemory=mem.get('maximum'))
        else:
            settings = '.hmcl/config/instance-game-settings.json'
            if (p/settings).is_file() or (p/(p.name+'.json')).is_file():
                launcher,src = 'HMCL',str(p/settings)
                cfg = json.loads(local(settings) or '{}')
                mc,loader,lv = version_info(json.loads(local(p.name+'.json') or '{}'))
                isolated = 'runningDirectory' in (cfg.get('overrideProperties') or []) or 'runningDirectory' in cfg
                if not isolated and p.parent.name == 'versions' and (p.parent.parent/'mods').is_dir():
                    root = p.parent.parent
            elif (p/'instance-game-settings.json').is_file():
                launcher,src = 'HMCL',str(p/'instance-game-settings.json')
                cfg = json.loads(local('instance-game-settings.json'))
        get = local
        files = sorted(f.relative_to(root).as_posix() for f in (root/'mods').glob('*.jar') if f.is_file())
        mods,games,votes = scan_mods(files,lambda n:safe(root/n),add)
    mc = mc or (games.most_common(1)[0][0] if games else 'unknown')
    loader = (loader or (votes.most_common(1)[0][0] if votes else 'unknown')).lower()
    r.update(launcher=launcher,minecraft=mc,loader=loader,loader_version=lv or None,
             java_target=java_target(mc,loader),jar_count=len(files),mod_ids=sorted(mods))
    jvm(r,cfg,src,add)
    ecosystem(r,mods,add,incomplete)
    scaler_configs = {}
    current = configs(r,mods,get,add,scaler_configs)
    r['upscaling'] = upscaling(scaler_configs,root,mods,log)
    r['active_shader'] = current
    if current and not z and Path(current).name==current and current not in ('.','..'):
        pack = root/'shaderpacks'/current
        if pack.exists():
            def encoded(v,default):
                nums = numbers(v)
                return sum(a*b for a,b in zip(nums,(10000,100,1))) if nums else default
            iris = mods.get('iris',('', '',None))[1]
            r['shaders'].append(shader(pack,cgl,encoded(mc,12001),encoded(iris,10706)))
        else:
            add('D','WARN','shaderpacks','shaderPack',current,'未找到已启用光影')
    return r


def _inspect(p,ram,cgl,only,log):
    p = safe(Path(p).expanduser().absolute())
    if not p.exists():
        raise FileNotFoundError(str(p))
    if log is not None and (only or not p.is_dir()):
        raise LogError('--log 仅可搭配一个解包后的实例目录')
    if only:
        return dict(path=str(p),findings=[],shaders=[shader(f,cgl) for f in targets(p)])
    if p.is_file() and p.name!='instance-game-settings.json':
        with zipfile.ZipFile(p) as z:
            return instance(p,ram,cgl,z)
    return instance(p,ram,cgl,log=log)


def version(value):
    return value if isinstance(value,str) and re.fullmatch(r'[0-9]{1,3}(?:\.[0-9]{1,3}){1,2}',value) else None


def share_current(key,value):
    # Only values generated by this script or validated against a bounded domain.
    if key in ('缺少优化候选','GC','渲染路线','JVM','metadata','projectID','RenderScale #version 410'):
        return value
    if value is None or type(value) is bool:
        return value
    if key == 'JavaPath':
        return value.rsplit(' ',1)[-1]  # architecture() or 'missing'
    if key == 'Xms/Xmx MiB' and all(0 <= v <= 1048576 for v in value):
        return value
    if key in ('JAVA_VERSION','Fabric Loader','Supplementaries','forgeggtu','ggtu','slipstream',
               'gla','recurrentcomplex','tectonic','create'):
        return version(value) or '未确认'
    if key == 'shaderPack':
        return '已选' if value else '未选'
    if key in ('maxFps','maxThreads','renderDistance','block_colors','colours','configVersion'):
        if re.fullmatch(r'[0-9]{1,3}',str(value)):
            return value
    if key == 'irisScale' and re.fullmatch(r'[01](?:\.[0-9]{1,9})?',str(value)):
        return round(float(value),4)
    if value in ('true','false','CUSTOM','custom','AUTO','OFF','disabled','0','2X','3X',
                 'flywheel:off','flywheel:instancing','DEFAULT'):
        return value
    return '已隐藏'


def share_report(raw,index):
    """Project into a shareable schema. Never copy arbitrary keys, paths, compiler errors or source text."""
    out = dict(path='对象 %d'%index, findings=[], shaders=[], privacy='redacted')
    if 'launcher' in raw:
        loader = raw['loader']
        out.update(launcher=raw['launcher'], minecraft=version(raw['minecraft']) or 'unknown',
                   loader=loader if loader in ('forge','neoforge','fabric','cleanroom','quilt') else 'unknown',
                   loader_version=version(raw['loader_version']), java_target=raw['java_target'],
                   ram_gb=raw['ram_gb'], jar_count=raw['jar_count'], active_shader=bool(raw['active_shader']),
                   upscaling=raw['upscaling'])
        if 'unresolved' in raw:
            out['unresolved_count'] = len(raw['unresolved'])
    for item in raw['findings']:
        # module/level/key/target are controlled by the checks, never by filenames or user-defined keys.
        row = {k:item[k] for k in ('module','level','key','target')}
        source = {'A':'启动器','B':'模组','C':'设置','D':'光影'}[row['module']]
        if row['module'] == 'C':
            parent = Path(item['path']).parent
            if 'defaultconfigs' in parent.parts[-5:]:
                source = '默认模板'
        row.update(path=source,current=share_current(row['key'],item['current']))
        out['findings'].append(row)
    for i,s in enumerate(raw['shaders'],1):
        why = {'A':'未见硬依赖','B':'需核对 GLSL 版本','C':'有不兼容的图形功能依赖',
               'U':'无法完成预筛，详情仅本机查看'}[s['grade']]
        row = dict(name='光影 %d'%i,grade=s['grade'],evidence_scope=SCOPE,reasons=[why],
                   enabled_count=len(s.get('enabled',[])), disabled_count=len(s.get('disabled',[])))
        if 'cgl' in s:
            row['cgl'] = ('一对编译链接通过' if s['cgl'].endswith('编译链接通过（仅此对）')
                          else '版本超限，未送编译' if s['cgl']=='版本超限，未送编译' else '抽测未通过')
        out['shaders'].append(row)
    return out


def inspect_path(p,ram=None,cgl=False,only=False,*,local=False,log=None,index=1):
    raw = _inspect(p,ram,cgl,only,log)
    return raw if local else share_report(raw,index)


def human(r,md):
    print(('# ' if md else '')+'Mac MC 只读体检 · '+r['path'])
    print('已隐藏路径、文件名及自由文本' if r.get('privacy') else '本机详情含隐私，请勿分享')
    if 'launcher' in r:
        print('%s · MC %s · %s %s · Java 建议 %s · 内存 %s GB · %d 个本地/清单 JAR' %
              (r['launcher'],r['minecraft'],r['loader'],r['loader_version'] or '?',
               r['java_target'] or '待核',r['ram_gb'] or '?',r['jar_count']))
        print(('\n## ' if md else '\n')+'超分检查（配置通过不代表运行生效）')
        for key,label in [('ggtu','GGTU'), ('fsr1','FSR1')]:
            row = r['upscaling'][key]
            setting = {'enabled':'已开','disabled':'已关闭','unknown':'未知'}[row['setting']]
            runtime = {'matched':'符合生效条件','fallback':'回退','failed':'故障',
                       'unknown':'未知','stale':'过期或时间异常'}[row['runtime']]
            print('- %s · 配置%s · 运行%s · %s · %s' % (
                label, setting, runtime, ' + '.join(row['evidence']) or '无可用证据', row['reason']))
    for level,title in [('FAIL','红灯必查'),('WARN','黄灯建议'),('PASS','绿灯通过'),('INFO','参考信息')]:
        rows = [f for f in r['findings'] if f['level']==level]
        if rows:
            print(('\n## ' if md else '\n')+title)
            for f in rows:
                print('- [{level}] {key} = {current} → {target} ({path})'.format(**f))
    if r['shaders']:
        print('\n光影仅静态 / CGL 预筛，未经实机验证。A 原生候选，B 开关或小修，C 硬依赖，U 待核验')
        if md:
            print('|光影|等级|依据|\n|---|---|---|')
        for s in r['shaders']:
            why = '，'.join(s['reasons'][:3]) or '已扫描 %d 个启用入口，未见硬依赖'%len(s.get('enabled',[]))
            why += ' '+s.get('cgl','')
            print(('|{}|{}|{}|' if md else '{} [{}] {}').format(s['name'],s['grade'],why.replace('\n',' ')))


class PrivateParser(argparse.ArgumentParser):
    def error(self, message):
        # argparse normally echoes unrecognised options and invalid values, including paths.
        self.exit(2,'参数无效，请用 --help 查看用法\n')


def main():
    parser = PrivateParser(description=__doc__, allow_abbrev=False, prog='mac_mc_doctor.py')
    parser.add_argument('paths',nargs='+',help='实例、整合包或光影路径')
    parser.add_argument('--local',action='store_true',help='保留本机路径、文件名和配置详情，请勿分享')
    parser.add_argument('--log',action='append',metavar='PATH',
                        help='仅指定一个实例的完整 UTF-8 .log 文件（上限 8 MiB，24 小时内），默认不读日志')
    parser.add_argument('--shaders-only',action='store_true',help='仅扫描光影目录或 ZIP')
    parser.add_argument('--cgl',action='store_true',help='每包另启子进程抽测一对图形入口')
    parser.add_argument('--ram-gb',type=int,help='物理内存覆盖值')
    fmt = parser.add_mutually_exclusive_group()
    fmt.add_argument('--md',action='store_true')
    fmt.add_argument('--json',action='store_true')
    args = parser.parse_args()
    if args.ram_gb is not None and args.ram_gb<=0:
        parser.exit(2,'物理内存必须为正\n')
    if args.log is not None and (args.shaders_only or len(args.paths) != 1 or len(args.log) != 1):
        parser.exit(2,'--log 仅可搭配一个解包后的实例目录\n')
    log = args.log[0] if args.log else None
    ram = args.ram_gb or ram_size()
    try:
        with warnings.catch_warnings():
            if not args.local:
                warnings.simplefilter('ignore')
            results = [inspect_path(p,ram,args.cgl,args.shaders_only,local=args.local,log=log,index=i)
                       for i,p in enumerate(args.paths,1)]
    except LogError as exc:
        parser.exit(2,str(exc)+'\n')
    except Exception as exc:  # A traceback or arbitrary third-party parse error can expose local paths.
        message = '无法读取或解析输入，请检查路径、权限和文件格式'
        if isinstance(exc, FileNotFoundError):
            message = '未找到指定的实例或文件'
        if args.local:
            message += ' · '+str(exc)
        parser.exit(2,message+'\n')
    if args.json:
        print(json.dumps(results[0] if len(results)==1 else results,ensure_ascii=False,indent=2))
    else:
        for r in results:
            human(r,args.md)


if __name__=='__main__':
    if sys.argv[1:]==['--cgl-worker']:
        cgl_worker()
    else:
        main()
