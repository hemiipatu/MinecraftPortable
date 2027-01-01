#!/bin/bash

# Synopsis:
#   Set up and launch Minecraft portably on Linux.
# Description:
#   Download the Minecraft Launcher and Adoptium JDK when missing, and store
#   launcher and game data beneath the script directory.
# Options:
#   --update  Replace the Java runtime when Adoptium has a newer patch.
# Notes:
#   The Adoptium endpoint selects the latest patch for the configured LTS release.

# Fail on command and pipeline errors.
set -eo pipefail

# Configuration
JAVA_LTS_VERSION="25"
# Resolve paths relative to this script.
ROOT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
JAVA_HOME="${ROOT_DIR}/bin/runtime/temurin-${JAVA_LTS_VERSION}"
JAVA_OLD="${JAVA_HOME}-old"
JAVA_EXTRACT_PATH="${ROOT_DIR}/bin/runtime/temurin-${JAVA_LTS_VERSION}-extract"
DATA_DIR="${ROOT_DIR}/data"
LAUNCHER_DIR="${ROOT_DIR}/bin/minecraft-launcher"
LAUNCHER_PATH="${LAUNCHER_DIR}/minecraft-launcher"
LAUNCHER_URL="https://launcher.mojang.com/download/Minecraft.tar.gz"

# Adoptium returns the latest patch for the configured LTS feature release.
JAVA_URL="https://api.adoptium.net/v3/binary/latest/${JAVA_LTS_VERSION}/ga/linux/x64/jdk/hotspot/normal/eclipse?project=jdk"
JAVA_CHECKSUM_URL="https://api.adoptium.net/v3/assets/latest/${JAVA_LTS_VERSION}/hotspot?os=linux&architecture=x64&image_type=jdk&vendor=eclipse"
JAVA_ARCHIVE="${ROOT_DIR}/bin/runtime/temurin-${JAVA_LTS_VERSION}.tar.gz"
JAVA_HOME_BIN="${JAVA_HOME}/bin/java"

# Helpers

download() {
    # Gives up on a stalled download instead of waiting forever
    curl -fsS --proto '=https' --connect-timeout 30 --speed-limit 1000 --speed-time 60 --retry 3 "$@"
}

create_dirs() {
    echo "Ensuring necessary directories exist..."
    mkdir -p "${ROOT_DIR}/bin/runtime" "${DATA_DIR}"
}

# Adoptium redirects to a file named after the version, such as ..._hotspot_25.0.1_8.tar.gz
java_is_outdated() {
    local latest installed=""
    if ! latest="$(download -o /dev/null -w '%{redirect_url}' "${JAVA_URL}")" || [ -z "${latest}" ]; then
        echo "ERROR: Could not check for a newer Java. The installed one was kept."
        exit 1
    fi
    if [ -f "${JAVA_HOME}/release" ]; then
        installed="$(sed -n 's/^IMPLEMENTOR_VERSION="Temurin-\(.*\)".*/\1/p' "${JAVA_HOME}/release")"
    fi
    [ -z "${installed}" ] || [[ "${latest}" != *"_${installed/+/_}."* ]]
}

# Whether Adoptium publishes the checksum of the downloaded Java
java_matches_checksum() {
    local published checksum
    published="$(download "${JAVA_CHECKSUM_URL}")" || return 1
    checksum="$(sha256sum < "${JAVA_ARCHIVE}")" || return 1
    [[ "${published}" == *"\"${checksum%% *}\""* ]]
}

download_and_extract_java() {
    echo "Downloading the latest Adoptium LTS (Java ${JAVA_LTS_VERSION})..."

    rm -rf "${JAVA_EXTRACT_PATH}"
    mkdir -p "${JAVA_EXTRACT_PATH}"
    if ! download -L "${JAVA_URL}" -o "${JAVA_ARCHIVE}"; then
        rm -rf "${JAVA_EXTRACT_PATH}" "${JAVA_ARCHIVE}"
        echo "ERROR: Failed to download Java. Check network connection and URL."
        exit 1
    fi
    if ! java_matches_checksum; then
        rm -rf "${JAVA_EXTRACT_PATH}" "${JAVA_ARCHIVE}"
        echo "ERROR: The downloaded Java does not match Adoptium's checksum, or it could not be checked."
        exit 1
    fi
    if ! tar -xzf "${JAVA_ARCHIVE}" -C "${JAVA_EXTRACT_PATH}" --strip-components=1; then
        rm -rf "${JAVA_EXTRACT_PATH}" "${JAVA_ARCHIVE}"
        echo "ERROR: Failed to extract Java."
        exit 1
    fi
    rm -f "${JAVA_ARCHIVE}"
    if [ ! -f "${JAVA_EXTRACT_PATH}/bin/java" ]; then
        rm -rf "${JAVA_EXTRACT_PATH}"
        echo "ERROR: Java extraction completed, but java was not found."
        exit 1
    fi
    if [ -d "${JAVA_HOME}" ]; then
        rm -rf "${JAVA_OLD}"
        mv "${JAVA_HOME}" "${JAVA_OLD}"
    fi
    if ! mv "${JAVA_EXTRACT_PATH}" "${JAVA_HOME}"; then
        if [ -d "${JAVA_OLD}" ]; then
            mv "${JAVA_OLD}" "${JAVA_HOME}"
        fi
        echo "ERROR: Failed to install Java."
        exit 1
    fi
    rm -rf "${JAVA_OLD}"
    echo "Java Runtime extracted to ${JAVA_HOME}."
}

check_and_start() {
    if [ -f "${LAUNCHER_DIR}" ]; then
        LAUNCHER_PATH="${LAUNCHER_DIR}"
    fi
    if [ ! -f "${LAUNCHER_PATH}" ]; then
        echo "Minecraft Launcher not found. Downloading..."
        local extract_path
        extract_path="$(mktemp -d "${ROOT_DIR}/bin/.launcher-XXXXXX")"
        # Saved first, because a retry would repeat data already sent to tar
        if ! download -L "${LAUNCHER_URL}" -o "${extract_path}/launcher.tar.gz" ||
            ! tar -xzf "${extract_path}/launcher.tar.gz" -C "${extract_path}" minecraft-launcher/minecraft-launcher; then
            rm -rf "${extract_path}"
            echo "ERROR: Failed to download or extract Minecraft Launcher."
            return 1
        fi
        if [ ! -f "${extract_path}/minecraft-launcher/minecraft-launcher" ]; then
            rm -rf "${extract_path}"
            echo "ERROR: Minecraft Launcher executable was not found in the archive."
            return 1
        fi
        chmod +x "${extract_path}/minecraft-launcher/minecraft-launcher"
        mkdir -p "${LAUNCHER_DIR}"
        mv "${extract_path}/minecraft-launcher/minecraft-launcher" "${LAUNCHER_PATH}"
        rm -rf "${extract_path}"
    fi

    if [ ! -f "${JAVA_HOME_BIN}" ]; then
        echo "Java Runtime not found."
        download_and_extract_java
    elif [ -n "${UPDATE_JAVA}" ]; then
        if java_is_outdated; then
            echo "A newer Java is available."
            download_and_extract_java
        else
            echo "Java is up to date."
        fi
    else
        echo "Java Runtime found."
    fi
    
    echo "Starting Minecraft Launcher in portable mode (WorkDir: ${DATA_DIR})..."
    
    export JAVA_HOME
    export PATH="${JAVA_HOME}/bin:${PATH}"
    
    "${LAUNCHER_PATH}" --workDir "${DATA_DIR}" &
    
    echo "Script finished. Check your desktop for the Minecraft Launcher window."
}

# Main

UPDATE_JAVA=""
case "${1:-}" in
    "") ;;
    --update) UPDATE_JAVA=1 ;;
    *) echo "Usage: $0 [--update]"; exit 1 ;;
esac

create_dirs
check_and_start
