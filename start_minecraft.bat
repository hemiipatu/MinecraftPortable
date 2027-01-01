@echo off
:: Synopsis:
::   Set up and launch Minecraft portably on Windows.
:: Description:
::   Download the Minecraft Launcher and Adoptium JDK when missing, and store
::   launcher and game data beneath the script directory.
:: Options:
::   --update  Replace the Java runtime when Adoptium has a newer patch.
:: Notes:
::   The Adoptium endpoint selects the latest patch for the configured LTS release.

title Minecraft 'portable' launcher.
color 02

set "update_java="
IF /i "%~1" == "--update" (
    set "update_java=1"
) ELSE IF NOT "%~1" == "" (
    echo Usage: %~nx0 [--update]
    exit /b 1
)

:: Configuration
set "java_lts=25"
set "launcher_url=https://launcher.mojang.com/download/Minecraft.exe"
set "java_url=https://api.adoptium.net/v3/binary/latest/%java_lts%/ga/windows/x64/jdk/hotspot/normal/eclipse?project=jdk"

:: Paths relative to this script
set "locationroot=%~dp0"
IF "%locationroot:~-1%" == "\" (
    set "locationroot=%locationroot:~0,-1%"
)
set "bindir=%locationroot%\bin"
set "runtimepath=%bindir%\runtime"
set "launcherpath=%bindir%\MinecraftLauncher.exe"
set "java_home=%runtimepath%\temurin-%java_lts%"
set "java_old=%java_home%-old"
set "java_extract_path=%runtimepath%\temurin-%java_lts%-extract"
set "java_zip_path=%runtimepath%\temurin-%java_lts%.zip"
set "java_exe_path=%java_home%\bin\java.exe"
set "datadir=%locationroot%\data"

:: Required Windows utilities
set "curl=%systemroot%\system32\curl.exe"
set "tar=%systemroot%\system32\tar.exe"

:: Download and install launcher
IF NOT exist "%bindir%" mkdir "%bindir%"
IF NOT exist "%runtimepath%" mkdir "%runtimepath%"
IF NOT exist "%datadir%" mkdir "%datadir%"

echo Checking for Minecraft Launcher...
IF NOT exist "%launcherpath%" (
    echo Launcher not found. Downloading...

    rem Renamed once complete, so an interrupted download is never taken for an installed launcher
    "%curl%" --fail --location --silent --show-error "%launcher_url%" -o "%launcherpath%.part" && move /y "%launcherpath%.part" "%launcherpath%" >nul
    IF errorlevel 1 (
        del "%launcherpath%.part" 2>nul
        echo ERROR: Failed to download Minecraft Launcher. Exiting.
        pause
        exit /b 1
    )
)

:: Download and install Java runtime
echo Checking for Java runtime...
set "install_java="
IF NOT exist "%java_exe_path%" (
    echo Java runtime not found. Downloading and unzipping...
    set "install_java=1"
) ELSE IF defined update_java (
    call :check_java_update
    IF errorlevel 1 (
        echo ERROR: Could not check for a newer Java. The installed one was kept.
        pause
        exit /b 1
    )
)

IF defined install_java (
    "%curl%" --fail --location --silent --show-error "%java_url%" -o "%java_zip_path%"
    IF errorlevel 1 (
        del "%java_zip_path%" 2>nul
        echo ERROR: Failed to download Java Runtime. Exiting.
        pause
        exit /b 1
    )
    
    echo Unzipping Java...
    IF exist "%java_extract_path%" rmdir /s /q "%java_extract_path%"
    mkdir "%java_extract_path%"
    "%tar%" -xf "%java_zip_path%" -C "%java_extract_path%" --strip-components 1
    IF errorlevel 1 (
        rmdir /s /q "%java_extract_path%" 2>nul
        del "%java_zip_path%" 2>nul
        echo ERROR: Failed to extract Java Runtime. Exiting.
        pause
        exit /b 1
    )

    IF NOT exist "%java_extract_path%\bin\java.exe" (
        rmdir /s /q "%java_extract_path%" 2>nul
        del "%java_zip_path%" 2>nul
        echo ERROR: Failed to verify Java Runtime. Exiting.
        pause
        exit /b 1
    )
    rem Renaming fails as a whole while Java is in use, so the installed one is never left half deleted
    IF exist "%java_home%" (
        IF exist "%java_old%" rmdir /s /q "%java_old%"
        move "%java_home%" "%java_old%" >nul
        IF errorlevel 1 goto java_in_use
    )
    move "%java_extract_path%" "%java_home%" >nul
    IF errorlevel 1 (
        IF exist "%java_old%" move "%java_old%" "%java_home%" >nul
        del "%java_zip_path%" 2>nul
        echo ERROR: Failed to install Java Runtime. Exiting.
        pause
        exit /b 1
    )
    
    del "%java_zip_path%"
    IF exist "%java_old%" rmdir /s /q "%java_old%"
    
    IF NOT exist "%java_exe_path%" (
        echo ERROR: Failed to extract Java Runtime. Exiting.
        pause
        exit /b 1
    )
)

:: Launch Minecraft
echo Starting Minecraft Launcher...
set "JAVA_HOME=%java_home%"
set "PATH=%JAVA_HOME%\bin;%PATH%"
start "" "%launcherpath%" --workDir "%datadir%" --lockDir "%datadir%\.minecraft"

exit /b 0

:: Outside the blocks above, because exit /b loses its code when nested that deep
:java_in_use
rmdir /s /q "%java_extract_path%" 2>nul
del "%java_zip_path%" 2>nul
echo ERROR: The installed Java is in use. Close Minecraft and try again.
pause
exit /b 1

:: Sets install_java when Adoptium has a newer patch; fails when it cannot be reached.
:: Adoptium redirects to a file named after the version, such as ..._hotspot_25.0.1_8.zip
:check_java_update
set "java_latest="
set "java_installed=unknown"
for /f "delims=" %%U in ('^""%curl%" --fail --silent --show-error --output NUL --write-out "%%{redirect_url}" "%java_url%"^"') do set "java_latest=%%~nxU"
IF NOT defined java_latest exit /b 1
IF exist "%java_home%\release" for /f "tokens=2 delims==" %%V in ('findstr /b "IMPLEMENTOR_VERSION=" "%java_home%\release"') do set "java_installed=%%~V"
set "java_installed=%java_installed:Temurin-=%"
set "java_installed=%java_installed:+=_%"
echo "%java_latest%" | findstr /l /c:"_%java_installed%." >nul
IF errorlevel 1 (
    echo A newer Java is available. Downloading and unzipping...
    set "install_java=1"
) ELSE (
    echo Java is up to date.
)
exit /b 0
