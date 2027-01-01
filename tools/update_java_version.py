"""
Synopsis:
    Move the launchers and docs to the Java version the latest Minecraft release needs.
Description:
    Mojang lists the Java version of every Minecraft release. When the latest one needs
    a newer Java than the launchers download, and Adoptium offers it for every platform,
    the version is replaced in the files below. It never moves to an older Java.
Notes:
    Run with --check to report without changing files. In GitHub Actions the result is
    also written to GITHUB_OUTPUT for .github/workflows/java_version.yml.
"""

import argparse
import json
import os
import re
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MANIFEST_URL = "https://piston-meta.mojang.com/mc/game/version_manifest_v2.json"
ADOPTIUM_URL = "https://api.adoptium.net/v3"
PLATFORMS = ("windows", "linux", "mac")

# The setting in each launcher; group 2 is the version
SETTINGS = {
    "start_minecraft.ps1": r'(?m)^(\$JavaVersion = ")(\d+)(?=")',
    "start_minecraft.bat": r'(?m)^(set "java_lts=)(\d+)(?=")',
    "start_minecraft.py": r'(?m)^(JAVA_LTS_VERSION = ")(\d+)(?=")',
    "start_minecraft.sh": r'(?m)^(JAVA_LTS_VERSION=")(\d+)(?=")',
}
DOCS = ("README.md", "docs/INSTALLATION_GUIDE.md")
# The ways the docs write the version, followed by the version itself
DOC_PREFIX = r'(Java |JDK |temurin-|\$JavaVersion = "|JAVA_LTS_VERSION = ")'


def fetch_json(url: str):
    if not url.startswith("https://"):  # some addresses come from Mojang's answer
        raise RuntimeError(f"Not an HTTPS address: {url}")
    request = urllib.request.Request(url, headers={"User-Agent": "MinecraftPortableJavaCheck/1.0"})
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)


def required_java() -> tuple:
    """The latest Minecraft release and the Java version it needs."""
    manifest = fetch_json(MANIFEST_URL)
    release = manifest["latest"]["release"]
    if not re.fullmatch(r"[\w. -]+", release):  # it is written to the workflow's outputs and pull request
        raise RuntimeError(f"Unexpected Minecraft version: {release!r}")
    url = next(version["url"] for version in manifest["versions"] if version["id"] == release)
    return release, int(fetch_json(url)["javaVersion"]["majorVersion"])


def missing_platforms(java: int) -> list:
    """The platforms Adoptium has no JDK for yet."""
    query = "architecture=x64&image_type=jdk"
    releases = fetch_json(f"{ADOPTIUM_URL}/info/available_releases")["available_releases"]
    if java not in releases:
        return list(PLATFORMS)
    return [name for name in PLATFORMS
            if not fetch_json(f"{ADOPTIUM_URL}/assets/latest/{java}/hotspot?os={name}&{query}")]


def current_java(root: Path) -> int:
    """The version the launchers download; they must all agree."""
    found = {}
    for name, pattern in SETTINGS.items():
        match = re.search(pattern, (root / name).read_text(encoding="utf-8"))
        if not match:
            raise RuntimeError(f"No Java version setting found in {name}")
        found[name] = int(match.group(2))
    if len(set(found.values())) != 1:
        raise RuntimeError(f"The launchers use different Java versions: {found}")
    return found.popitem()[1]


def replace_version(root: Path, old: int, new: int) -> list:
    """Replaces the version in the launchers and docs, and returns the changed files."""
    patterns = dict(SETTINGS)
    patterns.update({name: rf"{DOC_PREFIX}({old})\b" for name in DOCS})
    changed = []
    for name, pattern in patterns.items():
        path = root / name
        before = path.read_bytes().decode("utf-8")  # bytes, so line endings stay as they are
        after = re.sub(pattern, rf"\g<1>{new}", before)
        if after != before:
            path.write_bytes(after.encode("utf-8"))
            changed.append(name)
    return changed


def write_outputs(**values) -> None:
    output = os.environ.get("GITHUB_OUTPUT")
    if output:
        with open(output, "a", encoding="utf-8") as file:
            file.writelines(f"{key}={value}\n" for key, value in values.items())


def main(argv=None, root: Path = ROOT) -> int:
    parser = argparse.ArgumentParser(description="Match the launchers' Java to the latest Minecraft release.")
    parser.add_argument("--check", action="store_true", help="report without changing files")
    args = parser.parse_args(argv)

    old = current_java(root)
    minecraft, new = required_java()
    print(f"Minecraft {minecraft} needs Java {new}; the launchers download Java {old}.")
    if new <= old:
        print("Nothing to update.")
        return 0

    missing = missing_platforms(new)
    if missing:
        print(f"::warning::Adoptium has no Java {new} for {', '.join(missing)} yet, so nothing was changed.")
        return 0
    if args.check:
        print(f"Java {new} is available. Run without --check to update the files.")
        return 0

    changed = replace_version(root, old, new)
    print(f"Updated to Java {new}: {', '.join(changed)}")
    write_outputs(old=old, new=new, minecraft=minecraft, files=json.dumps(changed))
    return 0


if __name__ == "__main__":
    sys.exit(main())
