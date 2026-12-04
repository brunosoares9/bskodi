#!/usr/bin/env python3
"""Organiza ZIPs de incoming/ em docs/ e gera addons.xml, addons.xml.md5 e index.html."""
import hashlib
import html
import re
import shutil
import sys
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
INCOMING = ROOT / "incoming"
OUT = ROOT / "docs"
KEEP = 3                      # versões mantidas por addon
MAX_XML = 1024 * 1024         # limite de leitura do addon.xml
ID_RE = re.compile(r"^[A-Za-z0-9_.\-]+$")
ASSETS = {"icon.png", "fanart.jpg"}


def vkey(v: str):
    """Chave de comparação de versão (1.10.0 > 1.9.0)."""
    return [(0, int(p), "") if p.isdigit() else (-1, 0, p)
            for p in re.split(r"[.\-+~]", v) if p]


def read_addon(zip_path: Path):
    """Retorna (id, version, xml_text) lendo só <pasta>/addon.xml."""
    with zipfile.ZipFile(zip_path) as z:
        for info in z.infolist():
            if re.fullmatch(r"[^/]+/addon\.xml", info.filename):
                if info.file_size > MAX_XML:
                    raise ValueError("addon.xml grande demais")
                text = z.read(info).decode("utf-8")
                root = ET.fromstring(text)
                aid, ver = root.get("id", ""), root.get("version", "")
                folder = info.filename.split("/")[0]
                if not aid or not ver or not ID_RE.match(aid) or not ID_RE.match(ver):
                    raise ValueError("id/versão inválidos no addon.xml")
                if folder != aid:
                    raise ValueError(f"pasta '{folder}' diferente do id '{aid}'")
                return aid, ver, text
    raise ValueError("addon.xml não encontrado em <id>/addon.xml")


def ingest():
    for zp in sorted(INCOMING.glob("*.zip")):
        try:
            aid, ver, _ = read_addon(zp)
        except Exception as e:
            print(f"::warning::{zp.name} rejeitado: {e}")
            rej = INCOMING / "rejected"
            rej.mkdir(exist_ok=True)
            shutil.move(str(zp), str(rej / zp.name))
            continue
        dest_dir = OUT / aid
        dest_dir.mkdir(parents=True, exist_ok=True)
        dest = dest_dir / f"{aid}-{ver}.zip"
        shutil.move(str(zp), str(dest))
        print(f"OK {zp.name} -> {dest.relative_to(ROOT)}")


def zips_sorted(addon_dir: Path):
    out = []
    for z in addon_dir.glob("*.zip"):
        try:
            aid, ver, _ = read_addon(z)
            out.append((vkey(ver), ver, z))
        except Exception as e:
            print(f"::warning::{z} ignorado: {e}")
    out.sort(key=lambda t: t[0])
    return out


def prune_and_assets(addon_dir: Path, items):
    for _, _, old in items[:-KEEP]:
        old.unlink()
        print(f"removida versão antiga {old.name}")
    latest = items[-1][2]
    with zipfile.ZipFile(latest) as z:
        for info in z.infolist():
            name = Path(info.filename).name.lower()
            if name in ASSETS and not info.is_dir() and info.file_size < 10 * 1024 * 1024:
                with z.open(info) as src, open(addon_dir / name, "wb") as dst:
                    shutil.copyfileobj(src, dst)


def write_index(directory: Path, title: str):
    """Listagem estilo Apache (uma entrada por linha) que o Kodi consegue navegar."""
    lines = []
    if directory != OUT:
        lines.append('<a href="../">../</a>')
    for child in sorted(directory.iterdir(), key=lambda c: (c.is_file(), c.name)):
        if child.name in ("index.html", ".nojekyll"):
            continue
        name = child.name + ("/" if child.is_dir() else "")
        lines.append(f'<a href="{html.escape(name)}">{html.escape(name)}</a>')
    body = "\n".join(lines)
    (directory / "index.html").write_text(
        f"<html><head><title>Index of {title}</title></head><body>"
        f"<h1>Index of {title}</h1><pre>\n{body}\n</pre></body></html>",
        encoding="utf-8")


def write_indexes():
    write_index(OUT, "/")
    for d in OUT.iterdir():
        if d.is_dir():
            write_index(d, f"/{d.name}/")


def build():
    root = ET.Element("addons")
    rows = []
    for addon_dir in sorted(p for p in OUT.iterdir() if p.is_dir()):
        items = zips_sorted(addon_dir)
        if not items:
            continue
        prune_and_assets(addon_dir, items)
        _, ver, latest = items[-1]
        aid, _, xml_text = read_addon(latest)
        root.append(ET.fromstring(xml_text))
        rows.append((aid, ver, latest.relative_to(OUT).as_posix()))

    ET.indent(root, space="  ")
    data = ('<?xml version="1.0" encoding="UTF-8"?>\n'
            + ET.tostring(root, encoding="unicode")).encode("utf-8")
    (OUT / "addons.xml").write_bytes(data)
    (OUT / "addons.xml.md5").write_text(hashlib.md5(data).hexdigest())

    write_indexes()
    print(f"addons.xml gerado com {len(rows)} addon(s)")


if __name__ == "__main__":
    INCOMING.mkdir(exist_ok=True)
    OUT.mkdir(exist_ok=True)
    ingest()
    build()
    sys.exit(0)
