import json
import math
import os
import urllib.request
from datetime import datetime, timezone

TOKEN = os.environ.get("FOOTBALL_DATA_TOKEN", "").strip()
URL_FINISHED = "https://api.football-data.org/v4/competitions/PL/matches?status=FINISHED"
URL_SCHEDULED = "https://api.football-data.org/v4/competitions/PL/matches?status=SCHEDULED"


def poisson_pmf(k, lam):
    return (math.pow(lam, k) * math.exp(-lam)) / math.factorial(k)


def calcular_1x2(lam_h, lam_a, max_goles=6):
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


def consultar_api(url):
    if not TOKEN:
        raise RuntimeError("Falta configurar FOOTBALL_DATA_TOKEN en GitHub Secrets.")
    req = urllib.request.Request(url, headers={"X-Auth-Token": TOKEN})
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def calcular_estadisticas_equipos(matches_finished):
    home_gf, home_ga, home_pj = {}, {}, {}
    away_gf, away_ga, away_pj = {}, {}, {}
    total_home_goals = 0
    total_away_goals = 0
    total_matches = 0

    for m in matches_finished:
        score = m.get("score", {}).get("fullTime", {})
        gh = score.get("home")
        ga = score.get("away")
        home = m.get("homeTeam", {}).get("name")
        away = m.get("awayTeam", {}).get("name")

        if gh is None or ga is None or not home or not away:
            continue

        home_gf[home] = home_gf.get(home, 0) + gh
        home_ga[home] = home_ga.get(home, 0) + ga
        home_pj[home] = home_pj.get(home, 0) + 1

        away_gf[away] = away_gf.get(away, 0) + ga
        away_ga[away] = away_ga.get(away, 0) + gh
        away_pj[away] = away_pj.get(away, 0) + 1

        total_home_goals += gh
        total_away_goals += ga
        total_matches += 1

    avg_home_goals = (total_home_goals / total_matches) if total_matches > 0 else 1.5
    avg_away_goals = (total_away_goals / total_matches) if total_matches > 0 else 1.15

    return {
        "home_gf": home_gf,
        "home_ga": home_ga,
        "home_pj": home_pj,
        "away_gf": away_gf,
        "away_ga": away_ga,
        "away_pj": away_pj,
        "avg_home_goals": avg_home_goals,
        "avg_away_goals": avg_away_goals,
    }


def estimar_lambdas(local, visitante, stats):
    avg_h = stats["avg_home_goals"]
    avg_a = stats["avg_away_goals"]

    pj_h = stats["home_pj"].get(local, 0)
    pj_a = stats["away_pj"].get(visitante, 0)

    att_h = (stats["home_gf"].get(local, 0) / pj_h) / avg_h if pj_h > 0 else 1.0
    def_h = (stats["home_ga"].get(local, 0) / pj_h) / avg_a if pj_h > 0 else 1.0

    att_a = (stats["away_gf"].get(visitante, 0) / pj_a) / avg_a if pj_a > 0 else 1.0
    def_a = (stats["away_ga"].get(visitante, 0) / pj_a) / avg_h if pj_a > 0 else 1.0

    lam_local = max(0.15, min(5.0, att_h * def_a * avg_h))
    lam_visitante = max(0.15, min(5.0, att_a * def_h * avg_a))
    return round(lam_local, 2), round(lam_visitante, 2)


def construir_predicciones():
    data_fin = consultar_api(URL_FINISHED)
    data_sch = consultar_api(URL_SCHEDULED)

    stats = calcular_estadisticas_equipos(data_fin.get("matches", []))
    partidos_salida = []

    for match in data_sch.get("matches", [])[:15]:
        local = match.get("homeTeam", {}).get("name", "Local")
        visitante = match.get("awayTeam", {}).get("name", "Visitante")
        lam_l, lam_v = estimar_lambdas(local, visitante, stats)
        p_loc, p_emp, p_vis = calcular_1x2(lam_l, lam_v)

        partidos_salida.append({
            "local": local,
            "visitante": visitante,
            "lambda_local": lam_l,
            "lambda_visitante": lam_v,
            "prob_local": p_loc,
            "prob_empate": p_emp,
            "prob_visitante": p_vis,
        })

    return partidos_salida


def main():
    partidos = construir_predicciones()
    os.makedirs("data", exist_ok=True)
    salida = {
        "actualizado": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "partidos": partidos,
    }
    with open("data/predicciones.json", "w", encoding="utf-8") as f:
        json.dump(salida, f, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()
    
