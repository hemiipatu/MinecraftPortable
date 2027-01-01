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
$locationroot = $PSScriptRoot
$bindir = Join-Path $locationroot "bin"
$runtimepath = Join-Path $bindir "runtime"
$datadir = Join-Path $locationroot "data"
$launcherpath = Join-Path $bindir "MinecraftLauncher.exe"
$javaHome = Join-Path $runtimepath "temurin-$JavaVersion"
$oldJavaHome = "$javaHome-old"
$javaExePath = Join-Path $javaHome "bin\java.exe"
$javaZipPath = Join-Path $runtimepath "temurin-$JavaVersion.zip"

# Helpers

function New-Directory {
    param(
        [Parameter(Mandatory=$true)][string]$Path
    )
    if (-not (Test-Path -LiteralPath $Path)) {
        Write-Verbose "Creating directory: $Path"
        New-Item -ItemType Directory -Path $Path -Force | Out-Null
    }
}

function Save-Download {
    param(
        [Parameter(Mandatory=$true)][string]$Uri,
        [Parameter(Mandatory=$true)][string]$OutputFile,
        [string]$Description = "File",
        [Parameter(Mandatory=$true)][scriptblock]$Verify
    )
    Write-Host "Downloading $($Description)..." -ForegroundColor Yellow
    # Renamed once complete, so an interrupted download is never taken for an installed file
    $partialFile = "$OutputFile.part"
    try {
        $curlPath = Join-Path $env:SystemRoot "System32\curl.exe"
        if (-not (Test-Path -LiteralPath $curlPath -PathType Leaf)) {
            throw "curl.exe was not found at $curlPath."
        }

        & $curlPath @CurlOptions --location --output $partialFile $Uri
        if ($LASTEXITCODE -ne 0) {
            throw "curl.exe exited with code $LASTEXITCODE."
        }
        if (-not (Test-Path -LiteralPath $partialFile -PathType Leaf) -or (Get-Item -LiteralPath $partialFile).Length -eq 0) {
            throw "Download failed: File is missing or empty at $($partialFile)."
        }
        & $Verify $partialFile
        Move-Item -LiteralPath $partialFile -Destination $OutputFile -Force -ErrorAction Stop
        Write-Host "Download successful: $($Description)" -ForegroundColor Green
        return $true
    }
    catch {
        Remove-Item -LiteralPath $partialFile -Force -ErrorAction SilentlyContinue
        Write-Error "Failed to download $($Description). Details: $($_.Exception.Message)"
        return $false
    }
}

function Assert-LauncherSignature {
    param([string]$Path)
    $signature = Get-AuthenticodeSignature -LiteralPath $Path
    if ($signature.Status -ne 'Valid' -or $signature.SignerCertificate.GetNameInfo('SimpleName', $false) -notin 'Mojang AB', 'Microsoft Corporation') {
        throw "The file is not signed by Mojang, so it was deleted."
    }
}

function Assert-JavaChecksum {
    param([string]$Path)
    $curlPath = Join-Path $env:SystemRoot "System32\curl.exe"
    $published = (& $curlPath @CurlOptions $JavaChecksumUrl) -join "`n"
    if ($LASTEXITCODE -ne 0) {
        throw "Could not get the checksum from Adoptium."
    }
    $checksum = (Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash.ToLowerInvariant()
    if (-not $published.Contains("`"$checksum`"")) {
        throw "The file does not match Adoptium's checksum, so it was deleted."
    }
}

function Test-JavaOutdated {
    # Adoptium redirects to a file named after the version, such as ..._hotspot_25.0.1_8.zip
    $curlPath = Join-Path $env:SystemRoot "System32\curl.exe"
    $latest = & $curlPath @CurlOptions --output NUL --write-out "%{redirect_url}" $JavaApiUrl
    if ($LASTEXITCODE -ne 0 -or -not $latest) {
        throw "Could not check for a newer Java. The installed one was kept."
    }
    $release = Join-Path $javaHome "release"
    if (-not (Test-Path -LiteralPath $release -PathType Leaf)) { return $true }
    $installed = Select-String -LiteralPath $release -Pattern '^IMPLEMENTOR_VERSION="Temurin-(.+)"'
    if (-not $installed) { return $true }
    $version = $installed.Matches[0].Groups[1].Value.Replace("+", "_")
    return -not $latest.Contains("_$version.")
}

# Main

Write-Host "Setting up required directories..." -ForegroundColor Cyan
New-Directory -Path $bindir
New-Directory -Path $runtimepath
New-Directory -Path $datadir

# Download and install launcher.
Write-Host "`nChecking for Minecraft Launcher..." -ForegroundColor Cyan
if (-not (Test-Path -LiteralPath $launcherpath)) {
    if (-not (Save-Download -Uri $LauncherUrl -OutputFile $launcherpath -Description "Minecraft Launcher" -Verify ${function:Assert-LauncherSignature})) {
        Write-Host "Setup failed. Exiting." -ForegroundColor Red
        exit 1
    }
} else {
    Write-Host "Minecraft Launcher found." -ForegroundColor Green
}

# Download and install Java runtime.
Write-Host "`nChecking for Java runtime..." -ForegroundColor Cyan

$installJava = -not (Test-Path -LiteralPath $javaExePath -PathType Leaf)
if ($installJava) {
    Write-Host "Java runtime not found. Downloading and unzipping..." -ForegroundColor Yellow
} elseif ($Update) {
    try {
        $installJava = Test-JavaOutdated
    }
    catch {
        Write-Error $_.Exception.Message
        exit 1
    }
    if ($installJava) {
        Write-Host "A newer Java is available. Downloading and unzipping..." -ForegroundColor Yellow
    } else {
        Write-Host "Java is up to date." -ForegroundColor Green
    }
}

if ($installJava) {
    if (-not (Save-Download -Uri $JavaApiUrl -OutputFile $javaZipPath -Description "Java Runtime" -Verify ${function:Assert-JavaChecksum})) {
        Write-Host "Setup failed. Exiting." -ForegroundColor Red
        exit 1
    }

    Write-Host "Unzipping Java..." -ForegroundColor Yellow
    $extractPath = Join-Path $runtimepath "temurin-$JavaVersion-extract"
    try {
        Remove-Item -LiteralPath $extractPath -Recurse -Force -ErrorAction SilentlyContinue
        # Expand-Archive does not work in folders with square brackets in their name
        Add-Type -AssemblyName System.IO.Compression.FileSystem
        [System.IO.Compression.ZipFile]::ExtractToDirectory($javaZipPath, $extractPath)

        $extractedJavaExe = Get-ChildItem -LiteralPath $extractPath -Filter 'java.exe' -Recurse | Select-Object -First 1
        if (-not $extractedJavaExe) {
            throw "Failed to find java.exe in the downloaded archive."
        }
        $extractedJavaHome = $extractedJavaExe.Directory.Parent.FullName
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
            [System.IO.Directory]::Move($extractedJavaHome, $javaHome)
        }
        catch {
            if (Test-Path -LiteralPath $oldJavaHome) { [System.IO.Directory]::Move($oldJavaHome, $javaHome) }
            throw
        }
        Remove-Item -LiteralPath $oldJavaHome -Recurse -Force -ErrorAction SilentlyContinue
        Write-Host "Java extraction successful." -ForegroundColor Green

        Remove-Item -LiteralPath $javaZipPath -Force -ErrorAction SilentlyContinue
        Remove-Item -LiteralPath $extractPath -Recurse -Force -ErrorAction SilentlyContinue
    }
    catch {
        Remove-Item -LiteralPath $extractPath -Recurse -Force -ErrorAction SilentlyContinue
        Remove-Item -LiteralPath $javaZipPath -Force -ErrorAction SilentlyContinue
        Write-Error "Failed to extract Java Runtime. Details: $($_.Exception.Message)"
        exit 1
    }
}

if (Test-Path -LiteralPath $javaExePath -PathType Leaf) {
    Write-Host "Java runtime found." -ForegroundColor Green
} else {
    Write-Error "Java runtime was not found at $javaExePath."
    exit 1
}

# Launch Minecraft.
Write-Host "`nStarting Minecraft Launcher..." -ForegroundColor Green
$env:JAVA_HOME = $javaHome
$env:PATH = "$(Join-Path $javaHome 'bin');$env:PATH"

$Arguments = @(
    "--workDir", "`"$datadir`"",
    "--lockDir", "`"$datadir\.minecraft`""
)

Start-Process -FilePath $launcherpath -ArgumentList $Arguments -NoNewWindow
