"""Runs the PowerShell and batch launchers on Windows, against a local server and a stand-in launcher."""

import contextlib
import hashlib
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
POWERSHELL = ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass"]
LATEST_JAVA = "25.0.2+10"
JAVA_LTS = re.search(r'"java_lts=(\d+)"', (ROOT / "start_minecraft.bat").read_text()).group(1)
JAVA_FOLDER = f"temurin-{JAVA_LTS}"

# CI starts from PowerShell 7, whose modules do not work in the Windows PowerShell that runs the launcher
ENVIRONMENT = {name: value for name, value in os.environ.items() if name.upper() != "PSMODULEPATH"}

# Records how it was started; the rename means the test never reads half a file
STAND_IN = """
using System;
using System.IO;
class StandIn {
    static void Main(string[] args) {
        string file = Path.Combine(AppDomain.CurrentDomain.BaseDirectory, "started.txt");
        File.WriteAllText(file + ".tmp", Environment.GetEnvironmentVariable("JAVA_HOME") + "\\n" + string.Join("\\n", args));
        File.Move(file + ".tmp", file);
    }
}
"""


def java_archive(executable=True):
    content = io.BytesIO()
    with zipfile.ZipFile(content, "w") as archive:
        archive.writestr("jdk/release", f'IMPLEMENTOR_VERSION="Temurin-{LATEST_JAVA}"\n')
        archive.writestr("jdk/bin/java.exe" if executable else "jdk/readme", "new")
    return content.getvalue()


class DownloadServer(ThreadingHTTPServer):
    """Stands in for Mojang and Adoptium."""

    def __init__(self, launcher):
        super().__init__(("127.0.0.1", 0), DownloadHandler)
        self.launcher = launcher
        self.java = java_archive()
        self.launcher_mode = "complete"
        self.java_online = True
        self.checksum = None  # the right one
        self.requests = []
        self.half_sent = threading.Event()
        self.send_rest = threading.Event()


class DownloadHandler(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def handle(self):
        with contextlib.suppress(ConnectionError):  # the launcher gave up
            super().handle()

    def do_GET(self):
        server = self.server
        server.requests.append(self.path)
        if self.path == "/download/Minecraft.exe" and server.launcher_mode != "missing":
            self.send_launcher()
        elif self.path.startswith("/v3/binary/latest/") and server.java_online:
            self.send_response(302)
            self.send_header("Location", f"/jdk_hotspot_{LATEST_JAVA.replace('+', '_')}.zip")
            self.send_header("Content-Length", "0")
            self.end_headers()
        elif self.path.startswith("/v3/assets/latest/"):
            checksum = server.checksum or hashlib.sha256(server.java).hexdigest()
            self.send_content(json.dumps([{"binary": {"package": {"checksum": checksum}}}], indent=4).encode())
        elif self.path.startswith("/jdk_hotspot_") and server.java:
            self.send_content(server.java)
        else:
            self.send_error(404)

    def send_content(self, content):
        self.send_response(200)
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)

    def send_launcher(self):
        server = self.server
        half = len(server.launcher) // 2
        if server.launcher_mode == "complete":
            self.send_content(server.launcher)
            return
        self.send_response(200)
        self.send_header("Content-Length", str(len(server.launcher)))
        self.end_headers()
        self.wfile.write(server.launcher[:half])
        if server.launcher_mode == "paused":
            server.half_sent.set()
            server.send_rest.wait(60)
            self.wfile.write(server.launcher[half:])


def wait_for(condition, seconds=30):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if condition():
            return True
        time.sleep(0.05)
    return False


class WindowsLauncherTests:
    """Tests shared by both launchers."""

    script = command = update_option = ""
    short_limits = ()

    @classmethod
    def setUpClass(cls):
        cls.build = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.build.cleanup)
        folder = Path(cls.build.name)
        (folder / "StandIn.cs").write_text(STAND_IN)
        subprocess.run(
            [*POWERSHELL, "-Command",
             "Add-Type -Path StandIn.cs -OutputAssembly StandIn.exe -OutputType WindowsApplication"],
            cwd=folder, env=ENVIRONMENT, stdin=subprocess.DEVNULL, check=True,
        )
        cls.stand_in = (folder / "StandIn.exe").read_bytes()

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        # Spaces, brackets and ampersands break paths that are not quoted or not taken literally
        self.root = Path(temporary.name) / "games [portable] (1) & mods"
        self.bin = self.root / "bin"
        self.launcher = self.bin / "MinecraftLauncher.exe"
        self.runtime = self.bin / "runtime"
        self.root.mkdir()

        self.server = DownloadServer(self.stand_in)
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.addCleanup(self.server.send_rest.set)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

        address = f"http://127.0.0.1:{self.server.server_port}".encode()
        self.change_script(b"https://launcher.mojang.com", address)
        self.change_script(b"https://api.adoptium.net", address, count=2)
        self.change_script(b"=https", b"=http")
        # The stand-in cannot be signed, so only a valid signature of someone else is refused
        self.change_script(b"-ne 'Valid' -or", b"-eq 'Valid' -and")

    def change_script(self, old, new, count=1):
        script = self.root / self.script
        content = (script if script.exists() else ROOT / self.script).read_bytes()
        self.assertEqual(content.count(old), count, old)
        script.write_bytes(content.replace(old, new))

    def start(self, *options):
        return subprocess.Popen(
            [*self.command, self.script, *options], cwd=self.root, env=ENVIRONMENT,
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        )

    def run_launcher(self, *options, code=0):
        process = self.start(*options)
        output = process.communicate(timeout=60)[0].decode(errors="replace")
        self.assertEqual(process.returncode, code, output)
        return output

    def install(self, java):
        """Puts a launcher and a Java in place, and returns the Java folder."""
        home = self.runtime / JAVA_FOLDER
        (home / "bin").mkdir(parents=True)
        (home / "bin" / "java.exe").write_text("installed")
        (home / "release").write_text(f'IMPLEMENTOR_VERSION="Temurin-{java}"\n')
        self.launcher.write_bytes(self.stand_in)
        return home

    def assert_java(self, home, expected):
        self.assertEqual((home / "bin" / "java.exe").read_text(), expected)
        self.assertEqual([path.name for path in self.runtime.iterdir()], [home.name])

    def assert_started(self):
        started = self.bin / "started.txt"
        self.assertTrue(wait_for(started.exists), "The launcher was not started.")
        java_home, *arguments = started.read_text().splitlines()
        started.unlink()
        runtime = rf"\bin\runtime\{JAVA_FOLDER}"
        self.assertTrue(java_home.endswith(rf"\{self.root.name}{runtime}"), java_home)
        root = java_home[:-len(runtime)]
        self.assertEqual(
            arguments, ["--workDir", rf"{root}\data", "--lockDir", rf"{root}\data\.minecraft"]
        )

    def test_first_run_installs_and_later_runs_reuse(self):
        self.run_launcher()
        self.assert_started()
        self.assertEqual(self.launcher.read_bytes(), self.stand_in)
        self.assert_java(self.runtime / JAVA_FOLDER, "new")
        self.assertTrue((self.root / "data").is_dir())
        self.assertEqual(len(self.server.requests), 4, self.server.requests)
        self.assertIn(f"/v3/binary/latest/{JAVA_LTS}/ga/windows/x64/jdk/", self.server.requests[1])

        self.run_launcher()
        self.assert_started()
        self.assertEqual(len(self.server.requests), 4, self.server.requests)

    def test_unfinished_download_is_not_taken_for_the_launcher(self):
        self.install(LATEST_JAVA)
        self.launcher.unlink()
        partial = self.bin / "MinecraftLauncher.exe.part"
        partial.write_bytes(b"left over")  # from a run that was interrupted
        self.server.launcher_mode = "paused"

        process = self.start()
        try:
            self.assertTrue(self.server.half_sent.wait(30))
            self.assertTrue(wait_for(lambda: partial.read_bytes() != b"left over"))
            self.assertFalse(self.launcher.exists())
        finally:
            self.server.send_rest.set()
            output = process.communicate(timeout=60)[0]
        self.assertEqual(process.returncode, 0, output)
        self.assert_started()
        self.assertEqual(self.launcher.read_bytes(), self.stand_in)
        self.assertFalse(partial.exists())

    def test_failed_launcher_download_leaves_nothing_behind(self):
        for mode in ("missing", "dropped"):
            with self.subTest(mode=mode):
                self.server.launcher_mode = mode
                self.run_launcher(code=1)
                self.assertEqual([path.name for path in self.bin.iterdir()], ["runtime"])

    def test_launcher_not_signed_by_mojang_is_refused(self):
        self.install(LATEST_JAVA)
        self.launcher.unlink()
        system_program = Path(os.environ["SYSTEMROOT"], "System32", "whoami.exe").read_bytes()
        for signer, content in (("Microsoft Windows", system_program), ("nobody", self.stand_in)):
            with self.subTest(signer=signer):
                if signer == "nobody":
                    self.change_script(b"-eq 'Valid' -and", b"-ne 'Valid' -or")  # as in the real script
                self.server.launcher = content
                self.assertIn("not signed by Mojang", self.run_launcher(code=1))
                self.assertEqual([path.name for path in self.bin.iterdir()], ["runtime"])

    def test_stalled_download_is_given_up(self):
        self.change_script(*self.short_limits)
        self.server.launcher_mode = "paused"
        self.run_launcher(code=1)
        self.assertEqual([path.name for path in self.bin.iterdir()], ["runtime"])

    def test_download_without_https_is_refused(self):
        self.change_script(b'=http"', b'=https"')  # as in the real script
        self.run_launcher(code=1)
        self.assertEqual(self.server.requests, [])

    def test_update_replaces_an_older_java(self):
        home = self.install("25.0.1+8")
        (self.runtime / f"{JAVA_FOLDER}-old").mkdir()  # left over from an update that was interrupted
        self.assertIn("A newer Java is available", self.run_launcher(self.update_option))
        self.assert_java(home, "new")
        self.assert_started()

    def test_update_keeps_the_latest_java(self):
        home = self.install(LATEST_JAVA)
        self.assertIn("Java is up to date", self.run_launcher(self.update_option))
        self.assert_java(home, "installed")
        self.assert_started()

    def test_failed_update_keeps_the_installed_java(self):
        home = self.install("25.0.1+8")
        for problem, archive, checksum in (
            ("offline", None, None),
            ("download fails", None, None),
            ("wrong checksum", java_archive(), "0" * 64),
            ("no java", java_archive(executable=False), None),
            ("broken archive", b"not a zip", None),
        ):
            with self.subTest(problem=problem):
                self.server.java_online = problem != "offline"
                self.server.java = archive
                self.server.checksum = checksum
                self.run_launcher(self.update_option, code=1)
                self.assert_java(home, "installed")

    def test_update_keeps_a_java_that_is_in_use(self):
        home = self.install("25.0.1+8")
        with open(home / "bin" / "java.exe", "rb"):
            self.assertIn("in use", self.run_launcher(self.update_option, code=1))
        self.assert_java(home, "installed")
        self.assertEqual((home / "release").read_text(), 'IMPLEMENTOR_VERSION="Temurin-25.0.1+8"\n')


@unittest.skipUnless(sys.platform == "win32", "needs Windows")
class PowerShellLauncherTests(WindowsLauncherTests, unittest.TestCase):
    script = "start_minecraft.ps1"
    command = (*POWERSHELL, "-File")
    update_option = "-Update"
    short_limits = (b'"60", "--retry", "3"', b'"2", "--retry", "0"')


@unittest.skipUnless(sys.platform == "win32", "needs Windows")
class BatchLauncherTests(WindowsLauncherTests, unittest.TestCase):
    script = "start_minecraft.bat"
    command = ("cmd.exe", "/d", "/c")
    update_option = "--update"
    short_limits = (b"60 --retry 3", b"2 --retry 0")

    def test_settings_do_not_leak_into_the_command_prompt(self):
        self.install(LATEST_JAVA)
        (self.root / "prompt.bat").write_bytes(
            b"@echo off\r\nset JAVA_HOME=before\r\ncall start_minecraft.bat\r\necho JAVA_HOME=%JAVA_HOME%\r\n"
        )
        result = subprocess.run(
            [*self.command, "prompt.bat"], cwd=self.root, env=ENVIRONMENT, timeout=60,
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, text=True, check=True,
        )
        self.assertIn("JAVA_HOME=before", result.stdout)
        self.assert_started()


if __name__ == "__main__":
    unittest.main()
