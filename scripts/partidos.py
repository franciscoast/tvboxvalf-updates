"""Partidos: arma partidos.json con los partidos de los proximos dias de todos los torneos, para el launcher.

Fuente: el marcador publico de ESPN (un pedido por torneo y por dia). Uso:
    python partidos.py [salida.json] [dias]
Por defecto escribe publicar/tvboxvalf-updates/partidos/partidos.json con 10 dias (ayer incluido, para resultados).
"""
import datetime as dt
import gzip
import json
import os
import sys
import urllib.request

# (codigo ESPN, nombre que ve el cliente, orden)
TORNEOS = [
    ("arg.1", "Liga Profesional"),
    ("arg.copa", "Copa Argentina"),
    ("arg.2", "Primera Nacional"),
    ("conmebol.libertadores", "Copa Libertadores"),
    ("conmebol.sudamericana", "Copa Sudamericana"),
    ("fifa.worldq.conmebol", "Eliminatorias"),
    ("conmebol.america", "Copa América"),
    ("fifa.world", "Mundial"),
    ("fifa.cwc", "Mundial de Clubes"),
    ("fifa.friendly", "Amistosos"),
    ("uefa.champions", "Champions League"),
    ("uefa.europa", "Europa League"),
    ("esp.1", "LaLiga"),
    ("eng.1", "Premier League"),
    ("ita.1", "Serie A"),
    ("ger.1", "Bundesliga"),
    ("fra.1", "Ligue 1"),
    ("bra.1", "Brasileirão"),
    ("ksa.1", "Liga Saudí"),
    ("usa.1", "MLS"),
]

API = "https://site.api.espn.com/apis/site/v2/sports/soccer/{}/scoreboard?dates={}"


def bajar(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0", "Accept-Encoding": "gzip"})
    with urllib.request.urlopen(req, timeout=20) as r:
        data = r.read()
        if r.headers.get("Content-Encoding") == "gzip" or data[:2] == b"\x1f\x8b":
            data = gzip.decompress(data)
    return json.loads(data.decode("utf-8"))


def equipo(c):
    t = c.get("team", {})
    return {
        "id": t.get("id", ""),
        "name": t.get("displayName") or t.get("name", ""),
        "short": t.get("abbreviation", ""),
        "logo": t.get("logo", ""),
        "score": c.get("score", ""),
    }


def main():
    salida = sys.argv[1] if len(sys.argv) > 1 else os.path.join("publicar", "tvboxvalf-updates", "partidos", "partidos.json")
    dias = int(sys.argv[2]) if len(sys.argv) > 2 else 10
    hoy = dt.date.today()
    torneos, partidos, vistos = [], [], set()
    for codigo, nombre in TORNEOS:
        logo, hay = "", False
        for d in range(-1, dias - 1):
            fecha = (hoy + dt.timedelta(days=d)).strftime("%Y%m%d")
            try:
                js = bajar(API.format(codigo, fecha))
            except Exception as e:  # un torneo o dia caido no frena el resto
                print("  falla", codigo, fecha, e)
                continue
            if not logo:
                for lg in js.get("leagues", []):
                    for l in lg.get("logos", []):
                        logo = logo or l.get("href", "")
            for ev in js.get("events", []):
                if ev["id"] in vistos:
                    continue
                vistos.add(ev["id"])
                comp = ev["competitions"][0]
                cs = comp.get("competitors", [])
                home = next((c for c in cs if c.get("homeAway") == "home"), cs[0] if cs else {})
                away = next((c for c in cs if c.get("homeAway") == "away"), cs[1] if len(cs) > 1 else {})
                st = ev.get("status", {}).get("type", {})
                tv = []
                for b in comp.get("broadcasts", []):
                    tv += b.get("names", [])
                partidos.append({
                    "id": ev["id"],
                    "comp": codigo,
                    "date": ev["date"],
                    "state": st.get("state", "pre"),          # pre | in | post
                    "detail": st.get("shortDetail", ""),
                    "home": equipo(home),
                    "away": equipo(away),
                    "venue": comp.get("venue", {}).get("fullName", ""),
                    "tv": "",   # ESPN lists US channels (ESPN+, Paramount+): not what Argentina sees
                })
                hay = True
        if hay:
            torneos.append({"id": codigo, "name": nombre, "logo": logo})
        print(f"{nombre}: {sum(1 for p in partidos if p['comp'] == codigo)} partidos")
    partidos.sort(key=lambda p: p["date"])
    os.makedirs(os.path.dirname(salida) or ".", exist_ok=True)
    out = {"updated": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%MZ"), "competitions": torneos, "matches": partidos}
    with open(salida, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, separators=(",", ":"))
    print(f"Listo: {len(partidos)} partidos en {salida} ({os.path.getsize(salida) // 1024} KB)")


if __name__ == "__main__":
    main()
