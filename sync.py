import json
import re
import time
import urllib.parse
import urllib.request

SOURCE_URL = "https://raw.githubusercontent.com/StarkillerVv/switch-ports-daily/main/CATALOGUE.md"
OUTPUT_FILE = "ports.json"


def fetch_cover_image(game_name):
    # Limpiar el nombre para mejorar la búsqueda (quitar paréntesis, guiones, versiones)
    clean_name = re.sub(r"\(.*?\)", "", game_name).split(" - ")[0].split(":")[0].strip()
    if not clean_name:
        clean_name = game_name.strip()

    query = urllib.parse.quote(clean_name)
    try:
        url = f"https://store.steampowered.com/api/storesearch/?term={query}&l=english&cc=US"
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=6) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            if data.get("total", 0) > 0:
                app_id = data["items"][0]["id"]
                return f"https://cdn.akamai.steamstatic.com/steam/apps/{app_id}/header.jpg"
    except Exception:
        pass
    return ""


def parse_markdown_catalogue(md_text):
    items = []
    seen = set()

    # 1. Leer filas de tablas Markdown: | Nombre | ... |
    for line in md_text.splitlines():
        stripped = line.strip()
        if not stripped.startswith("|") or not stripped.endswith("|"):
            continue
        if re.match(r"^\|[\s\-:|]+\|$", stripped):
            continue

        cols = [c.strip() for c in stripped.strip("|").split("|")]
        if len(cols) < 2:
            continue

        first_col = cols[0]
        if first_col.lower() in ("game", "title", "name", "port", "juego", "nombre", "project"):
            continue

        link_match = re.search(r"\[([^\]]+)\]\((https?://[^)]+)\)", stripped)
        name_match = re.search(r"\[([^\]]+)\]\(", first_col)
        name = name_match.group(1).strip() if name_match else re.sub(r"[*_`]", "", first_col).strip()
        repo = link_match.group(2).strip() if link_match else ""

        if not name or name.lower() in seen:
            continue
        seen.add(name.lower())

        status = cols[1] if len(cols) > 1 and cols[1] else "Jugable"
        platform = cols[2] if len(cols) > 2 and cols[2] else "PC"
        desc = " · ".join(re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", c) for c in cols[1:] if c)

        items.append({
            "name": name,
            "image": "",
            "status": status[:35],
            "platform": platform[:35],
            "author": "StarkillerVv / Comunidad",
            "performance": "",
            "repo": repo,
            "path": "",
            "description": desc,
        })

    # 2. Si no encontró tablas, buscar listas con enlaces: - [Nombre](https://...) descripción
    if not items:
        for line in md_text.splitlines():
            m = re.match(r"^\s*[-*]\s+\[([^\]]+)\]\((https?://[^)]+)\)\s*(.*)$", line)
            if not m:
                continue
            name, repo, rest = m.group(1).strip(), m.group(2).strip(), m.group(3).strip(" -—:")
            if name.lower() in seen:
                continue
            seen.add(name.lower())
            items.append({
                "name": name,
                "image": "",
                "status": "Jugable",
                "platform": "PC",
                "author": "StarkillerVv / Comunidad",
                "performance": "",
                "repo": repo,
                "path": "",
                "description": rest,
            })

    return items


def main():
    req = urllib.request.Request(SOURCE_URL, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=20) as response:
        md_text = response.read().decode("utf-8", errors="replace")

    remote_items = parse_markdown_catalogue(md_text)
    print(f"Entradas detectadas en CATALOGUE.md: {len(remote_items)}")

    try:
        with open(OUTPUT_FILE, "r", encoding="utf-8") as f:
            local_items = json.load(f)
            if not isinstance(local_items, list):
                local_items = []
    except FileNotFoundError:
        local_items = []

    existing = {str(item.get("name", "")).lower() for item in local_items}
    added = 0
    for item in remote_items:
        key = item["name"].lower()
        if key and key not in existing:
            local_items.append(item)
            existing.add(key)
            added += 1

    # Buscar carátulas para las entradas que aún no tengan imagen
    images_added = 0
    for item in local_items:
        if not item.get("image"):
            cover = fetch_cover_image(item.get("name", ""))
            if cover:
                item["image"] = cover
                images_added += 1
            time.sleep(0.15)  # Pausa breve para evitar límites de Steam

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(local_items, f, ensure_ascii=False, indent=2)

    print(
        f"Guardado {OUTPUT_FILE} con {len(local_items)} ports totales "
        f"({added} nuevos, {images_added} carátulas añadidas)."
    )


if __name__ == "__main__":
    main()
