import json

from pit import telegram


def test_anteprima_manda_anche_la_curiosita(monkeypatch, tmp_path):
    (tmp_path / "carosello_01.png").write_bytes(b"png")
    (tmp_path / "curiosita_biathlon.png").write_bytes(b"png")
    piano = {"giorno": "2026-12-14", "carosello": ["carosello_01.png"], "avvisi": [], "storie": [],
             "post_singoli": [{"file": "curiosita_biathlon.png", "sport": "biathlon", "tipo": "curiosita",
                               "pubblica_alle": "13:00", "didascalia": "Titolo\n\nTesto della curiosità"}]}
    (tmp_path / "piano.json").write_text(json.dumps(piano), encoding="utf-8")
    chiamate = []
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "1")
    monkeypatch.setattr(telegram, "_chiama", lambda metodo, dati=None, file=None: chiamate.append((metodo, dati, file)))
    telegram.anteprima(tmp_path, con_tasti=True)
    metodi = [m for m, _, _ in chiamate]
    assert metodi == ["sendMediaGroup", "sendPhoto", "sendMessage"]  # i tasti restano sull'ultimo messaggio
    _, dati, file = chiamate[1]
    assert "esce alle 13:00" in dati["caption"] and "Testo della curiosità" in dati["caption"]
    assert file["photo"][0] == "curiosita_biathlon.png"
