from datetime import date, datetime

from pit import diritti
from pit.modelli import FUSO, Evento


def test_tabella_progetto_vale_anche_con_foglio(monkeypatch):
    class Risposta:
        text = "competizione,piattaforme,valida_dal,valida_al,note\nSerie A,DAZN,,,\n"
    monkeypatch.setenv("DIRITTI_TV_CSV_URL", "https://esempio")
    monkeypatch.setattr(diritti.requests, "get", lambda *a, **k: Risposta())
    e = Evento(id="x", sport="calcio", competizione="LaLiga", titolo="LaLiga",
               inizio=datetime(2026, 12, 9, 20, tzinfo=FUSO))
    assert diritti.applica([e], date(2026, 12, 9))[0].piattaforme == ["DAZN"]
