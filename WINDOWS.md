# Classifier on Windows

## What you need

- **Python 3.10 or newer.** If you don't have it, type this in **PowerShell**:
  `winget install --id Python.Python.3.13 -e --scope user`
- **git and the GitHub CLI**, for the GitHub features (publishing, checking GitHub, the catalogue):
  `winget install --id Git.Git -e` and `winget install --id GitHub.cli -e`, then sign in once with
  `gh auth login`.
- **For Review with Claude only — Docker Desktop**, in which Claude runs inside a locked-down
  container. In **PowerShell**: `winget install --id Docker.DockerDesktop -e`, or download it from
  [docker.com](https://docs.docker.com/desktop/setup/install/windows-install/).
- **For Review with Claude only — WSL2** (the Windows Subsystem for Linux, version 2). **Docker
  Desktop on Windows depends on it**: Docker's containers run inside WSL2. Docker Desktop's installer
  sets it up; if it doesn't, type `wsl --install` in PowerShell and restart Windows. WSL2 needs
  Windows 10 (version 22H2) or Windows 11, with virtualization switched on.
- **For Review with Claude only — a Claude account** (Pro, Max, Team or Enterprise).
- **This Classifier folder**, copied anywhere you like, for example `Documents\Classifier-app`
  (without git: **Code ▸ Download ZIP** on the project's GitHub page, then unzip it).

## Install

In **PowerShell**, go to the Classifier folder and run:

```
powershell -ExecutionPolicy Bypass -File install.ps1
```

It doesn't need administrator rights. It installs PyQt6 into a `.venv` folder inside Classifier,
adds a `classifier` command, installs `claude-classifier-docker` (the container Claude runs in for
Review with Claude), and puts **Classifier** in the Start menu. At the end it says whether Docker
Desktop, WSL2, git or the GitHub CLI are still missing.

## First start

Open Classifier from the Start menu, or type `classifier` in a **new** PowerShell or Command Prompt
window. **Find software** registers the folders with code in your software folders (Settings).

- **Review with Claude** opens Claude in a console window of its own, inside Classifier's
  locked-down Docker container, on the software's folder (read-only). Docker Desktop has to be
  running; Classifier's container starts it if it isn't. The first review builds the container,
  which takes a few minutes. Close the window by typing `/exit` in it.
- **Signing in to Claude:** **Sign in to Claude…** on the Provenance tab opens a Claude window. In
  it, press Enter to choose your Claude account, open the link it shows in your browser, approve,
  paste the code the page gives you back into the Claude window, press Enter, then type `/exit` and
  press Enter. The sign-in is saved for Classifier only.
- **Licences:** the first time Classifier writes a GPL, LGPL, Apache or MPL licence, it fetches the
  licence's official text (from gnu.org, apache.org or mozilla.org) and keeps a copy.
- **Where things are kept:** Classifier's registry and settings in `%APPDATA%\Classifier`; the
  container's sign-in and settings in `%APPDATA%\claude-classifier-docker` and
  `%LOCALAPPDATA%\claude-classifier-docker`.
- If Docker Desktop reports a WSL problem, type `wsl --update` in PowerShell and start it again.

## From the command line

```
classifier                    the window
classifier --help             the terminal commands (list, scan, show, publish, …)
claude-classifier-docker --selftest
                              check the container's protections one by one (needs Docker Desktop)
```

If something doesn't work, please write to zklaastest-testing@yahoo.com.
