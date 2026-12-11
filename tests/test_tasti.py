from datetime import datetime

from pit import tasti
from pit.modelli import FUSO


def test_conferma_e_avvio(monkeypatch, tmp_path):
    monkeypatch.setattr(tasti, "STATO", tmp_path / "stato.json")
    chiamate, avvii = [], []
    aggiornamenti = [{"update_id": 5, "callback_query": {"id": "c1", "data": "pit|2026-12-10|blocca_tutto",
                      "message": {"chat": {"id": 1}, "message_id": 9, "text": "Anteprima",
                                  "reply_markup": {"inline_keyboard": []}}}}]

    def finta(metodo, dati=None, file=None):
        chiamate.append((metodo, dati))
        return aggiornamenti if metodo == "getUpdates" else {}
    monkeypatch.setattr(tasti, "_chiama", finta)
    monkeypatch.setattr(tasti, "_avvia_orologio", lambda: avvii.append(1))
    adesso = datetime(2026, 12, 10, 7, 12, tzinfo=FUSO)
    tasti.main(adesso)
    testo = next(d for m, d in chiamate if m == "editMessageText")["text"]
    assert "07:12 ricevuto «Blocca tutto oggi»" in testo and avvii == [1]
    # secondo giro 2 minuti dopo: niente di nuovo, nessuna nuova conferma né avvio
    chiamate.clear()
    tasti.main(datetime(2026, 12, 10, 7, 14, tzinfo=FUSO))
    assert not any(m == "editMessageText" for m, _ in chiamate) and avvii == [1]
    # dopo 15 minuti riparte l'orologio normale
    tasti.main(datetime(2026, 12, 10, 7, 27, tzinfo=FUSO))
    assert avvii == [1, 1]


def test_storia_promo_si_blocca_e_si_sblocca(monkeypatch, tmp_path):
    from pit import orologio
    from pit.orologio import Orologio

    pubblicate, salvataggi = [], []

    class Dep:
        cartella = tmp_path
        def leggi_stato(self, nome):
            return dict(stato)
        def scrivi_stato(self, nome, s):
            stato.clear(); stato.update(s)
        def aspetta_online(self, percorso):
            return "https://x/" + percorso
        def url(self, percorso):
            return "https://x/" + percorso

    stato = {"promo-9": "pronta"}
    tocchi = []
    monkeypatch.setattr(orologio, "PROMO", [{"id": "promo-9", "quando": "2026-12-11 12:30", "tipo": "lancio"}])
    monkeypatch.setattr(orologio.telegram, "leggi_tasti", lambda g: list(tocchi))
    monkeypatch.setattr(orologio.instagram, "pubblica_storia", lambda v, i: pubblicate.append(v) or "id")
    monkeypatch.setattr(orologio, "_avvisa", lambda t: None)
    o = Orologio.__new__(Orologio)
    o.dep = Dep()
    o._salva = lambda m: salvataggi.append(m)

    tocchi.append(("a", "blocca"))
    o.adesso = datetime(2026, 12, 11, 12, 35, tzinfo=FUSO)
    o.storie_promo()
    assert stato["promo-9"] == "bloccata" and not pubblicate

    tocchi.append(("b", "sblocca"))
    o.storie_promo()
    assert stato["promo-9"] == "pubblicata" and len(pubblicate) == 1
