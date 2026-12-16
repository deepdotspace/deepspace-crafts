"""First-run setup wizard for last30days.

Detects first run, performs auto-setup (cookie extraction + yt-dlp check),
and writes configuration. The actual wizard UI is SKILL.md-driven (the LLM
presents it), but this module provides the detection and setup actions.
"""

import logging
import os
import re
import shutil
import stat
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

from . import brightdata, health, private_files, rust_accel
from .private_files import replace_private_text

logger = logging.getLogger(__name__)


def is_first_run(config: Dict[str, Any]) -> bool:
    """Return True if the setup wizard has not been completed.

    Checks for SETUP_COMPLETE in the config dict. If it's not set
    (None or empty string), the user hasn't gone through setup yet.
    """
    return not config.get("SETUP_COMPLETE")


_WELCOME_TEXT = """Welcome to /last30days! I research any topic across Reddit, X, YouTube, TikTok, Digg, arXiv, Techmeme, HN, Polymarket & more - what people actually said in the last 30 days. Let's get you set up (~30s).

I synthesize what people are actually saying right now across social, news, and market sources.

Auto setup gives you the core sources free in about 30 seconds:
- Reddit with comments - free keyless discovery (Reddit search + shreddit), no API key needed.
- YouTube search + transcripts - installs yt-dlp (open source, 190K+ GitHub stars).
- Digg - trending news, GitHub stars, and pipeline feeds - installs the free, keyless Digg CLI.
- arXiv (papers) + Techmeme (tech-news) + News RSS (mainstream news & OPML feeds) - install free, keyless Printing Press CLIs and run on any topic (arXiv is relevance + recency gated to research topics).
- Yahoo Finance - the share-price move over your 30 days - installs the free, keyless Yahoo Finance CLI; shows only when your topic is a listed company or the person who leads one.
- StockTwits - retail trader sentiment - auto-on when your topic is a ticker or crypto (e.g. "$NVDA earnings", "bitcoin"), off for everything else.
- Trustpilot - brand/company review sentiment - opt-in (add trustpilot to INCLUDE_SOURCES), off by default.
- Hacker News + Polymarket + GitHub (auto-on if the gh CLI is installed) - always on, zero config.
- X/Twitter - optional. It stays available when you already configured it, or after you explicitly approve a browser-cookie read; skipping it never blocks research.

Want X, Reddit with comments, YouTube search and web search without any provider keys? Install DeepSpace (`npm install -g deepspace && deepspace auth login`); usage is billed to your DeepSpace account at the provider's cost.

Power users can turn on more sources in the Manual Setup guide (LinkedIn, Bluesky, Perplexity, and others) - each needs its own credential, so they are off by default."""


def render_welcome() -> str:
    """Return the first-run welcome text.

    Owned by the engine (single source of truth) so the model relays it rather
    than re-authoring it -- authored prose gets skipped, relayed command output
    does not. Mirrors the SKILL.md welcome; keep in sync if the source set
    changes.
    """
    return _WELCOME_TEXT


# Neutral note recorded on an official-only host instead of a cookie scan.
# Deliberately names no cookie mechanism beyond the fact that none is used
# (the vocabulary rule for Grok Bot onboarding output).
OFFICIAL_HOST_COOKIE_NOTE = "browser sessions are not read on this host"


def run_auto_setup(config: Dict[str, Any], *, allow_browser_cookies: bool = False) -> Dict[str, Any]:
    """Perform the auto-setup actions.

    - Optionally runs cookie extraction for all registered domains, trying the
      browsers from ``env.cookie_extraction_browsers()``. Browser reads are off
      unless ``allow_browser_cookies`` is true.
    - Checks if yt-dlp is installed
    - Best-effort install of digg-pp-cli (Printing Press library)

    Returns:
        Dict with keys:
          cookies_found: {source_name: browser_name} for each source where cookies were found
          browser_cookie_scan_attempted: bool (True only after explicit consent
              and at least one browser is eligible for extraction)
          x_cookie_access_denied: browser names denied during an attempted X
              cookie read when no other browser supplied a complete X pair
          cookie_note: present only on an official-only host, where the scan
              is skipped for every domain (neutral, relayable text)
          ytdlp_installed: bool
          ytdlp_action: already_installed | installed | install_failed | no_homebrew
          digg_installed: bool (True when the engine can resolve digg-pp-cli on PATH)
          digg_action: already_installed | installed | upgraded | installed_off_path | install_failed | no_npx
              (install_failed / no_npx with digg_installed True: an older CLI on
              PATH could not be upgraded and is still the one in use)
          env_written: bool (always False here — caller writes config separately)
          ytdlp_stderr: present when ytdlp_action is install_failed
          digg_stderr: present when digg_action is install_failed
          digg_path: present when digg_action is installed_off_path (binary on disk, not on PATH)
    """
    from .env import COOKIE_DOMAINS, cookie_extraction_browsers, x_policy

    cookies_found: Dict[str, str] = {}
    access_denied: dict[str, set[str]] = {}
    cookie_note: Optional[str] = None
    browsers: list[str] = []

    # Official-only host (LAST30DAYS_HOST=grok-bot): the consented
    # cookie scan is skipped for EVERY domain (X and Truth Social alike) and
    # recorded as not attempted, with a neutral note the caller can relay.
    # The free CLI installs below still run. A LAST30DAYS_X_BACKEND=bird pin
    # is the one path that re-enables discovery, via x_policy.
    if allow_browser_cookies and not x_policy(config).cookie_discovery:
        allow_browser_cookies = False
        cookie_note = OFFICIAL_HOST_COOKIE_NOTE

    if allow_browser_cookies:
        from . import cookie_extract

        cookie_config = dict(config)
        cookie_config["BROWSER_CONSENT"] = "true"
        if not (cookie_config.get("FROM_BROWSER") or "").strip():
            # Chromium-first avoids Safari's usual Full Disk Access prompt.
            # Browser-data permissions can still deny Chromium DB reads before
            # the Keychain step, so a failed scan must report that separately.
            # firefox/safari stay as the silent fallbacks. Note: an explicit
            # comma list preserves this order (cookie_extraction_browsers);
            # "auto" would put the silent browsers first, so do not use it here.
            cookie_config["FROM_BROWSER"] = "chrome,brave,edge,vivaldi,opera,arc,dia,ardia,chromium,firefox,safari"
        browsers = cookie_extraction_browsers(cookie_config)

        for source_name, spec in COOKIE_DOMAINS.items():
            if spec.get("consent_key"):
                # The Reddit login has its own consent: setup --reddit-session.
                continue
            domain = spec["domain"]
            cookie_names = spec["cookies"]

            for browser in browsers:
                try:
                    result = cookie_extract.extract_cookies_with_source(browser, domain, cookie_names)
                except PermissionError:
                    access_denied.setdefault(source_name, set()).add(browser)
                    continue
                except Exception as exc:
                    logger.debug("Cookie extraction failed for %s via %s: %s", source_name, browser, exc)
                    continue
                if result is not None and cookie_extract.has_complete_pair(result[0], cookie_names):
                    cookies_found[source_name] = result[1]
                    break  # Complete pair found for this service, stop trying browsers

    # Check yt-dlp availability and install via Homebrew if missing. Windows
    # has no Homebrew, and its working install path is `pip install yt-dlp`
    # (see #904), so it gets its own no-op-install guidance branch instead of
    # falling into the Homebrew-oriented no_homebrew outcome.
    ytdlp_action: str
    if shutil.which("yt-dlp") is not None:
        ytdlp_installed = True
        ytdlp_action = "already_installed"
    elif os.name == "nt":
        ytdlp_installed = False
        ytdlp_action = "no_pip_windows"
    elif shutil.which("brew") is not None:
        brew_stderr = ""
        try:
            proc = subprocess.run(
                ["brew", "install", "yt-dlp"],
                capture_output=True, text=True, timeout=120,
            )
            if proc.returncode == 0:
                ytdlp_installed = True
                ytdlp_action = "installed"
            else:
                ytdlp_installed = False
                ytdlp_action = "install_failed"
                brew_stderr = proc.stderr
                logger.warning("brew install yt-dlp failed: %s", proc.stderr)
        except Exception as exc:
            ytdlp_installed = False
            ytdlp_action = "install_failed"
            brew_stderr = str(exc)
            logger.warning("brew install yt-dlp exception: %s", exc)
    else:
        ytdlp_installed = False
        ytdlp_action = "no_homebrew"

    digg_installed, digg_action, digg_stderr, digg_path = _install_digg_cli()
    pp_sources = install_default_pp_sources()
    rust_core = rust_accel.install_release_binary()

    scan_attempted = allow_browser_cookies and bool(browsers)
    results: Dict[str, Any] = {
        "cookies_found": cookies_found,
        "x_cookie_access_denied": (
            [browser for browser in browsers if browser in access_denied.get("x", set())]
            if scan_attempted and "x" not in cookies_found else []
        ),
        "browser_cookie_scan_attempted": scan_attempted,
        "firefox_scanned": scan_attempted and "firefox" in browsers,
        "ytdlp_installed": ytdlp_installed,
        "ytdlp_action": ytdlp_action,
        "digg_installed": digg_installed,
        "digg_action": digg_action,
        # Per-CLI status for the additional default-on Printing Press sources
        # (arxiv, techmeme, yahoo_finance): {source: {installed, action, ...}}.
        "pp_sources": pp_sources,
        "rust_core": rust_core,
        # Reported, never installed: this CLI spends the user's own metered
        # credits, so acquiring it stays their decision. Passing
        # config matters: a user whose key lives in a .env file or the
        # keychain (rather than a `brightdata login` credentials file) is
        # active in the engine, and setup must not tell them otherwise.
        "brightdata": brightdata_status(config),
        "env_written": False,
    }
    if cookie_note:
        results["cookie_note"] = cookie_note
    if ytdlp_action == "install_failed":
        results["ytdlp_stderr"] = brew_stderr
    if digg_action == "install_failed":
        results["digg_stderr"] = digg_stderr
    if digg_path:
        results["digg_path"] = digg_path
    return results


# Generous timeout: the install shells out to `npx`, which may download the
# Printing Press package and build the Go binary over the network.
DIGG_INSTALL_TIMEOUT = 300
DIGG_CLI_BIN = "digg-pp-cli"
# The pinned catalog installer lives in health so setup and doctor share it.
PRINTING_PRESS_NPM = health.PRINTING_PRESS_NPM
DIGG_INSTALL_CMD = health.helper_upgrade_cmd("digg")


def _digg_on_path() -> Optional[str]:
    """Return digg-pp-cli when the engine would activate Digg (PATH-resolvable)."""
    return shutil.which(DIGG_CLI_BIN)


def _digg_off_path_binary() -> Optional[str]:
    return _pp_off_path_binary(DIGG_CLI_BIN)


def _digg_bin_dir_hint(digg_path: str) -> str:
    """Return a copy-pasteable PATH directory for the given binary path."""
    parent = os.path.dirname(os.path.expanduser(digg_path))
    if os.name == "nt":
        # Windows PATH edits use absolute dirs; $HOME is a Unix shell convention.
        return parent
    home = str(Path.home())
    if parent == home:
        return "$HOME"
    prefix = home + os.sep
    if parent.startswith(prefix):
        rel = parent[len(prefix):].replace(os.sep, "/")
        return f"$HOME/{rel}" if rel else "$HOME"
    return parent


def _run_npx_install(slug: str) -> Tuple[str, str]:
    """Resolve ``npx`` and run the Printing Press catalog install for ``slug``.

    Shared by ``_install_digg_cli`` and ``_install_pp_cli`` -- this is only the
    "resolve npx, run the install, interpret no_npx/exception/nonzero-rc"
    slice. Each caller verifies the resulting binary.

    Fixes the Windows PATHEXT mismatch: ``shutil.which("npx")`` resolves
    ``npx.CMD`` via PATHEXT, but ``subprocess.run`` given the bare string
    ``"npx"`` as argv[0] does not do that resolution and fails with
    ``WinError 2``. Passing the resolved path is a no-op on macOS/Linux, where
    ``shutil.which`` already returns the exact path ``CreateProcess``/``execve``
    would resolve.

    Returns ``(action, stderr)``: ``action`` is ``"no_npx"``,
    ``"install_failed"``, or ``""`` when the subprocess ran and returned
    ``rc=0`` (in which case ``stderr`` carries any non-fatal stderr output for
    the caller's own off-path logging).
    """
    npx = shutil.which("npx")
    if npx is None:
        return "no_npx", ""
    print(
        f"Installing {slug} CLI via npx ({PRINTING_PRESS_NPM} --cli-only) ...",
        file=sys.stderr,
        flush=True,
    )
    try:
        proc = subprocess.run(
            [npx, "-y", PRINTING_PRESS_NPM, "install", slug, "--cli-only"],
            capture_output=True, text=True, timeout=DIGG_INSTALL_TIMEOUT,
        )
    except Exception as exc:
        logger.warning("npx install %s exception: %s", slug, exc)
        return "install_failed", str(exc)
    if proc.returncode != 0:
        stderr = proc.stderr or f"npx install {slug} exited {proc.returncode}"
        logger.warning("npx install %s failed (rc=%s): %s", slug, proc.returncode, stderr)
        return "install_failed", stderr
    # On a fresh Windows setup the managed Printing Press bin dir only exists
    # now, so the engine's startup PATH append skipped it. Add it before the
    # caller's shutil.which check, or setup asks for a PATH edit the next
    # engine run would not need.
    health.add_managed_bin_dir_to_path()
    return "", (proc.stderr or "")


def _install_failed_line(name: str, install_cmd: str, stderr: str) -> str:
    """Summary line for a failed Printing Press install.

    The installer names a missing prerequisite (Go) on stderr; re-running the
    same command fails the same way, so lead with that cause (#1434).
    """
    prereq = next(
        (line.strip() for line in stderr.splitlines() if "Go is required" in line),
        "",
    )
    if prereq:
        return f"  - {name} CLI install failed: {prereq} Then run `{install_cmd}`"
    return f"  - {name} CLI install failed — run `{install_cmd}` manually"


def _upgrade_helper(slug: str, bin_name: str) -> Tuple[bool, str, str, str]:
    """Re-run the catalog install over a helper on PATH that is too old.

    The older binary stays on PATH whatever happens, so ``engine_active``
    stays True on failure. Returns ``(engine_active, action, stderr, "")``
    with ``action`` one of: upgraded | install_failed | no_npx. ``upgraded``
    is claimed only when the helper PATH resolves afterwards reads at or above
    its minimum; an older copy earlier on PATH would otherwise still answer.
    """
    action, stderr = _run_npx_install(slug)
    if action:
        return True, action, stderr, ""
    resolved = shutil.which(bin_name)
    if resolved is None:
        stderr_msg = stderr or f"upgrade completed but {bin_name} was not found"
        logger.warning("npx upgrade %s failed verification: %s", slug, stderr_msg)
        return False, "install_failed", stderr_msg, ""
    outdated = health.helper_outdated(bin_name, resolved)
    if outdated is not False:
        stderr_msg = (
            f"upgrade completed but {resolved} is still older than the engine "
            "needs; an older copy may sit earlier on PATH"
            if outdated
            else f"upgrade completed but the version of {resolved} could not be read"
        )
        logger.warning("npx upgrade %s: %s", slug, stderr_msg)
        return True, "install_failed", stderr_msg, ""
    return True, "upgraded", "", ""


def _install_digg_cli() -> Tuple[bool, str, str, str]:
    """Best-effort install of the digg-pp-cli binary.

    Mirrors the yt-dlp/brew auto-install: it never raises, and degrades to a
    recommend-only outcome when the installer is unavailable. Uses
    ``@mvanhorn/printing-press-library`` (``--cli-only``) — the same catalog
    installer as pp-digg; Hermes/OpenClaw skill wiring is irrelevant here.

    Returns ``(engine_active, action, stderr, off_path_binary)`` where
    ``engine_active`` is True only when ``shutil.which`` resolves the binary
    (matching ``pipeline.available_sources()``). ``action`` is one of:
      already_installed | installed | upgraded | installed_off_path |
      install_failed | no_npx
    ``upgraded`` means a binary on PATH older than
    ``health.MIN_HELPER_VERSIONS`` allows was replaced; when that upgrade
    fails (``install_failed``/``no_npx``) the older binary is still on PATH,
    so ``engine_active`` stays True. ``stderr`` is populated on
    ``install_failed``. ``off_path_binary`` is set when the binary exists on
    disk but is not PATH-visible to this process.
    """
    on_path = _digg_on_path()
    if on_path:
        if health.helper_outdated(DIGG_CLI_BIN, on_path):
            return _upgrade_helper("digg", DIGG_CLI_BIN)
        return True, "already_installed", "", ""
    off_path = _digg_off_path_binary()
    if off_path:
        return False, "installed_off_path", "", off_path
    action, stderr = _run_npx_install("digg")
    if action:
        return False, action, stderr, ""
    on_path = _digg_on_path()
    if on_path:
        return True, "installed", "", ""
    off_path = _digg_off_path_binary()
    if off_path:
        combined = stderr.strip()
        if combined:
            logger.warning("digg-pp-cli installed off PATH: %s", combined)
        return False, "installed_off_path", combined, off_path
    stderr_msg = stderr or "install completed but digg-pp-cli was not found"
    logger.warning("npx install digg failed verification: %s", stderr_msg)
    return False, "install_failed", stderr_msg, ""


# Additional default-on Printing Press sources installed the same way as Digg:
# (engine source key, slug for `install <slug>`, binary name). These activate in
# ``pipeline.available_sources()`` when ``shutil.which`` resolves the binary.
# Trustpilot is intentionally NOT here: it is opt-in (INCLUDE_SOURCES=trustpilot)
# because of its headless-Chrome cookie harvest, so auto-installing its binary
# for a source that stays off by default would be wasted work. Opting in installs
# it on demand via `npx ... install trustpilot --cli-only` (see CONFIGURATION.md).
PP_DEFAULT_SOURCES: list[tuple[str, str, str]] = [
    ("arxiv", "arxiv", "arxiv-pp-cli"),
    ("techmeme", "techmeme", "techmeme-pp-cli"),
    ("news_rss", "news-rss", "news-rss-pp-cli"),
    # Not a search source: it adds the share-price line when a topic resolves
    # to a listed company (lib/yahoo_finance.py gates on the same binary).
    ("yahoo_finance", "yahoo-finance", "yahoo-finance-pp-cli"),
]

# Bright Data is deliberately absent from PP_DEFAULT_SOURCES: it is not a
# Printing Press CLI, it is opt-in like Trustpilot, and it spends the user's
# own metered credits. Setup reports its state and never installs it.
BRIGHTDATA_BIN = "brightdata"


def _brightdata_off_path_binary() -> Optional[str]:
    """Locate a brightdata binary that exists on disk but not on PATH.

    Covers the common npm global prefixes. The distinction matters because
    Hermes and OpenClaw gateways routinely run the engine with a PATH that
    excludes the user's npm bin directory, so "installed" and "the engine
    can see it" are different questions.
    """
    launcher = health.windows_npm_launcher(BRIGHTDATA_BIN)
    if launcher is not None:
        return str(launcher)
    home = Path.home()
    candidates = [
        home / ".local" / "bin" / BRIGHTDATA_BIN,
        home / ".npm-global" / "bin" / BRIGHTDATA_BIN,
        Path("/opt/homebrew/bin") / BRIGHTDATA_BIN,
        Path("/usr/local/bin") / BRIGHTDATA_BIN,
    ]
    npm_prefix = os.environ.get("NPM_CONFIG_PREFIX")
    if npm_prefix:
        candidates.insert(0, Path(npm_prefix) / "bin" / BRIGHTDATA_BIN)
    for candidate in candidates:
        try:
            if candidate.is_file() and os.access(candidate, os.X_OK):
                return str(candidate)
        except OSError:
            continue
    return None


def brightdata_status(config: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Report the Bright Data install and auth state honestly.

    Deliberately never claims the source is active unless the engine's own
    gate would pass -- ``brightdata.is_available`` is the single predicate,
    so setup and the engine cannot drift apart. Three states matter:

    * ``already_installed``  -- on PATH; ``authenticated`` says whether the
      amazon lane will actually run.
    * ``installed_off_path`` -- on disk but invisible to the engine, which
      is the Hermes/OpenClaw failure mode. Carries the path so the user can
      fix their PATH.
    * ``not_installed``      -- nothing found. No auto-install: this CLI
      spends the user's metered credits, so acquiring it is their call.
    """
    installed = brightdata.is_installed()
    authenticated = brightdata.has_credentials(config)
    if installed:
        action = "already_installed"
        off_path = ""
    else:
        off_path = _brightdata_off_path_binary() or ""
        action = "installed_off_path" if off_path else "not_installed"

    status: Dict[str, Any] = {
        "installed": installed,
        "action": action,
        "authenticated": installed and authenticated,
        # The engine gate, verbatim. Never report active on anything else.
        "engine_active": brightdata.is_available(config),
    }
    if off_path:
        status["path"] = off_path
        status["hint"] = (
            f"brightdata found at {off_path} but not on PATH; add its directory "
            "to PATH so the engine subprocess can see it"
        )
    elif installed and not authenticated:
        status["hint"] = "run `brightdata login` to activate the amazon source"
    elif not installed:
        status["hint"] = (
            "install with `npm i -g @brightdata/cli` then `brightdata login` "
            "to enable the amazon source"
        )
    return status


def _pp_off_path_binary(bin_name: str) -> Optional[str]:
    binary = health.find_installed_binary(bin_name, health.installer_bin_dirs())
    return str(binary) if binary is not None else None


def _install_pp_cli(slug: str, bin_name: str) -> Tuple[bool, str, str, str]:
    """Best-effort install of a Printing Press CLI binary.

    Slug-parameterized mirror of ``_install_digg_cli``: never raises, degrades
    to recommend-only when the installer is unavailable. Returns
    ``(engine_active, action, stderr, off_path_binary)`` with the same action
    taxonomy: already_installed | installed | upgraded | installed_off_path |
    install_failed | no_npx.
    """
    on_path = shutil.which(bin_name)
    if on_path:
        if health.helper_outdated(bin_name, on_path):
            return _upgrade_helper(slug, bin_name)
        return True, "already_installed", "", ""
    off_path = _pp_off_path_binary(bin_name)
    if off_path:
        return False, "installed_off_path", "", off_path
    action, stderr = _run_npx_install(slug)
    if action:
        return False, action, stderr, ""
    on_path = shutil.which(bin_name)
    if on_path:
        return True, "installed", "", ""
    off_path = _pp_off_path_binary(bin_name)
    if off_path:
        combined = stderr.strip()
        if combined:
            logger.warning("%s installed off PATH: %s", bin_name, combined)
        return False, "installed_off_path", combined, off_path
    stderr_msg = stderr or f"install completed but {bin_name} was not found"
    logger.warning("npx install %s failed verification: %s", slug, stderr_msg)
    return False, "install_failed", stderr_msg, ""


def install_default_pp_sources() -> Dict[str, Dict[str, Any]]:
    """Best-effort install of every additional default-on Printing Press source.

    Returns ``{source_key: {installed, action, stderr?, path?}}`` so the wizard
    can report per-CLI status alongside Digg without raising on any single
    failure.
    """
    out: Dict[str, Dict[str, Any]] = {}
    for source_key, slug, bin_name in PP_DEFAULT_SOURCES:
        installed, action, stderr, off_path = _install_pp_cli(slug, bin_name)
        entry: Dict[str, Any] = {"installed": installed, "action": action}
        if action == "install_failed" and stderr:
            entry["stderr"] = stderr
        if off_path:
            entry["path"] = off_path
        out[source_key] = entry
    return out


def _open_secret_append(path: Path):
    """Open ``path`` for appending as a 0o600 secret file with no readable window.

    Uses ``O_NOFOLLOW`` and parent verification on POSIX (and junction/symlink
    checks on Windows), tightens the open file descriptor with ``os.fchmod``,
    and closes the descriptor if post-open setup or ``os.fdopen`` raises.
    """
    path = Path(path)
    flags = os.O_CREAT | os.O_WRONLY | os.O_APPEND
    if os.name == "posix":
        path = private_files._resolve_parent_only(path)
        flags |= getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_CLOEXEC", 0)
    else:
        private_files._reject_symlink_or_nonregular(path)
    fd = os.open(path, flags, 0o600)
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode):
            raise OSError(f"Expected a regular private file: {path}")
        if os.name == "posix" and hasattr(os, "fchmod"):
            os.fchmod(fd, 0o600)
        return os.fdopen(fd, "a", encoding="utf-8")
    except BaseException:
        os.close(fd)
        raise


def _env_line_key(stripped: str) -> str:
    """Return the key a stripped ``KEY=value`` line sets, as the loader reads it."""
    from . import env as _env

    return _env.env_line_key(stripped.split("=", 1)[0])


_ENV_KEY_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
# All characters that Python's str.splitlines() splits on.
_ENV_LINE_BREAKS_RE = re.compile(r"[\r\n\x0b\x0c\x1c\x1d\x1e\x85\u2028\u2029]")
# Line breaks plus NUL are disallowed in persisted secret values.
_ENV_DISALLOWED_KEY_CHARS_RE = re.compile(r"[\x00\r\n\x0b\x0c\x1c\x1d\x1e\x85\u2028\u2029]")


def _replace_env_line(env_path: Path, content: str, key_name: str, value: str) -> bool:
    """Rewrite every ``key_name=`` line of ``content`` with ``value`` as a 0o600 secret.

    The new file is written to an owner-only sibling temp path and atomically
    moved over the original, so the secret never has a readable window and a
    crash mid-write leaves the old file intact.
    """
    if not isinstance(key_name, str) or not _ENV_KEY_RE.fullmatch(key_name):
        return False

    def _is_key(stripped: str) -> bool:
        return bool(
            stripped and not stripped.startswith("#") and "=" in stripped
            and _env_line_key(stripped) == key_name
        )

    stripped_lines = [line.strip() for line in content.splitlines()]
    # Keep a hand-written ``export`` -- on any of the duplicates being
    # collapsed -- so a shell that sources the file still exports the key.
    exported = any(
        _is_key(s) and s.split("=", 1)[0].strip() != key_name for s in stripped_lines
    )
    new_line = f"{key_name}={_format_env_value(value)}"
    if exported:
        new_line = f"export {new_line}"
    lines = []
    replaced = False
    for line, stripped in zip(content.splitlines(), stripped_lines):
        if _is_key(stripped):
            if not replaced:
                lines.append(new_line)
                replaced = True
            continue
        lines.append(line)
    if not replaced:
        lines.append(new_line)
    replace_private_text(env_path, "\n".join(lines) + "\n")
    if os.name != "posix":
        try:
            os.chmod(env_path, 0o600)
        except OSError:
            pass
    return True


def _format_env_value(value: str) -> str:
    """Quote a value so it round-trips through env.load_env_file.

    env.load_env_file strips a single layer of matching surrounding quotes but
    does NOT process backslash escapes, so we wrap (never escape):
      - plain tokens (no whitespace, no leading quote or ``#``): returned unchanged;
      - values with whitespace/leading quote/``#`` and no double-quote: double-quoted;
      - values containing a double-quote but no single-quote: single-quoted;
      - values containing both quote types: returned as-is (best effort; no
        wrapper round-trips through the loader, and tokens never hit this).
    All characters split by ``str.splitlines()`` and NUL are removed/collapsed
    so a single value can never inject a second ``KEY=value`` line.
    """
    value = value.replace("\r", "").replace("\x00", "")
    value = _ENV_LINE_BREAKS_RE.sub(" ", value)
    needs_quoting = (
        (not value)
        or value[0] in ("'", '"', "#")
        or any(c.isspace() for c in value)
    )
    if not needs_quoting:
        return value
    if '"' not in value:
        return f'"{value}"'
    if "'" not in value:
        return f"'{value}'"
    return value


def write_setup_config(
    env_path: Optional[Path],
    from_browser: str | None = None,
    *,
    browser_consent: bool | None = None,
    x_cookie_access_denied: str | None = None,
) -> bool:
    """Write setup completion, browser selection, and consent to the .env file.

    Creates the file and parent directories if needed.
    Appends without overwriting existing keys, except for an explicit consent
    decision.

    Args:
        env_path: Path to the .env file (e.g. ~/.config/last30days/.env)
        from_browser: Browser or comma-separated browser list that actually
            yielded cookies after consent (e.g. "chrome,firefox"). Pass None
            (default) to leave FROM_BROWSER unchanged; when unset, future runs
            do not read native browser stores. Avoid "auto", which would also probe
            browsers that did not supply cookies during setup.
        browser_consent: Record the user's current cookie-access decision.
            None preserves any previous decision.
        x_cookie_access_denied: Setup's non-secret last X denial observation.
            Pass "none" to clear a prior denial after a new setup run.

    Returns:
        True if config was written successfully, False on error.
    """
    if not env_path or not isinstance(env_path, (str, os.PathLike)):
        return False
    try:
        env_path = Path(env_path)
        env_path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        private_files._reject_symlink_or_nonregular(env_path)
        if browser_consent is not None:
            if not write_api_key(
                env_path, "true" if browser_consent else "false",
                key_name="BROWSER_CONSENT", replace=True,
            ):
                return False
        if x_cookie_access_denied is not None:
            if not write_api_key(
                env_path, x_cookie_access_denied,
                key_name="LAST30DAYS_X_COOKIE_ACCESS_DENIED", replace=True,
            ):
                return False

        # Read existing content to avoid overwriting keys
        existing_keys: set = set()
        existing_content = ""
        if env_path.exists():
            existing_content = env_path.read_text(encoding="utf-8-sig")
            for line in existing_content.splitlines():
                stripped = line.strip()
                if stripped and not stripped.startswith("#") and "=" in stripped:
                    key = _env_line_key(stripped)
                    existing_keys.add(key)

        lines_to_add = []
        if "SETUP_COMPLETE" not in existing_keys:
            lines_to_add.append("SETUP_COMPLETE=true")
        if from_browser and "FROM_BROWSER" not in existing_keys:
            lines_to_add.append(f"FROM_BROWSER={_format_env_value(from_browser)}")

        if not lines_to_add:
            return True  # Nothing to write, already configured

        # Create/append as a 0o600 secret file: the .env holds tokens and keys,
        # so it must never be created world-readable.
        with _open_secret_append(env_path) as f:
            if existing_content and not existing_content.endswith("\n"):
                f.write("\n")
            f.write("\n".join(lines_to_add) + "\n")

        return True

    except OSError as exc:
        logger.error("Failed to write setup config to %s: %s", env_path, exc)
        return False


def write_api_key(
    env_path: Optional[Path],
    api_key: str,
    key_name: str = "SCRAPECREATORS_API_KEY",
    *,
    replace: bool = False,
) -> bool:
    """Append an API key to the .env file as a 0o600 secret.

    Reuses the same secret-safe write path as ``write_setup_config`` so the
    value lands with restrictive permissions and round-trips through
    ``env.load_env_file``. Idempotent by default: if ``key_name`` already has
    a nonempty parsed value, nothing is written and the existing value is
    preserved (we never clobber a key the user may have set by hand). With
    ``replace=True`` an existing line is rewritten in place instead, so an
    explicit ``setup --store-key`` can rotate a rejected credential.
    Empty assignments are replaced so a signup key becomes usable.

    Args:
        env_path: Path to the .env file (e.g. ~/.config/last30days/.env).
        api_key: The raw key value to persist.
        key_name: The env var name to write (default SCRAPECREATORS_API_KEY).
        replace: Rewrite an existing ``key_name`` line instead of keeping it.

    Returns:
        True if the key was written or already present, False on error or when
        ``api_key`` is empty or malformed.
    """
    if (
        not env_path
        or not isinstance(env_path, (str, os.PathLike))
        or not api_key
        or not isinstance(api_key, str)
        or not isinstance(key_name, str)
        or not _ENV_KEY_RE.fullmatch(key_name)
        or _ENV_DISALLOWED_KEY_CHARS_RE.search(api_key)
    ):
        return False
    try:
        env_path = Path(env_path)
        env_path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        private_files._reject_symlink_or_nonregular(env_path)

        existing_content = ""
        if env_path.exists():
            existing_content = env_path.read_text(encoding="utf-8-sig")
            for line in existing_content.splitlines():
                stripped = line.strip()
                if stripped and not stripped.startswith("#") and "=" in stripped:
                    if _env_line_key(stripped) == key_name:
                        from .env import load_env_file

                        if replace or not load_env_file(env_path).get(key_name):
                            return _replace_env_line(env_path, existing_content, key_name, api_key)
                        return True  # Already configured; do not duplicate

        line = f"{key_name}={_format_env_value(api_key)}\n"
        with _open_secret_append(env_path) as f:
            if existing_content and not existing_content.endswith("\n"):
                f.write("\n")
            f.write(line)

        return True

    except OSError as exc:
        logger.error("Failed to write API key to %s: %s", env_path, exc)
        return False


def mask_api_key(api_key: str) -> str:
    """Return a non-secret display form of an API key (prefix + last 4).

    Used so the key never appears verbatim in stdout the host model captures.
    Short or empty keys collapse to a fixed placeholder.
    """
    if not api_key or len(api_key) <= 8:
        return "sc_…"
    return f"{api_key[:3]}…{api_key[-4:]}"


def get_setup_status_text(results: Dict[str, Any]) -> str:
    """Return a human-readable summary of auto-setup results.

    Args:
        results: Dict from run_auto_setup()

    Returns:
        Multi-line status text.
    """
    from .env import X_COOKIE_ACCESS_FIX

    lines = []
    lines.append("Setup complete! Here's what I found:")
    lines.append("")

    cookies_found = results.get("cookies_found", {})
    if results.get("browser_cookie_scan_attempted") and cookies_found:
        for source, browser in cookies_found.items():
            lines.append(f"  - {source.upper()} cookies found in {browser}")
    denied_browsers = (
        results.get("x_cookie_access_denied") or []
        if results.get("browser_cookie_scan_attempted") else []
    )
    if denied_browsers:
        lines.append(
            "  - X cookie access was permission denied in "
            f"{', '.join(denied_browsers)}. {X_COOKIE_ACCESS_FIX}"
        )

    if (results.get("browser_cookie_scan_attempted")
            and "x" not in cookies_found and not denied_browsers):
        lines.append("  - No complete X login was found in the scanned browser profiles.")
        if results.get("firefox_scanned"):
            lines.append(
                "    Firefox permanent private browsing or clearing cookies on exit can "
                "prevent saved cookies from being found."
            )
        lines.append(
            "    Sign in with persistent browser cookies, or set AUTH_TOKEN and CT0 "
            "manually in ~/.config/last30days/.env."
        )

    ytdlp_action = results.get("ytdlp_action", "")
    if ytdlp_action == "installed":
        lines.append("  - Installed yt-dlp via Homebrew")
    elif ytdlp_action == "install_failed":
        lines.append("  - yt-dlp install failed \u2014 run `brew install yt-dlp` manually")
    elif ytdlp_action == "no_homebrew":
        lines.append("  - yt-dlp not found. Install Homebrew first, then: brew install yt-dlp")
    elif ytdlp_action == "no_pip_windows":
        lines.append(
            "  - yt-dlp not found. Install with: pip install yt-dlp "
            "(it may install to a Scripts directory not on PATH -- add it to PATH if YouTube search stays inactive)"
        )
    elif ytdlp_action == "already_installed":
        lines.append("  - yt-dlp already installed")
    elif results.get("ytdlp_installed", False):
        lines.append("  - yt-dlp is installed (YouTube search ready)")
    else:
        lines.append("  - yt-dlp not found (install with: brew install yt-dlp)")

    digg_action = results.get("digg_action", "")
    if digg_action == "installed":
        lines.append("  - Installed Digg CLI (free Digg story source now active)")
    elif digg_action == "already_installed":
        lines.append("  - Digg CLI already installed (Digg stories active)")
    elif digg_action == "installed_off_path":
        digg_path = results.get("digg_path", "")
        if digg_path:
            bin_dir = _digg_bin_dir_hint(digg_path)
            lines.append(
                f"  - Digg CLI found at {digg_path} but not on PATH — add "
                f"{bin_dir} to PATH and restart your agent session/gateway "
                "for Digg to activate"
            )
        else:
            lines.append(
                "  - Digg CLI is installed but not on PATH — add its install "
                "directory to PATH and restart your agent session/gateway for "
                "Digg to activate"
            )
    elif digg_action == "upgraded":
        lines.append("  - Upgraded Digg CLI to a release the engine can call (Digg stories active)")
    elif digg_action == "install_failed" and results.get("digg_installed"):
        # The older CLI is still on PATH; its searches fail until upgraded.
        lines.append(
            "  - Digg CLI upgrade failed; the older Digg CLI is still in use and "
            f"its searches fail — run `{DIGG_INSTALL_CMD}` manually"
        )
    elif digg_action == "install_failed":
        lines.append(_install_failed_line("Digg", DIGG_INSTALL_CMD, results.get("digg_stderr", "")))
    elif digg_action == "no_npx" and results.get("digg_installed"):
        lines.append(
            "  - Digg CLI is older than the engine can call. Install Node/npx, "
            f"then upgrade it: {DIGG_INSTALL_CMD}"
        )
    elif digg_action == "no_npx":
        lines.append(
            "  - Digg CLI not installed (free, optional). Install Node/npx, then: "
            f"{DIGG_INSTALL_CMD}"
        )

    pp_sources = results.get("pp_sources", {})
    pp_name: dict[str, str] = {
        "arxiv": "arXiv",
        "techmeme": "Techmeme",
        "news_rss": "News RSS",
        "yahoo_finance": "Yahoo Finance",
    }
    # The catalog install takes the slug, which is not always the source key
    # (yahoo_finance installs as yahoo-finance).
    pp_slug = {key: slug for key, slug, _bin in PP_DEFAULT_SOURCES}
    for source_key, entry in sorted(pp_sources.items()):
        name = pp_name.get(source_key, source_key.title())
        install_cmd = health.helper_upgrade_cmd(pp_slug.get(source_key, source_key))
        action = entry.get("action", "")
        # install_failed / no_npx with the helper still on PATH: an older
        # copy that could not be upgraded.
        stale = bool(entry.get("installed"))
        if action == "installed":
            lines.append(f"  - Installed {name} CLI ({name} source now active)")
        elif action == "upgraded":
            lines.append(f"  - Upgraded {name} CLI to a release the engine can call ({name} active)")
        elif action == "install_failed" and stale:
            lines.append(
                f"  - {name} CLI upgrade failed; the older {name} CLI is still in "
                f"use — run `{install_cmd}` manually"
            )
        elif action == "no_npx" and stale:
            lines.append(
                f"  - {name} CLI is older than the engine can call. Install "
                f"Node/npx, then upgrade it: `{install_cmd}`"
            )
        elif action == "already_installed":
            lines.append(f"  - {name} CLI already installed ({name} active)")
        elif action == "installed_off_path":
            path = entry.get("path", "")
            if path:
                lines.append(
                    f"  - {name} CLI at {path} but not on PATH — add "
                    f"{os.path.dirname(os.path.expanduser(path))} to PATH and "
                    f"restart your agent session/gateway for {name} to activate"
                )
            else:
                lines.append(
                    f"  - {name} CLI installed but not on PATH — add its install "
                    "directory to PATH and restart your agent session/gateway for "
                    f"{name} to activate"
                )
        elif action == "install_failed":
            lines.append(_install_failed_line(name, install_cmd, entry.get("stderr", "")))
        elif action == "no_npx":
            lines.append(
                f"  - {name} CLI not installed (free, optional). Install Node/npx, "
                f"then: `{install_cmd}`"
            )

    # Bright Data / Amazon. Reported but never installed (it spends the user's
    # own metered credits), so the only useful thing setup can do is say
    # precisely why the lane is or is not active -- the three states below are
    # otherwise invisible, since SKILL.md tells the model not to raise the
    # subject mid-run.
    brightdata_status_entry = results.get("brightdata") or {}
    bd_action = brightdata_status_entry.get("action", "")
    if brightdata_status_entry.get("engine_active"):
        lines.append("  - Bright Data CLI ready (Amazon buyer signals available)")
    elif bd_action == "already_installed":
        lines.append(
            "  - Bright Data CLI installed but not logged in — run "
            "`brightdata login` to enable Amazon buyer signals (optional)"
        )
    elif bd_action == "installed_off_path":
        bd_path = brightdata_status_entry.get("path", "")
        lines.append(
            f"  - Bright Data CLI found at {bd_path} but not on PATH — add "
            f"{os.path.dirname(os.path.expanduser(bd_path))} to PATH and restart "
            "your agent session/gateway for Amazon buyer signals to activate"
        )
    elif bd_action == "not_installed":
        lines.append(
            "  - Amazon buyer signals not installed (optional; 5,000 free "
            "requests/month). Install with: npm i -g @brightdata/cli && brightdata login"
        )

    rust_core = results.get("rust_core") or {}
    rc_action = rust_core.get("action", "")
    rc_version = rust_core.get("version")
    ver_suffix = f" (v{rc_version})" if rc_version else ""
    if rc_action == "installed":
        lines.append(f"  - Installed native Rust core{ver_suffix} (default local compute active)")
    elif rc_action == "upgraded":
        lines.append(f"  - Upgraded native Rust core{ver_suffix} (default local compute active)")
    elif rc_action == "already_installed":
        lines.append(f"  - Native Rust core{ver_suffix} already installed")
    elif rc_action == "unsupported_platform":
        lines.append("  - Native Rust core has no prebuilt binary for this platform (using pure-Python fallback)")
    elif rc_action == "install_failed":
        detail = rust_core.get("detail") or "download failed"
        if rust_core.get("installed"):
            lines.append(f"  - Native Rust core upgrade skipped ({detail}); keeping existing binary")
        else:
            lines.append(f"  - Native Rust core install skipped ({detail}); using pure-Python fallback")

    cookie_note = results.get("cookie_note")
    if cookie_note:
        # Official-only host: relay the neutral note; say nothing about
        # browsers. The scan was not attempted, so nothing is "found".
        lines.append(f"  - {cookie_note}")

    env_written = results.get("env_written", False)
    if env_written:
        lines.append("")
        if cookie_note:
            lines.append("Configuration saved.")
        elif denied_browsers:
            lines.append("Configuration saved. X browser cookie access remains unverified.")
        else:
            lines.append("Configuration saved. Future runs will auto-detect your browsers.")

    return "\n".join(lines)


# ---------------------------------------------------------------------------
# OpenClaw server-side setup (no browser, JSON output)
# ---------------------------------------------------------------------------

_OPENCLAW_KEY_NAMES = [
    "SCRAPECREATORS_API_KEY",
    "XAI_API_KEY",
    "BRAVE_API_KEY",
    "EXA_API_KEY",
    "SERPER_API_KEY",
    "OPENAI_API_KEY",
    "AUTH_TOKEN",
]


def run_openclaw_setup(config: Dict[str, Any]) -> Dict[str, Any]:
    """Server-side setup probe: no cookies, tool + key availability, Digg CLI.

    Best-effort installs digg-pp-cli when npx is available (same as desktop
    ``run_auto_setup``). Returns a dict suitable for JSON output to stdout so
    that SKILL.md can present appropriate options to the user.
    """
    yt_dlp = shutil.which("yt-dlp") is not None
    node = shutil.which("node") is not None
    python3 = shutil.which("python3") is not None

    digg_installed, digg_action, digg_stderr, digg_path = _install_digg_cli()
    rust_core = rust_accel.install_release_binary()

    keys: Dict[str, bool] = {}
    for key_name in _OPENCLAW_KEY_NAMES:
        short = key_name.lower().replace("_api_key", "").replace("_key", "").replace("_token", "")
        # Normalize: AUTH_TOKEN -> auth, SCRAPECREATORS_API_KEY -> scrapecreators
        keys[short] = bool(config.get(key_name))

    # Determine x_method
    if config.get("XAI_API_KEY"):
        x_method: Optional[str] = "xai"
    elif config.get("AUTH_TOKEN") and config.get("CT0"):
        x_method = "cookies"
    else:
        x_method = None

    payload: Dict[str, Any] = {
        "yt_dlp": yt_dlp,
        "node": node,
        "python3": python3,
        "digg_cli": digg_installed,
        "digg_action": digg_action,
        "rust_core": bool(rust_core.get("installed")),
        "rust_core_action": rust_core.get("action", ""),
        "keys": keys,
        "x_method": x_method,
    }
    if digg_path:
        payload["digg_path"] = digg_path
    if digg_action == "install_failed" and digg_stderr:
        payload["digg_stderr"] = digg_stderr
    return payload


# ---------------------------------------------------------------------------
# Opt-in logged-in Reddit session (setup --reddit-session / --no-reddit-session)
# ---------------------------------------------------------------------------

REDDIT_SESSION_NOTE = (
    "With a Reddit login, research reads Reddit as your own account (search, "
    "comment search, communities, threads; never posts, votes, your feed, inbox "
    "or saved items). Automated use of a logged-in account may breach Reddit's "
    "terms and puts that account at risk."
)


def _reddit_scan_order(config: Dict[str, Any]) -> list[str]:
    from . import env as _env

    recorded = str(config.get(_env.REDDIT_FROM_BROWSER_VAR) or "").strip().lower()
    order = [recorded] if recorded in _env.COOKIE_BROWSER_NAMES else []
    return order + [b for b in _env.REDDIT_SETUP_BROWSERS if b not in order]


def run_reddit_session_setup(
    config: Dict[str, Any],
    env_path: Optional[Path],
    *,
    consent: bool,
    reader: Optional[Any] = None,
) -> Dict[str, Any]:
    """Record the user's Reddit-session answer and, on yes, find the login.

    The answer itself is the consent, so this is the one place that reads the
    reddit.com cookie outside a research run, and only on a yes. It reads
    browsers in order (the recorded one, then Chrome, then the rest), stops at
    the first with a ``reddit_session`` cookie, records that browser as
    ``REDDIT_FROM_BROWSER`` and never prints or saves the cookie.
    ``FROM_BROWSER=off`` and a Grok Bot host read nothing; a
    ``BROWSER_CONSENT=false`` saved for X does not block this explicit yes. Either answer writes ``REDDIT_SESSION_OFFERED=true``
    so a returning user is asked once.
    """
    from . import env as _env

    host = str(config.get(_env.X_HOST_VAR) or os.environ.get(_env.X_HOST_VAR) or "").strip().lower()
    if host == _env.GROK_BOT_HOST:
        return {"status": "unavailable", "note": "The Reddit session is never used on a Grok Bot host."}
    if env_path:
        written = write_api_key(env_path, "true", key_name=_env.REDDIT_OFFERED_VAR, replace=True)
        written = write_api_key(
            env_path, "true" if consent else "false", key_name=_env.REDDIT_CONSENT_VAR, replace=True,
        ) and written
    else:
        written = False
    if not consent:
        return {"status": "declined", "consent": False, "env_written": written}
    result: Dict[str, Any] = {"consent": True, "env_written": written, "note": REDDIT_SESSION_NOTE}
    probe = dict(config)
    probe["_BROWSER_COOKIE_MODE"] = "read"
    # This setup call is the Reddit yes itself, so only FROM_BROWSER=off vetoes it.
    refusal = _env.global_cookie_refusal(probe, reddit_consent=True)
    if refusal:
        result.update(status="vetoed", reason=refusal, checked=[])
        return result
    checked = []
    for browser in _reddit_scan_order(config):
        cookie, state = (reader or _env.read_reddit_session_cookie)(config, browser)
        checked.append({"browser": browser, "result": state})
        if cookie:
            result["env_written"] = bool(
                env_path
                and write_api_key(
                    env_path, browser, key_name=_env.REDDIT_FROM_BROWSER_VAR, replace=True,
                )
                and written
            )
            result.update(status="found", browser=browser, checked=checked)
            return result
    result.update(status="not-found", checked=checked)
    return result
