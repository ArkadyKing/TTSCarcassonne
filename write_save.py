#!/usr/bin/env python3
r"""
Build the scripts (merge_scripts.py) and write them into a TTS save file, so the
game can be loaded with the new code without pasting anything by hand.

Usage:
    python write_save.py <save.json> [--out OUT.json] [--no-build]

Writes:
    merged/global_merged.ttslua          -> Global Lua script
    merged/global.xml                    -> Global XML UI
    merged/control_panel_page_N.ttslua   -> Lua of control panel page N
    merged/control_panel_page_N.xml      -> XML UI of control panel page N

The control panel is one object (CONTROL_PANEL_GUID) whose pages are TTS states:
the active page is the object itself, the others are in its "States". Each page is
recognised by its nickname "Control Panel p. N", so all pages are written whichever
one is currently shown.

Without --out the save is overwritten; a copy of the original is kept next to it
as <save>.bak (not .json, so TTS does not list it as a save).
"""

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
MERGED = ROOT / "merged"
CONTROL_PANEL_GUID = "45460c"
PAGE_RE = re.compile(r"Control Panel p\. (\d+)")


def read(name):
    path = MERGED / name
    if not path.is_file():
        raise RuntimeError("built file not found: {}".format(path))
    return path.read_text(encoding="utf-8")


def write_page(obj, report):
    m = PAGE_RE.search(obj.get("Nickname") or "")
    if not m:
        raise RuntimeError("control panel state {} has no 'Control Panel p. N' nickname: {!r}".format(
            obj.get("GUID"), obj.get("Nickname")))
    page = m.group(1)
    obj["LuaScript"] = read("control_panel_page_{}.ttslua".format(page))
    obj["XmlUI"] = read("control_panel_page_{}.xml".format(page))
    report.append(page)


def main():
    args = sys.argv[1:]
    out = None
    if "--out" in args:
        i = args.index("--out")
        if i + 1 >= len(args):
            print("ERROR: --out needs a path")
            sys.exit(1)
        out = Path(args[i + 1])
        del args[i:i + 2]
    build = "--no-build" not in args
    args = [a for a in args if a != "--no-build"]
    if len(args) != 1:
        print(__doc__)
        sys.exit(1)
    save = Path(args[0])
    if not save.is_file():
        print("ERROR: save not found: {}".format(save))
        sys.exit(1)

    if build:
        if subprocess.call([sys.executable, str(ROOT / "merge_scripts.py"), str(ROOT)]) != 0:
            print("ERROR: build failed, save not changed")
            sys.exit(1)

    try:
        data = json.loads(save.read_text(encoding="utf-8-sig"))
        data["LuaScript"] = read("global_merged.ttslua")
        data["XmlUI"] = read("global.xml")
        panel = next((o for o in data.get("ObjectStates", []) if o.get("GUID") == CONTROL_PANEL_GUID), None)
        if panel is None:
            raise RuntimeError("control panel {} not found on the table".format(CONTROL_PANEL_GUID))
        pages = []
        write_page(panel, pages)
        for state in (panel.get("States") or {}).values():
            write_page(state, pages)
        if sorted(pages, key=int) != [str(n) for n in range(1, len(pages) + 1)]:
            raise RuntimeError("unexpected control panel pages: {}".format(sorted(pages, key=int)))
        built = len(list(MERGED.glob("control_panel_page_*.ttslua")))
        if len(pages) != built:
            raise RuntimeError("the save has {} control panel pages, but {} are built".format(len(pages), built))
    except (RuntimeError, ValueError) as e:
        print("ERROR: {} (save not changed)".format(e))
        sys.exit(1)

    if out is None:
        out = save
        backup = save.with_suffix(".bak")
        shutil.copyfile(save, backup)
        print("Backup      : {}".format(backup))
    text = json.dumps(data, ensure_ascii=False, indent=2)
    out.write_text(text, encoding="utf-8")
    print("Written     : {} (Global + control panel pages {})".format(out, ", ".join(sorted(pages, key=int))))
    print("Load it in TTS (Games -> Save & Load) to use the new scripts.")


if __name__ == "__main__":
    main()
