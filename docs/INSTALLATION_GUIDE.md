# 📘 Installation Guide - Minecraft Portable

A step-by-step guide to install, verify, update and troubleshoot Minecraft Portable with the launcher script best suited to your operating system.

## 📋 Table of Contents

1. [Requirements](#️-requirements)
2. [Installation](#-installation)
3. [Verification Steps](#-verification-steps)
4. [Updating](#-updating)
5. [Troubleshooting](#-troubleshooting)
6. [Uninstallation](#️-uninstallation)
7. [Security Notes](#-security-notes)
8. [Support and Related Resources](#-support-and-related-resources)

---

## ⚙️ Requirements

### Prerequisites Checklist

- [ ] **Windows 10 or 11** with PowerShell, Command Prompt or Python 3.8+, **or**
- [ ] **Linux** with Bash, `curl` and `tar` for the shell script, or Python 3.8+ for the Python script, **or**
- [ ] **macOS** with Python 3.8+ (the bundled Java download targets x64; Apple Silicon Macs may require Rosetta)
- [ ] **The `requests` package** for the Python script, when it needs to download a component
- [ ] **Internet access** for the first run
- [ ] **About 1–2 GB of free disk space**
- [ ] **A writable folder** for the project; administrator/root access is not normally required

### What Gets Installed

On first run, the selected script creates the required folders and downloads missing components:

```text
MinecraftPortable/
├── bin/                 # Downloaded Minecraft Launcher
│   └── runtime/         # Downloaded Adoptium Java runtime
├── data/                # Minecraft working data
├── docs/                # Installation guide
├── tests/               # Launcher and tool tests
├── tools/               # Java version check
└── start_minecraft.*    # Platform launcher scripts
```

This installation will:
- ✅ Download the official Minecraft Launcher and Adoptium Java 25 into the project folder
- ✅ Keep Minecraft's working data in `data`
- ✅ Check the downloads before using them (see [Security Notes](#-security-notes))
- ✅ **NOT** install the launcher or Java system-wide

---

## 🚀 Installation

### Step 1: Download Minecraft Portable

Download and extract this repository, or clone it:

```bash
git clone https://github.com/hemiipatu/MinecraftPortable.git
cd MinecraftPortable
```

### Step 2: Run the Launcher for Your Operating System

#### 🪟 Windows: PowerShell (recommended)

From PowerShell, change to the extracted project folder and run:

```powershell
.\start_minecraft.ps1
```

If PowerShell blocks the script, use the process-scoped policy for this run:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\start_minecraft.ps1
```

#### 🪟 Windows: Command Prompt

Open Command Prompt in the project folder and run:

```cmd
start_minecraft.bat
```

#### 🪟 Windows: Python

Install Python 3.8 or later if needed, then run:

```powershell
python --version
python start_minecraft.py
```

If a download fails because `requests` is unavailable, install it for the Python interpreter you are using and retry:

```powershell
python -m pip install requests
```

#### 🐧 Linux: Bash script

```bash
./start_minecraft.sh
```

If this shows "Permission denied", for example after extracting a ZIP download, run `chmod +x start_minecraft.sh` first.

#### 🐧 Linux: Python script

```bash
python3 -m pip install requests
python3 start_minecraft.py
```

The Python script downloads and extracts the Linux launcher and Java runtime as needed.

#### 🍎 macOS: Python script

The Python launcher downloads the official macOS disk image and copies the launcher app into the project folder.

```bash
python3 -m pip install requests
python3 start_minecraft.py
```

Each script downloads the official Minecraft Launcher and Adoptium Java 25 if they are missing, then starts the launcher
with its working data under `data`.

### Step 3: Sign In

Sign in to the Minecraft Launcher when it opens. The launcher may download game files on its first start.

---

## ✅ Verification Steps

### Check 1: The Launcher Opens

The Minecraft Launcher opens after the script finishes its downloads.

### Check 2: Java Is in the Project Folder

`bin/runtime/` contains the Adoptium Java runtime, for example on Windows:

```powershell
Test-Path "bin\runtime\temurin-25\bin\java.exe"
```

### Check 3: Game Data Is in the Project Folder

After the launcher's first start, `data/` holds the launcher profiles, versions and assets.

---

## 🔄 Updating

1. Close the Minecraft Launcher
2. Download or clone the newer repository version
3. **Keep the `data` folder**: it holds your local Minecraft data. Back it up before updating if you want to be safe

Downloaded components are checked and reused on later runs.

### Updating Java

Java is downloaded once and then kept. To get the latest patch of the same Java version, close Minecraft and run your launcher with the update option:

| Launcher | Command |
|----------|---------|
| PowerShell | `.\start_minecraft.ps1 -Update` |
| Command Prompt | `start_minecraft.bat --update` |
| Python | `python start_minecraft.py --update` |
| Bash | `./start_minecraft.sh --update` |

The installed Java is kept until the new one is ready, and the launcher then starts as usual.

---

## 🐛 Troubleshooting

### Issue 1: A Download Fails

**Solutions:**
1. Check your internet connection and confirm that the relevant Mojang or Adoptium download site is reachable
2. Check that the project folder is writable and that there is enough free disk space
3. Retry the launcher script; downloaded components are checked and reused on later runs

---

### Issue 2: Python Reports That `requests` Is Missing

**Solution:** Install it using the same Python command used to start the script:

```bash
python3 -m pip install requests
```

On Windows, use `python -m pip install requests`.

---

### Issue 3: The Linux Launcher Fails to Download or Extract

**Solution:** Check that `curl` and `tar` are installed, that the project folder is writable, and that Mojang's download
site is reachable. Retry `./start_minecraft.sh` or use `python3 start_minecraft.py`.

---

### Issue 4: The macOS Launcher Disk Image Fails to Mount or Copy

**Solution:** Check the error from `hdiutil` or `ditto`, ensure that the project folder is writable, and retry. If macOS
prevents the app from opening, check the system's security settings.

---

### Issue 5: Minecraft Data Is Not Appearing in the Project Folder

**Cause:** Minecraft was started without one of the project scripts.

**Solution:** Start Minecraft using one of the project scripts. These pass the project's `data` directory as the
launcher working directory. The Linux Bash script passes `--workDir`; the PowerShell, batch, and Python launchers also
pass `--lockDir`.

More problems and answers: [README Troubleshooting](../README.md#-troubleshooting).

---

## 🗑️ Uninstallation

1. Close the Minecraft Launcher
2. Back up `data` if you want to keep your local game data
3. Delete the project folder

This also removes the downloaded launcher, bundled Java runtime, and local data stored inside that folder. It does not
uninstall separately installed copies of the Minecraft Launcher.

---

## 🔒 Security Notes

- **Official sources:** Download the repository from its official GitHub page. The scripts download the launcher from Mojang and Java from [Adoptium](https://adoptium.net/).
- **Checked downloads:** Java must match Adoptium's published checksum, and the Windows launcher must be signed by Mojang. The Linux and macOS launchers rely on HTTPS alone.
- **No administrator access:** The scripts do not require administrator/root privileges for normal use.
- **Local data:** Keep the project folder on storage you trust and make backups of `data`.
- **Portability limits:** Portable game data does not mean that Minecraft account authentication or every operating-system setting is stored in this folder.

To report a vulnerability privately, see the [Security Policy](../SECURITY.md).

---

## 📚 Support and Related Resources

If you encounter issues not covered here:

1. **Check the main [README.md](../README.md)** for usage and troubleshooting
2. **Search GitHub issues:** https://github.com/hemiipatu/MinecraftPortable/issues
3. **Create a new issue** with:
   - Operating system and version
   - Launcher script used
   - Python version, if applicable
   - Full error message and steps to reproduce

- [Minecraft Launcher download](https://www.minecraft.net/download)
- [Adoptium](https://adoptium.net/)
- [PowerShell documentation](https://learn.microsoft.com/en-us/powershell/)
- [Python documentation](https://www.python.org/doc/)

---

**Last Updated:** January 2027
