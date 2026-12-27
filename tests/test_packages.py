from pathlib import Path
import re
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

from tools.package import build, NAME


class Packages(unittest.TestCase):
    def test_portable_uploads(self):
        with TemporaryDirectory() as temp:
            build(Path(temp))
            with ZipFile(Path(temp) / (NAME + ".zip")) as claude, \
                    ZipFile(Path(temp) / (NAME + "-gemini.zip")) as gemini:
                self.assertIsNone(claude.testzip())
                self.assertIsNone(gemini.testzip())
                self.assertEqual({NAME + "/" + n for n in gemini.namelist()},
                                 set(claude.namelist()))
                for name in gemini.namelist():
                    self.assertEqual(gemini.read(name), claude.read(NAME + "/" + name))
                    self.assertIn(Path(name).suffix, {".md", ".txt", ".py"})
                skill = gemini.read("SKILL.md").decode()
                for ref in re.findall(r"\]\((references/[^)]+)\)", skill):
                    self.assertIn(ref, gemini.namelist())
                for item in ("scripts/check.py", "scripts/keywords.py", "scripts/research_plan.py", "scripts/seo.py",
                             "references/keyword-data.md"):
                    self.assertIn(item, gemini.namelist())

    def test_local_publisher_separate(self):
        with TemporaryDirectory() as temp:
            build(Path(temp))
            with ZipFile(Path(temp) / "etsy-listing-publisher.zip") as client:
                self.assertIsNone(client.testzip())
                for path in ["publisher/__main__.py", "publisher/listings.py", "publisher/api.py",
                             "publisher/requirements.txt", "scripts/check.py", "scripts/keywords.py", "scripts/research_plan.py",
                             "references/keyword-data.md", "references/publishing.md"]:
                    self.assertIn("etsy-listing-publisher/" + path, client.namelist())
            for suffix in (".zip", "-gemini.zip"):
                with ZipFile(Path(temp) / (NAME + suffix)) as upload:
                    self.assertFalse(any("publisher/" in name for name in upload.namelist()))
