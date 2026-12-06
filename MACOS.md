# Classifier on macOS

## What you need

- **Python 3.10 or newer**, from [python.org](https://www.python.org/downloads/macos/) or Homebrew
  (`brew install python@3.13`).
- **git and the GitHub CLI**, for the GitHub features (publishing, checking GitHub, the catalogue):
  `xcode-select --install` (or `brew install git`) and `brew install gh`, then sign in once with
  `gh auth login`.
- **For Review with Claude only — Docker Desktop**, in which Claude runs inside a locked-down
  container: from [docker.com](https://docs.docker.com/desktop/setup/install/mac-install/) or Homebrew
  (`brew install --cask docker`). Open it once after installing, so it can finish setting up.
- **For Review with Claude only — a Claude account** (Pro, Max, Team or Enterprise).
- **This Classifier folder**, copied anywhere you like, for example `Documents/Classifier-app`
  (without git: **Code ▸ Download ZIP** on the project's GitHub page, then unzip it).

## Install

In **Terminal**, go to the Classifier folder and run:

```
bash install-macos.sh
```

It doesn't need administrator rights. It installs PyQt6 into a `.venv` folder inside Classifier,
adds a `classifier` command in `~/.local/bin`, installs `claude-classifier-docker` (the container
Claude runs in for Review with Claude) beside it, and puts **Classifier** in `~/Applications`, so it
opens from Launchpad, Spotlight or the Dock.

## First start

Open Classifier from Launchpad, or type `classifier` in Terminal. **Find software** registers the
folders with code in your software folders (Settings).

- **Review with Claude** opens Claude in a **Terminal** window, inside Classifier's locked-down Docker
  container, on the software's folder (read-only). The first time, macOS asks whether Classifier may
  control Terminal: allow it. Docker Desktop has to be running; Classifier's container starts it if
  it isn't. The first review builds the container, which takes a few minutes. Close it by typing
  `/exit`.
- **Signing in to Claude:** **Sign in to Claude…** on the Provenance tab shows a sign-in link and a
  box for the code the page gives you, the same three steps as on Linux. The sign-in is saved for
  Classifier only.
- **Licences:** the first time Classifier writes a GPL, LGPL, Apache or MPL licence, it fetches the
  licence's official text (from gnu.org, apache.org or mozilla.org) and keeps a copy.
- **Where things are kept:** Classifier's registry and settings in
  `~/Library/Application Support/Classifier`; the container's sign-in and settings in
  `~/Library/Application Support/claude-classifier-docker`.
- **First launch warning:** if macOS says the app can't be checked, right-click Classifier in
  Applications and choose **Open**.

## From the command line

```
classifier                    the window
classifier --help             the terminal commands (list, scan, show, publish, …)
claude-classifier-docker --selftest
                              check the container's protections one by one (needs Docker Desktop)
```

If something doesn't work, please write to zklaastest-testing@yahoo.com.
