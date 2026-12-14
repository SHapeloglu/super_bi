"""
expression_builder.py (v2 — SBX + SQL compat mode)
----------------------
Kullanıcının SQL'e benzer VEYA SBX (SuperBI Expression Language) formül
metinlerini güvenli bir şekilde hedef DB dialect'ine SQL'e çevirir.

Syntax desteği:
  - SQL: "price * qty", "ROUND(price * 1.18, 2)"
  - SBX:  "[Fiyat] * [Miktar]", "ROUND([Fiyat] * 1.20, 2)", "IF([Kar]>0, 'Pozitif', 'Negatif')"

GÜVENLİK MODELİ — whitelist tabanlı:
  - SBX: lark + sqlglot AST derlemesi, whitelist'd fonksiyonlar
  - SQL: sqlglot parse → AST walk, ALLOWED_NODE_TYPES whitelist
  - Her ikisinde de allowed_columns kontrolü zorunlu
"""
from __future__ import annotations

import logging

import sqlglot
from sqlglot import exp

logger = logging.getLogger(__name__)

# SBX derleyicisi yüklenemezse (ör. bağımlılık eksik) modül çökmez; sadece SQL modu kullanılır.
# Bu durum log'a yazılır: sessiz kapanma, köşeli parantezli formüllerin fark edilmeden bozulmasına yol açmıştı.
try:
    from app.services.sbx_compiler import compile_sbx, SBXError
except ImportError as _e:
    compile_sbx = None
    SBXError = Exception
    logger.warning("SBX derleyicisi yüklenemedi, yalnız SQL modu çalışır: %s", _e)

DIALECT_MAP = {
    "sqlite":     "sqlite",
    "postgresql": "postgres",
    "mysql":      "mysql",
    "mssql":      "tsql",
    "oracle":     "oracle",
    # sqlglot 25.34.1 'doris' lehçesini içerir (MySQL'den türetilmiş). Doris'e özgü
    # fonksiyon/sözdizimi farkları için "mysql" yerine bu kullanılır.
    "doris":      "doris",
}

# Formül uzunluk sınırı: 500 karakter. Çok uzun formüller hem güvenlik hem performans için reddedilir.
MAX_FORMULA_LENGTH = 500

# Formülde kullanılabilecek SQL düğüm türleri (whitelist). Listede olmayan her şey reddedilir.
ALLOWED_NODE_TYPES = (
    exp.Column, exp.Identifier, exp.Literal, exp.Null, exp.Paren, exp.Tuple,
    exp.Add, exp.Sub, exp.Mul, exp.Div, exp.Mod, exp.Neg,
    exp.EQ, exp.NEQ, exp.GT, exp.GTE, exp.LT, exp.LTE,
    exp.And, exp.Or, exp.Not, exp.Is, exp.Between, exp.In,
    exp.Case, exp.If,
    exp.Cast, exp.DataType,
    exp.Sum, exp.Avg, exp.Count, exp.Min, exp.Max,
    exp.Round, exp.Abs, exp.Coalesce, exp.Concat,
    exp.Upper, exp.Lower, exp.Length, exp.Trim,
)


class ExpressionError(ValueError):
    """Kullanıcıya doğrudan gösterilebilecek, anlaşılır bir hata mesajı."""


def validate_and_compile(formula: str, db_type: str, allowed_columns: set[str]) -> str:
    """
    formula:          SBX VEYA SQL ifadesi
    db_type:          "sqlite" | "postgresql" | "mysql" | "mssql"
    allowed_columns:  bu sorguda var olan kolon adları (whitelist)

    Döner: hedef dialect'te derlenmiş, güvenli SQL ifadesi.
    """
    if not formula or not formula.strip():
        raise ExpressionError("Formül boş olamaz")
    if len(formula) > MAX_FORMULA_LENGTH:
        raise ExpressionError(f"Formül çok uzun (maksimum {MAX_FORMULA_LENGTH} karakter)")
    # Noktalı virgül yasak: birden çok ifadenin birlikte çalıştırılmasını (enjeksiyon) engeller.
    if ";" in formula:
        raise ExpressionError("Formülde noktalı virgül (;) kullanılamaz")

    dialect = DIALECT_MAP.get(db_type)
    if dialect is None:
        raise ExpressionError(f"Desteklenmeyen veritabanı tipi: {db_type!r}")

    # Oracle: quote_identifier kolonları büyük harfe çevirir; formül kolonları da aynı biçimde karşılaştırılır.
    fold_case = db_type == "oracle"
    if fold_case:
        allowed_columns = {c.upper() for c in allowed_columns}

    # ADIM 1: SBX olarak dene (eğer [ varsa, SBX olabilir)
    # Köşeli parantez '[' varsa formül önce SBX (SuperBI ifade dili) olarak denenir.
    if "[" in formula and compile_sbx is not None:
        try:
            compiled_sql = compile_sbx(formula, dialect=dialect)
            # SBX sonucu SQL olarak doğrula (güvenlik)
            # SBX'ten üretilen SQL de tekrar ayrıştırılıp aynı kurallarla kontrol edilir.
            tree = sqlglot.parse_one(compiled_sql, read=dialect)
            if tree:
                _validate_node_tree(tree, allowed_columns, fold_case)
                return compiled_sql
        # DİKKAT: Burada her hata sessizce yutulur ve SQL denemesine geçilir. SBX'in neden çalışmadığı kullanıcıya gösterilmez.
        except (SBXError, ExpressionError, Exception):
            # SBX başarısız oldu, SQL olarak devam et
            pass

    # ADIM 2: SQL olarak dene (fallback veya direkt SQL)
    try:
        tree = sqlglot.parse_one(formula, read=dialect)
    except Exception as e:
        raise ExpressionError(f"Formül anlaşılamadı (SBX veya SQL): {e}")

    if tree is None:
        raise ExpressionError("Formül boş bir ifadeye çözüldü")

    _validate_node_tree(tree, allowed_columns, fold_case)

    try:
        compiled = tree.sql(dialect=dialect)
    except Exception as e:
        raise ExpressionError(f"Formül hedef veritabanına çevrilemedi: {e}")

    if not compiled or not compiled.strip():
        raise ExpressionError("Formül geçerli bir SQL ifadesine dönüşmedi")

    return compiled


def _validate_node_tree(root: exp.Expression, allowed_columns: set[str], fold_case: bool = False) -> None:
    """Formül ağacındaki her düğümü kontrol eder. İzin listesinde olmayan bir düğüm, izinsiz bir kolon adı veya yorum varsa ExpressionError fırlatır."""
    # Ağaçtaki her düğüm tek tek kontrol edilir.
    for node in root.walk():
        if not isinstance(node, ALLOWED_NODE_TYPES):
            raise ExpressionError(
                f"İzin verilmeyen ifade: {type(node).__name__} "
                f"({node.sql() if hasattr(node, 'sql') else node!r})"
            )
        if isinstance(node, exp.Column):
            col_name = node.name.upper() if fold_case else node.name
            # Kolon adı, bu sorguda var olan kolonlardan biri olmalı (whitelist).
            if col_name not in allowed_columns:
                raise ExpressionError(f"Bilinmeyen veya izin verilmeyen kolon: {col_name!r}")
        # Yorum satırları (-- ve /* */) yasak; SQL içine gizlenmiş komut taşınabileceği için.
        if getattr(node, "comments", None):
            raise ExpressionError("Formülde yorum satırı (-- veya /* */) kullanılamaz")
