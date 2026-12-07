"""Sign in to Claude from Classifier, without the terminal.

claude-classifier-docker runs Claude Code in a container; signing in there
means choosing an account type, opening a long link, and pasting back a code.
This drives that conversation through a pseudo-terminal:

  1. start claude-classifier-docker (terminal mode) on /login, in an empty folder
  2. choose "Claude account with subscription"
  3. read the sign-in link out of the output   -> shown with an Open button
  4. type the code the person pastes            -> Claude finishes the sign-in
  5. /exit, so the launcher saves the new sign-in

Windows has no pseudo-terminal (CONSOLE is true there): ConsoleSession opens the
same Claude sign-in in a console window of its own, the person follows it there and
types /exit, and the sign-in is judged by the saved credentials afterwards.
"""

from __future__ import annotations

import os
import re
import select
import signal
import struct
import subprocess
import time

CONSOLE = os.name == "nt"
if not CONSOLE:                 # Linux and macOS: a pseudo-terminal
    import fcntl
    import pty
    import termios

from . import review

ANSI = re.compile(rb"\x1b\[[0-9;?<>=]*[ -/]*[@-~]|\x1b\][^\x07\x1b]*(\x07|\x1b\\)|\x1b[()][A-Z0-9]|\x1b[=>78]")
URL = re.compile(r"https://\S*oauth/authorize\?\S+")


def _clean(b: bytes) -> str:
    return ANSI.sub(b"", b).decode("utf-8", "replace").replace("\r", "")


class Session:
    """One sign-in conversation.  Methods block; run them off the GUI thread."""

    def __init__(self, log=print):
        self.log = log
        self.proc = None
        self.fd = None
        self.buf = b""

    def _read(self, seconds: float, until=None) -> str | None:
        """Read for up to `seconds`; return the first match of `until` (regex on
        the cleaned text read since the call began), or None."""
        start = len(self.buf)
        end = time.time() + seconds
        while time.time() < end:
            if self.proc.poll() is not None:
                break
            r, _, _ = select.select([self.fd], [], [], 0.3)
            if r:
                try:
                    self.buf += os.read(self.fd, 65536)
                except OSError:
                    break
                if until:
                    txt = _clean(self.buf[start:])
                    # Claude Code often draws words with cursor moves instead of
                    # spaces, so also try the text with its spaces taken out.
                    m = re.search(until, txt, re.S) or re.search(until, re.sub(r"[ \t]+", "", txt), re.S)
                    if m:
                        return m.group(0)
        return None

    def recent(self, n=600) -> str:
        return _clean(self.buf)[-n:]

    def start(self) -> str:
        """Start Claude on /login and return the sign-in link."""
        argv = review.launcher_argv()
        if not argv:
            raise RuntimeError("claude-classifier-docker is not installed")
        review.SIGNIN_DIR.mkdir(parents=True, exist_ok=True)
        (review.SIGNIN_DIR / "prompt.md").write_text("/login\n", encoding="utf-8")
        master, slave = pty.openpty()
        # Very wide, so the link is printed on one line.
        fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", 50, 1000, 0, 0))
        env = dict(os.environ, COLUMNS="1000", LINES="50", TERM="xterm-256color")
        self.proc = subprocess.Popen(
            [*argv, str(review.SIGNIN_DIR.resolve()), "--prompt-file",
             str((review.SIGNIN_DIR / "prompt.md").resolve())],
            stdin=slave, stdout=slave, stderr=slave, env=env, start_new_session=True,
            cwd=str(review.SIGNIN_DIR))
        os.close(slave)
        self.fd = master
        self.log("Starting Claude (this takes about 20 seconds)…")
        # A first sign-in starts with Claude Code's own welcome: a text-style (theme)
        # choice, perhaps a notice to press Enter.  Accept the defaults until the
        # sign-in screen shows.
        end = time.time() + 150
        while True:
            hit = self._read(max(5, end - time.time()),
                             r"(?i)select ?login ?method|login ?method|choose ?the ?text ?style|press ?enter")
            if not hit:
                raise RuntimeError("Claude did not reach its sign-in screen:\n" + self.recent())
            if "method" in hit.lower():
                break
            self._read(1)
            os.write(self.fd, b"\r")
            if time.time() > end:
                raise RuntimeError("Claude did not reach its sign-in screen:\n" + self.recent())
        self.log("Choosing your Claude account…")
        os.write(self.fd, b"\r")               # option 1 is already selected
        link = self._read(40, r"https://\S*oauth/authorize\?[^\s]+")
        if not link:
            raise RuntimeError("No sign-in link appeared:\n" + self.recent())
        return link

    def _session_creds(self, since):
        """The running session's new sign-in file, written the moment Claude
        accepts the code (the launcher copies it to CREDS when the session ends)."""
        for f in (review.CREDS.parent / "run").glob("*/config/.credentials.json"):
            try:
                if f.stat().st_mtime >= since and f.stat().st_size > 0:
                    return f
            except OSError:
                pass
        return None

    def finish(self, code: str) -> tuple[bool, str]:
        """Give Claude the code, wait until it is accepted, end the session so the
        launcher saves the sign-in, and judge by the saved sign-in.

        The code and its Enter are typed apart: arriving in one piece they read as a
        paste and the code is never submitted (the old hang after "Finish signing
        in", fixed 2026-12-07). Acceptance is judged by the session's sign-in file,
        not Claude's on-screen wording."""
        before = review.signin_expiry()
        t0 = time.time() - 1
        self._keys(code.strip().encode(), 1.0)
        self._keys(b"\r", 0.5)
        self.log("Checking the code with Claude…")
        accepted, bad, pressed = False, None, 1
        end = time.time() + 90
        while time.time() < end and self.proc.poll() is None:
            hit = self._read(1.5, r"(?i)invalid code|invalid_grant|oauth error|failed to|"
                                  r"login successful|logged in")
            if self._session_creds(t0):
                accepted = True
                break
            if hit and re.search(r"(?i)invalid|oauth error|failed", hit):
                bad = hit
                break
            if pressed < 3 and time.time() - t0 > 12 * pressed:   # still waiting: Enter again
                pressed += 1
                self._keys(b"\r", 0.3)
        screen = self.recent(400)
        if accepted:
            self.log("Signed in. Saving the sign-in…")
            self._read(2)
            self._keys(b"\r", 0.5)          # "Press Enter to continue", if shown
        self._quit()
        state, text = review.signin_state()
        if state in ("ok", "renews") and review.signin_expiry() > before:
            return True, text
        if state == "ok":
            return True, text + " (it was already current)"
        if bad:
            why = ("Claude did not accept the code. Codes work once and only for a few "
                   "minutes: close this window and start again.")
        elif accepted:
            why = "Claude accepted the code, but the sign-in was not saved."
        else:
            why = "Claude did not confirm the sign-in within 90 seconds."
        return False, why + "\n\nLast thing Claude showed:\n" + screen

    def _keys(self, data: bytes, pause=0.6):
        """Type, then give Claude time to react. Keys are sent apart on purpose:
        Esc followed at once by "/" reads as one Alt+/ keypress, and text arriving
        with its Enter in one piece reads as a paste, not a submitted command."""
        try:
            os.write(self.fd, data)
        except OSError:
            return
        self._read(pause)

    def _wait_exit(self, seconds):
        """Wait for the session to end, reading its output meanwhile: an unread
        pseudo-terminal fills up, and Claude, blocked writing to it, never acts on
        /exit (the slow "Saving the sign-in…" fixed 2026-12-07)."""
        end = time.time() + seconds
        while time.time() < end:
            if self.proc.poll() is not None:
                return True
            self._read(0.5)
        return self.proc.poll() is not None

    def _quit(self):
        """End Claude so the launcher saves the sign-in: /exit, then Ctrl+C twice,
        then SIGTERM to the launcher (which also saves it as it cleans up)."""
        if not self.proc or self.proc.poll() is not None:
            return
        self.log("Closing Claude…")
        self._keys(b"\x1b")                     # out of any menu
        self._keys(b"\x15", 0.3)                # clear the prompt line (Ctrl+U)
        self._keys(b"/exit", 0.8)
        self._keys(b"\r", 0.3)
        if self._wait_exit(10):
            return
        self._keys(b"\x03", 0.8)                # Ctrl+C twice: Claude Code's own quit
        self._keys(b"\x03", 0.3)
        if self._wait_exit(8):
            return
        self.log("Stopping Claude's container…")
        try:
            os.killpg(self.proc.pid, signal.SIGTERM)
        except OSError:
            return
        self._wait_exit(30)

    def stop(self):
        """Cancel (or finish): end Claude; the launcher saves any sign-in and
        cleans up its containers."""
        if self.proc and self.proc.poll() is None:
            self._quit()
        if self.fd is not None:
            try:
                os.close(self.fd)
            except OSError:
                pass
            self.fd = None


class ConsoleSession:
    """Windows: the sign-in in a console window of its own (no pseudo-terminal to
    drive it through). start() opens it; wait() blocks until it is closed and says
    whether a newer sign-in was saved."""

    def __init__(self, log=print):
        self.log = log
        self.proc = None
        self.before = 0.0

    def start(self) -> str:
        argv = review.launcher_argv(console=True)
        if not argv:
            raise RuntimeError("claude-classifier-docker is not installed")
        review.SIGNIN_DIR.mkdir(parents=True, exist_ok=True)
        (review.SIGNIN_DIR / "prompt.md").write_text("/login\n", encoding="utf-8")
        self.before = review.signin_expiry()
        self.proc = subprocess.Popen(
            [*argv, str(review.SIGNIN_DIR.resolve()), "--prompt-file",
             str((review.SIGNIN_DIR / "prompt.md").resolve())],
            cwd=str(review.SIGNIN_DIR), creationflags=getattr(subprocess, "CREATE_NEW_CONSOLE", 0))
        return ""

    def wait(self) -> tuple[bool, str]:
        self.proc.wait()
        state, text = review.signin_state()
        if state in ("ok", "renews") and review.signin_expiry() > self.before:
            return True, text
        if state == "ok":
            return True, text + " (it was already current)"
        return False, ("The sign-in was not saved. Sign in again, and when the Claude window says "
                       "you are signed in, type /exit and press Enter there (closing the window "
                       "with its X does not save the sign-in).")

    def stop(self):
        """Cancel: close the Claude window. Its containers are removed the next
        time Claude starts."""
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()
