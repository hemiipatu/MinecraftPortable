import hashlib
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

    def download(self, verify=None, url="https://example.test"):
        """Downloads b"content", and returns the result, the output and the file."""
        destination = self.root / "download"
        response = mock.MagicMock(url=url)
        response.__enter__.return_value = response
        response.iter_content.return_value = [b"content"]
        requests = mock.Mock(get=mock.Mock(return_value=response))
        requests.exceptions.RequestException = ConnectionError
        with mock.patch.object(launcher, "requests", requests), redirect_stdout(io.StringIO()) as output:
            result = launcher.download_file("https://example.test", destination, verify)
        self.assertFalse(destination.with_name("download.part").exists())
        return result, output.getvalue(), destination

    def test_download_is_kept_only_when_verified_and_sent_over_https(self):
        result, _, destination = self.download(verify=lambda path: self.assertEqual(path.read_bytes(), b"content"))
        self.assertTrue(result)
        self.assertEqual(destination.read_bytes(), b"content")
        destination.unlink()

        for options, message in (
            ({"verify": mock.Mock(side_effect=RuntimeError("not genuine"))}, "not genuine"),
            ({"url": "http://example.test"}, "without HTTPS"),
        ):
            with self.subTest(message=message):
                result, output, destination = self.download(**options)
                self.assertFalse(result)
                self.assertIn(message, output)
                self.assertFalse(destination.exists())

    def test_java_must_match_the_published_checksum(self):
        path = self.root / "java"
        path.write_bytes(b"java")
        checksum = hashlib.sha256(b"java").hexdigest()
        with mock.patch.object(launcher, "requests") as requests:
            requests.get.return_value.text = f'[{{"checksum": "{checksum}"}}]'
            launcher.check_java_checksum(path)
            requests.get.return_value.text = f'[{{"checksum": "{"0" * 64}"}}]'
            with self.assertRaisesRegex(RuntimeError, "checksum"):
                launcher.check_java_checksum(path)

    def test_windows_launcher_must_be_signed(self):
        with mock.patch.dict(os.environ, {"SYSTEMROOT": "Windows", "PSModulePath": "newer"}), \
             mock.patch.object(launcher.subprocess, "run") as run:
            run.return_value.returncode = 0
            launcher.check_launcher_signature(self.root / "launcher")
            self.assertEqual(run.call_args[1]["env"]["LAUNCHER_FILE"], str(self.root / "launcher"))
            self.assertNotIn("PSModulePath", run.call_args[1]["env"])
            run.return_value.returncode = 1
            with self.assertRaisesRegex(RuntimeError, "not signed"):
                launcher.check_launcher_signature(self.root / "launcher")

    def test_older_python_extracts_links_only_within_the_folder(self):
        def extract(*links):
            archive = self.root / "links.tar.gz"
            with tarfile.open(archive, "w:gz") as file:
                info = tarfile.TarInfo("jdk/legal/base/LICENSE")
                info.size = 7
                file.addfile(info, io.BytesIO(b"licence"))
                for name, target in links:
                    info = tarfile.TarInfo(name)
                    info.type, info.linkname = tarfile.SYMTYPE, target
                    file.addfile(info)
            destination = self.root / "extracted"
            shutil.rmtree(destination, ignore_errors=True)
            destination.mkdir()
            launcher.safe_extract_tar(archive, destination)
            return destination

        with mock.patch.object(launcher, "tarfile", mock.Mock(spec=["open"], open=tarfile.open)):
            destination = extract(("jdk/legal/jlink/LICENSE", "../base/LICENSE"))
            self.assertEqual((destination / "jdk/legal/jlink/LICENSE").read_text(), "licence")
            for links in (
                [("jdk/link", "/etc/passwd")],
                [("jdk/link", "../../outside")],
                [("jdk/folder", ".."), ("jdk/folder/link", "../outside")],  # leaves only through the first link
            ):
                with self.subTest(links=links), self.assertRaisesRegex(RuntimeError, "Unsafe TAR member"):
                    extract(*links)

    def test_invalid_java_archive_is_reported_and_cleaned_up(self):
        archive = self.bin / "runtime" / "java.zip"
        archive.parent.mkdir(parents=True)

        def download(url, output, verify=None):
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

        def download(url, output, verify=None):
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

    def update_java(self, installed, archive_java=True, latest="25.0.2_10"):
        """Runs an update over an installed Java, and returns the output and the Java folder."""
        runtime = self.bin / "runtime"
        home = runtime / "java"
        (home / "bin").mkdir(parents=True)
        (home / "bin" / "java").write_text("installed")
        (home / "release").write_text(f'IMPLEMENTOR_VERSION="Temurin-{installed}"\n')
        (runtime / "java-old").mkdir()  # left over from an update that was interrupted

        def download(url, output, verify=None):
            with tarfile.open(output, "w:gz") as archive:
                info = tarfile.TarInfo("jdk/bin/java" if archive_java else "jdk/readme")
                info.size = 3
                archive.addfile(info, io.BytesIO(b"new"))
            return True

        response = mock.Mock(headers={"Location": f"https://example.test/jdk_hotspot_{latest}.tar.gz"})
        with mock.patch.multiple(
            launcher, JAVA_DIR=home, JAVA_HOME=home, JAVA_OLD_DIR=runtime / "java-old",
            JAVA_EXE_PATH=home / "bin" / "java", JAVA_EXE_SUBPATH=Path("bin/java"),
            JAVA_ARCHIVE_PATH=runtime / "java.tar.gz", JAVA_ARCHIVE_EXT="tar.gz",
            requests=mock.Mock(get=mock.Mock(return_value=response)),
        ), mock.patch.object(launcher, "download_file", side_effect=download), \
             redirect_stdout(io.StringIO()) as output:
            try:
                launcher.check_and_install_java(update=True)
            except SystemExit as error:
                self.assertEqual(error.code, 1)
        return output.getvalue(), home

    def test_update_replaces_an_older_java(self):
        output, home = self.update_java("25.0.1+8")
        self.assertIn("A newer Java is available", output)
        self.assertEqual((home / "bin" / "java").read_text(), "new")
        self.assertEqual([path.name for path in home.parent.iterdir()], ["java"])

    def test_update_keeps_the_latest_java(self):
        output, home = self.update_java("25.0.2+10")
        self.assertIn("Java is up to date", output)
        self.assertEqual((home / "bin" / "java").read_text(), "installed")

    def test_failed_update_keeps_the_installed_java(self):
        output, home = self.update_java("25.0.1+8", archive_java=False)
        self.assertIn("Failed to extract Java Runtime", output)
        self.assertEqual((home / "bin" / "java").read_text(), "installed")

    def test_java_is_put_back_when_the_new_one_cannot_be_moved(self):
        home, old = self.root / "java", self.root / "java-old"
        home.mkdir()
        (home / "installed").touch()
        with mock.patch.multiple(launcher, JAVA_DIR=home, JAVA_OLD_DIR=old), self.assertRaises(OSError):
            launcher.replace_java(self.root / "missing")
        self.assertTrue((home / "installed").exists())
        self.assertFalse(old.exists())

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

        def download(url, output, verify=None):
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

        def download(url, output, verify=None):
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

        def download(url, output, verify=None):
            output.write_bytes(b"disk image")
            return True

        with mock.patch.object(launcher, "SYSTEM", "Darwin"), \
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

        def download(url, output, verify=None):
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

        def download(url, output, verify=None):
            output.write_bytes(b"disk image")
            return True

        with mock.patch.object(launcher, "SYSTEM", "Darwin"), \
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
            java = root / "bin" / "runtime" / f"temurin-{launcher.JAVA_LTS_VERSION}" / "bin" / "java"
            java.parent.mkdir(parents=True)
            java.touch()
            tools = root / "tools"
            tools.mkdir()
            curl = tools / "curl"
            curl.write_text('#!/bin/sh\nfor output; do :; done\nprintf x >> "$DOWNLOAD_LOG"\ncp "$LAUNCHER_ARCHIVE" "$output"\n')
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

    def test_update_replaces_only_an_older_java(self):
        for installed, latest, checksum_matches, expected in (
            ("25.0.1+8", "25.0.2_10", True, "new"),
            ("25.0.1+8", "25.0.2_10", False, "installed"),
            ("25.0.2+10", "25.0.2_10", True, "installed"),
            ("25.0.1+8", "", True, "installed"),  # Adoptium cannot be reached
        ):
            with self.subTest(installed=installed, latest=latest, checksum_matches=checksum_matches), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                shutil.copyfile(ROOT / "start_minecraft.sh", root / "start_minecraft.sh")
                app = root / "bin" / "minecraft-launcher" / "minecraft-launcher"
                app.parent.mkdir(parents=True)
                app.write_text("#!/bin/sh\n")
                app.chmod(0o755)
                home = root / "bin" / "runtime" / f"temurin-{launcher.JAVA_LTS_VERSION}"
                (home / "bin").mkdir(parents=True)
                (home / "bin" / "java").write_text("installed")
                (home / "release").write_text(f'IMPLEMENTOR_VERSION="Temurin-{installed}"\n')
                archive = root / "java.tar.gz"
                with tarfile.open(archive, "w:gz") as file:
                    info = tarfile.TarInfo("jdk/bin/java")
                    info.size = 3
                    file.addfile(info, io.BytesIO(b"new"))
                tools = root / "tools"
                tools.mkdir()
                curl = tools / "curl"
                url = f"https://example.test/jdk_hotspot_{latest}.tar.gz" if latest else ""
                checksum = hashlib.sha256(archive.read_bytes()).hexdigest() if checksum_matches else "0" * 64
                curl.write_text(
                    "#!/bin/sh\n"
                    'for output; do :; done\n'  # the last argument
                    'case "$*" in\n'
                    f'*redirect_url*) printf %s "{url}" ;;\n'
                    f"*assets/latest*) printf %s '\"checksum\": \"{checksum}\"' ;;\n"
                    f'*) cp "{archive}" "$output" ;;\n'
                    "esac\n"
                )
                curl.chmod(0o755)
                env = {**os.environ, "PATH": str(tools) + os.pathsep + os.environ["PATH"]}

                result = subprocess.run(
                    ["bash", str(root / "start_minecraft.sh"), "--update"],
                    env=env, capture_output=True, text=True, check=False,
                )
                self.assertEqual(result.returncode, 0 if latest and checksum_matches else 1, result.stdout)
                self.assertEqual((home / "bin" / "java").read_text(), expected)
                self.assertEqual([path.name for path in home.parent.iterdir()], [home.name])


if __name__ == "__main__":
    unittest.main()
