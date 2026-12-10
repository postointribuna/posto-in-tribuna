from datetime import datetime

from pit import tasti
from pit.modelli import FUSO


def test_conferma_e_avvio(monkeypatch, tmp_path):
    monkeypatch.setattr(tasti, "STATO", tmp_path / "stato.json")
    chiamate, avvii = [], []
    aggiornamenti = [{"update_id": 5, "callback_query": {"id": "c1", "data": "pit|2026-12-10|blocca",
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
    assert "07:12 ricevuto «Blocca carosello»" in testo and avvii == [1]
    # secondo giro 2 minuti dopo: niente di nuovo, nessuna nuova conferma né avvio
    chiamate.clear()
    tasti.main(datetime(2026, 12, 10, 7, 14, tzinfo=FUSO))
    assert not any(m == "editMessageText" for m, _ in chiamate) and avvii == [1]
    # dopo 15 minuti riparte l'orologio normale
    tasti.main(datetime(2026, 12, 10, 7, 27, tzinfo=FUSO))
    assert avvii == [1, 1]
