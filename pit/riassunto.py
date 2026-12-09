"""Sport "a torneo": una riga per competizione al posto delle singole partite.

Per gli sport con "torneo" in config/sport.yaml (calcio, tennis, basket...) le partite della stessa
competizione nello stesso giorno diventano una sola voce: "Serie A · 6 partite · dalle 12:30".
Gli sport "a eventi" (F1, sci, ciclismo...) restano gara per gara.
"""
from __future__ import annotations

from datetime import date

from pit.modelli import Evento
from pit.ordinamento import SPORT


def riassumi(eventi: list[Evento], giorno: date) -> list[Evento]:
    risultato, gruppi = [], {}
    for e in eventi:
        # Le partite delle nazionali restano singole ("Italia – Svezia"): sono poche e sono l'evento
        if SPORT.get(e.sport, {}).get("torneo") and not e.competizione.lower().startswith("nazionale"):
            gruppi.setdefault((e.sport, e.competizione), []).append(e)
        else:
            risultato.append(e)
    for (sport, competizione), lista in gruppi.items():
        lista.sort(key=lambda e: e.inizio)
        primo = lista[0]
        if len(lista) == 1 and primo.titolo == competizione:
            risultato.append(primo)  # già scritto come voce unica (es. "Roland Garros")
            continue
        unita = SPORT[sport]["torneo"]
        quanti = len(lista)
        if quanti == 1:
            unita = {"partite": "partita", "incontri": "incontro", "giri": "giro"}.get(unita, unita)
        orario = f"ore {primo.ora}" if quanti == 1 else f"dalle {primo.ora}"
        piattaforme = []
        for e in lista:
            piattaforme += [p for p in e.piattaforme if p not in piattaforme]
        risultato.append(Evento(
            id=f"{sport}-{competizione}-{giorno.isoformat()}".lower().replace(" ", "-"),
            sport=sport, competizione=competizione, titolo=competizione,
            inizio=primo.inizio, dettaglio=f"{quanti} {unita} · {orario}",
            importanza=max(e.importanza for e in lista), piattaforme=piattaforme))
    return sorted(risultato, key=lambda e: e.inizio)
