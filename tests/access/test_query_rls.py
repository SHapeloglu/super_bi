"""
/api/query/run ve /api/query/stream satır kuralları (RLS) testi.

Kural: kurallar veri setinde tanımlıdır ve sorgudaki HER tabloya (ana tablo + join'ler) o tabloyu
ana tablo alan, aynı bağlantıdaki veri setlerinden uygulanır. Yönetici muaftır. Öznitelik eksikse
ya da tablo adı belirsizse sorgu reddedilir. Kullanıcı filtresi kuralı atlatamaz.

Çalıştırma:
  cd <repo> && venv/bin/python -m pytest -q tests/access/test_query_rls.py
"""
from __future__ import annotations

import os
import sys
from types import SimpleNamespace

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from fastapi import HTTPException  # noqa: E402

from app.api import query as query_api  # noqa: E402
from app.core.rls import AttributeRepository, RuleRepository, build_query_rls_filters  # noqa: E402
from app.core.repository import Dataset, DatasetRepository  # noqa: E402
from app.db.sqlite_store import SQLiteStore  # noqa: E402
from app.models.schemas import FilterDef, JoinDef, QueryRunRequest  # noqa: E402


class _Exec:
    def __init__(self):
        self.calls = []

    def execute(self, **kw):
        self.calls.append(kw)
        return {"columns": ["x"], "rows": [], "row_count": 0}

    def stream_execute(self, engine, sql, params, sample):
        self.calls.append({"sql": sql, "params": params})
        return iter([])


def _u(uid, role="viewer"):
    return SimpleNamespace(user_id=uid, role=role)


def _setup():
    store = SQLiteStore(":memory:")
    dr = DatasetRepository(store)
    rr = RuleRepository(store)
    ar = AttributeRepository(store)
    # D1: Product üzerinde, kuralı Product'a bağlı
    dr.save(Dataset(dataset_id="d_prod", name="Ürünler", conn_id="c1", base_table="Product",
                    schema_name="Production", owner_id="owner", fields={"Name": "dim"}))
    # D2: SalesOrderDetail üzerinde bölge kuralı (join edilen tablo)
    dr.save(Dataset(dataset_id="d_sod", name="Satışlar", conn_id="c1", base_table="SalesOrderDetail",
                    schema_name="Sales", owner_id="owner", fields={"LineTotal": "metric"}))
    rr.add("d_sod", "Region", "=", "TR", None, "owner")
    return store, dr, rr, ar


def _body(joins=None, filters=None, base="Product", schema="Production"):
    return QueryRunRequest(
        conn_id="c1", base_table=base, schema_name=schema, fields={"Name": "dim"},
        joins=joins or [], filters=filters or [], group_by=["Name"] if joins else [],
        calculated_fields=[], sample=10,
    )


def _run(monkeypatch, current, body, deps):
    monkeypatch.setattr(query_api, "resolve_connection_engine",
                        lambda conn_id, cur, reg, rep: (object(), SimpleNamespace(conn_id=conn_id, db_type="sqlite")))
    ex = _Exec()
    query_api.run_query(body=body, current=current, registry=None, repo=None, executor=ex,
                        dataset_repo=deps[1], rls_repo=deps[2], attr_repo=deps[3])
    return ex.calls[-1]


JOIN_SOD = [JoinDef(type="INNER JOIN", t1="Product", f1="ProductID", t2="Sales.SalesOrderDetail", f2="ProductID")]


def test_kural_sorguya_uygulanir(monkeypatch):
    deps = _setup()
    store, dr, rr, ar = deps
    rr.add("d_prod", "Category", "=", "Bisiklet", None, "owner")
    call = _run(monkeypatch, _u("u1"), _body(), deps)
    assert "WHERE" in call["sql"] and "Category" in call["sql"], call["sql"]
    assert "Bisiklet" in call["params"].values()


def test_join_edilen_tablonun_kurali_uygulanir(monkeypatch):
    """Sorgu Product'tan başlayıp SalesOrderDetail'e join eder: SalesOrderDetail'in bölge kuralı da eklenmeli."""
    deps = _setup()
    call = _run(monkeypatch, _u("u1"), _body(joins=JOIN_SOD), deps)
    assert "SalesOrderDetail" in call["sql"] and "Region" in call["sql"], call["sql"]
    assert "TR" in call["params"].values()


def test_kullanici_filtresi_kurali_atlatamaz(monkeypatch):
    deps = _setup()
    store, dr, rr, ar = deps
    rr.add("d_prod", "Category", "=", "Bisiklet", None, "owner")
    user_filter = FilterDef(table="Product", column="Name", operator="=", value="X")
    call = _run(monkeypatch, _u("u1"), _body(filters=[user_filter]), deps)
    assert "Bisiklet" in call["params"].values() and "X" in call["params"].values()


def test_yonetici_kurallardan_muaf(monkeypatch):
    deps = _setup()
    store, dr, rr, ar = deps
    rr.add("d_prod", "Category", "=", "Bisiklet", None, "owner")
    call = _run(monkeypatch, _u("adm", "admin"), _body(), deps)
    assert "WHERE" not in call["sql"], call["sql"]


def test_sahip_de_kurallara_tabi(monkeypatch):
    deps = _setup()
    store, dr, rr, ar = deps
    rr.add("d_prod", "Category", "=", "Bisiklet", None, "owner")
    call = _run(monkeypatch, _u("owner"), _body(), deps)
    assert "Bisiklet" in call["params"].values()


def test_oznitelik_eksikse_403(monkeypatch):
    deps = _setup()
    store, dr, rr, ar = deps
    rr.add("d_prod", "Department", "=", None, "department", "owner")
    try:
        _run(monkeypatch, _u("u1"), _body(), deps)
    except HTTPException as e:
        assert e.status_code == 403
    else:
        raise AssertionError("403 bekleniyordu")


def test_ayni_tablo_iki_semada_belirsiz_403(monkeypatch):
    """Customer adı iki şemada geçiyor ve kural var: hangisine uygulanacağı belirsiz, sorgu reddedilir."""
    deps = _setup()
    store, dr, rr, ar = deps
    dr.save(Dataset(dataset_id="d_cust", name="Müşteri", conn_id="c1", base_table="Customer",
                    schema_name="Sales", owner_id="owner", fields={"Id": "dim"}))
    rr.add("d_cust", "TerritoryID", "=", 1, None, "owner")
    joins = [JoinDef(type="INNER JOIN", t1="Product", f1="ProductID", t2="Person.Customer", f2="ProductID")]
    body = _body(joins=joins, base="Customer", schema="Sales")
    try:
        _run(monkeypatch, _u("u1"), body, deps)
    except HTTPException as e:
        assert e.status_code == 403
    else:
        raise AssertionError("403 bekleniyordu")


def test_baska_baglantinin_kurali_uygulanmaz(monkeypatch):
    deps = _setup()
    store, dr, rr, ar = deps
    rr.add("d_prod", "Category", "=", "Bisiklet", None, "owner")
    monkeypatch.setattr(query_api, "resolve_connection_engine",
                        lambda conn_id, cur, reg, rep: (object(), SimpleNamespace(conn_id=conn_id, db_type="sqlite")))
    ex = _Exec()
    body = _body().model_copy(update={"conn_id": "c2"})
    query_api.run_query(body=body, current=_u("u1"), registry=None, repo=None, executor=ex,
                        dataset_repo=dr, rls_repo=rr, attr_repo=ar)
    assert "WHERE" not in ex.calls[-1]["sql"]


def test_stream_da_kural_uygulanir(monkeypatch):
    from app.models.schemas import QueryRequest
    deps = _setup()
    store, dr, rr, ar = deps
    rr.add("d_prod", "Category", "=", "Bisiklet", None, "owner")
    monkeypatch.setattr(query_api, "resolve_connection_engine",
                        lambda conn_id, cur, reg, rep: (object(), SimpleNamespace(conn_id=conn_id, db_type="sqlite")))
    ex = _Exec()
    body = QueryRequest(conn_id="c1", base_table="Product", schema_name="Production",
                        fields={"Name": "dim"}, limit=10)
    query_api.stream_query(body=body, current=_u("u1"), registry=None, repo=None, executor=ex,
                           dataset_repo=dr, rls_repo=rr, attr_repo=ar)
    assert "Bisiklet" in ex.calls[-1]["params"].values()


def test_cache_anahtari_kullaniciya_ozel():
    from app.services.query_executor import QueryExecutor
    k1 = QueryExecutor._make_cache_key("u1", "c1", "SELECT 1", {}, 10)
    k2 = QueryExecutor._make_cache_key("u2", "c1", "SELECT 1", {}, 10)
    assert k1 != k2
