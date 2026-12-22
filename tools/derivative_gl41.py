"""Convert Derivative Main d24.4.14 shaderpack for native Apple OpenGL 4.1 (no game/template writes)."""
import argparse
import hashlib
import io
from pathlib import Path, PurePosixPath
import re
import zipfile

DEFAULT_SOURCE = Path("Derivative-Main-d24.4.14.zip")
DEFAULT_output = Path("Derivative-MacGL41.zip")
SHA = "71d2ee4bca827efa0bd9419ce9c0f94d0f2fe3b882bedc2a565d6d2f612e0e95"
LANG = (".glsl", ".inc", ".vsh", ".fsh", ".vert", ".frag")
PROPS = "shaders/shaders.properties"
WORLDS = ("world0", "world1", "world-1")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def rewrite(name, data):
    if name == PROPS:
        # Preserve the author's original 3/7 gates for every dimension.
        start, tail = data.split(b"#if MC_VERSION < 11605\r\n")
        frag, rest = tail.split(b"#else\r\n", 1)
        end = rest.split(b"#endif\r\n", 1)[1]
        return start + frag + end
    if not name.endswith(LANG):
        return data
    s = data.decode("utf8")
    s = re.sub(r"(?m)^#version (450|430) ", "#version 410 ", s)
    s = re.sub(r"\bin const ", "const in ", s)
    # In GLSL 4.10 these initializers are runtime expressions, e.g. uniforms
    # and user-defined function calls. Keep all values and calculations.
    s = re.sub(r"\bconst (?=(?:float|vec[23]|mat2) (?:gg|yb|rs|angleStep|rotStep|"
               r"maxLength|minLength|lightWeight|sunLuminance|coeff|focalLength|aperture)\b)", "", s)
    s = s.replace("textureLod(shadowtex1, vec3(sampleCoord, shadowProjPos.z), 0).x",
                  "textureLod(shadowtex1, vec3(sampleCoord, shadowProjPos.z), 0.0)")
    if name.endswith("/Noise.inc"):
        # Apple's offline linker crashes when this global initializer calls
        # triple32(). Compute the same deterministic seed at first use.
        s, count = re.subn(
            r"uint randState = (triple32\(.*?\));\s*uint RandNext\(\) \{ return randState = triple32\(randState\); \}",
            r"uint randState;\r\nbool randSeeded = false;\r\nuint RandNext() {\r\n"
            r"    if (!randSeeded) { randState = \1; randSeeded = true; }\r\n"
            r"    return randState = triple32(randState);\r\n}", s)
        require(count == 1, name)
    if name.endswith(("/Hand.vert", "/HandWater.vert")):
        # Without a normal map the fragment multiplies by (0,0,1). Give the
        # two unused columns defined values for Apple's varying linker.
        s = s.replace("tbnMatrix[2] = normalize", "tbnMatrix = mat3(1.0);\r\n    tbnMatrix[2] = normalize")
    if name.endswith(("SpatialFilter.frag", "ReflectionFilter.frag")):
        # Compute coordinates denote the pixel's integer corner, not its center.
        s = s.replace("gl_FragCoord.xy * screenPixelSize", "vec2(texel) * screenPixelSize")
    if name.endswith("SpatialFilter.frag"):
        # Match imageLoad outside the full image and across the packed quadrants.
        # Dropping out-of-quadrant samples changes the original edge weights.
        helper = """vec4 readPacked(ivec2 p) {
    if (any(lessThan(p, ivec2(0))) || any(greaterThanEqual(p, textureSize(colortex0, 0))))
        return vec4(0.0);
    return texelFetch(colortex0, p, 0);
}

""".replace("\n", "\r\n")
        s = s.replace("void main()", helper + "void main()")
        s = re.sub(r"(?m)^\s*if \(clamp\(sampleTexel,.*?continue;", "", s)
        s = re.sub(r"texelFetch\(colortex0, (sampleTexel(?: \+ shift)?), 0\)", r"readPacked(\1)", s)
        s = s.replace("indirectData /= sumWeight;", "indirectData = clamp16F(indirectData / sumWeight);")
        s = s.replace("lessThan(texel, ceil", "lessThan(vec2(texel), ceil")
        s = s.replace("dotSelf(offset)", "dotSelf(vec2(offset))")
    return s.encode("utf8")


def validate(z):
    require(z.testzip() is None, "CRC")
    files = set(z.namelist())
    require(len(files) == len(z.namelist()), "duplicate entries")
    forbidden = re.compile(rb"imageLoad|imageStore|std430|gl_GlobalInvocationID|gl_LocalInvocation|"
                           rb"gl_WorkGroup|\bimage2D\b|\bcolorimg\d|\batomic\w*\(|layout\s*\([^)]*binding")
    versions = []
    for name in files:
        require(not name.lower().endswith((".csh", ".comp")), name)
        data = z.read(name)
        require(not forbidden.search(data), name)
        versions.extend(re.findall(rb"(?m)^\s*#\s*version\s+(\d+)", data))
        if name.endswith(LANG):
            if name.endswith((".vsh", ".fsh")):
                require(data.startswith(b"#version 410 compatibility"), name)
                require(name[:-3] + ("vsh" if name.endswith(".fsh") else "fsh") in files, name)
            for inc in re.findall(rb'(?m)^[ \t]*#include\s+"([^"]+)"', data):
                path = inc.decode()
                dest = PurePosixPath("shaders") / path[1:] if path.startswith("/") else PurePosixPath(name).parent / path
                require(str(dest) in files, str(dest))
    require(versions == [b"410"] * 202, "version or stage count")
    props = z.read(PROPS).decode()
    for world in WORLDS:
        for slot, target, effect, gate in (
            (3, 0, "SpatialFilter", "SSAO_ENABLED" if world == "world-1" else "GI_ENABLED || SSAO_ENABLED"),
            (7, 2, "ReflectionFilter", "REFLECTION_FILTER && SPECULAR_MAP"),
        ):
            for number, setting in ((slot, gate), (slot + 1, "false")):
                match = re.findall(rf"(?m)^\s*program\.{world}/deferred{number}\.enabled\s*=\s*([^\r\n]+)", props)
                require(match == [setting], (world, number, match))
            require(f'/program/{effect}.frag' in z.read(f'shaders/{world}/deferred{slot}.fsh').decode(), effect)
            frag = z.read(f"shaders/program/{effect}.frag").decode()
            require(f"DRAWBUFFERS:{target} " in frag and f"texelFetch(colortex{target}," in frag, effect)
    require("clamp16F(indirectData / sumWeight)" in z.read("shaders/program/SpatialFilter.frag").decode(), "spatial")
    print("Static OK: 100 pairs, 202 version 410, 0 compute/forbidden, all includes and 12 gates checked")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=DEFAULT_SOURCE, help="Path to original Derivative Main d24.4.14 .zip")
    parser.add_argument("--output", type=Path, default=DEFAULT_output, help="Path for generated macOS GL 4.1 .zip")
    parser.add_argument("--build", action="store_true", help="create output zip once, refuses to overwrite")
    args = parser.parse_args()
    source = args.source.expanduser()
    output = args.output.expanduser()
    data = source.read_bytes()
    require(hashlib.sha256(data).hexdigest() == SHA, "unexpected source version")
    with zipfile.ZipFile(io.BytesIO(data)) as src:
        expected = {n: rewrite(n, src.read(n)) for n in src.namelist() if not n.endswith((".csh", ".comp"))}
        if args.build:
            stream = io.BytesIO()
            with zipfile.ZipFile(stream, "w") as out:
                for name, blob in expected.items():
                    out.writestr(src.getinfo(name), blob)
            with zipfile.ZipFile(stream) as candidate:
                validate(candidate)
            require(output.parent.resolve() == output.parent, "refusing redirected destination")
            with output.open("xb") as f:
                f.write(stream.getvalue())
        with zipfile.ZipFile(output) as actual:
            validate(actual)
            require(expected == {n: actual.read(n) for n in actual.namelist()}, "unexpected modifications")
    print(output, hashlib.sha256(output.read_bytes()).hexdigest())


if __name__ == "__main__":
    main()
