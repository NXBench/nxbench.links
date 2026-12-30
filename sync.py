import json
import re
import urllib.request

SOURCE_URL = "https://raw.githubusercontent.com/StarkillerVv/switch-ports-daily/main/CATALOGUE.md"
OUTPUT_FILE = "ports.json"


def parse_markdown_catalogue(md_text):
    items = []
    seen = set()

    # 1. Intentar leer filas de tablas Markdown: | Nombre | ... |
    for line in md_text.splitlines():
        stripped = line.strip()
        if not stripped.startswith("|") or not stripped.endswith("|"):
            continue
        # Ignorar separadores | --- | --- |
        if re.match(r"^\|[\s\-:|]+\|$", stripped):
            continue

        cols = [c.strip() for c in stripped.strip("|").split("|")]
        if len(cols) < 2:
            continue

        first_col = cols[0]
        # Ignorar cabeceras típicas
        if first_col.lower() in ("game", "title", "name", "port", "juego", "nombre", "project"):
            continue

        # Extraer nombre y URL si viene en formato [Nombre](https://...)
        link_match = re.search(r"\[([^\]]+)\]\((https?://[^)]+)\)", stripped)
        name_match = re.search(r"\[([^\]]+)\]\(", first_col)
        name = name_match.group(1).strip() if name_match else re.sub(r"[*_`]", "", first_col).strip()
        repo = link_match.group(2).strip() if link_match else ""

        if not name or name.lower() in seen:
            continue
        seen.add(name.lower())

        # Usar columnas adicionales como estado/origen/descripción si existen
        status = cols[1] if len(cols) > 1 and cols[1] else "Jugable"
        platform = cols[2] if len(cols) > 2 and cols[2] else "PC"
        desc = " · ".join(re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", c) for c in cols[1:] if c)

        items.append({
            "name": name,
            "status": status[:25],
            "platform": platform[:25],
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

    # Fusionar con tu ports.json actual si ya existe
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

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(local_items, f, ensure_ascii=False, indent=2)

    print(f"Guardado {OUTPUT_FILE} con {len(local_items)} ports totales ({added} nuevos).")


if __name__ == "__main__":
    main()
