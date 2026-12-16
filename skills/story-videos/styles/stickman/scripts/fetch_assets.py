#!/usr/bin/env python3
"""Download this skill's heavy media on first use.

The large media files are not shipped in the skill folder. `remote-assets.json` (next to SKILL.md) names the
public upstream repository, the exact commit this skill was forked from, and groups of paths inside the skill.

    python3 scripts/fetch_assets.py GROUP [GROUP ...]   fetch groups and put their files in place
    python3 scripts/fetch_assets.py --all               fetch every group
    python3 scripts/fetch_assets.py --list              show the groups and whether each is in place

A group is fetched once with a sparse, blob-filtered git checkout of that commit into
~/.cache/deepspace-skills/<style>/<commit> (git verifies every file against the commit). Each file the skill
folder lacks is then hard-linked (or copied) into its usual path, so scripts and docs keep their normal paths.
Scripts call ensure(GROUP) before they read a group's files; it returns at once when the files are in place.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1]
MANIFEST = json.loads((SKILL / 'remote-assets.json').read_text())


def cache_dir():
    base = Path(os.environ.get('XDG_CACHE_HOME') or Path.home() / '.cache')
    return base / 'deepspace-skills' / MANIFEST['cache'] / MANIFEST['commit'][:12]


def upstream_path(path):
    return '/'.join(p for p in (MANIFEST['path'].strip('/'), path) if p and p != '.')


def git(*args, cwd):
    result = subprocess.run(['git', *args], cwd=cwd, capture_output=True, text=True)
    if result.returncode:
        raise RuntimeError(f"git {' '.join(args)} failed: {result.stderr.strip()}")
    return result.stdout


def checkout(paths):
    """Make sure the cache checkout holds these skill-relative paths."""
    root = cache_dir()
    done = fetched()
    wanted = [p for p in paths if p not in done]
    if not wanted:
        return root
    if shutil.which('git') is None:
        raise RuntimeError('git is needed to download this skill\'s media; install git and run the command again')
    patterns = ['/' + upstream_path(p) for p in sorted(done | set(wanted))]
    print(f'Downloading {", ".join(wanted)} from {MANIFEST["repo"]} at {MANIFEST["commit"][:12]} ...', file=sys.stderr)
    if done:
        git('sparse-checkout', 'set', '--no-cone', *patterns, cwd=root)
    else:
        shutil.rmtree(root, ignore_errors=True)
        root.mkdir(parents=True)
        git('init', '-q', cwd=root)
        git('remote', 'add', 'origin', MANIFEST['repo'], cwd=root)
        git('fetch', '-q', '--depth', '1', '--filter=blob:none', 'origin', MANIFEST['commit'], cwd=root)
        git('sparse-checkout', 'set', '--no-cone', *patterns, cwd=root)
        git('-c', 'advice.detachedHead=false', 'checkout', '-q', MANIFEST['commit'], cwd=root)
    missing = [p for p in wanted if not (root / upstream_path(p)).exists()]
    if missing:
        raise RuntimeError(f'{", ".join(missing)} not found in {MANIFEST["repo"]} at {MANIFEST["commit"]}')
    (root / '.fetched.json').write_text(json.dumps(sorted(done | set(wanted)), indent=1))
    return root


def files(path):
    """(cached file, its place in the skill folder) for every file under a skill-relative path."""
    source = cache_dir() / upstream_path(path)
    if source.is_file():
        return [(source, SKILL / path)]
    return [(f, SKILL / path / f.relative_to(source)) for f in source.rglob('*') if f.is_file()]


def place(path):
    """Hard-link or copy each cached file the skill folder lacks. Returns how many were placed."""
    placed = 0
    for source, destination in files(path):
        if destination.exists():
            continue
        destination.parent.mkdir(parents=True, exist_ok=True)
        try:
            os.link(source, destination)
        except OSError:
            shutil.copy2(source, destination)
        placed += 1
    return placed


def fetched():
    done_file = cache_dir() / '.fetched.json'
    return set(json.loads(done_file.read_text())) if done_file.is_file() else set()


def in_place(group):
    paths = MANIFEST['groups'][group]['paths']
    return set(paths) <= fetched() and all(d.exists() for p in paths for _, d in files(p))


def ensure(*groups):
    """Fetch the groups if needed and put their files in place. Returns the skill folder."""
    unknown = [g for g in groups if g not in MANIFEST['groups']]
    if unknown:
        raise KeyError(f'unknown asset group {", ".join(unknown)}; known: {", ".join(MANIFEST["groups"])}')
    paths = list(dict.fromkeys(p for g in groups for p in MANIFEST['groups'][g]['paths']))
    checkout(paths)
    placed = sum(place(p) for p in paths)
    if placed:
        print(f'Placed {placed} files for {", ".join(groups)} in {SKILL}', file=sys.stderr)
    return SKILL


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('groups', nargs='*')
    parser.add_argument('--all', action='store_true', help='fetch every group')
    parser.add_argument('--list', action='store_true', help='list the groups and whether each is in place')
    args = parser.parse_args()
    if args.list:
        for name, group in MANIFEST['groups'].items():
            state = 'in place' if in_place(name) else 'not fetched'
            print(f'{name:24} {group.get("size", ""):>8}  {state:11}  {group.get("use", "")}')
        return 0
    groups = list(MANIFEST['groups']) if args.all else args.groups
    if not groups:
        parser.error('name one or more groups, or use --all or --list')
    try:
        ensure(*groups)
    except (KeyError, RuntimeError) as error:
        print(f'fetch_assets: {error}', file=sys.stderr)
        return 1
    print(f'Ready: {", ".join(groups)}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
