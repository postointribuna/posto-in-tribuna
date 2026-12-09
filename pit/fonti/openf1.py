"""Formula 1 da OpenF1 (gratuito, senza registrazione per i dati non in tempo reale)."""
from __future__ import annotations

from datetime import date, datetime, timedelta

import requests

from pit.modelli import FUSO, Evento

URL = "https://api.openf1.org/v1/sessions"

# Sessioni da mostrare e loro importanza
SESSIONI = {"Race": ("Gara", 3), "Qualifying": ("Qualifiche", 2), "Sprint": ("Sprint", 2),
            "Sprint Qualifying": ("Qualifiche Sprint", 1)}


def eventi_del_giorno(giorno: date) -> list[Evento]:
    # OpenF1 vuole i filtri scritti così nell'indirizzo: date_start>=...&date_start<...
    prima, dopo = giorno - timedelta(days=1), giorno + timedelta(days=1)
    risposta = requests.get(f"{URL}?date_start>={prima.isoformat()}&date_start<{dopo.isoformat()}", timeout=30)
    if risposta.status_code == 404:  # OpenF1 risponde 404 quando non ci sono sessioni (es. in inverno)
        return []
    risposta.raise_for_status()
    eventi = []
    for s in risposta.json():
        if s.get("session_name") not in SESSIONI or s.get("is_cancelled"):
            continue
        inizio = datetime.fromisoformat(s["date_start"]).astimezone(FUSO)
        if inizio.date() != giorno:
            continue
        nome, importanza = SESSIONI[s["session_name"]]
        luogo = s.get("country_name") or s.get("location") or ""
        eventi.append(
            Evento(
                id=f"f1-{s['session_key']}",
                sport="motorsport",
                competizione="Formula 1",
                titolo=f"F1 · {nome}",
                dettaglio=f"Gran Premio · {luogo}".strip(" ·"),
                inizio=inizio,
                importanza=importanza,
            )
        )
    return eventi
