from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SELF = Path(__file__).resolve()
SYNC_GUIDE = ROOT / "UPSTREAM_SYNC.md"
IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".gif", ".ico", ".webp", ".bmp", ".tif", ".tiff", ".avif"}
SKIP_DIRS = {".git", "node_modules", ".venv", "venv", "__pycache__", ".mypy_cache", ".pytest_cache", ".ruff_cache"}
LOCK_NAMES = {"uv.lock", "poetry.lock", "pdm.lock", "pipfile.lock", "cargo.lock", "package-lock.json", "npm-shrinkwrap.json", "yarn.lock", "pnpm-lock.yaml", "bun.lock", "bun.lockb"}


def brand_replacement(match: re.Match[str]) -> str:
    word = match.group(0)
    if word.lower() == "openultron":
        if word.isupper():
            return "OPENJARVIS"
        if word.islower():
            return "openjarvis"
        return "OpenJARVIS"
    if word.islower():
        return "jarvis"
    return "JARVIS"


BRAND_RE = re.compile(r"openultron|ultron", re.IGNORECASE)
CRIMSON_RE = re.compile(r"\bcrimson\b", re.IGNORECASE)
TAILWIND_RED_RE = re.compile(
    r"(?<![\w-])((?:[A-Za-z0-9_-]+:)*(?:text|bg|border|ring|outline|decoration|shadow|from|via|to|accent|caret|fill|stroke)-)red-(\d{2,3})(/\d+)?",
    re.IGNORECASE,
)
HEX_RE = re.compile(r"#([0-9a-fA-F]{3,4}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})\b")
RGB_RE = re.compile(r"\b(rgba?)\(\s*([^)]*?)\s*\)", re.IGNORECASE)
HSL_RE = re.compile(r"\b(hsla?)\(\s*([^)]*?)\s*\)", re.IGNORECASE)
CSS_RED_WORD_RE = re.compile(r"(?i)(^|[:(,]\s*)(red|crimson|firebrick|darkred|indianred)(?=\s*[;,)])")
VEC3_RE = re.compile(r"\bvec3\(\s*([-+0-9.eE]+)\s*,\s*([-+0-9.eE]+)\s*,\s*([-+0-9.eE]+)\s*\)")
WARNING_RGB = {(239, 68, 68), (220, 38, 38), (255, 59, 59), (255, 107, 107), (243, 139, 168), (243, 133, 136)}


def hud_color(r: float, g: float, b: float) -> str:
    # Established UI error shades remain diagnostic amber; other red-dominant art becomes Butler Cyan.
    key = tuple(round(v) for v in (r, g, b))
    return "#FF8A00" if key in WARNING_RGB else "#19D3F0"


def color_is_red(r: float, g: float, b: float) -> bool:
    high, low = max(r, g, b), min(r, g, b)
    if high < 150 or high == low:
        return False
    delta = high - low
    if high == r:
        hue = 60 * (((g - b) / delta) % 6)
    elif high == g:
        hue = 60 * (((b - r) / delta) + 2)
    else:
        hue = 60 * (((r - g) / delta) + 4)
    saturation = delta / high
    return saturation >= 0.3 and (hue <= 22 or hue >= 338)


def replace_hex(match: re.Match[str]) -> str:
    raw = match.group(1)
    # Avoid rewriting numeric issue references such as #923 as if they were #rgb colors.
    if len(raw) in (3, 4) and not any(char.lower() in "abcdef" for char in raw):
        return match.group(0)
    if len(raw) in (3, 4):
        r, g, b = (int(c * 2, 16) for c in raw[:3])
        alpha = raw[3] * 2 if len(raw) == 4 else ""
    else:
        r, g, b = (int(raw[i:i + 2], 16) for i in (0, 2, 4))
        alpha = raw[6:] if len(raw) == 8 else ""
    if not color_is_red(r, g, b):
        return match.group(0)
    mapped = hud_color(r, g, b)
    return mapped + (alpha.upper() if alpha else "")


def replace_rgb(match: re.Match[str]) -> str:
    fn, body = match.group(1), match.group(2)
    normalized = body.replace("/", " ").replace(",", " ")
    parts = normalized.split()
    if len(parts) < 3:
        return match.group(0)
    try:
        rgb = [float(part.rstrip("%")) * (2.55 if "%" in part else 1) for part in parts[:3]]
    except ValueError:
        return match.group(0)
    if not color_is_red(*rgb):
        return match.group(0)
    mapped = hud_color(*rgb).removeprefix("#")
    channels = tuple(int(mapped[i:i + 2], 16) for i in (0, 2, 4))
    if len(parts) > 3:
        if "," in body:
            return f"{fn}({channels[0]}, {channels[1]}, {channels[2]}, {parts[3]})"
        return f"{fn}({channels[0]} {channels[1]} {channels[2]} / {parts[3]})"
    return f"{fn}({channels[0]}, {channels[1]}, {channels[2]})"


def replace_hsl(match: re.Match[str]) -> str:
    fn, body = match.group(1), match.group(2)
    normalized = body.replace("/", " ").replace(",", " ")
    parts = normalized.split()
    if len(parts) < 3:
        return match.group(0)
    try:
        hue = float(parts[0].rstrip("deg")) % 360
        saturation = float(parts[1].rstrip("%"))
    except ValueError:
        return match.group(0)
    if saturation < 45 or min(hue, 360 - hue) > 18:
        return match.group(0)
    hue_out = 190
    if len(parts) > 3:
        if "," in body:
            return f"{fn}({hue_out}, 100%, {parts[2]}, {parts[3]})"
        return f"{fn}({hue_out} 100% {parts[2]} / {parts[3]})"
    return f"{fn}({hue_out}, 100%, {parts[2]})"


def convert_text(text: str) -> str:
    text = BRAND_RE.sub(brand_replacement, text)
    text = CRIMSON_RE.sub("amber", text)
    text = TAILWIND_RED_RE.sub(lambda m: f"{m.group(1)}amber-{m.group(2)}{m.group(3) or ''}", text)
    text = HEX_RE.sub(replace_hex, text)
    text = RGB_RE.sub(replace_rgb, text)
    text = HSL_RE.sub(replace_hsl, text)
    def replace_vec3(match: re.Match[str]) -> str:
        try:
            rgb = tuple(float(match.group(i)) for i in (1, 2, 3))
        except ValueError:
            return match.group(0)
        if not color_is_red(*rgb):
            return match.group(0)
        mapped = hud_color(*rgb).removeprefix("#")
        channels = tuple(int(mapped[i:i + 2], 16) for i in (0, 2, 4))
        return f"vec3({channels[0]}.0, {channels[1]}.0, {channels[2]}.0)"
    text = VEC3_RE.sub(replace_vec3, text)
    text = CSS_RED_WORD_RE.sub(lambda m: f"{m.group(1)}#FF8A00", text)
    return text


def excluded_dir(path: Path) -> bool:
    return any(part.lower() in SKIP_DIRS for part in path.parts)


def is_lockfile(path: Path) -> bool:
    return path.name.lower() in LOCK_NAMES or path.name.lower().endswith((".lock", ".lockb"))


def text_files() -> list[Path]:
    files: list[Path] = []
    for base, dirs, names in os.walk(ROOT):
        relbase = Path(base).relative_to(ROOT)
        dirs[:] = [d for d in dirs if d.lower() not in SKIP_DIRS]
        for name in names:
            path = Path(base) / name
            if path.resolve() == SELF or path.resolve() == SYNC_GUIDE.resolve() or is_lockfile(path):
                continue
            files.append(path)
    return files


def text_bytes(path: Path) -> tuple[bytes, str] | None:
    try:
        raw = path.read_bytes()
        if b"\0" in raw:
            return None
        return raw, raw.decode("utf-8")
    except (OSError, UnicodeDecodeError):
        return None


def rename_name(name: str) -> str:
    return BRAND_RE.sub(brand_replacement, name)


def safe_rename(source: Path, target: Path, dry_run: bool) -> None:
    if source == target:
        return
    if target.exists() and not os.path.samefile(source, target):
        raise RuntimeError(f"Rename destination already exists: {target.relative_to(ROOT)}")
    if dry_run:
        print(f"RENAME {source.relative_to(ROOT)} -> {target.relative_to(ROOT)}")
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists():  # case-only rename on case-insensitive filesystems
        temp = source.with_name(source.name + ".jarvis-rename-tmp")
        source.rename(temp)
        temp.rename(target)
    else:
        source.rename(target)


def all_paths() -> list[Path]:
    paths: list[Path] = []
    for base, dirs, names in os.walk(ROOT):
        dirs[:] = [d for d in dirs if d.lower() not in SKIP_DIRS]
        paths.extend(Path(base) / d for d in dirs)
        paths.extend(Path(base) / n for n in names)
    return sorted(paths, key=lambda p: len(p.parts), reverse=True)


def convert(dry_run: bool) -> tuple[int, int]:
    changed_text = 0
    for path in text_files():
        result = text_bytes(path)
        if result is None:
            continue
        raw, text = result
        converted = convert_text(text)
        if converted != text:
            changed_text += 1
            if dry_run:
                print(f"TEXT  {path.relative_to(ROOT)}")
            else:
                path.write_bytes(converted.encode("utf-8"))

    renamed = 0
    for path in all_paths():
        if not path.exists() or path.resolve() == SELF or path.resolve() == SYNC_GUIDE.resolve() or (path.is_file() and is_lockfile(path)):
            continue
        new_name = rename_name(path.name)
        if new_name != path.name:
            safe_rename(path, path.with_name(new_name), dry_run)
            renamed += 1
    return changed_text, renamed


def changed_paths(upstream_base: str | None) -> set[str]:
    if not upstream_base:
        return set()
    try:
        out = subprocess.check_output(
            ["git", "diff", "--name-only", "--diff-filter=ACMR", upstream_base, "--"],
            cwd=ROOT,
            stderr=subprocess.DEVNULL,
            text=True,
        )
    except (OSError, subprocess.CalledProcessError):
        print(f"WARNING: could not inspect image changes against {upstream_base}.", file=sys.stderr)
        return set()
    return {line.strip().replace("\\", "/") for line in out.splitlines() if line.strip()}


def warn_binary_assets(upstream_base: str | None) -> list[str]:
    touched = changed_paths(upstream_base)
    flagged: list[str] = []
    for rel in sorted(touched):
        path = ROOT / Path(rel)
        if path.suffix.lower() not in IMAGE_SUFFIXES:
            continue
        under_assets = any(part.lower() in {"assets", "icons", "images"} for part in Path(rel).parts)
        filename_brand = bool(BRAND_RE.search(path.name))
        if under_assets or filename_brand:
            flagged.append(rel)
    if flagged:
        print("WARNING: manually review changed raster/image assets; binary art was not modified:")
        for item in flagged:
            print(f"  - {item}")
    return flagged


def audit() -> list[str]:
    needle = "ult" + "ron"
    hits: list[str] = []
    for path in text_files():
        if path.suffix.lower() in IMAGE_SUFFIXES:
            continue
        result = text_bytes(path)
        if result is None:
            continue
        _, text = result
        for line_no, line in enumerate(text.splitlines(), 1):
            if needle in line.lower():
                hits.append(f"{path.relative_to(ROOT)}:{line_no}:{line.strip()}")
    return hits


def main() -> int:
    parser = argparse.ArgumentParser(description="Apply the OpenJARVIS naming and HUD conversion to this checkout.")
    parser.add_argument("--dry-run", action="store_true", help="show planned text and path changes without writing")
    parser.add_argument("--audit", action="store_true", help="audit text files for upstream branding after conversion")
    parser.add_argument("--upstream-base", help="base revision for flagging changed raster assets during a sync")
    args = parser.parse_args()
    changed_text, renamed = convert(args.dry_run)
    print(f"Conversion {'would change' if args.dry_run else 'changed'} {changed_text} text file(s) and {renamed} path(s).")
    warn_binary_assets(args.upstream_base)
    if args.audit:
        hits = audit()
        if hits:
            print("AUDIT FAILED: upstream branding remains in text files:", file=sys.stderr)
            for hit in hits:
                print(hit, file=sys.stderr)
            return 1
        print("AUDIT PASSED: no upstream branding remains in text files.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
