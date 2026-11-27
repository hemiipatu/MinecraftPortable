import importlib.util
import io
import os
import shutil
import subprocess
import tarfile
import tempfile
import time
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
SPEC = importlib.util.spec_from_file_location("portable_launcher", ROOT / "start_minecraft.py")
launcher = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(launcher)


def create_linux_archive(path, executable=True):
    with tarfile.open(path, "w:gz") as archive:
        content = b'#!/bin/sh\nprintf launched > "$LAUNCH_MARKER"\n'
        info = tarfile.TarInfo(
            "minecraft-launcher/minecraft-launcher" if executable else "unexpected"
        )
        info.size = len(content)
        info.mode = 0o755
        archive.addfile(info, io.BytesIO(content))


class PythonLauncherTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.bin = self.root / "bin"
        self.patches = [
            mock.patch.object(launcher, "BIN_DIR", self.bin),
            mock.patch.object(launcher, "RUNTIME_PATH", self.bin / "runtime"),
            mock.patch.object(launcher, "DATA_DIR", self.root / "data"),
        ]
        for patch in self.patches:
            patch.start()
            self.addCleanup(patch.stop)

    def test_download_errors_are_reported_and_partial_files_removed(self):
        class RequestError(Exception):
            pass

        destination = self.root / "download"
        response = mock.MagicMock()
        response.__enter__.return_value = response
        response.iter_content.return_value = []
        requests = mock.Mock()
        requests.exceptions.RequestException = RequestError
        requests.get.return_value = response

        with mock.patch.object(launcher, "requests", requests), \
             redirect_stdout(io.StringIO()) as output:
            self.assertFalse(launcher.download_file("https://example.test", destination))
        self.assertIn("empty file", output.getvalue())
        self.assertFalse(destination.exists())
        self.assertFalse(destination.with_name("download.part").exists())

        for error in (RequestError("network unavailable"), PermissionError("disk unavailable")):
            with self.subTest(error=error):
                requests.get.side_effect = error
                with mock.patch.object(launcher, "requests", requests), \
                     redirect_stdout(io.StringIO()) as output:
                    self.assertFalse(launcher.download_file("https://example.test", destination))
                self.assertIn(str(error), output.getvalue())

    def test_unexpected_download_errors_are_not_hidden(self):
        requests = mock.Mock()
        requests.exceptions.RequestException = ConnectionError
        requests.get.side_effect = TypeError("programming error")

        with mock.patch.object(launcher, "requests", requests), \
             self.assertRaisesRegex(TypeError, "programming error"):
            launcher.download_file("https://example.test", self.root / "download")

    def test_invalid_java_archive_is_reported_and_cleaned_up(self):
        archive = self.bin / "runtime" / "java.zip"
        archive.parent.mkdir(parents=True)

        def download(url, output):
            output.write_bytes(b"not a zip archive")
            return True

        with mock.patch.object(launcher, "JAVA_ARCHIVE_PATH", archive), \
             mock.patch.object(launcher, "JAVA_ARCHIVE_EXT", "zip"), \
             mock.patch.object(launcher, "JAVA_EXE_PATH", self.root / "missing-java"), \
             mock.patch.object(launcher, "download_file", side_effect=download), \
             redirect_stdout(io.StringIO()) as output, \
             self.assertRaises(SystemExit):
            launcher.check_and_install_java()
        self.assertIn("Failed to extract Java Runtime", output.getvalue())
        self.assertFalse(archive.exists())
        self.assertFalse((archive.parent / f"temurin-{launcher.JAVA_LTS_VERSION}-extract").exists())

    def test_unexpected_java_error_is_not_hidden_and_is_cleaned_up(self):
        archive = self.bin / "runtime" / "java.zip"
        archive.parent.mkdir(parents=True)

        def download(url, output):
            output.write_bytes(b"archive")
            return True

        with mock.patch.object(launcher, "JAVA_ARCHIVE_PATH", archive), \
             mock.patch.object(launcher, "JAVA_ARCHIVE_EXT", "zip"), \
             mock.patch.object(launcher, "JAVA_EXE_PATH", self.root / "missing-java"), \
             mock.patch.object(launcher, "download_file", side_effect=download), \
             mock.patch.object(launcher, "safe_extract_zip", side_effect=TypeError("programming error")), \
             self.assertRaisesRegex(TypeError, "programming error"):
            launcher.check_and_install_java()
        self.assertFalse(archive.exists())
        self.assertFalse((archive.parent / f"temurin-{launcher.JAVA_LTS_VERSION}-extract").exists())

    def test_launch_os_errors_are_reported_but_unexpected_errors_propagate(self):
        with mock.patch.object(launcher.subprocess, "Popen", side_effect=PermissionError("denied")), \
             redirect_stdout(io.StringIO()) as output, \
             self.assertRaises(SystemExit):
            launcher.start_minecraft()
        self.assertIn("denied", output.getvalue())

        with mock.patch.object(launcher.subprocess, "Popen", side_effect=TypeError("programming error")), \
             self.assertRaisesRegex(TypeError, "programming error"):
            launcher.start_minecraft()

    def test_linux_installs_nested_executable_and_reuses_it(self):
        archive = self.root / "source.tar.gz"
        create_linux_archive(archive)
        destination = self.bin / "minecraft-launcher" / "minecraft-launcher"

        def download(url, output):
            shutil.copyfile(archive, output)
            return True

        with mock.patch.object(launcher, "SYSTEM", "Linux"), \
             mock.patch.object(launcher, "LAUNCHER_PATH", destination), \
             mock.patch.object(launcher, "LAUNCHER_DOWNLOAD_FILE", self.bin / "download.tar.gz"), \
             mock.patch.object(launcher, "download_file", side_effect=download) as downloader:
            launcher.check_and_install_launcher()
            launcher.check_and_install_launcher()
            self.assertEqual(downloader.call_count, 1)

        self.assertTrue(destination.is_file())
        self.assertTrue(os.access(destination, os.X_OK))
        self.assertFalse((self.bin / "download.tar.gz").exists())

    def test_linux_invalid_archive_does_not_leave_launcher(self):
        archive = self.root / "source.tar.gz"
        create_linux_archive(archive, executable=False)
        destination = self.bin / "minecraft-launcher" / "minecraft-launcher"

        def download(url, output):
            shutil.copyfile(archive, output)
            return True

        with mock.patch.object(launcher, "SYSTEM", "Linux"), \
             mock.patch.object(launcher, "LAUNCHER_PATH", destination), \
             mock.patch.object(launcher, "LAUNCHER_DOWNLOAD_FILE", self.bin / "download.tar.gz"), \
             mock.patch.object(launcher, "download_file", side_effect=download), \
             self.assertRaises(SystemExit):
            launcher.check_and_install_launcher()
        self.assertFalse(destination.exists())
        self.assertFalse((self.bin / "download.tar.gz").exists())

    def test_macos_copies_app_and_detaches_image(self):
        destination = self.bin / "MinecraftLauncher.app"
        calls = []

        def run(args, check):
            calls.append(args[:2])
            if args[:2] == ["hdiutil", "attach"]:
                mount = Path(args[args.index("-mountpoint") + 1])
                (mount / "Minecraft.app" / "Contents" / "MacOS").mkdir(parents=True)
            elif args[0] == "ditto":
                shutil.copytree(args[1], args[2])
            elif args[:2] == ["hdiutil", "detach"]:
                shutil.rmtree(Path(args[2]) / "Minecraft.app")

        def download(url, output):
            output.write_bytes(b"disk image")
            return True

        with mock.patch.object(launcher, "SYSTEM", "Darwin"), \
             mock.patch.object(launcher, "LAUNCHER_FILENAME", "MinecraftLauncher.app", create=True), \
             mock.patch.object(launcher, "LAUNCHER_PATH", destination), \
             mock.patch.object(launcher, "LAUNCHER_DOWNLOAD_FILE", self.bin / "download.dmg"), \
             mock.patch.object(launcher, "download_file", side_effect=download), \
             mock.patch.object(launcher.subprocess, "run", side_effect=run):
            launcher.check_and_install_launcher()
            launcher.check_and_install_launcher()

        self.assertTrue((destination / "Contents" / "MacOS").is_dir())
        self.assertEqual([call[0] for call in calls], ["hdiutil", "ditto", "hdiutil"])
        self.assertEqual(calls[0][1], "attach")
        self.assertEqual(calls[2][1], "detach")
        self.assertFalse((self.bin / "download.dmg").exists())

    def test_macos_invalid_image_is_detached_without_installing(self):
        destination = self.bin / "MinecraftLauncher.app"
        calls = []

        def run(args, check):
            calls.append(args[:2])

        def download(url, output):
            output.write_bytes(b"disk image")
            return True

        with mock.patch.object(launcher, "SYSTEM", "Darwin"), \
             mock.patch.object(launcher, "LAUNCHER_PATH", destination), \
             mock.patch.object(launcher, "LAUNCHER_DOWNLOAD_FILE", self.bin / "download.dmg"), \
             mock.patch.object(launcher, "download_file", side_effect=download), \
             mock.patch.object(launcher.subprocess, "run", side_effect=run), \
             self.assertRaises(SystemExit):
            launcher.check_and_install_launcher()

        self.assertEqual(calls, [["hdiutil", "attach"], ["hdiutil", "detach"]])
        self.assertFalse(destination.exists())
        self.assertFalse((self.bin / "download.dmg").exists())

    def test_macos_copy_failure_detaches_image(self):
        destination = self.bin / "MinecraftLauncher.app"
        calls = []

        def run(args, check):
            calls.append(args[:2])
            if args[:2] == ["hdiutil", "attach"]:
                mount = Path(args[args.index("-mountpoint") + 1])
                (mount / "Minecraft.app" / "Contents" / "MacOS").mkdir(parents=True)
            elif args[0] == "ditto":
                raise subprocess.CalledProcessError(1, args)
            else:
                shutil.rmtree(Path(args[2]) / "Minecraft.app")

        def download(url, output):
            output.write_bytes(b"disk image")
            return True

        with mock.patch.object(launcher, "SYSTEM", "Darwin"), \
             mock.patch.object(launcher, "LAUNCHER_FILENAME", "MinecraftLauncher.app", create=True), \
             mock.patch.object(launcher, "LAUNCHER_PATH", destination), \
             mock.patch.object(launcher, "LAUNCHER_DOWNLOAD_FILE", self.bin / "download.dmg"), \
             mock.patch.object(launcher, "download_file", side_effect=download), \
             mock.patch.object(launcher.subprocess, "run", side_effect=run), \
             self.assertRaises(SystemExit):
            launcher.check_and_install_launcher()

        self.assertEqual([call[0] for call in calls], ["hdiutil", "ditto", "hdiutil"])
        self.assertEqual(calls[-1][1], "detach")
        self.assertFalse(destination.exists())
        self.assertFalse((self.bin / "download.dmg").exists())


class ShellLauncherTests(unittest.TestCase):
    def test_downloads_and_reuses_launcher(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            shutil.copyfile(ROOT / "start_minecraft.sh", root / "start_minecraft.sh")
            archive = root / "source.tar.gz"
            create_linux_archive(archive)
            java = root / "bin" / "runtime" / "temurin-25" / "bin" / "java"
            java.parent.mkdir(parents=True)
            java.touch()
            tools = root / "tools"
            tools.mkdir()
            curl = tools / "curl"
            curl.write_text('#!/bin/sh\nprintf x >> "$DOWNLOAD_LOG"\ncat "$LAUNCHER_ARCHIVE"\n')
            curl.chmod(0o755)
            env = os.environ.copy()
            env.update({
                "PATH": str(tools) + os.pathsep + env["PATH"],
                "LAUNCHER_ARCHIVE": str(archive),
                "DOWNLOAD_LOG": str(root / "downloads"),
                "LAUNCH_MARKER": str(root / "launched"),
            })

            for _ in range(2):
                (root / "launched").unlink(missing_ok=True)
                subprocess.run(["bash", str(root / "start_minecraft.sh")], env=env, check=True)
                for _ in range(50):
                    if (root / "launched").exists():
                        break
                    time.sleep(0.02)
                self.assertTrue((root / "launched").exists())
            self.assertEqual((root / "downloads").read_text(), "x")
            self.assertTrue((root / "bin" / "minecraft-launcher" / "minecraft-launcher").is_file())

    def test_failed_download_exits_without_installing(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            shutil.copyfile(ROOT / "start_minecraft.sh", root / "start_minecraft.sh")
            tools = root / "tools"
            tools.mkdir()
            curl = tools / "curl"
            curl.write_text("#!/bin/sh\nexit 1\n")
            curl.chmod(0o755)
            env = os.environ.copy()
            env["PATH"] = str(tools) + os.pathsep + env["PATH"]

            result = subprocess.run(
                ["bash", str(root / "start_minecraft.sh")],
                env=env, capture_output=True, text=True, check=False,
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("Failed to download or extract Minecraft Launcher", result.stdout)
            self.assertFalse((root / "bin" / "minecraft-launcher").exists())
            self.assertEqual(list((root / "bin").glob(".launcher-*")), [])


if __name__ == "__main__":
    unittest.main()
