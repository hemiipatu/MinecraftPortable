# MinecraftPortable Installation Guide

> Install and run Minecraft Portable with the launcher script best suited to your operating system.

## 📋 Overview

MinecraftPortable keeps the launcher, Java runtime, and Minecraft working data under the project folder. On first run, the selected script creates the required folders and downloads missing components where supported.

## ⚙️ Requirements

### Windows

- Windows 10 or 11
- Internet access for the first run
- About 1–2 GB of free disk space
- Use PowerShell, Command Prompt, or Python 3.8+ depending on the launcher script

### Linux

- A Linux distribution with Bash, `curl`, and `tar` to use the shell script, or Python 3.8+ to use the Python script
- Internet access for the first run
- About 1–2 GB of free disk space
- The Python script requires the `requests` package when it needs to download a component

### macOS

- macOS and Python 3.8+
- Internet access for the first run
- About 1–2 GB of free disk space
- The Python script requires the `requests` package when it needs to download a component
- The bundled Java download targets x64; Apple Silicon Macs may require Rosetta

## 🚀 Quick Start

1. Download and extract this repository, or clone it:

   ```bash
   git clone https://github.com/hemiipatu/MinecraftPortable.git
   cd MinecraftPortable
   ```

2. Choose the instructions for your operating system below.

3. Sign in to the Minecraft Launcher when it opens. The launcher may download game files on its first start.

Keep the project folder in a location where you have permission to create and modify files. Administrator/root access is not normally required.

## 🪟 Windows Installation

### PowerShell (recommended)

From PowerShell, change to the extracted project folder and run:

```powershell
.\start_minecraft.ps1
```

The script downloads the official Minecraft Launcher and Adoptium Java 25 if they are missing, then starts the launcher with its working data under `data`.

If PowerShell blocks the script, open PowerShell in the project folder and use the process-scoped policy for this run:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\start_minecraft.ps1
```

### Command Prompt

Open Command Prompt in the project folder and run:

```cmd
start_minecraft.bat
```

### Python

Install Python 3.8 or later if needed, then run:

```powershell
python --version
python start_minecraft.py
```

If a download fails because `requests` is unavailable, install it for the Python interpreter you are using and retry:

```powershell
python -m pip install requests
```

## 🐧 Linux Installation

### Bash script

From the project directory run:

```bash
chmod +x start_minecraft.sh
./start_minecraft.sh
```

The script downloads the official Minecraft Launcher and Adoptium Java 25 if needed and stores Minecraft working data in `data`.

### Python script (downloads launcher)

Use Python 3.8 or later. Make the optional download dependency available if it is not already installed:

```bash
python3 -m pip install requests
```

Then run:

```bash
python3 start_minecraft.py
```

The Python script downloads and extracts the Linux launcher and Java runtime as needed.

## 🍎 macOS Installation

The Python launcher downloads the official macOS disk image and copies the launcher app into the project folder. No system-wide launcher installation is required.

1. Install Python 3.8 or later and the `requests` package if needed:

   ```bash
   python3 -m pip install requests
   ```

2. From the project folder, run:

   ```bash
   python3 start_minecraft.py
   ```

The script downloads the launcher and Adoptium Java 25 when needed and starts the app with its working data under `data`.

## 📁 Installation Folders

The scripts create folders as needed:

```text
MinecraftPortable/
├── bin/                 # Downloaded Minecraft Launcher
│   └── runtime/         # Downloaded Adoptium Java runtime
├── data/                # Minecraft working data
├── cache/               # Created by the Linux shell launcher
├── docs/                # Installation guide
├── tests/               # Launcher tests
└── start_minecraft.*    # Platform launcher scripts
```

Keep the project folder together when moving the portable setup. Back up `data` before reinstalling, updating, or removing the project if you want to preserve local game data.

## 🔄 Updating and Removing

To update the scripts, download or clone the newer repository version. Do not overwrite or delete `data` if you want to keep your local Minecraft data.

To remove MinecraftPortable, close the launcher and delete the project folder. This also removes the downloaded launcher, bundled Java runtime, and local data stored inside that folder. It does not uninstall separately installed copies of the Minecraft Launcher.

## 🐛 Troubleshooting

### A download fails

- Check your internet connection and confirm that the relevant Mojang or Adoptium download site is reachable.
- Check that the project folder is writable and that there is enough free disk space.
- Retry the launcher script; downloaded components are checked and reused on later runs.

### Python reports that `requests` is missing

Install it using the same Python command used to start the script:

```bash
python3 -m pip install requests
```

On Windows, use `python -m pip install requests`.

### The Linux launcher fails to download or extract

Check that `curl` and `tar` are installed, that the project folder is writable, and that Mojang's download site is reachable. Retry `./start_minecraft.sh` or use `python3 start_minecraft.py`.

### The macOS launcher disk image fails to mount or copy

Check the error from `hdiutil` or `ditto`, ensure that the project folder is writable, and retry. If macOS prevents the app from opening, check the system's security settings.

### Minecraft data is not appearing in the project folder

Start Minecraft using one of the project scripts. These scripts pass the project’s `data` directory as the launcher working directory. The Linux Bash script passes `--workDir`; the PowerShell, batch, and Python launchers also pass `--lockDir`.

## 🔐 Security and Portability

- Download the repository from its official GitHub page. The scripts download the launcher from Mojang and Java from [Adoptium](https://adoptium.net/).
- Keep the project folder on storage you trust and make backups of `data`.
- The scripts do not require administrator/root privileges for normal use.
- Portable game data does not mean that Minecraft account authentication or every operating-system setting is stored in this folder.

## 📝 File Reference

| File | Purpose |
|------|---------|
| `start_minecraft.ps1` | Windows PowerShell setup and launcher |
| `start_minecraft.bat` | Windows Command Prompt setup and launcher |
| `start_minecraft.py` | Python launcher for Windows, Linux, and macOS |
| `start_minecraft.sh` | Linux setup and launcher |
| [README.md](../README.md) | Project overview and component details |

## 📄 License

MinecraftPortable is licensed under the GNU General Public License v3.0. See [LICENSE](../LICENSE) for details.

## 🤝 Contributing

To report an installation issue or suggest an improvement:

1. **Check existing issues:** [https://github.com/hemiipatu/MinecraftPortable/issues](https://github.com/hemiipatu/MinecraftPortable/issues)
2. **Submit a new issue:** [https://github.com/hemiipatu/MinecraftPortable/issues/new](https://github.com/hemiipatu/MinecraftPortable/issues/new)
3. **Provide details:**
   - Operating system and version
   - Launcher script used
   - Python version, if applicable
   - Full error message and steps to reproduce

## 🔗 Related Resources

- [Minecraft Launcher download](https://www.minecraft.net/download)
- [Adoptium](https://adoptium.net/)
- [PowerShell documentation](https://learn.microsoft.com/en-us/powershell/)
- [Python documentation](https://www.python.org/doc/)
