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
LAUNCHER_EXTRACT_PATH="${ROOT_DIR}/bin/.launcher-extract"

# Helpers

fail() {
    echo "ERROR: $1"
    exit 1
}

# Removes unfinished files however the script ends
trap 'rm -rf "${JAVA_ARCHIVE}" "${JAVA_EXTRACT_PATH}" "${LAUNCHER_EXTRACT_PATH}"' EXIT

download() {
    # Gives up on a stalled download instead of waiting forever
    curl -fsS --proto '=https' --connect-timeout 30 --speed-limit 1000 --speed-time 60 --retry 3 "$@"
}

# Adoptium redirects to a file named after the version, such as ..._hotspot_25.0.1_8.tar.gz
java_is_outdated() {
    local latest installed=""
    if ! latest="$(download -o /dev/null -w '%{redirect_url}' "${JAVA_URL}")" || [ -z "${latest}" ]; then
        fail "Could not check for a newer Java. The installed one was kept."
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
    mkdir "${JAVA_EXTRACT_PATH}"
    download -L "${JAVA_URL}" -o "${JAVA_ARCHIVE}" || fail "Failed to download Java. Check network connection and URL."
    java_matches_checksum || fail "The downloaded Java does not match Adoptium's checksum, or it could not be checked."
    tar -xzf "${JAVA_ARCHIVE}" -C "${JAVA_EXTRACT_PATH}" --strip-components=1 || fail "Failed to extract Java."
    [ -f "${JAVA_EXTRACT_PATH}/bin/java" ] || fail "Java extraction completed, but java was not found."
    if [ -d "${JAVA_HOME}" ]; then
        rm -rf "${JAVA_OLD}"
        mv "${JAVA_HOME}" "${JAVA_OLD}"
    fi
    if ! mv "${JAVA_EXTRACT_PATH}" "${JAVA_HOME}"; then
        if [ -d "${JAVA_OLD}" ]; then
            mv "${JAVA_OLD}" "${JAVA_HOME}"
        fi
        fail "Failed to install Java."
    fi
    rm -rf "${JAVA_OLD}"
    echo "Java Runtime extracted to ${JAVA_HOME}."
}

download_and_extract_launcher() {
    local archive="${LAUNCHER_EXTRACT_PATH}/launcher.tar.gz" executable="minecraft-launcher/minecraft-launcher"
    rm -rf "${LAUNCHER_EXTRACT_PATH}"
    mkdir "${LAUNCHER_EXTRACT_PATH}"
    # Saved first, because a retry would repeat data already sent to tar
    if ! download -L "${LAUNCHER_URL}" -o "${archive}" ||
        ! tar -xzf "${archive}" -C "${LAUNCHER_EXTRACT_PATH}" "${executable}"; then
        fail "Failed to download or extract Minecraft Launcher."
    fi
    chmod +x "${LAUNCHER_EXTRACT_PATH}/${executable}"
    mkdir -p "${LAUNCHER_DIR}"
    mv "${LAUNCHER_EXTRACT_PATH}/${executable}" "${LAUNCHER_PATH}"
}

check_and_start() {
    mkdir -p "${ROOT_DIR}/bin/runtime" "${DATA_DIR}"
    if [ -f "${LAUNCHER_DIR}" ]; then
        LAUNCHER_PATH="${LAUNCHER_DIR}"
    fi
    if [ ! -f "${LAUNCHER_PATH}" ]; then
        echo "Minecraft Launcher not found. Downloading..."
        download_and_extract_launcher
    fi

    if [ ! -f "${JAVA_HOME}/bin/java" ]; then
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

check_and_start
