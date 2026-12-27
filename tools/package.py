"""Build standalone chat archives and a separate local Etsy publisher."""
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
NAME = "etsy-listing-skill"
CLIENT = "etsy-listing-publisher"


def write_archive(dest, prefix, files):
    with ZipFile(dest, "w") as archive:
        for name, source in files.items():
            entry = ZipInfo(prefix + name)
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            archive.writestr(entry, source.read_bytes(), compress_type=ZIP_DEFLATED)
    print(dest.name)


def build(output):
    output.mkdir(parents=True, exist_ok=True)
    files = {"SKILL.md": ROOT / "SKILL.md", "LICENSE.txt": ROOT / "LICENSE"}
    for pattern in ("references/*.md", "scripts/*.py"):
        for path in sorted(ROOT.glob(pattern)):
            files[path.relative_to(ROOT).as_posix()] = path
    for suffix, prefix in (("", NAME + "/"), ("-gemini", "")):
        write_archive(output / (NAME + suffix + ".zip"), prefix, files)
    for pattern in ("publisher/*.py", "publisher/requirements.txt", "README.md"):
        for path in sorted(ROOT.glob(pattern)):
            files[path.relative_to(ROOT).as_posix()] = path
    write_archive(output / (CLIENT + ".zip"), CLIENT + "/", files)


if __name__ == "__main__":
    build(ROOT / "dist")
