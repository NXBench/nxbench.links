import json
import urllib.request

# Reemplaza esta URL por la URL RAW exacta del JSON en starkillervv/switch-ports-daily
SOURCE_URL = "https://raw.githubusercontent.com/starkillervv/switch-ports-daily/main/data.json"
OUTPUT_FILE = "ports.json"

def main():
    try:
        req = urllib.request.Request(SOURCE_URL, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=15) as response:
            remote_data = json.loads(response.read().decode("utf-8"))
    except Exception as e:
        print(f"Error al descargar el catálogo remoto: {e}")
        return

    # Si ya tienes un ports.json local, cargamos tus entradas para fusionarlas
    try:
        with open(OUTPUT_FILE, "r", encoding="utf-8") as f:
            local_data = json.load(f)
    except FileNotFoundError:
        local_data = []

    # Si la estructura es una lista de objetos, evitamos duplicados por nombre/id
    if isinstance(remote_data, list) and isinstance(local_data, list):
        existing_keys = {item.get("name") or item.get("title") for item in local_data}
        added = 0
        for item in remote_data:
            key = item.get("name") or item.get("title")
            if key and key not in existing_keys:
                local_data.append(item)
                existing_keys.add(key)
                added += 1
        final_data = local_data
        print(f"Sincronización completada. Nuevos ports añadidos: {added}")
    else:
        # Si el JSON remoto tiene otra estructura, lo guarda tal cual
        final_data = remote_data
        print("Catálogo sobrescrito con el remoto.")

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(final_data, f, ensure_ascii=False, indent=2)

if __name__ == "__main__":
    main()
