"""
Native dashboard filtreleri — kalıcılık ve doğrulama testi (Aşama 1).

Kontroller:
  - filters_json kolonu oluşur; kayıt/okuma filtreleri aynen korur.
  - Eski satırlar (filters_json yok/'[]') boş filtre listesiyle okunur.
  - API modeli: en fazla 5 filtre, benzersiz kimlik, geçersiz kimlik ve tür reddi.

Çalıştırma:
  cd <worktree> && venv/bin/python tests/unit/test_dashboard_filters.py
"""
from __future__ import annotations

import os
import sys
import traceback

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from pydantic import ValidationError  # noqa: E402

from app.api.dashboard import DashboardIn  # noqa: E402
from app.core.repository import Dashboard, DashboardRepository  # noqa: E402
from app.db.sqlite_store import SQLiteStore  # noqa: E402

FILTER = {"id": "f1", "label": "Bölge", "type": "select",
          "source": {"conn_id": "c1", "table": "satis", "column": "bolge"}}


def _filter(i: int, **over) -> dict:
    f = {**FILTER, "id": f"f{i}"}
    f.update(over)
    return f


def t_kayit_ve_okuma_filtreleri_korur():
    store = SQLiteStore(":memory:")
    repo = DashboardRepository(store)
    repo.save(Dashboard(dashboard_id="d1", name="Test", owner_id="u1", filters=[FILTER]))
    got = repo.get("d1")
    assert got.filters == [FILTER], got.filters


def t_guncelleme_filtreleri_degistirir():
    store = SQLiteStore(":memory:")
    repo = DashboardRepository(store)
    repo.save(Dashboard(dashboard_id="d1", name="Test", owner_id="u1", filters=[FILTER]))
    repo.save(Dashboard(dashboard_id="d1", name="Test", owner_id="u1", filters=[]))
    assert repo.get("d1").filters == []


def t_eski_satir_bos_filtre_doner():
    store = SQLiteStore(":memory:")
    repo = DashboardRepository(store)
    repo.save(Dashboard(dashboard_id="d1", name="Test", owner_id="u1"))
    # Boş metin (kolon NOT NULL; NULL yazılamaz): okuma boş liste döner.
    store.execute("UPDATE dashboards SET filters_json='' WHERE dashboard_id='d1'")
    assert repo.get("d1").filters == []


def t_api_en_fazla_bes_filtre():
    DashboardIn(name="x", filters=[_filter(i) for i in range(5)])
    try:
        DashboardIn(name="x", filters=[_filter(i) for i in range(6)])
    except ValidationError:
        return
    raise AssertionError("6 filtre kabul edildi")


def t_api_benzersiz_kimlik():
    try:
        DashboardIn(name="x", filters=[_filter(1), _filter(1)])
    except ValidationError:
        return
    raise AssertionError("yinelenen filtre kimliği kabul edildi")


def t_api_gecersiz_kimlik_ve_tur():
    for bad in ({"id": "f 1"}, {"id": "../x"}, {"type": "bogus"}, {"label": ""}):
        try:
            DashboardIn(name="x", filters=[_filter(1, **bad)])
        except ValidationError:
            continue
        raise AssertionError(f"geçersiz filtre kabul edildi: {bad}")


def t_api_tarih_araligi_turu_gecerli():
    d = DashboardIn(name="x", filters=[_filter(1, type="date_range")])
    assert d.filters[0].type == "date_range"


def t_api_coklu_secim_turu_gecerli():
    d = DashboardIn(name="x", filters=[_filter(1, type="multi_select")])
    assert d.filters[0].type == "multi_select"


def t_api_varsayilan_bos():
    assert DashboardIn(name="x").filters == []


TESTS = [v for k, v in list(globals().items()) if k.startswith("t_")]

if __name__ == "__main__":
    failed = 0
    for fn in TESTS:
        try:
            fn()
            print(f"PASS {fn.__name__}")
        except Exception:
            failed += 1
            print(f"FAIL {fn.__name__}")
            traceback.print_exc()
    print(f"\n{len(TESTS) - failed} geçti, {failed} başarısız")
    sys.exit(1 if failed else 0)
