import concurrent.futures
import json
import re
import urllib.parse
import urllib.request

SOURCE_URL = "https://raw.githubusercontent.com/StarkillerVv/switch-ports-daily/main/CATALOGUE.md"
OUTPUT_FILE = "ports.json"


def fetch_json(url, timeout=6):
    req = urllib.request.Request(url, headers={"User-Agent": "NXBenchLinks/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def fetch_cover_image(game_name):
    clean_name = re.sub(r"\(.*?\)|\[.*?\]", "", game_name).split(" - ")[0].split(":")[0].strip()
    if not clean_name:
        clean_name = game_name.strip()

    query = urllib.parse.quote(clean_name)

    # 1. Buscar en Steam
    try:
        data = fetch_json(f"https://store.steampowered.com/api/storesearch/?term={query}&l=english&cc=US")
        if data.get("total", 0) > 0:
            app_id = data["items"][0]["id"]
            return f"https://cdn.akamai.steamstatic.com/steam/apps/{app_id}/header.jpg"
    except Exception:
        pass

    # 2. Respaldo en Wikipedia
    try:
        wiki_q = urllib.parse.quote(f"{clean_name} video game")
        data = fetch_json(
            f"https://en.wikipedia.org/w/api.php?action=query&generator=search&gsrsearch={wiki_q}"
            f"&gsrlimit=1&prop=pageimages&piprop=thumbnail&pithumbsize=500&format=json"
        )
        pages = data.get("query", {}).get("pages", {})
        for page in pages.values():
            thumb = page.get("thumbnail", {}).get("source")
            if thumb:
                return thumb
    except Exception:
        pass

    return ""


def parse_markdown_catalogue(md_text):
    items = []
    seen = set()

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

        # Saltar filas de avisos o disclaimers del principio del catálogo
        if "disclaimer" in stripped.lower() or "social-media" in first_col.lower():
            continue

        link_match = re.search(r"\[([^\]]+)\]\((https?://[^)]+)\)", stripped)
        name_match = re.search(r"\[([^\]]+)\]\(", first_col)
        name = name_match.group(1).strip() if name_match else re.sub(r"[*_`]", "", first_col).strip()
        repo = link_match.group(2).strip() if link_match else ""

        if not name or name.lower() in seen:
            continue
        seen.add(name.lower())

        # Columna 1 = plataforma/año, Columna 2 = método, resto = notas/estado
        platform = re.sub(r"[*_`]", "", cols[1]).strip() if len(cols) > 1 and cols[1] else "PC"
        full_text = " · ".join(re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", c) for c in cols[1:] if c)
        ft_low = full_text.lower()

        # Detectar el estado real leyendo toda la fila
        if any(k in ft_low for k in ("playable", "working", "complete", "stable", "released", "✅", "🟢")):
            status = "Jugable"
        elif any(k in ft_low for k in ("beta", "alpha", "partial", "early", "testing", "🟡")):
            status = "Beta"
        else:
            status = "WIP"

        items.append({
            "name": name,
            "image": "",
            "status": status,
            "platform": platform[:40],
            "author": "StarkillerVv / Comunidad",
            "performance": "",
            "repo": repo,
            "path": "",
            "description": full_text,
        })

    return items


def main():
    req = urllib.request.Request(SOURCE_URL, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=20) as response:
        md_text = response.read().decode("utf-8", errors="replace")

    remote_items = parse_markdown_catalogue(md_text)
    print(f"Entradas limpias detectadas en CATALOGUE.md: {len(remote_items)}", flush=True)

    # Cargar caché de imágenes si ya existe un ports.json anterior
    old_images = {}
    try:
        with open(OUTPUT_FILE, "r", encoding="utf-8") as f:
            old_data = json.load(f)
            if isinstance(old_data, list):
                for item in old_data:
                    if item.get("name") and item.get("image"):
                        old_images[item["name"].lower()] = item["image"]
    except FileNotFoundError:
        pass

    for item in remote_items:
        cached = old_images.get(item["name"].lower())
        if cached:
            item["image"] = cached

    missing = [item for item in remote_items if not item.get("image")]
    print(f"Buscando carátulas para {len(missing)} juegos...", flush=True)

    images_added = 0
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as executor:
        future_to_item = {executor.submit(fetch_cover_image, item["name"]): item for item in missing}
        for i, future in enumerate(concurrent.futures.as_completed(future_to_item), 1):
            item = future_to_item[future]
            try:
                cover = future.result()
                if cover:
                    item["image"] = cover
                    images_added += 1
            except Exception:
                pass
            if i % 25 == 0 or i == len(missing):
                print(f"Progreso: {i}/{len(missing)} ({images_added} carátulas encontradas)", flush=True)

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(remote_items, f, ensure_ascii=False, indent=2)

    print(
        f"Listo: {OUTPUT_FILE} regenerado con {len(remote_items)} ports "
        f"({images_added} carátulas nuevas).",
        flush=True,
    )


if __name__ == "__main__":
    main()
