"""
Synopsis: 
    Set up and launch Minecraft portably on Windows, Linux, and macOS.
Description:
    Download the Minecraft Launcher and Adoptium JDK when missing, and store
    launcher and game data beneath the script directory.
Notes:
    Downloads require requests. Adoptium selects the latest patch for the
    configured LTS release.
"""

import os
import platform
import shutil
import subprocess
import sys
import tarfile
import tempfile
import zipfile
import zlib
from pathlib import Path

# Optional dependency: requests is needed only when a download is required.
try:
    import requests
except ImportError:
    requests = None

# Configuration
JAVA_LTS_VERSION = "25"

# Launcher configuration
LAUNCHER_URL_WIN = "https://launcher.mojang.com/download/Minecraft.exe"
LAUNCHER_URL_LINUX_TAR = "https://launcher.mojang.com/download/Minecraft.tar.gz"
LAUNCHER_URL_MAC = "https://launcher.mojang.com/download/Minecraft.dmg"

# Paths
LOCATION_ROOT = Path(sys.argv[0]).resolve().parent

BIN_DIR = LOCATION_ROOT / "bin"
RUNTIME_PATH = BIN_DIR / "runtime"
DATA_DIR = LOCATION_ROOT / "data"

# Platform settings
SYSTEM = platform.system()

# Launcher paths
if SYSTEM == "Windows":
    LAUNCHER_URL = LAUNCHER_URL_WIN
    LAUNCHER_FILENAME = "MinecraftLauncher.exe"
    LAUNCHER_PATH = BIN_DIR / LAUNCHER_FILENAME
    LAUNCHER_DOWNLOAD_FILE = LAUNCHER_PATH
    
elif SYSTEM == "Darwin": # macOS
    LAUNCHER_URL = LAUNCHER_URL_MAC
    LAUNCHER_FILENAME = "MinecraftLauncher.app"
    LAUNCHER_PATH = BIN_DIR / LAUNCHER_FILENAME
    LAUNCHER_DOWNLOAD_FILE = BIN_DIR / "MinecraftLauncher.dmg"
    
else: # Linux
    LAUNCHER_URL = LAUNCHER_URL_LINUX_TAR
    LAUNCHER_DOWNLOAD_FILE = BIN_DIR / "MinecraftLauncher.tar.gz"
    linux_launcher = BIN_DIR / "minecraft-launcher"
    LAUNCHER_PATH = linux_launcher if linux_launcher.is_file() else linux_launcher / "minecraft-launcher"
    
# Java runtime paths
if SYSTEM == "Windows":
    JAVA_ARCHIVE_EXT = "zip"
    JAVA_API_OS = "windows"
    JAVA_EXE_SUFFIX = "java.exe"
elif SYSTEM == "Darwin":
    JAVA_ARCHIVE_EXT = "tar.gz"
    JAVA_API_OS = "mac"
    JAVA_EXE_SUFFIX = "java"
else: # Linux
    JAVA_ARCHIVE_EXT = "tar.gz"
    JAVA_API_OS = "linux"
    JAVA_EXE_SUFFIX = "java"

JAVA_URL = f"https://api.adoptium.net/v3/binary/latest/{JAVA_LTS_VERSION}/ga/{JAVA_API_OS}/x64/jdk/hotspot/normal/eclipse?project=jdk"
JAVA_ARCHIVE_PATH = RUNTIME_PATH / f"temurin-{JAVA_LTS_VERSION}.{JAVA_ARCHIVE_EXT}"
JAVA_DIR = RUNTIME_PATH / f"temurin-{JAVA_LTS_VERSION}"
JAVA_HOME = JAVA_DIR / "Contents" / "Home" if SYSTEM == "Darwin" else JAVA_DIR
JAVA_EXE_PATH = JAVA_HOME / "bin" / JAVA_EXE_SUFFIX

# Helpers
def download_file(url: str, destination: Path, headers=None) -> bool:
    """Optimized download using requests, streaming to handle large files efficiently."""
    if requests is None:
        print("ERROR: Downloading requires the 'requests' package. Install it with: pip install requests")
        return False

    filename = destination.name
    temporary_path = destination.with_name(f"{destination.name}.part")
    print(f"Downloading {filename}...")
    try:
        with requests.get(url, headers=headers or {}, stream=True, timeout=30) as r:
            r.raise_for_status()
            with open(temporary_path, 'wb') as f:
                for chunk in r.iter_content(chunk_size=1024 * 1024):
                    if chunk:
                        f.write(chunk)
        if temporary_path.stat().st_size == 0:
            print(f"ERROR: Failed to download {filename}. The server returned an empty file.")
            return False
        os.replace(temporary_path, destination)
        return True
    except (requests.exceptions.RequestException, OSError) as e:
        print(f"ERROR: Failed to download {filename}. Error: {e}")
        return False
    finally:
        temporary_path.unlink(missing_ok=True)


def safe_extract_zip(archive_path: Path, destination: Path) -> None:
    root = destination.resolve()
    with zipfile.ZipFile(archive_path, 'r') as archive:
        for member in archive.infolist():
            target = (root / member.filename).resolve()
            try:
                within_root = os.path.commonpath((str(root), str(target))) == str(root)
            except ValueError:
                within_root = False
            if not within_root:
                raise RuntimeError(f"Unsafe ZIP member path: {member.filename}")
        archive.extractall(destination)


def safe_extract_tar(archive_path: Path, destination: Path) -> None:
    with tarfile.open(archive_path, 'r:gz') as archive:
        if hasattr(tarfile, "data_filter"):
            archive.extractall(destination, filter="data")
            return

        root = destination.resolve()
        for member in archive.getmembers():
            target = (root / member.name).resolve()
            try:
                within_root = os.path.commonpath((str(root), str(target))) == str(root)
            except ValueError:
                within_root = False
            if not within_root or member.issym() or member.islnk():
                raise RuntimeError(f"Unsafe TAR member: {member.name}")
        archive.extractall(destination)


def install_macos_launcher(archive_path: Path) -> None:
    mount_path = Path(tempfile.mkdtemp(prefix="minecraft-launcher-mount-"))
    mounted = False
    try:
        subprocess.run(
            ["hdiutil", "attach", "-readonly", "-nobrowse", "-mountpoint", str(mount_path), str(archive_path)],
            check=True,
        )
        mounted = True
        apps = list(mount_path.glob("*.app"))
        if len(apps) != 1 or not (apps[0] / "Contents" / "MacOS").is_dir():
            raise RuntimeError("The disk image does not contain exactly one valid launcher app.")
        with tempfile.TemporaryDirectory(prefix=".launcher-", dir=BIN_DIR) as temporary_dir:
            staged_app = Path(temporary_dir) / LAUNCHER_FILENAME
            subprocess.run(["ditto", str(apps[0]), str(staged_app)], check=True)
            subprocess.run(["hdiutil", "detach", str(mount_path)], check=True)
            mounted = False
            staged_app.replace(LAUNCHER_PATH)
    finally:
        if mounted:
            subprocess.run(["hdiutil", "detach", str(mount_path)], check=True)
        mount_path.rmdir()


# Download and install launcher
def check_and_install_launcher():
    """Checks for, downloads, and prepares the Minecraft Launcher."""
    print("\n## 🚀 Checking for Minecraft Launcher...")
    
    BIN_DIR.mkdir(parents=True, exist_ok=True)
    RUNTIME_PATH.mkdir(parents=True, exist_ok=True)
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    
    if LAUNCHER_PATH.exists():
        print("Minecraft Launcher found. Skipping download.")
        return

    print("Launcher not found. Attempting to install...")

    if SYSTEM == "Windows":
        if not download_file(LAUNCHER_URL, LAUNCHER_DOWNLOAD_FILE):
            sys.exit(1)
            
    elif SYSTEM in ("Darwin", "Linux"):
        if not download_file(LAUNCHER_URL, LAUNCHER_DOWNLOAD_FILE):
            sys.exit(1)

        try:
            if SYSTEM == "Darwin":
                print("Copying macOS launcher from disk image...")
                install_macos_launcher(LAUNCHER_DOWNLOAD_FILE)
            else:
                print("Extracting Linux launcher...")
                with tempfile.TemporaryDirectory(prefix=".launcher-", dir=BIN_DIR) as temporary_dir:
                    extract_path = Path(temporary_dir)
                    safe_extract_tar(LAUNCHER_DOWNLOAD_FILE, extract_path)
                    executable = extract_path / "minecraft-launcher" / "minecraft-launcher"
                    if not executable.is_file():
                        raise RuntimeError("The launcher executable was not found in the archive.")
                    executable.chmod(0o755)
                    LAUNCHER_PATH.parent.mkdir(parents=True, exist_ok=True)
                    executable.replace(LAUNCHER_PATH)
        except (OSError, RuntimeError, tarfile.TarError, subprocess.SubprocessError) as e:
            print(f"ERROR: Failed to install Minecraft Launcher: {e}")
            sys.exit(1)
        finally:
            LAUNCHER_DOWNLOAD_FILE.unlink(missing_ok=True)
            
    if not LAUNCHER_PATH.exists():
        print("ERROR: Failed to verify Minecraft Launcher installation. Exiting.")
        sys.exit(1)

# Download and install Java runtime
def check_and_install_java():
    """Checks for, downloads, and extracts the platform-specific Java Runtime."""
    print("\n## ☕ Checking for Java Runtime...")
    if JAVA_EXE_PATH.exists():
        print("Java runtime found. Skipping download.")
        return
        
    print("Java runtime not found. Downloading and extracting...")

    if not download_file(JAVA_URL, JAVA_ARCHIVE_PATH):
        sys.exit(1)
            
    print(f"Extracting Adoptium LTS {JAVA_LTS_VERSION} JDK...")
    extract_path = RUNTIME_PATH / f"temurin-{JAVA_LTS_VERSION}-extract"
    try:
        if extract_path.exists():
            shutil.rmtree(extract_path)
        extract_path.mkdir(parents=True)

        if JAVA_ARCHIVE_EXT == "zip":
            safe_extract_zip(JAVA_ARCHIVE_PATH, extract_path)
        else:
            safe_extract_tar(JAVA_ARCHIVE_PATH, extract_path)

        extracted_root = next((path for path in extract_path.iterdir() if path.is_dir()), None)
        if extracted_root is None:
            raise RuntimeError("The JDK archive did not contain a top-level directory.")

        extracted_java = extracted_root / "Contents" / "Home" / "bin" / JAVA_EXE_SUFFIX if SYSTEM == "Darwin" else extracted_root / "bin" / JAVA_EXE_SUFFIX
        if not extracted_java.is_file():
            raise RuntimeError(f"Java executable not found in extracted archive: {extracted_java}")

        if JAVA_DIR.exists():
            shutil.rmtree(JAVA_DIR)
        extracted_root.replace(JAVA_DIR)
        
        JAVA_ARCHIVE_PATH.unlink()
        
    except (OSError, RuntimeError, tarfile.TarError, zipfile.BadZipFile, EOFError, zlib.error) as e:
        print(f"ERROR: Failed to extract Java Runtime. Error: {e}")
        sys.exit(1)
    finally:
        JAVA_ARCHIVE_PATH.unlink(missing_ok=True)
        if extract_path.exists():
            shutil.rmtree(extract_path)
        
    if not JAVA_EXE_PATH.exists():
        print("ERROR: Failed to verify extracted Java Runtime. Exiting.")
        sys.exit(1)
    
# Launch Minecraft
def start_minecraft():
    """Starts the Minecraft Launcher with the portable data directory."""
    print("\n## ▶️ Starting Minecraft Launcher...")
    
    launcher_args = [
        "open", "-a", str(LAUNCHER_PATH), "--args",
        "--workDir", str(DATA_DIR),
        "--lockDir", str(DATA_DIR / ".minecraft")
    ] if SYSTEM == "Darwin" else [
        str(LAUNCHER_PATH),
        "--workDir", str(DATA_DIR),
        "--lockDir", str(DATA_DIR / ".minecraft")
    ]
    
    try:
        env = os.environ.copy()
        env['JAVA_HOME'] = str(JAVA_HOME)
        env['PATH'] = str(JAVA_EXE_PATH.parent) + os.pathsep + env.get('PATH', '')

        subprocess.Popen(launcher_args, env=env)
        
    except FileNotFoundError:
        print(f"ERROR: Launcher executable not found at {LAUNCHER_PATH}. Exiting.")
        sys.exit(1)
    except OSError as e:
        print(f"An error occurred while starting the launcher: {e}")
        sys.exit(1)

# Main
if __name__ == "__main__":
    check_and_install_launcher()
    check_and_install_java()
    start_minecraft()
    print("\n✅ Script finished. Minecraft should be launching.")
    sys.exit(0)
