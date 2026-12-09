"""Calendari caricati a mano a inizio stagione (sci, vela, triathlon, NBA, NFL, ...).

Ogni file YAML in dati/calendari/ contiene una lista "eventi" con questi campi:
  sport, competizione, titolo, inizio ("2026-12-13 10:30", ora italiana),
  dettaglio (facoltativo), importanza (facoltativo, 1-3), piattaforme (facoltativo).
I file che iniziano con "esempio" vengono letti solo in modalità --demo.
"""
from __future__ import annotations

from datetime import date, datetime
from pathlib import Path

import yaml

from pit.modelli import FUSO, Evento

CARTELLA = Path(__file__).resolve().parents[2] / "dati" / "calendari"


def eventi_del_giorno(giorno: date, demo: bool = False) -> list[Evento]:
    eventi = []
    for file in sorted(CARTELLA.glob("*.yaml")):
        if file.name.startswith("esempio") != demo:
            continue
        dati = yaml.safe_load(file.read_text(encoding="utf-8")) or {}
        for i, e in enumerate(dati.get("eventi", [])):
            inizio = datetime.strptime(str(e["inizio"]), "%Y-%m-%d %H:%M").replace(tzinfo=FUSO)
            if inizio.date() != giorno:
                continue
            eventi.append(
                Evento(
                    id=e.get("id") or f"{file.stem}-{i}",
                    sport=e["sport"],
                    competizione=e["competizione"],
                    titolo=e["titolo"],
                    dettaglio=e.get("dettaglio", ""),
                    inizio=inizio,
                    importanza=int(e.get("importanza", 1)),
                    piattaforme=list(e.get("piattaforme", [])),
                )
            )
    return eventi


def data_demo() -> date:
    """Il primo giorno che compare nei calendari di esempio (usato da --demo senza --data)."""
    giorni = []
    for file in CARTELLA.glob("esempio*.yaml"):
        for e in (yaml.safe_load(file.read_text(encoding="utf-8")) or {}).get("eventi", []):
            giorni.append(datetime.strptime(str(e["inizio"]), "%Y-%m-%d %H:%M").date())
    return min(giorni)
