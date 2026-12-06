"""Have Claude review a software's provenance, in claude-classifier-docker.

The session opens on the software's folder READ-ONLY.  The only writable place
is the folder's `.classifier-review/` subfolder, which holds the brief Classifier
writes and the `review.json` Claude writes back.  Claude cannot change the
software, reach GitHub, or reach anything but Anthropic.

Claude's verdicts come back as suggestions: Classifier shows them beside each
finding, and only the licensor's "Accept" turns one into a resolution.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

from . import model

DIR = ".classifier-review"
LAUNCHER = "claude-classifier-docker"
SCHEMA = """{
  "reviewed_at": "YYYY-MM-DD HH:MM",
  "summary": "two or three sentences on the software's provenance as a whole",
  "items": [
    {
      "key": "the finding's key exactly as listed in the brief, or file:<path> for a new one",
      "verdict": "self | claude | generated | logic | opensource | excluded | restricted | unsure",
      "licence": "an SPDX id when the verdict is opensource, else empty",
      "reason": "one or two sentences: what you looked at and why you decided this"
    }
  ]
}"""


def _launcher_data() -> Path:
    """claude-classifier-docker's data folder (its sign-in): the place the launcher
    itself uses on this OS (see its _folders())."""
    if model.WINDOWS:
        return Path(os.environ.get("LOCALAPPDATA") or model.HOME / "AppData" / "Local") / LAUNCHER
    if model.MACOS:
        return model.HOME / "Library" / "Application Support" / LAUNCHER / "Data"
    return model.HOME / ".local" / "share" / LAUNCHER


CREDS = _launcher_data() / "credentials.json"
# Windows: console programs started from Classifier (pythonw, no console) would each
# flash a console window up unless told not to make one.
NO_WINDOW = {"creationflags": 0x08000000} if model.WINDOWS else {}      # CREATE_NO_WINDOW


def launcher() -> str | None:
    """The installed launcher script, or None."""
    q = model.bin_dir() / LAUNCHER
    if model.WINDOWS or model.MACOS:
        return str(q) if q.is_file() else None
    return shutil.which(LAUNCHER) or (str(q) if q.exists() else None)


def launcher_argv(console=False) -> list[str] | None:
    """How to start the launcher, or None. On Windows and macOS it runs with this
    Python: Windows can't run a script by its #! line, and an app opened from the
    Finder may find no python3. console: Windows, for a window of its own:
    python.exe, not the pythonw.exe the Start-menu shortcut runs Classifier with."""
    exe = launcher()
    if not exe:
        return None
    if not (model.WINDOWS or model.MACOS):
        return [exe]
    py = sys.executable
    if console and model.WINDOWS and os.path.basename(py).lower() == "pythonw.exe":
        con = os.path.join(os.path.dirname(py), "python.exe")
        if os.path.isfile(con):
            py = con
    return [py, exe]


def install_hint() -> str:
    here = Path(__file__).resolve().parent.parent
    if model.WINDOWS:
        return f'powershell -ExecutionPolicy Bypass -File "{here / "install.ps1"}"'
    if model.MACOS:
        return f'bash "{here / "install-macos.sh"}"'
    return f"bash {here / LAUNCHER / 'install.sh'}"


def _open_window(argv, cwd, log=None):
    """Start the launcher in a window of its own; returns a Popen that ends when that
    window's Claude session ends.
      Linux: the launcher's own xterm window (--gui), its messages in log.
      Windows: a console window (python.exe running the launcher in terminal mode).
      macOS: a Terminal window, through osascript, which waits until it is done (the
      first time, macOS asks whether Classifier may control Terminal)."""
    if model.WINDOWS:
        if log:
            Path(log).write_text("Claude runs in a window of its own; its messages are shown there.\n",
                                 encoding="utf-8")
        return subprocess.Popen(argv, cwd=str(cwd), creationflags=getattr(subprocess, "CREATE_NEW_CONSOLE", 0))
    if model.MACOS:
        import shlex
        if log:
            Path(log).write_text("Claude runs in a Terminal window; its messages are shown there.\n",
                                 encoding="utf-8")
        cmd = f"cd {shlex.quote(str(cwd))} && exec {' '.join(shlex.quote(a) for a in argv)}"
        script = ('on run argv\n'
                  '  tell application "Terminal"\n'
                  '    activate\n'
                  '    set t to do script (item 1 of argv)\n'
                  '    delay 3\n'
                  '    repeat while busy of t\n'
                  '      delay 2\n'
                  '    end repeat\n'
                  '  end tell\n'
                  'end run')
        return subprocess.Popen(["osascript", "-e", script, cmd], stdin=subprocess.DEVNULL,
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    out = open(log, "w", encoding="utf-8") if log else subprocess.DEVNULL
    try:
        return subprocess.Popen([argv[0], "--gui", *argv[1:]], stdin=subprocess.DEVNULL, stdout=out,
                                stderr=subprocess.STDOUT, start_new_session=True, cwd=str(cwd))
    finally:
        if log:
            out.close()


SIGNIN_DIR = model.DATA_DIR / "signin"


def signin_state() -> tuple[str, str]:
    """('ok'|'renews'|'expired'|'none', text) for the Claude sign-in the review
    window uses.  The stored access key lasts hours and Claude renews it when
    used, so a recently expired key is fine ('renews'); one unused for weeks
    may no longer renew ('expired')."""
    import time
    try:
        o = json.loads(CREDS.read_text(encoding="utf-8")).get("claudeAiOauth", {})
    except (OSError, ValueError):
        return "none", "Claude sign-in: not signed in yet"
    exp = o.get("expiresAt", 0) / 1000
    now = time.time()
    if not exp or exp > now:
        return "ok", "Claude sign-in: OK"
    if o.get("refreshToken") and now - exp < 14 * 86400:
        return "renews", "Claude sign-in: OK (renews itself when used)"
    return "expired", ("Claude sign-in: not used since "
                       + time.strftime("%Y-%m-%d", time.localtime(exp))
                       + "; it may need signing in again")


def signin_expiry() -> float:
    try:
        o = json.loads(CREDS.read_text(encoding="utf-8")).get("claudeAiOauth", {})
        return o.get("expiresAt", 0) / 1000
    except (OSError, ValueError):
        return 0.0


def login_note() -> str:
    state, text = signin_state()
    if state in ("ok", "renews"):
        return ""
    return (f"\n\n{text}. Use Sign in to Claude… first, or type /login in the "
            "Claude window if it says \"Login expired\".")


def signin_launch():
    """Open the Claude window straight on /login, in an empty folder.  The new
    sign-in is saved when that window is closed."""
    argv = launcher_argv(console=True)
    if not argv:
        raise FileNotFoundError(f"{LAUNCHER} is not installed")
    SIGNIN_DIR.mkdir(parents=True, exist_ok=True)
    (SIGNIN_DIR / "prompt.md").write_text("/login\n", encoding="utf-8")
    log = SIGNIN_DIR / "launch.log"
    return _open_window(argv + [str(SIGNIN_DIR.resolve()), "--prompt-file",
                                str((SIGNIN_DIR / "prompt.md").resolve())], SIGNIN_DIR, log), log


def brief(sw: dict, settings: dict) -> str:
    licensor = settings.get("licensor") or "the licensor"
    ai = settings.get("ai_system", "Claude")
    lines = []
    for f in model.findings(sw):
        r = model.resolution_of(sw, f)
        state = (f"currently: {model.RESOLUTIONS.get(r.get('kind', ''), '?')}"
                 + (f" {r.get('licence')}" if r.get("licence") else "")
                 + (" (automatic guess)" if r.get("by") == "auto" else ""))
        paths = ", ".join(f["paths"][:12]) + (" ..." if len(f["paths"]) > 12 else "")
        lines.append(f"- key `{f['key']}`: {f['title']}. {f['detail']} Files: {paths}. "
                     f"[{state}]")
    findings = "\n".join(lines) or "- (the scan found nothing to ask about)"
    return f"""# Provenance review for {sw['name']}

You are helping Classifier decide whether **{sw['name']}** can be *Cleared* for an
open-source licence. Software is Cleared only when everything in it was written by
{licensor} (the licensor) or by {ai}, follows plainly from the programming
language's own logic, or comes from open-source sources under an open licence.
Anything else (copied code under no licence or a closed one, images or data under
non-open terms, material whose origin cannot be told) blocks clearance unless it
is kept out of the release.

The software's folder is /workspace, read-only. You may write ONLY in
/workspace/{DIR}/. You cannot reach the internet beyond Anthropic, so judge from
what is in the files (headers, comments, credits, READMEs, style, embedded data)
and from what {licensor} tells you.

## What Classifier's scan found

{findings}

## Your job

1. Tell {licensor} in one short message what you are about to do, then work.
2. For each finding above, look at the files and give a verdict. Automatic
   guesses (marked) deserve a quick check, not a long one.
3. Then look through the code yourself for anything the scan cannot see:
   code that reads as copied (a sudden change of style, a credit or URL in a
   comment such as a Stack Overflow link, a known algorithm reproduced verbatim
   with its original comments), embedded tables of outside data, quoted texts
   (lyrics, scripts, books) still under copyright. Add each one as a new item
   with key `file:<relative path>`.
4. When you cannot tell, ask {licensor} (one question at a time) rather than
   guessing; if it stays unclear, use verdict `unsure`.
5. Write the result to /workspace/{DIR}/review.json in exactly this form, and
   rewrite it as you go so nothing is lost if the session ends:

```json
{SCHEMA}
```

Verdicts: `self` = {licensor}'s own work; `claude` = written by {ai}; `generated`
= produced by the software's own code; `logic` = follows plainly from the
language (boilerplate, standard idioms); `opensource` = from an open-source source
(give the SPDX licence); `excluded` = should be kept out of any release;
`restricted` = not open-source or of unknown origin; `unsure` = could not decide.

6. Finish with a short summary in the chat, and tell {licensor} to press
   **Import Claude's review** in Classifier. Classifier only offers your verdicts
   as suggestions; {licensor} accepts them.
"""


def prepare(sw: dict, settings: dict) -> Path:
    root = Path(sw["path"])
    d = root / DIR
    d.mkdir(exist_ok=True)
    (d / "brief.md").write_text(brief(sw, settings), encoding="utf-8")
    gi = root / ".gitignore"
    if (root / ".git").exists():
        text = gi.read_text(encoding="utf-8") if gi.exists() else ""
        if DIR not in text:
            gi.write_text(text + ("" if text.endswith("\n") or not text else "\n")
                          + f"{DIR}/\n", encoding="utf-8")
    return d


def launch(sw: dict, settings: dict):
    """Start the review window; returns (Popen, log path)."""
    argv = launcher_argv(console=True)
    if not argv:
        raise FileNotFoundError(f"{LAUNCHER} is not installed. Run:\n\n{install_hint()}")
    d = prepare(sw, settings)
    root = str(Path(sw["path"]).resolve())
    log = d / "launch.log"
    proc = _open_window(argv + [root, "--write", str(d.resolve()),
                                "--brief-file", str((d / "brief.md").resolve())], d, log)
    return proc, log


def load(sw: dict) -> dict | None:
    p = Path(sw["path"]) / DIR / "review.json"
    if not p.is_file():
        return None
    data = json.loads(p.read_text(encoding="utf-8"))
    data.setdefault("items", [])
    data["imported_at"] = model.now()
    return data


def accept(sw: dict, keys: list[str] | None = None) -> int:
    """Turn Claude's suggestions into resolutions ('unsure' ones are skipped)."""
    rev = sw.get("claude_review") or {}
    n = 0
    known = {f["key"] for f in model.findings(sw)}
    for it in rev.get("items", []):
        if keys is not None and it.get("key") not in keys:
            continue
        v = it.get("verdict", "")
        if v not in model.RESOLUTIONS or not v or it.get("key") not in known:
            continue
        sw.setdefault("resolutions", {})[it["key"]] = {
            "kind": v, "licence": it.get("licence", ""),
            "note": it.get("reason", ""), "by": "claude (accepted)"}
        n += 1
    return n
