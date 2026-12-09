from datetime import date, datetime

from pit.modelli import FUSO, Evento
from pit.riassunto import riassumi

G = date(2026, 12, 13)


def ev(sport, comp, titolo, h, tv):
    return Evento(id=titolo, sport=sport, competizione=comp, titolo=titolo,
                  inizio=datetime(2026, 12, 13, h, 0, tzinfo=FUSO), piattaforme=tv)


def test_calcio_una_riga_per_campionato_f1_resta_dettagliata():
    eventi = [ev("calcio", "Serie A", "Inter – Napoli", 20, ["DAZN"]),
              ev("calcio", "Serie A", "Como – Lecce", 12, ["DAZN", "Sky Sport"]),
              ev("calcio", "Serie C", "Bari – Foggia", 15, ["Sky Sport"]),
              ev("motorsport", "Formula 1", "Gara", 14, ["Sky Sport"]),
              ev("motorsport", "Formula 1", "Qualifiche", 10, ["Sky Sport"])]
    r = riassumi(eventi, G)
    titoli = [e.titolo for e in r]
    assert titoli.count("Serie A") == 1 and "Inter – Napoli" not in titoli
    serie_a = next(e for e in r if e.titolo == "Serie A")
    assert serie_a.dettaglio == "2 partite · dalle 12:00" and serie_a.piattaforme == ["DAZN", "Sky Sport"]
    assert next(e for e in r if e.titolo == "Serie C").dettaglio == "1 partita · ore 15:00"
    assert {"Gara", "Qualifiche"} <= set(titoli)


def test_torneo_gia_unico_resta_com_e():
    e = ev("tennis", "Roland Garros", "Roland Garros", 11, ["Eurosport"])
    e.dettaglio = "Parigi · ottavi"
    assert riassumi([e], G)[0].dettaglio == "Parigi · ottavi"


def test_nazionale_resta_singola():
    e = ev("calcio_femminile", "Nazionale femminile", "Italia – Svezia", 18, ["Rai 2"])
    assert riassumi([e], G)[0].titolo == "Italia – Svezia"
