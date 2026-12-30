import concurrent.futures
import json
import re
import urllib.parse
import urllib.request

SOURCE_URL = "https://raw.githubusercontent.com/StarkillerVv/switch-ports-daily/main/CATALOGUE.md"
OUTPUT_FILE = "ports.json"

# Alias comunes para mejorar la búsqueda automática
GAME_ALIASES = {
    "gta v": "Grand Theft Auto V",
    "gta 5": "Grand Theft Auto V",
    "gta iv": "Grand Theft Auto IV",
    "gta 4": "Grand Theft Auto IV",
    "gta sa": "Grand Theft Auto San Andreas",
    "gta vc": "Grand Theft Auto Vice City",
    "sm64": "Super Mario 64",
    "oot": "The Legend of Zelda Ocarina of Time",
    "mm": "The Legend of Zelda Majora's Mask",
    "cod": "Call of Duty",
    "nfsu2": "Need for Speed Underground 2",
    "nfsmw": "Need for Speed Most Wanted",
    "re2": "Resident Evil 2",
    "re4": "Resident Evil 4",
    "sh2": "Silent Hill 2",
    "hl2": "Half-Life 2",
    "tf2": "Team Fortress 2",
}

# Carátulas fijas garantizadas (CDN oficial de Steam / Wikimedia)
FIXED_COVERS = {
    "grand theft auto v": "https://cdn.akamai.steamstatic.com/steam/apps/271590/header.jpg",
    "grand theft auto iv": "https://cdn.akamai.steamstatic.com/steam/apps/12210/header.jpg",
    "grand theft auto san andreas": "https://cdn.akamai.steamstatic.com/steam/apps/12120/header.jpg",
    "grand theft auto vice city": "https://cdn.akamai.steamstatic.com/steam/apps/12110/header.jpg",
    "minecraft": "https://upload.wikimedia.org/wikipedia/en/5/51/Minecraft_cover.png",
    "super mario 64": "https://upload.wikimedia.org/wikipedia/en/6/6a/Super_Mario_64_box_cover.jpg",
    "the legend of zelda ocarina of time": "https://upload.wikimedia.org/wikipedia/en/5/57/The_Legend_of_Zelda_Ocarina_of_Time.jpg",
    "half-life 2": "https://cdn.akamai.steamstatic.com/steam/apps/220/header.jpg",
    "portal": "https://cdn.akamai.steamstatic.com/steam/apps/400/header.jpg",
    "portal 2": "https://cdn.akamai.steamstatic.com/steam/apps/620/header.jpg",
    "hollow knight": "https://cdn.akamai.steamstatic.com/steam/apps/367520/header.jpg",
    "celeste": "https://cdn.akamai.steamstatic.com/steam/apps/504230/header.jpg",
    "undertale": "https://cdn.akamai.steamstatic.com/steam/apps/391540/header.jpg",
    "cuphead": "https://cdn.akamai.steamstatic.com/steam/apps/268910/header.jpg",
    "stardew valley": "https://cdn.akamai.steamstatic.com/steam/apps/413150/header.jpg",
    "terraria": "https://cdn.akamai.steamstatic.com/steam/apps/105600/header.jpg",
}


def fetch_json(url, timeout=8):
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "Accept": "application/json",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def clean_game_title(raw_name):
    name = re.sub(r"\(.*?\)|\[.*?\]", "", raw_name)
    name = re.split(r"[,;/|—]", name)[0].strip()
    name = re.sub(r"[*_`\"']", "", name).strip()
    low = name.lower()
    return GAME_ALIASES.get(low, name)


def fetch_cover_image(game_name):
    clean_name = clean_game_title(game_name)
    if not clean_name:
        return ""

    low = clean_name.lower()
    # 0. Carátula fija si la tenemos (instantáneo y 100% fiable)
    if low in FIXED_COVERS:
        return FIXED_COVERS[low]
    for key, cover_url in FIXED_COVERS.items():
        if key in low:
            return cover_url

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
    for suffix in (" video game", ""):
        try:
            wiki_q = urllib.parse.quote(f"{clean_name}{suffix}")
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
        low_line = stripped.lower()

        # Ignorar cabeceras y avisos / disclaimers
        if first_col.lower() in ("game", "title", "name", "port", "juego", "nombre", "project"):
            continue
        if any(bad in low_line for bad in ("disclaimer", "social-media", "paid nsp", "ripped off", "telegram")):
            continue

        link_match = re.search(r"\[([^\]]+)\]\((https?://[^)]+)\)", stripped)
        name_match = re.search(r"\[([^\]]+)\]\(", first_col)
        raw_name = name_match.group(1).strip() if name_match else re.sub(r"[*_`]", "", first_col).strip()
        repo = link_match.group(2).strip() if link_match else ""

        if not raw_name or raw_name.lower() in seen:
            continue
        seen.add(raw_name.lower())

        display_name = clean_game_title(raw_name) or raw_name
        platform = re.sub(r"[*_`]", "", cols[1]).strip() if len(cols) > 1 and cols[1] else "PC"
        full_text = " · ".join(re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", c) for c in cols[1:] if c)
        ft_low = full_text.lower()

        if any(k in ft_low for k in ("playable", "working", "complete", "stable", "released", "✅", "🟢")):
            status = "Jugable"
        elif any(k in ft_low for k in ("beta", "alpha", "partial", "early", "testing", "🟡")):
            status = "Beta"
        else:
            status = "WIP"

        # Puntuación base de popularidad
        base_pop = 0
        if "grand theft auto" in display_name.lower() or "minecraft" in display_name.lower():
            base_pop = 5000
        elif status == "Jugable":
            base_pop = 100

        items.append({
            "name": display_name,
            "image": "",
            "status": status,
            "platform": platform[:40],
            "author": "StarkillerVv / Comunidad",
            "performance": "",
            "repo": repo,
            "path": "",
            "stars": base_pop,
            "description": full_text,
        })

    return items


def main():
    req = urllib.request.Request(SOURCE_URL, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=20) as response:
        md_text = response.read().decode("utf-8", errors="replace")

    remote_items = parse_markdown_catalogue(md_text)
    print(f"Entradas limpias detectadas en CATALOGUE.md: {len(remote_items)}", flush=True)

    old_images = {}
    try:
        with open(OUTPUT_FILE, "r", encoding="utf-8") as f:
            old_data = json.load(f)
            if isinstance(old_data, list):
                for item in old_data:
                    if item.get("name") and item.get("image"):
                        old_images[clean_game_title(item["name"]).lower()] = item["image"]
    except FileNotFoundError:
        pass

    for item in remote_items:
        cached = old_images.get(item["name"].lower())
        if cached:
            item["image"] = cached

    missing = [item for item in remote_items if not item.get("image")]
    print(f"Buscando carátulas para {len(missing)} juegos...", flush=True)

    images_added = 0
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as executor:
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
                print(f"Carátulas: {i}/{len(missing)} ({images_added} encontradas)", flush=True)

    remote_items.sort(key=lambda x: (x.get("stars", 0), 1 if x.get("status") == "Jugable" else 0), reverse=True)

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(remote_items, f, ensure_ascii=False, indent=2)

    print(f"Listo: {OUTPUT_FILE} guardado con {len(remote_items)} ports.", flush=True)


if __name__ == "__main__":
    main()
