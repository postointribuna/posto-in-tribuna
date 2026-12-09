from datetime import date, datetime

from pit.modelli import FUSO, Evento
from pit.ordinamento import raggruppa


def evento(sport: str, ora: int) -> Evento:
    return Evento(id=f"{sport}-{ora}", sport=sport, competizione="x", titolo="x",
                  inizio=datetime(2026, 12, 13, ora, tzinfo=FUSO))


def test_calcio_sempre_ultimo_e_invernali_primi_in_inverno():
    eventi = [evento("calcio", 9), evento("pallavolo", 10), evento("sport_invernali", 11), evento("basket", 12)]
    ordine = [s for s, _ in raggruppa(eventi, date(2026, 12, 13))]
    assert ordine[0] == "sport_invernali"
    assert ordine[-1] == "calcio"


def test_in_estate_gli_invernali_non_passano_avanti():
    eventi = [evento("sport_invernali", 11), evento("motorsport", 12), evento("calcio", 9)]
    ordine = [s for s, _ in raggruppa(eventi, date(2026, 7, 13))]
    assert ordine.index("motorsport") < ordine.index("sport_invernali")
    assert ordine[-1] == "calcio"
