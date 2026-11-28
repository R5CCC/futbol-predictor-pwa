import json
import math
import os
import urllib.request
from datetime import datetime, timezone

TOKEN = os.environ.get("FOOTBALL_DATA_TOKEN", "").strip()
URL = "https://api.football-data.org/v4/competitions/PL/matches?status=SCHEDULED"


def poisson_pmf(k, lam):
    return (math.pow(lam, k) * math.exp(-lam)) / math.factorial(k)


def calcular_1x2(lam_h=1.55, lam_a=1.15, max_goles=6):
    p_home = 0.0
    p_draw = 0.0
    p_away = 0.0
    for h in range(max_goles + 1):
        ph = poisson_pmf(h, lam_h)
        for a in range(max_goles + 1):
            pa = poisson_pmf(a, lam_a)
            p = ph * pa
            if h > a:
                p_home += p
            elif h == a:
                p_draw += p
            else:
                p_away += p
    total = p_home + p_draw + p_away or 1.0
    return (
        round((p_home / total) * 100, 1),
        round((p_draw / total) * 100, 1),
        round((p_away / total) * 100, 1),
    )


def obtener_partidos():
    if not TOKEN:
        raise RuntimeError("Falta configurar FOOTBALL_DATA_TOKEN en GitHub Secrets.")
    req = urllib.request.Request(URL, headers={"X-Auth-Token": TOKEN})
    with urllib.request.urlopen(req, timeout=20) as resp:
        data = json.loads(resp.read().decode("utf-8"))

    partidos_salida = []
    for match in data.get("matches", [])[:15]:
        local = match.get("homeTeam", {}).get("name", "Local")
        visitante = match.get("awayTeam", {}).get("name", "Visitante")
        p_loc, p_emp, p_vis = calcular_1x2()
        partidos_salida.append({
            "local": local,
            "visitante": visitante,
            "prob_local": p_loc,
            "prob_empate": p_emp,
            "prob_visitante": p_vis,
        })
    return partidos_salida


def main():
    partidos = obtener_partidos()
    os.makedirs("data", exist_ok=True)
    salida = {
        "actualizado": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "partidos": partidos,
    }
    with open("data/predicciones.json", "w", encoding="utf-8") as f:
        json.dump(salida, f, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()
