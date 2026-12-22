"""Read-only macOS OpenGL 4.1 shaderpack pre-flight auditor.

Usage:
    python3 tools/shader_audit.py /path/to/shader.zip
    python3 tools/shader_audit.py /path/to/shaderpacks_dir --cgl
"""
import argparse
import ctypes as ct
import hashlib
import posixpath
import re
import subprocess
import sys
import zipfile
from pathlib import Path

FEATURES = [
    r'\bimageLoad\s*\(',
    r'\bimageStore\s*\(',
    r'\bstd430\b',
    r'\b(?:imageAtomic|atomic)\w*\s*\(',
    r'layout\s*\([^)]*\bbinding\s*=',
    r'\bin\s+const\b',
]


def sources(p: Path):
    if p.is_dir():
        data = {f.relative_to(p).as_posix(): f.read_bytes() for f in p.rglob('*') if f.is_file()}
    else:
        with zipfile.ZipFile(p) as a:
            data = {n: a.read(n) for n in a.namelist() if not n.endswith('/')}
    return {
        n.split('shaders/', 1)[1]: v.decode('utf-8-sig', 'replace')
        for n, v in data.items()
        if 'shaders/' in n
        and '__MACOSX' not in n
        and not n.lower().endswith(('.png', '.jpg', '.dat', '.bin', '.properties', '.lang', '.txt', '.raw', '.noise'))
        and b'\0' not in v
    }


def clean(s: str) -> str:
    return re.sub(r'/\*.*?\*/|//[^\n]*', '', s, flags=re.S)


def check_gl(gl, obj, label: str, link: bool = False):
    status = ct.c_int()
    if link:
        gl.glGetProgramiv(obj, 0x8B82, ct.byref(status))
    else:
        gl.glGetShaderiv(obj, 0x8B81, ct.byref(status))
    if not status.value:
        buf = ct.create_string_buffer(2048)
        n = ct.c_int()
        if link:
            gl.glGetProgramInfoLog(obj, len(buf), ct.byref(n), buf)
        else:
            gl.glGetShaderInfoLog(obj, len(buf), ct.byref(n), buf)
        raise ValueError(f'{label}: {buf.value.decode("utf-8", "replace").strip()}')


def context():
    gl = ct.CDLL('/System/Library/Frameworks/OpenGL.framework/OpenGL')
    fmt, ctx, count = ct.c_void_p(), ct.c_void_p(), ct.c_int()
    if (
        gl.CGLChoosePixelFormat((ct.c_int * 5)(99, 0x4100, 96, 73, 0), ct.byref(fmt), ct.byref(count))
        or not count.value
        or gl.CGLCreateContext(fmt, None, ct.byref(ctx))
        or gl.CGLSetCurrentContext(ctx)
    ):
        raise RuntimeError('macOS CGL OpenGL 4.1 Core context unavailable')
    gl.CGLDestroyPixelFormat(fmt)
    gl.glGetString.restype = ct.c_char_p
    print('CGL:', gl.glGetString(0x1F02).decode(), '|', gl.glGetString(0x1F01).decode())
    return gl, ctx


def expand(d, n, parents=()):
    if n in parents:
        raise ValueError('include cycle ' + n)
    def inc(m):
        path = posixpath.normpath(posixpath.join(posixpath.dirname(n), m[1])).lstrip('/')
        return expand(d, path, parents + (n,))
    return re.sub(r'(?m)^[ \t]*#\s*include\s*"([^"]+)"', inc, clean(d[n]))


def probe(gl, d):
    files = sorted(
        (n for n in d if n.split('/')[-1] == 'final.fsh' and n[:-3] + 'vsh' in d),
        key=lambda n: (n not in ('final.fsh', 'world0/final.fsh'), len(n), n),
    )
    if not files:
        files = sorted(n for n in d if n.endswith('.fsh') and n[:-3] + 'vsh' in d)
    if not files:
        return 'no vsh/fsh pair'
    base = files[0][:-3]
    repaired = any('#include settings.glsl' in v for v in d.values())
    if repaired:
        d = {k: v.replace('#include settings.glsl', '#include "settings.glsl"') for k, v in d.items()}
    program = gl.glCreateProgram()
    try:
        for ext, stage in [('vsh', 0x8B31), ('fsh', 0x8B30)]:
            s = expand(d, base + ext)
            if re.search(r'#\s*version\s+4[2-9]0', s):
                return base + ' FAIL (version>410)'
            pre = """#version 410 core
#define IS_IRIS 1
#define MC_VERSION 12001
#define IRIS_VERSION 10706
#define MC_OS_MAC 1
#define MC_HAND_DEPTH 0.125
#define MC_GL_VENDOR_APPLE 1
#define MC_RENDER_QUALITY 1.0
#define MC_SHADOW_QUALITY 1.0
uniform mat4 mcModelViewMatrix, mcProjectionMatrix, mcModelViewProjectionMatrix, mcTextureMatrix[8];
uniform mat3 mcNormalMatrix;
"""
            if ext == 'vsh':
                pre += 'in vec4 mcVertex, mcColor, mcMultiTexCoord0, mcMultiTexCoord1;\nin vec3 mcNormal;\n'
            else:
                pre += 'out vec4 mcFragData[8];\n'
            s = re.sub(r'(?m)^\s*#\s*version[^\n]*', '', s)
            s = re.sub(r'\bgl_(Vertex|Color|MultiTexCoord[01]|Normal|ModelViewProjectionMatrix|ProjectionMatrix|ModelViewMatrix|NormalMatrix|TextureMatrix|FragData)\b', r'mc\1', s)
            if ext == 'vsh':
                s = re.sub(r'\battribute\b', 'in', s)
            s = re.sub(r'\bvarying\b', 'out' if ext == 'vsh' else 'in', s)
            s = re.sub(r'\btexture[23]D(Lod)?\s*\(', r'texture\1(', s)
            s = s.replace('gl_FragColor', 'mcFragData[0]').replace('ftransform()', '(mcModelViewProjectionMatrix*mcVertex)')
            raw = re.sub(r'(?m)^\s*#\s*extension[^\n]*', '', s)
            if re.search(r'(?m)^\s*#\s*(?:include|import|embed)', raw):
                raise ValueError('unexpanded directive')
            result = subprocess.run(
                ['/usr/bin/clang', '-E', '-P', '-undef', '-nostdinc', '-x', 'c', '-'],
                input=(pre.split('\n', 1)[1] + raw).encode(),
                capture_output=True,
            )
            if result.returncode:
                raise ValueError(result.stderr.decode('utf-8', 'replace')[:140])
            ptr = ct.c_char_p(b'#version 410 core\n' + result.stdout)
            shader = gl.glCreateShader(stage)
            try:
                gl.glShaderSource(shader, 1, ct.byref(ptr), None)
                gl.glCompileShader(shader)
                check_gl(gl, shader, base + ext)
                gl.glAttachShader(program, shader)
            finally:
                gl.glDeleteShader(shader)
        gl.glLinkProgram(program)
        check_gl(gl, program, base + 'link', True)
        return base + (' quoted-include OK' if repaired else ' CGL OK')
    finally:
        gl.glDeleteProgram(program)


def iter_targets(paths):
    for raw in paths:
        p = Path(raw).expanduser()
        if not p.exists():
            raise FileNotFoundError(p)
        if p.is_file() and p.suffix.lower() == '.zip':
            yield p
        elif p.is_dir():
            if (p / 'shaders').is_dir():
                yield p
            else:
                for child in sorted(p.iterdir()):
                    if child.suffix.lower() == '.zip' or (child.is_dir() and (child / 'shaders').is_dir()):
                        yield child


def main():
    parser = argparse.ArgumentParser(description='Read-only macOS OpenGL 4.1 shaderpack auditor.')
    parser.add_argument('paths', nargs='+', help='Shaderpack .zip file(s) or shaderpacks directory')
    parser.add_argument('--cgl', action='store_true', help='Run headless Apple OpenGL 4.1 Core compile probe (macOS only)')
    args = parser.parse_args()

    gl, ctx = context() if args.cgl else (None, None)
    try:
        for p in iter_targets(args.paths):
            d = sources(p)
            s = '\n'.join(map(clean, d.values()))
            digest = hashlib.sha256(p.read_bytes()).hexdigest()[:12] if p.is_file() else 'dir'
            versions = sorted(set(re.findall(r'(?m)^\s*#\s*version\s+(\d+)', s)))
            csh = sum(n.endswith(('.csh', '.comp')) for n in d)
            flags = [len(re.findall(x, s, re.M)) for x in FEATURES]
            verdict = 'FAIL_GL41' if (csh > 0 or any(int(v) > 410 for v in versions) or any(flags[:5])) else 'LIKELY_GL41_OK'
            print(f'{p.name} | sha256={digest} | versions={versions} | compute={csh} | gl42+_hits={flags} | {verdict}', flush=True)
            if gl:
                try:
                    print('  probe:', probe(gl, d), flush=True)
                except (ValueError, KeyError) as e:
                    print('  probe FAIL:', str(e)[:160], flush=True)
    finally:
        if ctx:
            gl.CGLSetCurrentContext(None)
            gl.CGLDestroyContext(ctx)


if __name__ == '__main__':
    main()
