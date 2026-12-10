"""Post "curiosità" sugli sport: una al giorno, scritte in anticipo dal controllo della domenica.

File dati/curiosita/AAAA-MM.yaml, un elenco di voci:
  - data: "2026-12-14"
    sport: biathlon            # chiave di config/sport.yaml
    tipo: regola               # regola | storia | oggi | record | losapevi
    argomento: giro di penalità  # chiave per non ripetersi (persona o tema)
    titolo: "Perché i biatleti fanno un giro in più?"
    testo: "..."               # massimo ~450 caratteri
    fonte: https://...
Le voci passate restano nei file: sono l'archivio che impedisce le ripetizioni.
"""
from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path

import yaml

CARTELLA = Path(__file__).resolve().parents[1] / "dati" / "curiosita"
PAUSA_ARGOMENTO = timedelta(days=183)


def tutte() -> list[dict]:
    voci = []
    for file in sorted(CARTELLA.glob("*.yaml")):
        voci += yaml.safe_load(file.read_text(encoding="utf-8")) or []
    return voci


def del_giorno(giorno: date) -> dict | None:
    for v in tutte():
        if str(v.get("data")) == giorno.isoformat() and v.get("titolo") and v.get("testo"):
            return v
    return None


def ripetizioni(voci: list[dict]) -> list[str]:
    """Argomenti ripetuti entro 6 mesi o stesso tipo e sport in giorni consecutivi."""
    problemi = []
    ordinate = sorted(voci, key=lambda v: str(v["data"]))
    visti: dict[str, date] = {}
    for v in ordinate:
        d = date.fromisoformat(str(v["data"]))
        chiave = str(v.get("argomento", v["titolo"])).strip().lower()
        if chiave in visti and d - visti[chiave] < PAUSA_ARGOMENTO:
            problemi.append(f"{d}: argomento «{chiave}» già usato il {visti[chiave]}")
        visti[chiave] = d
    for a, b in zip(ordinate, ordinate[1:]):
        da, db = date.fromisoformat(str(a["data"])), date.fromisoformat(str(b["data"]))
        if db - da == timedelta(days=1) and a["sport"] == b["sport"] and a.get("tipo") == b.get("tipo"):
            problemi.append(f"{db}: stesso sport e tipo del giorno prima")
    return problemi
