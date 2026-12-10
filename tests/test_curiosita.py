from pit.curiosita import ripetizioni, tutte


def test_ripetizioni_trovate():
    voci = [
        {"data": "2026-12-14", "sport": "biathlon", "tipo": "regola", "argomento": "giro di penalità", "titolo": "a"},
        {"data": "2026-12-15", "sport": "biathlon", "tipo": "regola", "argomento": "altro", "titolo": "b"},
        {"data": "2027-01-20", "sport": "biathlon", "tipo": "storia", "argomento": "Giro di penalità", "titolo": "c"},
    ]
    problemi = ripetizioni(voci)
    assert len(problemi) == 2


def test_archivio_senza_ripetizioni():
    voci = tutte()
    assert ripetizioni(voci) == []
    for v in voci:
        assert v["sport"] and v["titolo"] and v["testo"] and v.get("fonte")
