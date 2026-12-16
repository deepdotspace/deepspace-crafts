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
PUBLIC_FORK = "deepdotspace/skill-supercmohq-supercmo-skills"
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

Each style is an author's skill copied into `styles/<style>/` in its repo's own layout, keeping only the files the style needs. So `styles/<style>/` is the repo root: paths from the repo root, paths under `${CLAUDE_PLUGIN_ROOT}`, and relative paths (from the file they appear in) all resolve inside it. `${CLAUDE_SKILL_DIR}` is the folder holding the SKILL.md you are following.

Some styles hand work to another skill by name, such as `product-shots-image-gen` or `Skill("product-shots-image-gen", ...)`. Those skills are not installed on their own: they are folders in the same style, here `styles/studio-photoshoot/skills/product-shots-image-gen/`. Read that folder's SKILL.md and follow it. If the style has no folder for a named skill, that step is optional, so carry on without it.

Each style folder keeps its author's LICENSE, and a style under Apache-2.0 also has a CHANGES.md listing the files DeepSpace modified."""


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

    def changed_since_upstream(self, paths):
        """Files under paths that differ from the upstream commit this fork branched from."""
        out = git(self.path, "diff", "--name-only", "--diff-filter=d", "upstream/HEAD...HEAD", "--", *paths)
        return out.split()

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
    entry_name = pick.get("entry", "SKILL.md")
    skill_md = entry_name if skill == "." else f"{skill}/{entry_name}"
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

    # The style folder is a sparse copy of the fork: the fork's own layout, holding only
    # the copied paths and its licence files. So repo-root paths, relative links and
    # ${CLAUDE_PLUGIN_ROOT} resolve inside the style folder exactly as in the fork.
    dest = cap_dir / "styles" / slug
    fork.extract(sorted(set(paths) | set(fork.licences)), dest)
    for e in excludes:
        target = dest / e
        if target.is_dir():
            shutil.rmtree(target)
        elif target.exists():
            target.unlink()

    lic = next((n for n in fork.licences if n.upper().startswith("LICEN") and n in fork.sizes), None)
    licence = licence_name(fork.show(lic)) if lic else "none found"
    if licence == "Apache-2.0":
        write_changes(dest, sorted(f for f in fork.changed_since_upstream(paths) if f in files), entry["upstream"])
    entry_md = f"styles/{slug}/{skill_md}"
    warnings = []
    if not fork.pushed:
        warnings.append(f"HEAD {fork.commit[:7]} is not pushed to the fork's origin")
    if not fork.licences:
        warnings.append("the fork has no LICENSE file")
    warnings += missing_references(dest, fork, files, pick.get("not_needed", []))
    return {
        **entry,
        "status": "shipped",
        "path": f"skills/{cap_dir.name}/{entry_md}",
        "licence": licence,
        "size_kb": round(size / 1024),
        **({"warnings": warnings} if warnings else {}),
    }


def write_changes(dest, changed, upstream):
    """Apache-2.0 section 4(b): say which files we modified."""
    lines = [
        "# Changes from upstream",
        "",
        f"This style is copied from {upstream} (Apache-2.0). The files below were modified or added by DeepSpace "
        "to call the DeepSpace CLI (`deepspace integrations invoke`) instead of provider APIs. "
        "Paths are relative to this folder.",
        "",
        *[f"- `{f}`" for f in changed],
    ]
    (dest / "CHANGES.md").write_text("\n".join(lines) + "\n")


TEXT_SUFFIXES = {".md", ".py", ".sh", ".mjs", ".cjs", ".js", ".ts", ".json", ".toml", ".txt", ".yaml", ".yml", ""}
MD_LINK = re.compile(r"\]\(([^)\s#]+)")
PATH_REF = re.compile(
    r"\$\{?CLAUDE_(?:SKILL_DIR|PLUGIN_ROOT)\}?/[^\s`'\"),;|]+"
    r"|(?<![\w/.:$~-])(?:\.{1,2}/)*[\w.-]+(?:/[\w.-]+)+\.(?:py|sh|mjs|cjs|js|ts)\b"
)
PRIVATE_REPO = re.compile(r"deepdotspace/skill-[\w.-]*\w")


def missing_references(dest, fork, files, not_needed):
    """What a style's docs send the agent to that the fork has but the copy lacks: paths,
    and sibling skills named in backticks or Skill("..."). Also any private deepdotspace/skill-* repo."""
    def wanted(p):
        return not any(p == n or p.startswith(n + "/") for n in not_needed)

    skill_dirs = sorted({posixpath.dirname(f) for f in files if posixpath.basename(f) == "SKILL.md"}, key=len, reverse=True)
    shipped = {posixpath.basename(d) for d in skill_dirs}
    left_out = {}
    for f in fork.sizes:
        d = posixpath.dirname(f)
        name = posixpath.basename(d)
        if posixpath.basename(f) == "SKILL.md" and name not in shipped and not (dest / d).exists() and wanted(d):
            left_out.setdefault(name, d)
    skill_name = re.compile(r"(?:`|Skill\(\")(" + "|".join(map(re.escape, left_out)) + r")(?:`|\")") if left_out else None
    out = []
    for path in sorted(dest.rglob("*")):
        if not path.is_file() or path.suffix not in TEXT_SUFFIXES or path.stat().st_size > 2_000_000:
            continue
        rel = path.relative_to(dest).as_posix()
        text = path.read_text(errors="replace")
        for repo in sorted(set(PRIVATE_REPO.findall(text)) - {PUBLIC_FORK}):
            out.append(f"{rel} mentions the private repo {repo}")
        if path.suffix != ".md":
            continue
        here = posixpath.dirname(rel)
        owner = next((d for d in skill_dirs if here == d or here.startswith(d + "/")), "")
        for ref in sorted(set(MD_LINK.findall(text)) | set(PATH_REF.findall(text))):
            if re.match(r"^[a-z]+:", ref) or ref.startswith("/") or re.search(r"[<>{}*]", ref.split("}", 1)[-1]):
                continue
            var, _, rest = ref.partition("/") if ref.startswith("$") else ("", "", ref)
            roots = [owner] if "SKILL_DIR" in var else [""] if var else [here, owner, ""]
            candidates = {posixpath.normpath(posixpath.join(r, rest.rstrip("."))) for r in roots}
            candidates = {c for c in candidates if not c.startswith("..")}
            if not any((dest / c).exists() for c in candidates) and any(fork.exists(c) and wanted(c) for c in candidates):
                out.append(f"{rel} refers to {ref}, which is in the fork but not in the copy")
        for name in sorted(set(skill_name.findall(text))) if skill_name else []:
            out.append(f"{rel} sends the agent to the {name} skill ({left_out[name]}), which is not in the copy")
    return out


def clear(path):
    """Delete a folder. macOS can drop a .DS_Store into it mid-delete, so retry before failing."""
    for _ in range(5):
        shutil.rmtree(path, ignore_errors=True)
        if not path.exists():
            return
    shutil.rmtree(path)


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
    clear(skills_dir)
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
