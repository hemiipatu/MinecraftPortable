import contextlib
import importlib.util
import io
import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("update_java_version", ROOT / "tools" / "update_java_version.py")
updater = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(updater)

CURRENT = updater.current_java(ROOT)
NEWER = CURRENT + 4


class UpdateJavaVersionTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        (self.root / "docs").mkdir()
        self.files = [*updater.SETTINGS, *updater.DOCS]
        for name in self.files:
            shutil.copyfile(ROOT / name, self.root / name)

    def contents(self):
        return {name: (self.root / name).read_bytes() for name in self.files}

    def run_main(self, java, *arguments, unavailable=()):
        def fetch(url):
            if url == updater.MANIFEST_URL:
                return {"latest": {"release": "99.1"}, "versions": [{"id": "99.1", "url": "release"}]}
            if url == "release":
                return {"javaVersion": {"majorVersion": java}}
            if url.endswith("available_releases"):
                return {"available_releases": [CURRENT, NEWER]}
            return [] if any(f"os={name}&" in url for name in unavailable) else [{}]

        output = self.root / "output"
        with patch.object(updater, "fetch_json", side_effect=fetch), \
                patch.dict(os.environ, {"GITHUB_OUTPUT": str(output)}), \
                contextlib.redirect_stdout(io.StringIO()) as printed:
            self.assertEqual(updater.main(list(arguments), self.root), 0)
        return printed.getvalue(), output.read_text(encoding="utf-8") if output.exists() else ""

    def test_newer_java_updates_every_launcher_and_doc(self):
        before = self.contents()
        _, output = self.run_main(NEWER)

        self.assertEqual(updater.current_java(self.root), NEWER)
        for name, content in self.contents().items():
            self.assertNotEqual(content, before[name], name)
            # Only the version differs, and no mention of the old one is left behind
            self.assertEqual(content.replace(str(NEWER).encode(), str(CURRENT).encode()), before[name], name)
            self.assertNotRegex(content.decode("utf-8"), rf"(?i)(java|jdk|temurin)\W*{CURRENT}\b")
        self.assertIn(f"new={NEWER}\n", output)
        self.assertIn(f"files={json.dumps(self.files)}\n", output)

    def test_same_or_older_java_changes_nothing(self):
        before = self.contents()
        for java in (CURRENT, CURRENT - 4):
            with self.subTest(java=java):
                self.assertEqual(self.run_main(java)[1], "")
                self.assertEqual(self.contents(), before)

    def test_waits_until_adoptium_has_every_platform(self):
        before = self.contents()
        printed, output = self.run_main(NEWER, unavailable=("mac",))
        self.assertIn("for mac yet", printed)
        self.assertEqual((self.contents(), output), (before, ""))
        self.assertIn("windows, linux, mac", self.run_main(NEWER + 1)[0])

    def test_check_changes_nothing(self):
        before = self.contents()
        self.assertEqual(self.run_main(NEWER, "--check")[1], "")
        self.assertEqual(self.contents(), before)

    def test_launchers_that_disagree_are_reported(self):
        path = self.root / "start_minecraft.sh"
        path.write_text(path.read_text(encoding="utf-8").replace(f'"{CURRENT}"', '"21"'), encoding="utf-8")
        with self.assertRaisesRegex(RuntimeError, "different Java versions"):
            updater.current_java(self.root)

    def test_unexpected_minecraft_version_is_refused(self):
        manifest = {"latest": {"release": "99.1\nfiles=[]"}, "versions": []}
        with patch.object(updater, "fetch_json", return_value=manifest), \
                self.assertRaisesRegex(RuntimeError, "Unexpected Minecraft version"):
            updater.required_java()

    def test_address_without_https_is_refused(self):
        with self.assertRaisesRegex(RuntimeError, "Not an HTTPS address"):
            updater.fetch_json("file:///etc/passwd")


if __name__ == "__main__":
    unittest.main()
