"""
SBX formül motorunun canlıda gerçekten açık olduğunu doğrular.

Neden: lark ve rapidfuzz requirements.txt'te yoktu; üretim imajında SBX import edilemiyor,
ImportError sessizce yutuluyordu. Köşeli parantezli formüller (ör. "[Fiyat] * 2") PostgreSQL,
MySQL ve Oracle'da bu yüzden reddediliyordu. Bu test bağımlılık eksikse CI'ı kırar.
Ayrıca SBX kolon adlarının dialekte göre tırnaklandığını doğrular (karma harfli ve rezerve adlar).

Çalıştırma:
  cd <worktree> && venv/bin/python tests/security/test_sbx_dependencies.py
"""
from __future__ import annotations

import os
import sys
import traceback

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from app.services import expression_builder as eb  # noqa: E402


def t_sbx_derleyicisi_yuklu():
    assert eb.compile_sbx is not None, "SBX derleyicisi yüklenemedi (lark eksik?)"


def t_nlq_bagimliligi_yuklu():
    import rapidfuzz  # noqa: F401


def t_postgres_karma_harf_tirnakli():
    sql = eb.validate_and_compile("[Fiyat] * 2", "postgresql", {"Fiyat"})
    assert sql == '"Fiyat" * 2', sql


def t_postgres_rezerve_ad_tirnakli():
    sql = eb.validate_and_compile("[order] * 2", "postgresql", {"order"})
    assert sql == '"order" * 2', sql


def t_oracle_buyuk_harf():
    sql = eb.validate_and_compile("[fiyat] * 2", "oracle", {"fiyat"})
    assert sql == '"FIYAT" * 2', sql


def t_mysql_backtick():
    sql = eb.validate_and_compile("[Fiyat] * [Miktar]", "mysql", {"Fiyat", "Miktar"})
    assert sql == "`Fiyat` * `Miktar`", sql


def t_izinsiz_kolon_reddedilir():
    try:
        eb.validate_and_compile("[gizli] * 2", "postgresql", {"tutar"})
    except eb.ExpressionError:
        return
    raise AssertionError("whitelist dışı kolon kabul edildi")


TESTS = [v for k, v in list(globals().items()) if k.startswith("t_") and callable(v)]

if __name__ == "__main__":
    basarili, basarisiz = 0, 0
    for t in TESTS:
        try:
            t()
            print("PASS", t.__name__)
            basarili += 1
        except Exception:
            print("FAIL", t.__name__)
            traceback.print_exc()
            basarisiz += 1
    print(f"\n{basarili} geçti, {basarisiz} başarısız")
    sys.exit(1 if basarisiz else 0)
