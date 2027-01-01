"""Build a self-contained Pages artifact. No third-party runtime requests."""
import base64
import hashlib
import shutil
import sys
import tarfile
from pathlib import Path
from urllib.request import urlopen

VERSION = "0.6.4"
INTEGRITY = "iRuBmkwJ0/vjJ9YQDJC1kk5s1eZI+hiNE9bvLXF7FaO0nvLyYc31l4sek+oDmBkBYz8rJp/XK6gg3SnTdNs0vQ=="
out = Path("_site")
out.mkdir(exist_ok=True)
for file in ("app.js", "data.js", "style.css", "ops.js", "ops.css", "replay.js",
             "postgres.sql", "screen.sql", "browser.js"):
    shutil.copyfile(file, out/file)

html = Path("ops.html").read_text(encoding="utf8")
html = html.replace('data-mode="replay"', 'data-mode="browser"').replace(
    '<script src="ops.js">', '<script src="data.js"></script><script src="ops.js">')
html = html.replace("FastAPI + SQLite", "PostgreSQL · PGlite")
(out/"ops.html").write_text(html, encoding="utf8")
home = Path("index.html").read_text(encoding="utf8")
(out/"index.html").write_text(home, encoding="utf8")

archive = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("pglite.tgz")
if not archive.exists():
    with urlopen(f"https://registry.npmjs.org/@electric-sql/pglite/-/pglite-{VERSION}.tgz", timeout=60) as response:
        archive.write_bytes(response.read())
if base64.b64encode(hashlib.sha512(archive.read_bytes()).digest()).decode() != INTEGRITY:
    raise ValueError("Unexpected PGlite archive digest")
vendor = out/"pg"
vendor.mkdir(exist_ok=True)
with tarfile.open(archive) as tar:
    for item in tar:
        path = Path(item.name)
        if item.isfile() and (item.name == "package/LICENSE" or
            (path.parent == Path("package/dist") and path.suffix in (".js",".data",".wasm"))):
            (vendor/path.name).write_bytes(tar.extractfile(item).read())
