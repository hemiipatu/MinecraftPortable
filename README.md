# Minecraft Portable

> Run Minecraft anywhere without system-wide installation. All game data stored locally in portable directories.

![GitHub issues](https://img.shields.io/github/issues/hemiipatu/minecraftportable?style=for-the-badge)
![GitHub closed issues](https://img.shields.io/github/issues-closed/hemiipatu/minecraftportable?style=for-the-badge)
[![License: GPL v3](https://img.shields.io/badge/license-gplv3-blue.svg?style=for-the-badge)](https://www.gnu.org/licenses/gpl-3.0)
[![Maintenance](https://img.shields.io/badge/maintained%3f-yes-green.svg?style=for-the-badge)](https://github.com/hemiipatu/minecraftportable/graphs/commit-activity)
![GitHub contributors](https://img.shields.io/github/contributors/hemiipatu/minecraftportable?style=for-the-badge)
![GitHub commit activity](https://img.shields.io/github/commit-activity/m/hemiipatu/minecraftportable?style=for-the-badge)
[![CI](https://img.shields.io/github/actions/workflow/status/hemiipatu/minecraftportable/ci.yml?branch=master&label=ci&style=for-the-badge)](https://github.com/hemiipatu/MinecraftPortable/actions/workflows/ci.yml)

## 📋 Overview

**MinecraftPortable** allows the official Minecraft launcher to run as a completely portable application. Instead of installing Minecraft system-wide and storing data in `%appdata%` (Windows) or `~/.minecraft` (Linux), all game files and configuration are kept in self-contained local directories.

### What It Does

1. **Downloads the official Minecraft Launcher** automatically
2. **Downloads its own Java runtime** (Adoptium JDK 25 LTS) and offers it to the launcher, which may use the Java that comes with Minecraft instead
3. **Stores all game data locally** in organised subdirectories
4. **Supports cross-platform execution** via PowerShell, batch, Python, and shell scripts
5. **Eliminates system-wide installation** requirements

## ⚙️ Requirements

### Windows
- **Windows 10 or 11**
- **PowerShell 5.0+** (built-in) OR **cmd.exe** OR **Python 3.8+**
- **Internet connection** for initial setup (downloads launcher and Java)
- **~1-2 GB free disk space** (launcher + Java runtime)

### Linux
- **Linux distribution** with `bash` and standard utilities
- **`curl` and `tar`** for the shell launcher, or **Python 3.8+** and `requests` for the Python launcher
- **Internet connection** for initial setup
- **~1-2 GB free disk space** (launcher + Java runtime)

### macOS
- **Python 3.8+** and `requests` for automatic downloads
- **Internet connection** for initial setup
- The bundled Java download targets x64; Apple Silicon Macs may require Rosetta

## 🚀 Quick Start

For detailed platform-specific installation steps, see the [Installation Guide](docs/INSTALLATION_GUIDE.md).

### Windows Installation

#### Using PowerShell (Recommended)

1. **Clone or download** this repository:
   ```powershell
   git clone https://github.com/hemiipatu/MinecraftPortable.git
   cd MinecraftPortable
   ```

2. **Run the launcher:**
   ```powershell
   .\start_minecraft.ps1
   ```

   The script will:
   - Create necessary directories (`bin`, `bin/runtime`, `data`)
   - Download Minecraft Launcher if missing
   - Download and unzip Java 25 LTS if missing
   - Check both downloads before using them
   - Start the Minecraft Launcher with portable data storage

#### Using Batch File

1. **Navigate to the directory:**
   ```cmd
   cd C:\path\to\MinecraftPortable
   ```

2. **Run the batch launcher:**
   ```cmd
   start_minecraft.bat
   ```

#### Using Python

1. **Ensure Python 3.8+ is installed:**
   ```powershell
   python --version
   ```

2. **Install the download dependency:**
   ```powershell
   python -m pip install requests
   ```

3. **Run the Python launcher:**
   ```powershell
   python start_minecraft.py
   ```

### Linux Installation

#### Using Shell Script

1. **Clone the repository:**
   ```bash
   git clone https://github.com/hemiipatu/MinecraftPortable.git
   cd MinecraftPortable
   ```

2. **Run the launcher:**
   ```bash
   ./start_minecraft.sh
   ```

   The script downloads the Minecraft Launcher and Java if needed.

#### Using Python

1. **Install the download dependency:**
   ```bash
   python3 -m pip install requests
   ```

2. **Run the launcher:**
   ```bash
   python3 start_minecraft.py
   ```

### macOS Installation

Install `requests` for Python 3.8+ and run the Python launcher:

```bash
python3 -m pip install requests
python3 start_minecraft.py
```

The script downloads the Minecraft Launcher disk image and copies the app into `bin/`, then downloads Java if needed.

### Usage

Run the launcher for your operating system from the repository root:

| Platform | Command |
|----------|---------|
| Windows (PowerShell) | `.\start_minecraft.ps1` |
| Windows (Command Prompt) | `start_minecraft.bat` |
| Windows, Linux, or macOS (Python) | `python start_minecraft.py` |
| Linux (Bash) | `./start_minecraft.sh` |

The launcher creates the `bin/`, `bin/runtime/`, and `data/` directories when needed and uses `data/` for portable Minecraft working data.

### Updating Java

Java is downloaded once and then kept. To get the latest patch of the same Java version, add the update option:

| Launcher | Command |
|----------|---------|
| PowerShell | `.\start_minecraft.ps1 -Update` |
| Command Prompt | `start_minecraft.bat --update` |
| Python | `python start_minecraft.py --update` |
| Bash | `./start_minecraft.sh --update` |

It downloads Java only when Adoptium has a newer patch, and keeps the installed one until the new one is ready. Close Minecraft first. The launcher then starts as usual.

## 🏗️ Architecture Diagram

```
User executes start script (PS1 / BAT / PY / SH)
        ↓
Script checks for required components
        ↓
Downloads Minecraft Launcher if missing
        ↓
Downloads Adoptium Java 25 LTS if missing
        ↓
Checks the downloads, and extracts Java to the local runtime directory
        ↓
Sets JAVA_HOME environment variable
        ↓
Launches Minecraft with portable data path
        ↓
All game data stored in local /data directory
```

## 📁 Directory Structure

After first run, the following structure is created:

```
MinecraftPortable/
├── .github/                            (Issue forms, pull request template and workflows)
├── bin/
│   ├── MinecraftLauncher.exe           (Windows launcher; platform-dependent)
│   ├── minecraft-launcher/             (Linux launcher)
│   ├── MinecraftLauncher.app/          (macOS launcher)
│   └── runtime/
│       └── temurin-25/                 (Extracted Java JDK)
│           ├── bin/
│           ├── lib/
│           └── ...
├── data/                               (Game data - replaces .minecraft)
│   ├── launcher_profiles.json
│   ├── versions/
│   ├── libraries/
│   ├── assets/
│   └── ...
├── docs/
│   └── INSTALLATION_GUIDE.md           (Installation instructions)
├── tests/                              (Launcher and tool tests)
├── tools/
│   └── update_java_version.py          (Java version check)
├── start_minecraft.ps1                 (PowerShell launcher)
├── start_minecraft.bat                 (Batch launcher)
├── start_minecraft.py                  (Python launcher)
├── start_minecraft.sh                  (Shell launcher)
├── CONTRIBUTING.md                     (Commit message conventions)
├── LICENSE
├── README.md
└── SECURITY.md                         (Vulnerability reporting)
```

## 🧩 Components

### 1. **start_minecraft.ps1** - PowerShell Launcher
- **Platform:** Windows (PowerShell 5.0+)
- **Features:**
  - Downloads Minecraft Launcher to `bin/`
  - Downloads and extracts Adoptium Java 25 LTS
  - Launches game with `--workDir` pointing to portable `data/`
- **Best for:** Windows users with PowerShell

### 2. **start_minecraft.bat** - Batch Launcher
- **Platform:** Windows (cmd.exe)
- **Features:**
  - Alternative to PowerShell for Windows systems
  - Provides similar functionality to PowerShell version
- **Best for:** Legacy Windows systems or batch-only environments

### 3. **start_minecraft.py** - Python Launcher
- **Platform:** Windows, Linux, and macOS
- **Features:**
  - Cross-platform launcher using Python 3.8+
  - Automatic platform detection
- **Best for:** Users with Python installed

### 4. **start_minecraft.sh** - Shell Launcher
- **Platform:** Linux
- **Features:**
  - Downloads Minecraft Launcher to `bin/` if missing
  - Lightweight and efficient
- **Best for:** Linux users with Bash, curl, and tar

## ⚙️ Configuration

### Customising the Java Version

Edit the launcher script and modify the Java version variable:

**PowerShell (`start_minecraft.ps1`):**
```powershell
$JavaVersion = "25"  # Change to 21, 17, 11, etc.
```

**Python (`start_minecraft.py`):**
```python
JAVA_LTS_VERSION = "25"  # Change as needed
```

`start_minecraft.sh` calls it `JAVA_LTS_VERSION` and `start_minecraft.bat` calls it `java_lts`.

### Customising the Launcher URL

If you want to use a different launcher source (on Windows, the file must still be signed by Mojang):

**PowerShell:**
```powershell
$LauncherUrl = "https://your-custom-url/MinecraftLauncher.exe"
```

**Python** (in the block for your operating system):
```python
    LAUNCHER_URL = "https://your-custom-url/MinecraftLauncher.exe"
```

### Using a Custom Java Installation

Instead of auto-downloading Java, point to an existing installation:

1. Edit the relevant launcher script
2. Set its Java folder to yours, the one that contains `bin`: `$javaHome` in PowerShell, `java_home` in batch, `JAVA_HOME` in Bash, or `JAVA_DIR` in Python (on macOS, the folder that contains `Contents`)
3. Do not use the update option, which would replace that folder

The script finds Java there and skips the download.

## 🐛 Troubleshooting

### Launcher fails to download

**Problem:** Script exits with download error

**Solutions:**
1. **Check internet connection:**
   ```powershell
   Test-NetConnection -ComputerName api.adoptium.net -Port 443
   ```

2. **Verify URLs are accessible:**
   - Minecraft Launcher: https://launcher.mojang.com/download/Minecraft.exe
   - Adoptium API: https://api.adoptium.net/v3/info/available_releases

3. **Check disk space:**
   ```powershell
   Get-Volume | Select-Object DriveLetter, Size, SizeRemaining
   ```

### Java extraction fails

**Problem:** Script stops after downloading Java archive

**Solutions:**
1. **Check** that the project folder is writable and has enough free disk space.

2. **Run the script again.** It removes the unfinished files and downloads Java again.

3. **Extract Java by hand:** download the JDK 25 archive from [Adoptium](https://adoptium.net/), extract it into `bin/runtime/`, and rename the extracted folder to `temurin-25`.

### Game won't launch

**Problem:** Minecraft Launcher opens but game fails to start

**Solutions:**
1. **Verify Java is extracted:**
   ```powershell
   Test-Path "bin\runtime\temurin-25\bin\java.exe"
   ```

2. **Check `data` directory permissions:**
   - Ensure read/write access to `data` folder

3. **Review Minecraft Launcher logs:**
   - Look for `launcher_log.txt` in the `data` folder

4. **Clear launcher cache:**
   ```powershell
   Remove-Item -Recurse -Force data\launcher_packages
   ```
   If that is not enough, move `data\launcher_profiles.json` elsewhere too. It holds your installations (versions and settings), so keep the copy.

### Permission denied on Linux

**Problem:** Script shows permission error when executing, for example after extracting a ZIP download

**Solution:**
```bash
chmod +x start_minecraft.sh
./start_minecraft.sh
```

### Python reports a missing module

**Problem:** ImportError when running Python launcher

**Solution:**
```bash
python3 -m pip install requests
python3 start_minecraft.py
```

## 🔒 Security

- **No system modification:** The scripts install nothing system-wide and make no changes to the Windows Registry or system files
- **Local storage:** The scripts write only to the portable directory and tell the launcher to keep its data there. The Minecraft Launcher itself may still keep some things elsewhere, such as your sign-in
- **Official sources:** Launcher and Java downloaded from official Mojang and Adoptium repositories
- **Checked downloads:** Every download must use HTTPS. Java must match the SHA-256 checksum Adoptium publishes, and the Windows launcher must be signed by Mojang; anything else is deleted. Mojang publishes no checksum for the Linux launcher, and the macOS one is not checked by the script.
- **Standalone:** Game doesn't depend on system-wide Java installation, reducing compatibility issues

To report a vulnerability privately, see the [Security Policy](SECURITY.md).

### Automated Checks

- CI runs launcher tests on Python 3.8 and 3.14, the PowerShell and batch launchers on Windows, Ruff on Python files, and ShellCheck on the Linux launcher.
- CodeQL scans Python and GitHub Actions workflows on pushes, pull requests, and weekly. It does not analyse the batch, shell, or PowerShell launchers.
- CodeQL alerts appear in the repository's Security tab. Code scanning must be available and enabled for the repository; disable CodeQL default setup if using this advanced workflow.
- A weekly health check confirms the Minecraft Launcher downloads and the Adoptium Java API are reachable, and opens an issue when one fails. While that issue is open it checks daily, and closes it once they all answer.
- A weekly Java check compares the launchers with the Java version the latest Minecraft release needs, and opens a pull request when a newer one is needed. Run `python tools/update_java_version.py --check` to compare by hand.
- Dependabot keeps the GitHub Actions up to date weekly.

## 📚 File Reference

| File | Purpose | Platform |
|------|---------|----------|
| `.github/ISSUE_TEMPLATE/config.yml` | Issue chooser settings and support links | All |
| `.github/ISSUE_TEMPLATE/issue.yml` | Reusable form for reporting issues and suggestions | All |
| `.github/pull_request_template.md` | Checklist for pull requests | All |
| `.github/workflows/ci.yml` | Launcher tests, Ruff and ShellCheck | Linux, Windows |
| `.github/workflows/codeql.yml` | CodeQL security analysis | Linux |
| `.github/workflows/source_health.yml` | Weekly check of the launcher and Java download sources | All |
| `.github/workflows/java_version.yml` | Weekly check of the Java version Minecraft needs | All |
| `.github/dependabot.yml` | Weekly GitHub Actions updates | All |
| `tests/` | Launcher and tool tests | Python |
| `tools/update_java_version.py` | Moves the launchers and docs to the Java version Minecraft needs | Python |
| `start_minecraft.ps1` | Primary launcher | Windows (PowerShell) |
| `start_minecraft.bat` | Alternative launcher | Windows (cmd.exe) |
| `start_minecraft.py` | Cross-platform launcher | Windows, Linux & macOS (Python) |
| `start_minecraft.sh` | Portable launcher | Linux (Bash) |
| `docs/INSTALLATION_GUIDE.md` | Installation instructions | All |
| `CONTRIBUTING.md` | Commit message conventions and checks to run | All |
| `SECURITY.md` | How to report a vulnerability privately | All |
| `.editorconfig` | Line endings, indentation and encoding for editors | All |
| `LICENSE` | GPL v3 License | All |
| `README.md` | This file | All |

## 📄 License

This project is licensed under the **GNU General Public License v3.0**. See [LICENSE](LICENSE) file for details.

## 🤝 Contributing

To report issues or suggest improvements:

1. **Check existing issues:** [https://github.com/hemiipatu/MinecraftPortable/issues](https://github.com/hemiipatu/MinecraftPortable/issues)
2. **Submit a new issue:** [https://github.com/hemiipatu/MinecraftPortable/issues/new/choose](https://github.com/hemiipatu/MinecraftPortable/issues/new/choose)
3. **Provide details:**
   - Operating system and version
   - Launcher script used (`start_minecraft.ps1`, `start_minecraft.bat`, `start_minecraft.py`, or `start_minecraft.sh`)
   - Java version and installation details (if custom)
   - Full error message or description of unexpected behaviour
   - Steps to reproduce the issue

## 🔗 Related Resources

- [Minecraft Official Launcher](https://www.minecraft.net/download)
- [Adoptium JDK Project](https://adoptium.net/)
- [Minecraft Wiki](https://minecraft.wiki/)
- [PowerShell Documentation](https://learn.microsoft.com/en-us/powershell/)
- [Python Documentation](https://www.python.org/doc/)

---

**Last Updated:** January 2027
