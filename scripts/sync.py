#!/usr/bin/env python3
"""Regenerate skills/ and styles.json from the skills library.

Inputs, all read only:
  <library>/site/caps.json      the 13 capabilities and the styles that ship
  <library>/forks/manifest.json the forks and the style ids each one backs
  <library>/forks/repos/<fork>  local clones; each style is copied from HEAD
  scripts/sources.json          which skill in a fork backs each style

Run it from anywhere:  python3 scripts/sync.py [--library PATH]
It rewrites skills/ and styles.json completely, so never edit those by hand.
"""

import argparse
import io
import json
import os
import posixpath
import re
import shutil
import subprocess
import sys
import tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MAX_STYLE_MB = 60
ADAPTED_MARK = "deepspace auth whoami"
LICENCE_FILE = re.compile(r"^(LICEN[CS]E|COPYING|NOTICE|THIRD_PARTY)[^/]*$|^LICENSES$", re.I)

BEFORE_YOU_START = """## Before you start

Check that the DeepSpace CLI is installed and signed in:

```bash
deepspace auth whoami
```

If that fails, ask the user to run:

```bash
npm install -g deepspace
deepspace auth login
```

Every model and data call runs through DeepSpace (`deepspace integrations invoke ...`) and is billed to the user's DeepSpace account at the provider's cost, so they need no fal, OpenAI, ElevenLabs, Apify or other provider keys."""

PUBLISH_LINE = "\n\nThe finished site can be published with `npm create deepspace` and `deepspace deploy`."

HOW_TO_READ = """## How to use a style

If the user named a style, use it. Otherwise pick the closest one to their request, or offer these styles and let them choose. Then read that style's SKILL.md and follow it exactly.

Each style is an author's skill copied into `styles/<style>/`. Paths in its files are relative to the file they appear in. Where a style mentions `${CLAUDE_SKILL_DIR}`, use the folder holding that style's SKILL.md; where it mentions `${CLAUDE_PLUGIN_ROOT}` or the repo root, use `styles/<style>/`. Each style folder keeps its author's LICENSE."""


def git(repo, *args, binary=False):
    out = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, check=True)
    return out.stdout if binary else out.stdout.decode("utf-8", "replace")


def slugify(name):
    return re.sub(r"[^a-z0-9]+", "-", name.lower().replace("'", "")).strip("-")


def licence_name(text):
    if "Permission is hereby granted, free of charge" in text:
        return "MIT"
    if "Apache License" in text:
        return "Apache-2.0"
    if "Redistribution and use in source and binary forms" in text:
        return "BSD"
    if "Permission to use, copy, modify, and/or distribute" in text:
        return "ISC"
    return "see LICENSE"


class Fork:
    """A local clone, read at its HEAD commit only (the working tree is ignored)."""

    def __init__(self, path):
        self.path = path
        self.commit = git(path, "rev-parse", "HEAD").strip()
        self.pushed = bool(git(path, "branch", "-r", "--contains", self.commit).strip())
        self.sizes = {}
        for line in git(path, "ls-tree", "-r", "-l", "HEAD").splitlines():
            meta, name = line.split("\t", 1)
            size = meta.split()[3]
            self.sizes[name] = int(size) if size.isdigit() else 0
        self.dirs = {posixpath.dirname(f) for f in self.sizes}
        for d in list(self.dirs):
            while d:
                d = posixpath.dirname(d)
                self.dirs.add(d)
        self.licences = sorted(
            n for n in set(self.sizes) | self.dirs if "/" not in n and LICENCE_FILE.match(n)
        )

    def exists(self, p):
        return p in self.sizes or p in self.dirs

    def files_under(self, p):
        return [f for f in self.sizes if f == p or f.startswith(p + "/")]

    def show(self, p):
        return git(self.path, "show", f"HEAD:{p}")

    def extract(self, paths, dest):
        data = git(self.path, "archive", "--format=tar", "HEAD", "--", *paths, binary=True)
        with tarfile.open(fileobj=io.BytesIO(data)) as tar:
            tar.extractall(dest, filter="tar")


def build_style(style, slug, src, cap_dir, forks, manifest, library):
    """Copy one style's skill into cap_dir/styles/<slug>. Returns its styles.json entry."""
    entry = {"style": style["name"], "slug": slug, "src": src}

    def skip(reason):
        return {**entry, "status": "skipped", "reason": reason}

    pick = SOURCES.get(src)
    if not pick:
        return skip("no skill chosen for this style in scripts/sources.json")
    fork_name = pick["fork"]
    man = manifest.get(fork_name)
    entry.update(fork=fork_name, upstream=man["upstream"] if man else None, skill=pick["skill"])
    if not man:
        return skip(f"{fork_name} is not in forks/manifest.json")
    if src not in man["caps"]:
        return skip(f"forks/manifest.json does not list {src} under {fork_name}")
    repo = library / "forks" / "repos" / fork_name.split("/", 1)[1]
    if not repo.is_dir():
        return skip(f"no local clone at {repo}")
    if fork_name not in forks:
        forks[fork_name] = Fork(repo)
    fork = forks[fork_name]
    entry["commit"] = fork.commit

    skill = pick["skill"].strip("/")
    skill_md = "SKILL.md" if skill == "." else f"{skill}/SKILL.md"
    if skill_md not in fork.sizes:
        return skip(f"{skill_md} does not exist at {fork.commit[:7]}")
    if ADAPTED_MARK not in fork.show(skill_md):
        return skip(f"not adapted yet: {skill_md} has no DeepSpace 'Before you start' block at {fork.commit[:7]}")
    paths = [skill_md if skill == "." else skill] + pick.get("also", [])
    missing = [p for p in paths if not fork.exists(p)]
    if missing:
        return skip(f"missing at {fork.commit[:7]}: {', '.join(missing)}")

    skill_dir = "" if skill == "." else skill
    excludes = [posixpath.join(skill_dir, e) for e in pick.get("exclude", [])]
    files = {f for p in paths for f in fork.files_under(p)}
    files = {f for f in files if not any(f == e or f.startswith(e + "/") for e in excludes)}
    size = sum(fork.sizes[f] for f in files)
    if size > MAX_STYLE_MB * 1e6:
        return skip(f"too large: {size / 1e6:.0f} MB of files (limit {MAX_STYLE_MB} MB); the fork needs to fetch its media on demand")

    # The style folder mirrors the fork from the deepest folder holding every copied
    # path, so relative links between the skill and its companions keep working.
    base = posixpath.commonpath([p if p in fork.dirs else posixpath.dirname(p) for p in paths])
    dest = cap_dir / "styles" / slug
    tmp = cap_dir / "styles" / f".{slug}.tmp"
    shutil.rmtree(tmp, ignore_errors=True)
    fork.extract(paths, tmp)
    shutil.move(str(tmp / base) if base else str(tmp), str(dest))
    shutil.rmtree(tmp, ignore_errors=True)
    for e in excludes:
        target = dest / posixpath.relpath(e, base or ".")
        if target.is_dir():
            shutil.rmtree(target)
        elif target.exists():
            target.unlink()
    missing_licence = [n for n in fork.licences if not (dest / n).exists()]
    if missing_licence:
        tmp.mkdir(parents=True)
        fork.extract(missing_licence, tmp)
        for n in missing_licence:
            shutil.move(str(tmp / n), str(dest / n))
        shutil.rmtree(tmp)

    lic = next((n for n in fork.licences if n.upper().startswith("LICEN") and n in fork.sizes), None)
    entry_md = posixpath.normpath(posixpath.join("styles", slug, posixpath.relpath(skill_md, base or ".")))
    warnings = []
    if not fork.pushed:
        warnings.append(f"HEAD {fork.commit[:7]} is not pushed to the fork's origin")
    if not fork.licences:
        warnings.append("the fork has no LICENSE file")
    warnings += broken_links(cap_dir / entry_md)
    return {
        **entry,
        "status": "shipped",
        "path": f"skills/{cap_dir.name}/{entry_md}",
        "licence": licence_name(fork.show(lic)) if lic else "none found",
        "size_kb": round(size / 1024),
        **({"warnings": warnings} if warnings else {}),
    }


def broken_links(skill_md):
    """Relative markdown links in a style's SKILL.md that point at nothing."""
    out = []
    for target in re.findall(r"\]\(([^)\s#]+)", skill_md.read_text(errors="replace")):
        if re.match(r"^[a-z]+:", target) or target.startswith("/") or not re.search(r"[./]", target):
            continue
        if not (skill_md.parent / target).exists():
            out.append(f"SKILL.md links to {target}, which is not in the copy")
    return out


def router(cap, shipped):
    names = ", ".join(s["style"] for s in shipped)
    about = cap["about"]
    desc = f"{cap['name']} made with DeepSpace. {cap['line']} {about} Styles: {names}. Use when the user asks for {cap['name'].lower()} or any of these styles."
    if len(desc) > 1024:
        desc = f"{cap['name']} made with DeepSpace. {cap['line']} Styles: {names}. Use when the user asks for {cap['name'].lower()} or any of these styles."
    styles = {slugify(s["name"]): s for s in cap["styles"]}
    rows = []
    for s in shipped:
        style = styles[s["slug"]]
        link = s["path"].split("/", 2)[2]
        prompt = style["prompt"].replace("|", "\\|")
        rows.append(f"| {s['style']} | {style['note']} | [{link}]({link}) | {prompt} |")
    before = BEFORE_YOU_START + (PUBLISH_LINE if cap["id"] == "websites" else "")
    return (
        f"---\nname: {cap['id']}\ndescription: {json.dumps(desc, ensure_ascii=False)}\n---\n\n"
        f"# {cap['name']}\n\n{about}\n\n{before}\n\n## Styles\n\n"
        "| Style | Looks like | Read next | Example prompt |\n|---|---|---|---|\n"
        + "\n".join(rows)
        + f"\n\n{HOW_TO_READ}\n"
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--library", type=Path, default=ROOT.parent,
                        help="skills-library folder holding site/ and forks/ (default: the parent of this repo)")
    library = parser.parse_args().library.resolve()
    caps = json.loads((library / "site" / "caps.json").read_text())
    manifest = {f["fork"]: f for f in json.loads((library / "forks" / "manifest.json").read_text())}

    skills_dir = ROOT / "skills"
    shutil.rmtree(skills_dir, ignore_errors=True)
    forks, records = {}, []
    for cap in caps:
        cap_dir = skills_dir / cap["id"]
        (cap_dir / "styles").mkdir(parents=True)
        shipped = []
        for style in cap["styles"]:
            rec = build_style(style, slugify(style["name"]), style["src"], cap_dir, forks, manifest, library)
            rec = {"capability": cap["id"], **rec}
            records.append(rec)
            if rec["status"] == "shipped":
                shipped.append(rec)
        if shipped:
            (cap_dir / "SKILL.md").write_text(router(cap, shipped))
        else:
            shutil.rmtree(cap_dir)

    (ROOT / "styles.json").write_text(json.dumps(records, indent=2, ensure_ascii=False) + "\n")

    ok = [r for r in records if r["status"] == "shipped"]
    skipped = [r for r in records if r["status"] == "skipped"]
    caps_out = sorted({r["capability"] for r in ok})
    total = sum(f.stat().st_size for f in skills_dir.rglob("*") if f.is_file())
    print(f"Shipped {len(ok)} of {len(records)} styles in {len(caps_out)} capabilities ({total / 1e6:.1f} MB).")
    for r in ok:
        for w in r.get("warnings", []):
            print(f"  warning  {r['capability']}/{r['slug']}: {w}")
    if skipped:
        print(f"Skipped {len(skipped)}:")
        for r in skipped:
            print(f"  {r['capability']}/{r['slug']}: {r['reason']}")
    missing_caps = [c["id"] for c in caps if c["id"] not in caps_out]
    if missing_caps:
        print(f"No router written (no style shipped): {', '.join(missing_caps)}")


SOURCES = {k: v for k, v in json.loads((ROOT / "scripts" / "sources.json").read_text()).items() if not k.startswith("_")}

if __name__ == "__main__":
    sys.exit(main())
