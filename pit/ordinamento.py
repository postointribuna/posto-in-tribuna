"""Ordine degli sport: la pagina è dedicata soprattutto agli sport meno seguiti in Italia.

- In inverno gli sport invernali vengono per primi.
- Il calcio viene sempre per ultimo.
- Gli altri seguono la priorità scritta in config/sport.yaml.
"""
from __future__ import annotations

from datetime import date
from pathlib import Path

import yaml

from pit.modelli import Evento

CONFIG = yaml.safe_load((Path(__file__).resolve().parents[1] / "config" / "sport.yaml").read_text(encoding="utf-8"))
SPORT = CONFIG["sport"]


def chiave_sport(sport: str, giorno: date) -> tuple:
    info = SPORT.get(sport, {"priorita": 500})
    ultimo = bool(info.get("ultimo"))
    invernale_primo = bool(info.get("invernale")) and giorno.month in CONFIG["mesi_invernali"]
    return (ultimo, not invernale_primo, info.get("priorita", 500), sport)


def raggruppa(eventi: list[Evento], giorno: date) -> list[tuple[str, list[Evento]]]:
    """Restituisce [(sport, eventi ordinati per ora)] nell'ordine giusto degli sport."""
    gruppi: dict[str, list[Evento]] = {}
    for e in eventi:
        gruppi.setdefault(e.sport, []).append(e)
    ordine = sorted(gruppi, key=lambda s: chiave_sport(s, giorno))
    return [(s, sorted(gruppi[s], key=lambda e: e.inizio)) for s in ordine]
