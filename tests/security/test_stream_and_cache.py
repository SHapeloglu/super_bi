"""
Akış sorgusu ve önbellek sınırları.

  - stream_execute / stream_query SENKRON olmalı: async üreteç içindeki bloklayıcı DB çağrısı olay döngüsünü kilitler
    (tek worker'da uzun akış sorgusu sırasında tüm kullanıcıların istekleri beklerdi).
  - Akış çıktısı NDJSON: columns, row..., done.
  - Önbellek kayıt sayısı üst sınırı aşamaz; süresi dolanlar otomatik silinir; kalıcı (committed) kayıtlar en son atılır.

Çalıştırma:
  python tests/security/test_stream_and_cache.py
"""
from __future__ import annotations

import inspect
import json
import os
import sys
import time
import traceback

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

os.environ["DATALENS_CACHE_MAX_ENTRIES"] = "5"

from sqlalchemy import create_engine, text  # noqa: E402
from sqlalchemy.pool import StaticPool  # noqa: E402

from app.api import query as query_api  # noqa: E402
from app.services.query_executor import QueryExecutor  # noqa: E402


def _motor():
    eng = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    with eng.begin() as c:
        c.execute(text('CREATE TABLE "t" ("a" INTEGER)'))
        for i in range(1200):
            c.execute(text('INSERT INTO "t" VALUES (:i)'), {"i": i})
    return eng


def test_stream_execute_ve_endpoint_senkron():
    assert not inspect.isasyncgenfunction(QueryExecutor.stream_execute)
    assert not inspect.iscoroutinefunction(query_api.stream_query)


def test_stream_ndjson_icerigi():
    ex = QueryExecutor()
    parcalar = [json.loads(b) for b in ex.stream_execute(_motor(), 'SELECT "a" FROM "t" ORDER BY "a"', {}, sample=1100)]
    assert parcalar[0] == {"type": "columns", "columns": ["a"]}
    assert parcalar[-1] == {"type": "done", "row_count": 1100}
    assert sum(1 for p in parcalar if p["type"] == "row") == 1100


def _calistir(ex, eng, n, commit=False):
    return ex.execute(eng, f'SELECT {n} AS x', {}, sample=10, commit=commit, mode="live", user_id="u", conn_id="c")


def test_onbellek_ust_siniri_asilmaz():
    ex, eng = QueryExecutor(), _motor()
    for n in range(20):
        _calistir(ex, eng, n)
    assert len(ex._cache) <= 5, len(ex._cache)


def test_kalici_kayit_en_son_atilir():
    ex, eng = QueryExecutor(), _motor()
    kalici = _calistir(ex, eng, 999, commit=True)["cache_key"]
    for n in range(20):
        _calistir(ex, eng, n)
    assert kalici in ex._cache, "committed kayıt, geçici kayıtlar varken atılmamalı"
    assert len(ex._cache) <= 5


def test_suresi_dolanlar_otomatik_silinir():
    ex, eng = QueryExecutor(), _motor()
    for n in range(3):
        _calistir(ex, eng, n)
    for e in ex._cache.values():
        e.expires_at = time.time() - 1  # hepsini süresi dolmuş say
    _calistir(ex, eng, 100)  # yeni yazım süpürmeyi tetikler
    assert len(ex._cache) == 1, len(ex._cache)


if __name__ == "__main__":
    basarisiz = 0
    for ad, fn in sorted(globals().items()):
        if ad.startswith("test_") and callable(fn):
            try:
                fn()
                print(f"  ok  {ad}")
            except Exception:
                basarisiz += 1
                print(f"FAIL  {ad}")
                traceback.print_exc()
    sys.exit(1 if basarisiz else 0)
