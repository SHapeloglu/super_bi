"""
Regresyon testi — tablo/kolon listesi, şema verilmezse bağlantının kayıtlı şemasını kullanır.

Sorun: widget tablo listesini ?schema= göndermeden istiyordu; Postgres'te bu 'public' şemasını okur.
Bağlantının şeması (örn. 'monitor') yok sayıldığı için tablo listesi boş geliyordu.

Çalıştırma:
  cd <worktree> && venv/bin/python tests/unit/test_schema_default.py
"""
from __future__ import annotations

import os
import sys
import traceback
from types import SimpleNamespace

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import app.api.schema as schema_api  # noqa: E402


class _FakeInspector:
    """get_table_names / get_columns çağrılarındaki şema argümanını kaydeder."""
    calls: list = []

    def get_table_names(self, schema=None):
        _FakeInspector.calls.append(("tables", schema))
        return ["orders"]

    def get_columns(self, table, schema=None):
        _FakeInspector.calls.append(("columns", schema))
        return [{"name": "id", "type": "INTEGER", "nullable": False}]


def _with_fake_inspect(fn):
    original = schema_api.inspect
    schema_api.inspect = lambda engine: _FakeInspector()
    _FakeInspector.calls = []
    try:
        return fn()
    finally:
        schema_api.inspect = original


def _engine_meta(schema_name):
    return (object(), SimpleNamespace(schema_name=schema_name))


def test_tables_uses_connection_schema_when_none_given():
    def run():
        schema_api.list_tables("c1", schema=None, engine_meta=_engine_meta("monitor"))
        return list(_FakeInspector.calls)
    assert _with_fake_inspect(run) == [("tables", "monitor")]


def test_tables_explicit_schema_wins():
    def run():
        schema_api.list_tables("c1", schema="dwh", engine_meta=_engine_meta("monitor"))
        return list(_FakeInspector.calls)
    assert _with_fake_inspect(run) == [("tables", "dwh")]


def test_tables_no_connection_schema_stays_default():
    def run():
        schema_api.list_tables("c1", schema=None, engine_meta=_engine_meta(None))
        return list(_FakeInspector.calls)
    assert _with_fake_inspect(run) == [("tables", None)]


def test_columns_uses_connection_schema_when_none_given():
    def run():
        schema_api.list_columns("c1", "orders", schema=None, engine_meta=_engine_meta("monitor"))
        return list(_FakeInspector.calls)
    calls = _with_fake_inspect(run)
    assert calls and all(s == "monitor" for _, s in calls), calls


CHECKS = [
    test_tables_uses_connection_schema_when_none_given,
    test_tables_explicit_schema_wins,
    test_tables_no_connection_schema_stays_default,
    test_columns_uses_connection_schema_when_none_given,
]


def main() -> int:
    failed = 0
    for check in CHECKS:
        try:
            check()
            print(f"PASS {check.__name__}")
        except Exception:
            failed += 1
            print(f"FAIL {check.__name__}")
            traceback.print_exc()
    print(f"\n{len(CHECKS) - failed}/{len(CHECKS)} geçti")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
