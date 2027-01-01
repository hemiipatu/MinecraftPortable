<#
.SYNOPSIS
    Sets up and launches Minecraft in a portable manner.
.DESCRIPTION
    Downloads the Minecraft Launcher and Adoptium JDK, and stores launcher and game data
    beneath the script directory.
.PARAMETER Update
    Replaces the Java runtime when Adoptium has a newer patch, then starts the launcher.
.NOTES
    The Adoptium endpoint selects the latest patch for the configured LTS feature release.
#>
[CmdletBinding()]
param(
    [switch]$Update
)

$ErrorActionPreference = "Stop"

# Configuration

# Select the LTS feature release; Adoptium returns its latest patch.
$JavaVersion = "25"
$LauncherUrl = "https://launcher.mojang.com/download/Minecraft.exe"
$JavaApiUrl = "https://api.adoptium.net/v3/binary/latest/$($JavaVersion)/ga/windows/x64/jdk/hotspot/normal/eclipse?project=jdk"
$JavaChecksumUrl = "https://api.adoptium.net/v3/assets/latest/$($JavaVersion)/hotspot?os=windows&architecture=x64&image_type=jdk&vendor=eclipse"
$CurlOptions = "--fail", "--silent", "--show-error", "--proto", "=https"
# Gives up on a stalled download instead of waiting forever
$CurlOptions += "--connect-timeout", "30", "--speed-limit", "1000", "--speed-time", "60", "--retry", "3"

# Paths
$curlPath = Join-Path $env:SystemRoot "System32\curl.exe"
$tarPath = Join-Path $env:SystemRoot "System32\tar.exe"
$locationroot = $PSScriptRoot
$bindir = Join-Path $locationroot "bin"
$runtimepath = Join-Path $bindir "runtime"
$datadir = Join-Path $locationroot "data"
$launcherpath = Join-Path $bindir "MinecraftLauncher.exe"
$javaHome = Join-Path $runtimepath "temurin-$JavaVersion"
$oldJavaHome = "$javaHome-old"
$javaExePath = Join-Path $javaHome "bin\java.exe"
$javaExtractPath = "$javaHome-extract"
$javaZipPath = Join-Path $runtimepath "temurin-$JavaVersion.zip"

# Helpers

function Save-Download {
    param([string]$Uri, [string]$OutputFile, [string]$Description, [scriptblock]$Verify)
    Write-Host "Downloading $Description..." -ForegroundColor Yellow
    # Renamed once complete, so an interrupted download is never taken for an installed file
    $partialFile = "$OutputFile.part"
    try {
        & $curlPath @CurlOptions --location --output $partialFile $Uri
        if ($LASTEXITCODE -ne 0) {
            throw "Failed to download $Description. curl.exe exited with code $LASTEXITCODE."
        }
        & $Verify $partialFile
        Move-Item -LiteralPath $partialFile -Destination $OutputFile -Force
    }
    finally {
        Remove-Item -LiteralPath $partialFile -Force -ErrorAction SilentlyContinue
    }
}

function Assert-LauncherSignature {
    param([string]$Path)
    $signature = Get-AuthenticodeSignature -LiteralPath $Path
    if ($signature.Status -ne 'Valid' -or $signature.SignerCertificate.GetNameInfo('SimpleName', $false) -notin 'Mojang AB', 'Microsoft Corporation') {
        throw "The downloaded launcher is not signed by Mojang, so it was deleted."
    }
}

function Assert-JavaChecksum {
    param([string]$Path)
    $published = (& $curlPath @CurlOptions $JavaChecksumUrl) -join "`n"
    if ($LASTEXITCODE -ne 0) {
        throw "Could not get Java's checksum from Adoptium."
    }
    $checksum = (Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash.ToLowerInvariant()
    if (-not $published.Contains("`"$checksum`"")) {
        throw "The downloaded Java does not match Adoptium's checksum, so it was deleted."
    }
}

function Test-JavaOutdated {
    # Adoptium redirects to a file named after the version, such as ..._hotspot_25.0.1_8.zip
    $latest = & $curlPath @CurlOptions --output NUL --write-out "%{redirect_url}" $JavaApiUrl
    if ($LASTEXITCODE -ne 0 -or -not $latest) {
        throw "Could not check for a newer Java. The installed one was kept."
    }
    $release = Join-Path $javaHome "release"
    if (-not (Test-Path -LiteralPath $release)) { return $true }
    $installed = Select-String -LiteralPath $release -Pattern '^IMPLEMENTOR_VERSION="Temurin-(.+)"'
    if (-not $installed) { return $true }
    $version = $installed.Matches[0].Groups[1].Value.Replace("+", "_")
    return -not $latest.Contains("_$version.")
}

function Install-Java {
    try {
        Save-Download $JavaApiUrl $javaZipPath "Java Runtime" ${function:Assert-JavaChecksum}

        Write-Host "Unzipping Java..." -ForegroundColor Yellow
        Remove-Item -LiteralPath $javaExtractPath -Recurse -Force -ErrorAction SilentlyContinue
        New-Item -ItemType Directory -Path $javaExtractPath | Out-Null
        & $tarPath -xf $javaZipPath -C $javaExtractPath --strip-components 1
        if ($LASTEXITCODE -ne 0 -or -not (Test-Path -LiteralPath (Join-Path $javaExtractPath "bin\java.exe"))) {
            throw "Failed to extract Java Runtime."
        }

        # Directory.Move renames, so it fails as a whole while Java is in use; Move-Item would move part of it
        if (Test-Path -LiteralPath $javaHome) {
            Remove-Item -LiteralPath $oldJavaHome -Recurse -Force -ErrorAction SilentlyContinue
            try {
                [System.IO.Directory]::Move($javaHome, $oldJavaHome)
            }
            catch {
                throw "The installed Java is in use. Close Minecraft and try again."
            }
        }
        try {
            [System.IO.Directory]::Move($javaExtractPath, $javaHome)
        }
        catch {
            if (Test-Path -LiteralPath $oldJavaHome) { [System.IO.Directory]::Move($oldJavaHome, $javaHome) }
            throw
        }
        Write-Host "Java installed." -ForegroundColor Green
    }
    finally {
        # The old Java is still needed if the new one is not in place
        $leftovers = @($javaZipPath, $javaExtractPath)
        if (Test-Path -LiteralPath $javaExePath) { $leftovers += $oldJavaHome }
        Remove-Item -LiteralPath $leftovers -Recurse -Force -ErrorAction SilentlyContinue
    }
}

# Main

try {
    New-Item -ItemType Directory -Path $runtimepath, $datadir -Force | Out-Null

    Write-Host "Checking for Minecraft Launcher..." -ForegroundColor Cyan
    if (Test-Path -LiteralPath $launcherpath) {
        Write-Host "Minecraft Launcher found." -ForegroundColor Green
    } else {
        Save-Download $LauncherUrl $launcherpath "Minecraft Launcher" ${function:Assert-LauncherSignature}
    }

    Write-Host "`nChecking for Java runtime..." -ForegroundColor Cyan
    if (-not (Test-Path -LiteralPath $javaExePath)) {
        Install-Java
    } elseif (-not $Update) {
        Write-Host "Java runtime found." -ForegroundColor Green
    } elseif (Test-JavaOutdated) {
        Write-Host "A newer Java is available." -ForegroundColor Yellow
        Install-Java
    } else {
        Write-Host "Java is up to date." -ForegroundColor Green
    }

    Write-Host "`nStarting Minecraft Launcher..." -ForegroundColor Green
    $env:JAVA_HOME = $javaHome
    $env:PATH = "$(Join-Path $javaHome 'bin');$env:PATH"
    $arguments = "--workDir", "`"$datadir`"", "--lockDir", "`"$datadir\.minecraft`""
    Start-Process -FilePath $launcherpath -ArgumentList $arguments -NoNewWindow
}
catch {
    Write-Host "ERROR: $($_.Exception.Message)" -ForegroundColor Red
    exit 1
}
