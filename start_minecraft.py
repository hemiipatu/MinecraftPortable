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

import argparse
import hashlib
import os
import platform
import re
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

# Paths
LOCATION_ROOT = Path(sys.argv[0]).resolve().parent

BIN_DIR = LOCATION_ROOT / "bin"
RUNTIME_PATH = BIN_DIR / "runtime"
DATA_DIR = LOCATION_ROOT / "data"

# Platform settings
SYSTEM = platform.system()

if SYSTEM == "Windows":
    LAUNCHER_URL = "https://launcher.mojang.com/download/Minecraft.exe"
    LAUNCHER_PATH = BIN_DIR / "MinecraftLauncher.exe"
    LAUNCHER_DOWNLOAD_FILE = LAUNCHER_PATH
    JAVA_API_OS, JAVA_ARCHIVE_EXT, JAVA_EXE_NAME = "windows", "zip", "java.exe"
elif SYSTEM == "Darwin":  # macOS
    LAUNCHER_URL = "https://launcher.mojang.com/download/Minecraft.dmg"
    LAUNCHER_PATH = BIN_DIR / "MinecraftLauncher.app"
    LAUNCHER_DOWNLOAD_FILE = BIN_DIR / "MinecraftLauncher.dmg"
    JAVA_API_OS, JAVA_ARCHIVE_EXT, JAVA_EXE_NAME = "mac", "tar.gz", "java"
else:  # Linux
    LAUNCHER_URL = "https://launcher.mojang.com/download/Minecraft.tar.gz"
    LAUNCHER_PATH = BIN_DIR / "minecraft-launcher"
    if not LAUNCHER_PATH.is_file():  # a launcher placed directly in bin is used as it is
        LAUNCHER_PATH = LAUNCHER_PATH / "minecraft-launcher"
    LAUNCHER_DOWNLOAD_FILE = BIN_DIR / "MinecraftLauncher.tar.gz"
    JAVA_API_OS, JAVA_ARCHIVE_EXT, JAVA_EXE_NAME = "linux", "tar.gz", "java"

# Java runtime paths; a macOS JDK keeps its files in Contents/Home
JAVA_EXE_SUBPATH = Path("Contents/Home/bin" if SYSTEM == "Darwin" else "bin") / JAVA_EXE_NAME
JAVA_URL = f"https://api.adoptium.net/v3/binary/latest/{JAVA_LTS_VERSION}/ga/{JAVA_API_OS}/x64/jdk/hotspot/normal/eclipse?project=jdk"
JAVA_CHECKSUM_URL = f"https://api.adoptium.net/v3/assets/latest/{JAVA_LTS_VERSION}/hotspot?os={JAVA_API_OS}&architecture=x64&image_type=jdk&vendor=eclipse"
JAVA_ARCHIVE_PATH = RUNTIME_PATH / f"temurin-{JAVA_LTS_VERSION}.{JAVA_ARCHIVE_EXT}"
JAVA_DIR = RUNTIME_PATH / f"temurin-{JAVA_LTS_VERSION}"
JAVA_OLD_DIR = RUNTIME_PATH / f"temurin-{JAVA_LTS_VERSION}-old"
JAVA_EXE_PATH = JAVA_DIR / JAVA_EXE_SUBPATH
JAVA_HOME = JAVA_EXE_PATH.parent.parent

# Helpers
def check_launcher_signature(path: Path) -> None:
    """Raises RuntimeError unless a Windows launcher is signed by Mojang."""
    powershell = Path(os.environ["SYSTEMROOT"], "System32", "WindowsPowerShell", "v1.0", "powershell.exe")
    command = (
        "$signature = Get-AuthenticodeSignature -LiteralPath $env:LAUNCHER_FILE; "
        "if ($signature.Status -ne 'Valid' -or $signature.SignerCertificate.GetNameInfo('SimpleName', $false) "
        "-notin 'Mojang AB', 'Microsoft Corporation') { exit 1 }"
    )
    # Modules of a newer PowerShell this was started from do not work in Windows PowerShell
    env = {name: value for name, value in os.environ.items() if name.upper() != "PSMODULEPATH"}
    env["LAUNCHER_FILE"] = str(path)
    if subprocess.run([str(powershell), "-NoProfile", "-Command", command], env=env, check=False).returncode != 0:
        raise RuntimeError("The file is not signed by Mojang, so it was deleted.")


def check_java_checksum(path: Path) -> None:
    """Raises RuntimeError unless Adoptium publishes the checksum of a downloaded Java."""
    response = requests.get(JAVA_CHECKSUM_URL, timeout=30)
    response.raise_for_status()
    checksum = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            checksum.update(chunk)
    if f'"{checksum.hexdigest()}"' not in response.text:
        raise RuntimeError("The file does not match Adoptium's checksum, so it was deleted.")


def download_file(url: str, destination: Path, verify=None) -> bool:
    """Streams a download to a temporary file, verifies it, then moves it into place."""
    if requests is None:
        print("ERROR: Downloading requires the 'requests' package. Install it with: pip install requests")
        return False

    filename = destination.name
    temporary_path = destination.with_name(f"{destination.name}.part")
    print(f"Downloading {filename}...")
    try:
        with requests.get(url, stream=True, timeout=30) as r:
            r.raise_for_status()
            if not r.url.startswith("https://"):
                raise RuntimeError("The download was redirected to an address without HTTPS.")
            with open(temporary_path, 'wb') as f:
                for chunk in r.iter_content(chunk_size=1024 * 1024):
                    if chunk:
                        f.write(chunk)
        if temporary_path.stat().st_size == 0:
            print(f"ERROR: Failed to download {filename}. The server returned an empty file.")
            return False
        if verify:
            verify(temporary_path)
        os.replace(temporary_path, destination)
        return True
    except (requests.exceptions.RequestException, OSError, RuntimeError) as e:
        print(f"ERROR: Failed to download {filename}. Error: {e}")
        return False
    finally:
        temporary_path.unlink(missing_ok=True)


def is_within(root: Path, name: str) -> bool:
    """Whether an archive member stays inside the folder it is extracted to."""
    try:
        return os.path.commonpath((str(root), str((root / name).resolve()))) == str(root)
    except ValueError:  # another drive
        return False


def safe_extract_zip(archive_path: Path, destination: Path) -> None:
    root = destination.resolve()
    with zipfile.ZipFile(archive_path, 'r') as archive:
        for name in archive.namelist():
            if not is_within(root, name):
                raise RuntimeError(f"Unsafe ZIP member path: {name}")
        archive.extractall(destination)


def safe_extract_tar(archive_path: Path, destination: Path) -> None:
    with tarfile.open(archive_path, 'r:gz') as archive:
        if hasattr(tarfile, "data_filter"):
            archive.extractall(destination, filter="data")
            return

        # Older Python versions: each member is checked against the links already extracted
        root = destination.resolve()
        for member in archive:
            target = os.path.join(os.path.dirname(member.name), member.linkname) if member.issym() else member.linkname
            if not is_within(root, member.name) or not is_within(root, target):
                raise RuntimeError(f"Unsafe TAR member: {member.name}")
            archive.extract(member, destination)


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
            staged_app = Path(temporary_dir) / LAUNCHER_PATH.name
            subprocess.run(["ditto", str(apps[0]), str(staged_app)], check=True)
            subprocess.run(["hdiutil", "detach", str(mount_path)], check=True)
            mounted = False
            staged_app.replace(LAUNCHER_PATH)
    finally:
        if mounted:
            subprocess.run(["hdiutil", "detach", str(mount_path)], check=True)
        mount_path.rmdir()


def install_linux_launcher(archive_path: Path) -> None:
    with tempfile.TemporaryDirectory(prefix=".launcher-", dir=BIN_DIR) as temporary_dir:
        extract_path = Path(temporary_dir)
        safe_extract_tar(archive_path, extract_path)
        executable = extract_path / "minecraft-launcher" / "minecraft-launcher"
        if not executable.is_file():
            raise RuntimeError("The launcher executable was not found in the archive.")
        executable.chmod(0o755)
        LAUNCHER_PATH.parent.mkdir(parents=True, exist_ok=True)
        executable.replace(LAUNCHER_PATH)


# Download and install launcher
def check_and_install_launcher():
    """Checks for, downloads, and prepares the Minecraft Launcher."""
    print("\n## 🚀 Checking for Minecraft Launcher...")

    RUNTIME_PATH.mkdir(parents=True, exist_ok=True)  # inside BIN_DIR
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    if LAUNCHER_PATH.exists():
        print("Minecraft Launcher found. Skipping download.")
        return

    print("Launcher not found. Attempting to install...")
    verify = check_launcher_signature if SYSTEM == "Windows" else None
    if not download_file(LAUNCHER_URL, LAUNCHER_DOWNLOAD_FILE, verify):
        sys.exit(1)

    if SYSTEM != "Windows":  # there, the download is the launcher itself
        try:
            if SYSTEM == "Darwin":
                print("Copying macOS launcher from disk image...")
                install_macos_launcher(LAUNCHER_DOWNLOAD_FILE)
            else:
                print("Extracting Linux launcher...")
                install_linux_launcher(LAUNCHER_DOWNLOAD_FILE)
        except (OSError, RuntimeError, tarfile.TarError, subprocess.SubprocessError) as e:
            print(f"ERROR: Failed to install Minecraft Launcher: {e}")
            sys.exit(1)
        finally:
            LAUNCHER_DOWNLOAD_FILE.unlink(missing_ok=True)

    if not LAUNCHER_PATH.exists():
        print("ERROR: Failed to verify Minecraft Launcher installation. Exiting.")
        sys.exit(1)

# Download and install Java runtime
def java_is_outdated() -> bool:
    """Whether Adoptium has a newer patch than the installed Java Runtime."""
    if requests is None:
        print("ERROR: Updating requires the 'requests' package. Install it with: pip install requests")
        sys.exit(1)
    try:
        # Adoptium redirects to a file named after the version, such as ..._hotspot_25.0.1_8.zip
        response = requests.get(JAVA_URL, allow_redirects=False, timeout=30)
        response.raise_for_status()
        latest = response.headers["Location"]
    except (requests.exceptions.RequestException, KeyError) as e:
        print(f"ERROR: Could not check for a newer Java. The installed one was kept. Error: {e}")
        sys.exit(1)

    release = JAVA_HOME / "release"
    text = release.read_text(encoding="utf-8") if release.is_file() else ""
    installed = re.search(r'^IMPLEMENTOR_VERSION="Temurin-(.+)"', text, re.MULTILINE)
    return installed is None or f"_{installed.group(1).replace('+', '_')}." not in latest


def replace_java(new_java: Path) -> None:
    """Moves a new Java Runtime into place, putting the installed one back if that fails."""
    # Renaming fails as a whole while Java is in use, so the installed one is never left half deleted
    if JAVA_DIR.exists():
        if JAVA_OLD_DIR.exists():
            shutil.rmtree(JAVA_OLD_DIR)
        JAVA_DIR.replace(JAVA_OLD_DIR)
    try:
        new_java.replace(JAVA_DIR)
    except OSError:
        if JAVA_OLD_DIR.exists():
            JAVA_OLD_DIR.replace(JAVA_DIR)
        raise
    shutil.rmtree(JAVA_OLD_DIR, ignore_errors=True)


def check_and_install_java(update: bool = False):
    """Checks for, downloads, and extracts the platform-specific Java Runtime."""
    print("\n## ☕ Checking for Java Runtime...")
    if not JAVA_EXE_PATH.exists():
        print("Java runtime not found. Downloading and extracting...")
    elif not update:
        print("Java runtime found. Skipping download.")
        return
    elif java_is_outdated():
        print("A newer Java is available. Downloading and extracting...")
    else:
        print("Java is up to date.")
        return

    if not download_file(JAVA_URL, JAVA_ARCHIVE_PATH, check_java_checksum):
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

        extracted_java = extracted_root / JAVA_EXE_SUBPATH
        if not extracted_java.is_file():
            raise RuntimeError(f"Java executable not found in extracted archive: {extracted_java}")

        replace_java(extracted_root)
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

    launcher_args = ["open", "-a", str(LAUNCHER_PATH), "--args"] if SYSTEM == "Darwin" else [str(LAUNCHER_PATH)]
    launcher_args += ["--workDir", str(DATA_DIR), "--lockDir", str(DATA_DIR / ".minecraft")]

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
    parser = argparse.ArgumentParser(description="Set up and launch Minecraft portably.")
    parser.add_argument("--update", action="store_true",
                        help="replace the Java runtime when Adoptium has a newer patch")
    arguments = parser.parse_args()
    check_and_install_launcher()
    check_and_install_java(arguments.update)
    start_minecraft()
    print("\n✅ Script finished. Minecraft should be launching.")
    sys.exit(0)
