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


SITE_NAME = "BsKodi"

CSS = """
:root{--bg:#0b0b12;--card:#15151f;--card2:#1c1c2a;--line:#2a2a3d;--text:#e8e8f0;--muted:#8b8ba3;--accent:#e50914}
@media (prefers-color-scheme:light){:root{--bg:#f4f4f8;--card:#fff;--card2:#f0f0f6;--line:#e1e1ea;--text:#1a1a24;--muted:#6b6b80}}
*{box-sizing:border-box;margin:0;padding:0}
body{background:radial-gradient(1200px 500px at 50% -200px,rgba(229,9,20,.18),transparent),var(--bg);color:var(--text);
font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Helvetica,Arial,sans-serif;min-height:100vh;line-height:1.5}
main{max-width:760px;margin:0 auto;padding:48px 20px 40px}
.brand{display:flex;align-items:center;gap:14px;margin-bottom:6px}
.logo{width:46px;height:46px;border-radius:12px;background:linear-gradient(135deg,var(--accent),#8a050c);display:grid;place-items:center;
font-weight:800;color:#fff;font-size:18px;box-shadow:0 6px 24px rgba(229,9,20,.35)}
h1{font-size:28px;letter-spacing:.5px}
.sub{color:var(--muted);margin-bottom:28px}
h2{font-size:13px;text-transform:uppercase;letter-spacing:1.5px;color:var(--muted);margin:26px 0 12px;font-weight:600}
.box{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:18px}
.urlrow{display:flex;gap:10px;align-items:center;flex-wrap:wrap;margin-top:10px}
code{flex:1;min-width:200px;background:var(--card2);border:1px solid var(--line);border-radius:8px;padding:10px 12px;
font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;font-size:13px;color:var(--accent);word-break:break-all}
button{background:var(--accent);color:#fff;border:0;border-radius:8px;padding:10px 18px;font-weight:600;cursor:pointer;font-size:14px}
button:hover{filter:brightness(1.12)}
ol{margin:10px 0 0 20px;color:var(--muted);font-size:14px}
ol li{margin-bottom:4px}
.list{display:grid;gap:8px;white-space:normal;font-family:inherit;font-size:15px}
.list a{display:flex;align-items:center;gap:12px;padding:13px 16px;background:var(--card);border:1px solid var(--line);
border-radius:12px;color:var(--text);text-decoration:none;word-break:break-all;transition:.15s}
.list a:hover{border-color:var(--accent);background:var(--card2);transform:translateX(3px)}
.list a::before{content:"\\1F4C4";font-size:18px;flex:none}
.list a[href$="/"]::before{content:"\\1F4C1"}
.list a[href="../"]::before{content:"\\2B05\\FE0F"}
.list a[href$=".zip"]::before{content:"\\1F4E6"}
.list a[href$=".xml"]::before,.list a[href$=".md5"]::before{content:"\\1F9FE"}
.list a[href$=".png"]::before,.list a[href$=".jpg"]::before{content:"\\1F5BC\\FE0F"}
footer{margin-top:34px;text-align:center;color:var(--muted);font-size:12px}
"""

ROOT_BOX = """<h2>URL da fonte (Kodi)</h2>
<div class="box">
<div class="urlrow"><code id="u">...</code><button onclick="navigator.clipboard.writeText(document.getElementById('u').textContent);this.textContent='Copiado!'">Copiar</button></div>
<ol>
<li>Kodi: Gerenciador de arquivos &rsaquo; Adicionar fonte &rsaquo; cole a URL acima</li>
<li>Add-ons &rsaquo; Instalar de arquivo ZIP &rsaquo; escolha a fonte &rsaquo; repository.*</li>
<li>Depois: Instalar de repositório &rsaquo; escolha o addon</li>
</ol>
</div>
<script>document.getElementById('u').textContent=location.origin+location.pathname</script>
"""


def write_index(directory: Path, title: str):
    """Listagem navegável pelo Kodi (uma <a> por linha, sem links extras) com visual moderno."""
    lines = []
    if directory != OUT:
        lines.append('<a href="../">../</a>')
    for child in sorted(directory.iterdir(), key=lambda c: (c.is_file(), c.name)):
        if child.name in ("index.html", ".nojekyll"):
            continue
        name = child.name + ("/" if child.is_dir() else "")
        lines.append(f'<a href="{html.escape(name)}">{html.escape(name)}</a>')
    body = "\n".join(lines)
    extra = ROOT_BOX if directory == OUT else ""
    page = (
        '<!DOCTYPE html>\n<html lang="pt-BR"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        f"<title>Index of {html.escape(title)}</title><style>{CSS}</style></head><body><main>\n"
        f'<div class="brand"><div class="logo">{SITE_NAME[:2]}</div><h1>{SITE_NAME}</h1></div>\n'
        '<p class="sub">Repositório de addons para Kodi</p>\n'
        f"{extra}"
        f"<h2>Index of {html.escape(title)}</h2>\n"
        f'<pre class="list">\n{body}\n</pre>\n'
        f"<footer>{SITE_NAME} &middot; atualizado automaticamente</footer>\n"
        "</main></body></html>\n"
    )
    (directory / "index.html").write_text(page, encoding="utf-8")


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
