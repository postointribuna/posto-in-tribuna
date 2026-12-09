"""Strutture dati comuni a tutto il progetto."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from zoneinfo import ZoneInfo

FUSO = ZoneInfo("Europe/Rome")


@dataclass
class Evento:
    """Un evento sportivo del giorno, già con orario italiano."""

    id: str                      # identificativo stabile, usato per le eccezioni TV
    sport: str                   # chiave di config/sport.yaml (es. "calcio")
    competizione: str            # es. "Serie A", "Coppa del Mondo sci alpino"
    titolo: str                  # es. "Inter – Napoli", "Discesa maschile"
    inizio: datetime             # con fuso orario
    dettaglio: str = ""          # riga piccola sotto il titolo (es. "Val Gardena")
    importanza: int = 1          # 1 normale, 2 importante, 3 evento di punta
    piattaforme: list[str] = field(default_factory=list)

    @property
    def ora(self) -> str:
        return self.inizio.astimezone(FUSO).strftime("%H:%M")

    @property
    def senza_piattaforma(self) -> bool:
        return not self.piattaforme
