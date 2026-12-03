#!/usr/bin/env python3
r"""
Build TTS-ready Lua scripts from the split .ttslua sources by expanding
#include directives in place (the same thing the TTS VS Code extension does).
TTS itself does not understand #include, so the BUILT files are what get
pasted into the objects' scripts in TTS, never the sources.

Usage:
    python merge_scripts.py [root_folder] [output_file] [--entry PATH]

Without --entry, builds everything:
    scripts/global.ttslua               -> <root>/merged/global_merged.ttslua (or output_file)
    scripts/control_panel_page_N.ttslua -> <root>/merged/control_panel_page_N.ttslua
    xml/<name>.xml                      -> <root>/merged/<name>.xml (XML UI wrapped in include markers)
With --entry, builds only that file (default output <root>/merged/<name>.ttslua).

Include syntax handled:
    #include !\TTSCarcassonne\scripts\state_machine
    #include !\TTSCarcassonne\tile_data\base\Card.c107f0.ttslua

The leading "!" and the repo folder name ("TTSCarcassonne") map to root_folder.
If the path has no extension, ".ttslua" (then ".lua") is tried. Includes are
expanded recursively exactly where the directive appears, so tile data entries
end up inside the "globalTileData = { ... }" table.

Each included block is wrapped in "----#include <path>" comment markers, the
same bundle format the TTS extension produces. Commented-out directives
(e.g. "----#include ...") in sources are left untouched.
"""

import re
import sys
from pathlib import Path

INCLUDE_RE = re.compile(r"^[ \t]*#include[ \t]+(.+?)[ \t]*$")
EXTENSIONS = ("", ".ttslua", ".lua")
REPO_NAME = "TTSCarcassonne"  # folder name used in #include paths


def resolve_include(raw, root):
    # Map an #include argument to a file under root.
    path = raw.strip().strip('"').strip("<>")
    parts = [p for p in re.split(r"[\\/]+", path) if p]
    if parts and parts[0] == "!":
        parts = parts[1:]
    candidates = []
    if parts:
        candidates.append(parts[1:])  # drop repo folder name (e.g. TTSCarcassonne)
        candidates.append(parts)       # or treat the path as relative to root
    for rel in candidates:
        if not rel:
            continue
        base = root.joinpath(*rel)
        for ext in EXTENSIONS:
            p = base.with_name(base.name + ext) if ext else base
            if p.is_file():
                return p
    return None


def expand(path, root, stack, stats):
    # Return the contents of path with all #include lines expanded.
    path = path.resolve()
    if path in stack:
        chain = " -> ".join(p.name for p in stack + [path])
        raise RuntimeError("circular #include: " + chain)
    stats["files"] += 1
    text = path.read_text(encoding="utf-8-sig")
    out = []
    for lineno, line in enumerate(text.splitlines(), 1):
        m = INCLUDE_RE.match(line)
        if not m:
            out.append(line)
            continue
        target = resolve_include(m.group(1), root)
        if target is None:
            raise RuntimeError("{}:{}: cannot resolve '{}'".format(path, lineno, line.strip()))
        stats["includes"] += 1
        marker = "----#include " + m.group(1).strip()
        out.append(marker)
        out.append(expand(target, root, stack + [path], stats))
        out.append(marker)
    return "\n".join(out)


def include_name(path, root):
    # The #include path for a file, e.g. !\TTSCarcassonne\scripts\global
    rel = path.resolve().relative_to(root).with_suffix("")
    return "!\\" + REPO_NAME + "\\" + "\\".join(rel.parts)


def build(entry, output, root):
    # Expand entry into output, wrapped in ----#include markers like a TTS extension bundle.
    stats = {"files": 0, "includes": 0}
    body = expand(entry, root, [], stats)
    if stats["includes"] == 0 and entry.name == "global.ttslua":
        print("  SKIP {}: no #include lines (already merged), {} left unchanged".format(
            entry.relative_to(root), output))
        return
    marker = "----#include " + include_name(entry, root)
    merged = marker + "\n" + body + "\n" + marker + "\n"
    output.parent.mkdir(parents=True, exist_ok=True)
    with open(output, "w", encoding="utf-8") as f:
        f.write(merged)
    print("  {} -> {}  ({} include(s), {:,} lines)".format(
        entry.relative_to(root), output, stats["includes"], merged.count("\n")))


def build_xml(source, output, root):
    # Wrap an xml/ UI file in <!-- include --> markers, the format TTS saves for an included XML UI.
    rel = source.resolve().relative_to(root)
    marker = "<!-- include !\\" + REPO_NAME + "\\" + "\\".join(rel.parts) + " -->"
    body = source.read_text(encoding="utf-8-sig").replace("\r\n", "\n").rstrip("\n")
    output.parent.mkdir(parents=True, exist_ok=True)
    with open(output, "w", encoding="utf-8") as f:
        f.write(marker + "\n" + body + "\n" + marker + "\n")
    print("  {} -> {}".format(rel, output))


def main():
    args = sys.argv[1:]
    entry_arg = None
    if "--entry" in args:
        i = args.index("--entry")
        if i + 1 >= len(args):
            print("ERROR: --entry needs a path")
            sys.exit(1)
        entry_arg = args[i + 1]
        del args[i:i + 2]

    root = Path(args[0]) if args else Path(".")
    if not root.is_dir():
        print("ERROR: folder not found: {}".format(root))
        sys.exit(1)
    root = root.resolve()

    jobs = []
    if entry_arg is not None:
        entry = Path(entry_arg)
        if not entry.is_absolute():
            entry = root / entry
        output = Path(args[1]) if len(args) > 1 else root / "merged" / (entry.stem + ".ttslua")
        jobs.append((entry, output))
    else:
        output = Path(args[1]) if len(args) > 1 else root / "merged" / "global_merged.ttslua"
        jobs.append((root / "scripts" / "global.ttslua", output))
        for panel in sorted((root / "scripts").glob("control_panel_page_*.ttslua")):
            jobs.append((panel, root / "merged" / panel.name))

    print("Root folder : {}".format(root))
    try:
        for entry, output in jobs:
            if not entry.is_file():
                raise RuntimeError("entry file not found: {}".format(entry))
            if entry.resolve() == output.resolve():
                raise RuntimeError("output would overwrite the entry file: {}".format(entry))
            build(entry.resolve(), output, root)
        if entry_arg is None:
            # XML UI: copied to merged/ with include markers, ready to paste into the object's UI editor
            for xml in sorted((root / "xml").glob("*.xml")):
                build_xml(xml, root / "merged" / xml.name, root)
    except RuntimeError as e:
        print("ERROR: {}".format(e))
        sys.exit(1)
    print("Done!")


if __name__ == "__main__":
    main()
