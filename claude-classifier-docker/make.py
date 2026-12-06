#!/usr/bin/env python3
"""Build and install claude-classifier-docker from ZIS's claude-docker.

claude-classifier-docker is claude-docker under its own name: the same locked-down
container (launch folder read-only, --write for one folder, network allow-list
through a proxy, a policy the session cannot change), but with

  - its own settings, policy, allow-list and hide-list in ~/.config/claude-classifier-docker
  - its own Claude login, sessions and held memory in ~/.local/share/claude-classifier-docker
  - Classifier's window class and icon
  - its OWN Docker images (claude-classifier-docker:latest and
    claude-classifier-docker-proxy:latest), built from the Dockerfile copied into
    its config.  They used to be claude-docker's own images, but a newer
    claude-docker builds a different image layout under the same name, so each tool
    rebuilt the shared image (a few minutes) whenever the other had used it last.

Since 2026-12-06 the launcher is maintained in this folder instead (with its build
files, install.sh, and its Windows and macOS support), like the other per-program
forks of claude-docker: install it with ./install.sh (Linux) or
`python claude-classifier-docker --install` (Windows, macOS). This script is kept as
the record of how it was first made; it no longer overwrites the launcher unless
given --force (which would drop the Windows and macOS support).

    python3 make.py --force [--zis ~/Claude/ZIS/claude-docker] [--no-install]
"""

import argparse
import re
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
NAME = "claude-classifier-docker"
HOME = Path.home()

# Tokens that must keep the original name: paths that exist inside the image, and
# the Dockerfile's layout label.  The image names themselves are renamed, so
# claude-classifier-docker builds and uses images of its own.
PROTECT = ["/opt/claude-docker", "claude_docker_layout"]


FIT = '''
def _fit(widget, w, h):
    """Resize a window, but never beyond the screen it opens on (added by
    Classifier's make.py: a 1280x615 display could not show the whole window)."""
    try:
        from PyQt6.QtGui import QGuiApplication
        scr = QGuiApplication.primaryScreen()
        if scr is not None:
            g = scr.availableGeometry()
            w, h = min(w, g.width() - 16), min(h, g.height() - 48)
    except Exception:
        pass
    widget.resize(w, h)

'''


def share_login(data: Path):
    """Use claude-docker's sign-in instead of a second one.

    credentials.json becomes a link to claude-docker's file (both tools copy the
    newest token into it, through the link, so a token refreshed by either stays
    valid for both); claude.json (onboarding done, account id) is copied."""
    src = HOME / ".local" / "share" / "claude-docker"
    creds, mine = src / "credentials.json", data / "credentials.json"
    if not creds.is_file():
        print("claude-docker has no sign-in yet; sign in once in the first Claude window.")
        return
    if mine.is_symlink() and mine.resolve() == creds.resolve():
        print("Already using claude-docker's sign-in.")
    else:
        if mine.exists() or mine.is_symlink():
            mine.rename(mine.with_name("credentials.json.own"))
        mine.symlink_to(creds)
        print(f"Using claude-docker's sign-in ({creds}).")
    cj = src / "claude.json"
    if cj.is_file() and not (data / "claude.json").exists() or (
            cj.is_file() and b"hasCompletedOnboarding" not in (data / "claude.json").read_bytes()):
        shutil.copy2(cj, data / "claude.json")


def convert(src: str) -> str:
    keep = {}
    for i, tok in enumerate(PROTECT):
        mark = f"\x00KEEP{i}\x00"
        keep[mark] = tok
        src = src.replace(tok, mark)
    src = src.replace("zis-claude-docker", "classifier")       # window class / icon
    src = src.replace("claude-docker", NAME)
    src = src.replace("CLAUDE_DOCKER_WORKSPACE", "CLAUDE_CLASSIFIER_DOCKER_WORKSPACE")
    for mark, tok in keep.items():
        src = src.replace(mark, tok)
    # Fit every Qt window to the screen (ZIS's sizes assume a tall display).
    src = re.sub(r"\b(self|d)\.resize\((\d+), (\d+)\)", r"_fit(\1, \2, \3)", src)
    src = src.replace("\ndef write_json(", FIT + "\ndef write_json(", 1)
    # Start the terminal once.  The window can be "shown" twice in quick
    # succession (GNOME on Wayland does this); ZIS checks self.proc, which is only
    # set when start() runs 150 ms later, so both showings started an xterm: two
    # terminals in one window (one half-size on top), the second on the same
    # session and failing.
    old = ("            if self.proc is None and not shots:\n"
           "                QTimer.singleShot(150, self.start)\n")
    new = ("            if self.proc is None and not shots and not getattr(self, '_starting', False):\n"
           "                self._starting = True\n"
           "                QTimer.singleShot(150, self.start)\n")
    if old not in src:
        raise SystemExit("make.py: claude-docker's showEvent changed; update the start-once fix")
    src = src.replace(old, new)
    # The self-test's "a listed host is reachable" check (V1) and the Allow-a-host
    # examples use www.tides.gc.ca, a host only ZIS needs; nothing lists it for
    # Classifier, so V1 always failed.  Use docs.python.org instead, allowed for the
    # self-test's own session only (Classifier's allow-list stays empty).
    old = 'ns = argparse.Namespace(workspace=str(ws), write=["w"], allow_host=[],'
    if old not in src or "www.tides.gc.ca" not in src:
        raise SystemExit("make.py: claude-docker's self-test changed; update the test-host fix")
    src = src.replace(old, old.replace("allow_host=[]", 'allow_host=["docs.python.org"]'))
    src = src.replace("www.tides.gc.ca", "docs.python.org")
    # Say what this copy is, under the original docstring's first line.
    src = re.sub(r'^("""claude-classifier-docker[^\n]*\n)',
                 r'\1\n(Generated by Classifier/claude-classifier-docker/make.py: its own config, '
                 r'policy and images.)\n',
                 src, count=1, flags=re.M)
    return src


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--zis", default=str(HOME / "Claude" / "ZIS" / "claude-docker"),
                    help="ZIS's claude-docker folder")
    ap.add_argument("--own-login", action="store_true",
                    help="keep a separate sign-in instead of sharing claude-docker's")
    ap.add_argument("--no-install", action="store_true",
                    help="only write the generated script next to this file")
    ap.add_argument("--force", action="store_true",
                    help="regenerate even though the launcher is now maintained here")
    a = ap.parse_args()
    if not a.force:
        sys.exit("claude-classifier-docker is now maintained in this folder; install it with "
                 "./install.sh (Linux) or: python claude-classifier-docker --install\n"
                 "(make.py --force would regenerate it and drop its Windows and macOS support.)")
    zis = Path(a.zis).expanduser()
    if not (zis / "claude-docker").is_file():
        sys.exit(f"no claude-docker in {zis}")

    out = HERE / NAME
    text = convert((zis / "claude-docker").read_text(encoding="utf-8"))
    out.write_text(text, encoding="utf-8")
    out.chmod(0o755)
    left = [ln for ln in text.splitlines() if "claude-docker" in ln
            and not any(p in ln for p in PROTECT)]
    print(f"Wrote {out}")
    if left:
        print("Lines still naming claude-docker (check them):")
        for ln in left:
            print("  " + ln.strip())
    if a.no_install:
        return

    bin_dir = HOME / ".local" / "bin"
    conf = HOME / ".config" / NAME
    data = HOME / ".local" / "share" / NAME
    for d in (bin_dir, conf / "policy", conf / "proxy", data):
        d.mkdir(parents=True, exist_ok=True)
    data.chmod(0o700)
    shutil.copy2(out, bin_dir / NAME)
    for f in ("Dockerfile", ".dockerignore", "settings.json", "proxy/Dockerfile",
              "proxy/squid.conf"):
        shutil.copy2(zis / f, conf / f)
    pol = conf / "policy" / "managed-settings.json"
    if not pol.exists():
        shutil.copy2(zis / "policy" / "managed-settings.json", pol)
        print(f"Installed the policy: {pol}")
    # Classifier sessions need no hosts beyond Anthropic's: start the allow-list empty.
    allow = conf / "allowed-hosts.txt"
    if not allow.exists():
        allow.write_text("# Hosts a claude-classifier-docker session may reach besides "
                         "Anthropic's.\n# Classifier's reviews need none.\n", encoding="utf-8")
    hide = conf / "hide.txt"
    if not hide.exists():
        shutil.copy2(zis / "hide.template.txt", hide)
    ws = conf / "default-workspace"
    if not ws.exists() or not ws.read_text().strip():
        ws.write_text(str(HOME / "Claude") + "\n", encoding="utf-8")
    print(f"Installed {bin_dir / NAME} and {conf}/")
    if not a.own_login:
        share_login(data)
    print("It uses the claude-docker images.")


if __name__ == "__main__":
    main()
