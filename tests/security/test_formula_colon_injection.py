"""
Formül metin sabitindeki ':' karakteri — bağlama parametresi enjeksiyonu.

Sorun: sorgu SQLAlchemy text() ile çalıştırılır. Formülün metin sabitinde ':p_0' ya da ' :ad' geçerse text() bunu
bağlama parametresi sanır. psycopg2 / PyMySQL değeri İSTEMCİ tarafında, tırnağın içine yerleştirir; filtre değeri
metin sabitinden çıkıp SQL parçası olur (örn. "'' || (SELECT ...) || ''").

Düzeltme: sql_builder formül SQL'indeki ':' karakterini '\\:' ile kaçırır (text() bunu düz ':' işler).

Çalıştırma:
  python tests/security/test_formula_colon_injection.py
"""
from __future__ import annotations

import os
import re
import sys
import traceback

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from sqlalchemy import create_engine, text  # noqa: E402
from sqlalchemy.dialects import mysql, postgresql  # noqa: E402

from app.models.schemas import CalculatedFieldDef, FilterDef  # noqa: E402
from app.services.sql_builder import sql_builder  # noqa: E402


def _build(formula: str, db_type: str, value="1"):
    return sql_builder.build(
        base_table="t", fields={"a": "a"}, joins=[],
        filters=[FilterDef(table="t", column="a", operator="=", value=value)],
        group_by=[], order_by=[], limit=10, db_type=db_type,
        calculated_fields=[CalculatedFieldDef(name="r", formula=formula)],
    )


def _metin_sabitleri_icinde_parametre(sql: str) -> bool:
    """Üretilen (sürücü biçimli) SQL'de tek tırnaklı metin sabiti içinde %(...)s ya da %s var mı?"""
    for lit in re.findall(r"'((?:[^']|'')*)'", sql):
        if "%(" in lit or "%s" in lit:
            return True
    return False


def test_postgres_metin_sabiti_icinde_parametre_olusmaz():
    sql, params = _build("IF([a] > 0, ':p_0', 'z')", "postgresql")
    derlenmis = str(text(sql).compile(dialect=postgresql.dialect()))
    assert not _metin_sabitleri_icinde_parametre(derlenmis), derlenmis
    assert "':p_0'" in derlenmis, derlenmis  # sabit olduğu gibi kalır


def test_mysql_metin_sabiti_icinde_parametre_olusmaz():
    sql, params = _build("IF([a] > 0, ':p_0', 'z')", "mysql")
    derlenmis = str(text(sql).compile(dialect=mysql.dialect()))
    assert not _metin_sabitleri_icinde_parametre(derlenmis), derlenmis


def test_bosluklu_iki_nokta_da_kacirilir():
    sql, params = _build("IF([a] > 0, 'x :y', 'z')", "postgresql")
    derlenmis = str(text(sql).compile(dialect=postgresql.dialect()))
    assert not _metin_sabitleri_icinde_parametre(derlenmis), derlenmis


def test_sqlite_sabit_degismeden_doner_ve_hata_vermez():
    """Uçtan uca: metin sabiti ':p_0' sorgu sonucunda aynen gelir; filtre değeri sızmaz."""
    sql, params = _build("IF([a] > 0, ':p_0', 'z')", "sqlite", value="1")
    eng = create_engine("sqlite://")
    with eng.connect() as c:
        c.execute(text('CREATE TABLE "t" ("a" INTEGER)'))
        c.execute(text('INSERT INTO "t" VALUES (1)'))
        satirlar = c.execute(text(sql), params).fetchall()
    assert satirlar == [(1, ":p_0")] or [tuple(x) for x in satirlar] == [(1, ":p_0")], satirlar


def test_bosluklu_sabit_sqlite_hata_vermez():
    sql, params = _build("IF([a] > 0, 'x :y', 'z')", "sqlite", value="1")
    eng = create_engine("sqlite://")
    with eng.connect() as c:
        c.execute(text('CREATE TABLE "t" ("a" INTEGER)'))
        c.execute(text('INSERT INTO "t" VALUES (1)'))
        satirlar = c.execute(text(sql), params).fetchall()
    assert [tuple(x) for x in satirlar] == [(1, "x :y")], satirlar


def test_onizleme_kacis_karakteri_gostermez():
    """Önizleme ucu '\\:' yerine düz ':' göstermeli (kullanıcıya temiz SQL)."""
    from app.api.query import preview_sql
    from app.models.schemas import SQLPreviewRequest

    yanit = preview_sql(SQLPreviewRequest(conn_id="c1",
        base_table="t", fields={"a": "a"}, joins=[], filters=[], group_by=[], order_by=[], limit=10,
        db_type="sqlite", calculated_fields=[CalculatedFieldDef(name="r", formula="IF([a] > 0, ':p_0', 'z')")],
    ))
    assert "\\:" not in yanit.sql and ":p_0" in yanit.sql, yanit.sql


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
