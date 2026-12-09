"""Calcio da football-data.org (piano gratuito: 12 competizioni, 10 chiamate al minuto,
solo uso non commerciale). Serve la variabile d'ambiente FOOTBALL_DATA_TOKEN."""
from __future__ import annotations

import os
from datetime import date, datetime, timedelta

import requests

from pit.modelli import FUSO, Evento

URL = "https://api.football-data.org/v4/matches"

# codice football-data -> (nome italiano, importanza di base)
COMPETIZIONI = {
    "SA": ("Serie A", 2),
    "PL": ("Premier League", 1),
    "PD": ("LaLiga", 1),
    "BL1": ("Bundesliga", 1),
    "FL1": ("Ligue 1", 1),
    "CL": ("Champions League", 2),
}


def eventi_del_giorno(giorno: date) -> list[Evento]:
    token = os.environ.get("FOOTBALL_DATA_TOKEN")
    if not token:
        print("football-data: FOOTBALL_DATA_TOKEN mancante, calcio saltato")
        return []
    # L'API ragiona in UTC: chiedo anche il giorno dopo e filtro sull'ora italiana.
    params = {
        "competitions": ",".join(COMPETIZIONI),
        "dateFrom": giorno.isoformat(),
        "dateTo": (giorno + timedelta(days=1)).isoformat(),
    }
    risposta = requests.get(URL, params=params, headers={"X-Auth-Token": token}, timeout=30)
    risposta.raise_for_status()
    eventi = []
    for partita in risposta.json().get("matches", []):
        inizio = datetime.fromisoformat(partita["utcDate"].replace("Z", "+00:00")).astimezone(FUSO)
        if inizio.date() != giorno:
            continue
        codice = partita["competition"]["code"]
        nome, importanza = COMPETIZIONI.get(codice, (partita["competition"]["name"], 1))
        casa = partita["homeTeam"].get("shortName") or partita["homeTeam"]["name"]
        ospite = partita["awayTeam"].get("shortName") or partita["awayTeam"]["name"]
        eventi.append(
            Evento(
                id=f"fd-{partita['id']}",
                sport="calcio",
                competizione=nome,
                titolo=f"{casa} – {ospite}",
                inizio=inizio,
                importanza=importanza,
            )
        )
    return eventi
