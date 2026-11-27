#!/bin/bash

# Synopsis:
#   Set up and launch Minecraft portably on Linux.
# Description:
#   Download the Minecraft Launcher and Adoptium JDK when missing, and store
#   launcher and game data beneath the script directory.
# Notes:
#   The Adoptium endpoint selects the latest patch for the configured LTS release.

# Fail on command and pipeline errors.
set -eo pipefail

# Configuration
JAVA_LTS_VERSION="25"
# Resolve paths relative to this script.
ROOT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
JAVA_HOME="${ROOT_DIR}/bin/runtime/temurin-${JAVA_LTS_VERSION}"
JAVA_EXTRACT_PATH="${ROOT_DIR}/bin/runtime/temurin-${JAVA_LTS_VERSION}-extract"
DATA_DIR="${ROOT_DIR}/data"
LAUNCHER_DIR="${ROOT_DIR}/bin/minecraft-launcher"
LAUNCHER_PATH="${LAUNCHER_DIR}/minecraft-launcher"
LAUNCHER_URL="https://launcher.mojang.com/download/Minecraft.tar.gz"

# Adoptium returns the latest patch for the configured LTS feature release.
JAVA_URL_BASE="https://api.adoptium.net/v3/binary/latest/${JAVA_LTS_VERSION}/ga/linux/x64/jdk/hotspot/normal/eclipse?project=jdk"
JAVA_HOME_BIN="${JAVA_HOME}/bin/java"

# Helpers

create_dirs() {
    echo "Ensuring necessary directories exist..."
    mkdir -p "${ROOT_DIR}/bin/runtime" "${ROOT_DIR}/cache" "${DATA_DIR}"
}

download_and_extract_java() {
    echo "Java Runtime not found. Downloading the latest Adoptium LTS (Java ${JAVA_LTS_VERSION})..."

    rm -rf "${JAVA_EXTRACT_PATH}"
    mkdir -p "${JAVA_EXTRACT_PATH}"
    if ! curl -fsSL "${JAVA_URL_BASE}" | tar -xz -C "${JAVA_EXTRACT_PATH}" --strip-components=1; then
        rm -rf "${JAVA_EXTRACT_PATH}"
        echo "ERROR: Failed to download and extract Java. Check network connection and URL."
        exit 1
    fi
    if [ ! -f "${JAVA_EXTRACT_PATH}/bin/java" ]; then
        rm -rf "${JAVA_EXTRACT_PATH}"
        echo "ERROR: Java extraction completed, but java was not found."
        exit 1
    fi
    rm -rf "${JAVA_HOME}"
    mv "${JAVA_EXTRACT_PATH}" "${JAVA_HOME}"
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
        if ! curl -fsSL "${LAUNCHER_URL}" | tar -xz -C "${extract_path}" minecraft-launcher/minecraft-launcher; then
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
        download_and_extract_java
    else
        echo "Java Runtime found."
    fi
    
    echo "Starting Minecraft Launcher in portable mode (WorkDir: ${DATA_DIR})..."
    
    export JAVA_HOME="${JAVA_HOME}"
    export PATH="${JAVA_HOME}/bin:${PATH}"
    
    "${LAUNCHER_PATH}" "--workDir" "${DATA_DIR}" &
    
    echo "Script finished. Check your desktop for the Minecraft Launcher window."
}

# Main

create_dirs
check_and_start
