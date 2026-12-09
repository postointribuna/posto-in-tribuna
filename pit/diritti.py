"""Abbina a ogni evento le piattaforme italiane dove si vede.

La tabella si legge da:
  - DIRITTI_TV_CSV_URL (variabile d'ambiente): il link "Pubblica sul web → CSV" di un Google Sheet,
    così la tabella si modifica dal telefono;
  - altrimenti config/diritti_tv.csv.
Colonne: competizione, piattaforme (separate da |), valida_dal, valida_al, note.
Le eccezioni per singolo evento stanno in config/eccezioni_tv.csv (o DIRITTI_ECCEZIONI_CSV_URL).
"""
from __future__ import annotations

import csv
import io
import os
from datetime import date
from pathlib import Path

import requests

from pit.modelli import Evento

CONFIG = Path(__file__).resolve().parents[1] / "config"


def _leggi_csv(variabile: str, file: str) -> list[dict]:
    """Prima la tabella del progetto, poi (se c'è) il Google Sheet: le righe del foglio si aggiungono
    e, per la stessa competizione, prevalgono. Così le competizioni nuove non spariscono mai."""
    righe = list(csv.DictReader(io.StringIO((CONFIG / file).read_text(encoding="utf-8"))))
    url = os.environ.get(variabile)
    if url:
        try:
            righe += list(csv.DictReader(io.StringIO(requests.get(url, timeout=30).text)))
        except requests.RequestException as errore:
            print(f"Foglio {variabile} non raggiungibile, uso solo la tabella del progetto: {errore}")
    return righe


def _piattaforme(valore: str) -> list[str]:
    return [p.strip() for p in (valore or "").split("|") if p.strip()]


def applica(eventi: list[Evento], giorno: date) -> list[Evento]:
    regole = {}
    for riga in _leggi_csv("DIRITTI_TV_CSV_URL", "diritti_tv.csv"):
        dal = date.fromisoformat(riga["valida_dal"]) if riga.get("valida_dal") else date.min
        al = date.fromisoformat(riga["valida_al"]) if riga.get("valida_al") else date.max
        if dal <= giorno <= al:
            regole[riga["competizione"].strip().lower()] = _piattaforme(riga["piattaforme"])
    eccezioni = {
        r["id_evento"].strip(): _piattaforme(r["piattaforme"])
        for r in _leggi_csv("DIRITTI_ECCEZIONI_CSV_URL", "eccezioni_tv.csv")
    }
    for e in eventi:
        if e.id in eccezioni:
            e.piattaforme = eccezioni[e.id]
        elif not e.piattaforme:
            e.piattaforme = regole.get(e.competizione.strip().lower(), [])
    return eventi
