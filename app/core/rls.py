"""Satır bazlı güvenlik (Faz 1.3): kural ve kullanıcı özniteliği deposu, kural → filtre dönüşümü."""
from __future__ import annotations

import json
import uuid
from datetime import datetime
from typing import Any, Optional

RLS_OPERATORS = ("=", "!=", "IN", "NOT IN")


class RLSError(Exception):
    """Kullanıcı için gerekli kullanıcı özniteliği tanımlı değil: erişim reddedilir (fail-closed)."""


def _now() -> str:
    return datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%S")


class RuleRepository:
    """row_rules tablosu: bir veri setine bağlı satır kuralları."""

    def __init__(self, store) -> None:
        self._s = store

    def add(self, dataset_id: str, column: str, operator: str, value: Any,
            attr: Optional[str], created_by: str) -> str:
        rule_id = str(uuid.uuid4())[:12]
        self._s.execute(
            "INSERT INTO row_rules (rule_id, dataset_id, column_name, operator, value_json, attr_name, "
            "created_by, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (rule_id, dataset_id, column, operator, json.dumps(value), attr, created_by, _now()),
        )
        return rule_id

    @staticmethod
    def _row(r) -> dict:
        d = dict(r)
        d["value"] = json.loads(d.pop("value_json")) if d.get("value_json") is not None else None
        return d

    def list_for(self, dataset_id: str) -> list[dict]:
        rows = self._s.fetchall(
            "SELECT * FROM row_rules WHERE dataset_id=? ORDER BY created_at, rule_id", (dataset_id,))
        return [self._row(r) for r in rows]

    def get(self, rule_id: str) -> Optional[dict]:
        r = self._s.fetchone("SELECT * FROM row_rules WHERE rule_id=?", (rule_id,))
        return self._row(r) if r else None

    def delete(self, rule_id: str) -> bool:
        return self._s.execute("DELETE FROM row_rules WHERE rule_id=?", (rule_id,)).rowcount > 0

    def delete_for_dataset(self, dataset_id: str) -> None:
        self._s.execute("DELETE FROM row_rules WHERE dataset_id=?", (dataset_id,))


class AttributeRepository:
    """user_attributes tablosu: kullanıcı başına anahtar/değer öznitelikleri (ör. department)."""

    def __init__(self, store) -> None:
        self._s = store

    def set(self, user_id: str, key: str, value: str) -> None:
        self._s.execute(
            "INSERT INTO user_attributes (user_id, attr_key, attr_value) VALUES (?, ?, ?) "
            "ON CONFLICT(user_id, attr_key) DO UPDATE SET attr_value = excluded.attr_value",
            (user_id, key, value),
        )

    def get(self, user_id: str, key: str) -> Optional[str]:
        r = self._s.fetchone("SELECT attr_value FROM user_attributes WHERE user_id=? AND attr_key=?",
                             (user_id, key))
        return r["attr_value"] if r else None


def build_rls_filters(rules: list[dict], user_id: str, base_table: str, attrs: AttributeRepository) -> list[dict]:
    """
    Kuralları sorgu filtrelerine (FilterDef sözlüğü) çevirir. Özniteliğe bağlı kurallarda değer
    kullanıcının özniteliğinden alınır; öznitelik yoksa RLSError fırlatılır.
    """
    filtreler = []
    for r in rules:
        if r.get("attr_name"):
            deger = attrs.get(user_id, r["attr_name"])
            if deger is None:
                raise RLSError(r["attr_name"])
        else:
            deger = r["value"]
        filtreler.append({"table": base_table, "column": r["column_name"],
                          "operator": r["operator"], "value": deger})
    return filtreler


class RLSAmbiguousError(Exception):
    """Sorgudaki bir tablo için RLS kuralı var ama tablo adı belirsiz (aynı ad farklı şemalarda): reddedilir (fail-closed)."""


def _split_name(name: str) -> tuple[Optional[str], str]:
    """'Şema.Tablo' -> ('Şema', 'Tablo'); 'Tablo' -> (None, 'Tablo')."""
    if "." in name:
        schema, table = name.rsplit(".", 1)
        return schema, table
    return None, name


def query_table_refs(base_table: str, schema: Optional[str], joins) -> list[tuple[Optional[str], str]]:
    """
    Sorgunun okuduğu tabloların (şema, tablo) listesi: ana tablo + her join'in t2 tablosu.
    t1 atlanır: zincirde ya ana tablo ya da önceki t2'dir; ana tablo zaten listededir.
    joins: JoinDef nesneleri ya da sözlükler.
    """
    refs = [_split_name(base_table) if "." in base_table else (schema, base_table)]
    for j in joins or []:
        t2 = j["t2"] if isinstance(j, dict) else j.t2
        refs.append(_split_name(t2))
    return refs


def build_query_rls_filters(conn_id: str, user, tables, dataset_repo, rls_repo, attr_repo) -> list[dict]:
    """
    Bir sorgu için uygulanacak RLS filtrelerini (FilterDef sözlükleri) döner.

    Kural: bir tablo için, o bağlantıdaki ANA TABLOSU o tablo olan tüm veri setlerinin kuralları
    birlikte (AND) uygulanır. Yönetici muaftır (veri seti yoluyla aynı); sahip dahil herkes tabidir.
    Aynı tablo adı iki farklı şemada geçiyorsa ve kural varsa RLSAmbiguousError fırlatılır.
    """
    if getattr(user, "role", None) == "admin":
        return []

    # Tablo adı (küçük harf) -> sorguda geçen (şema, ad) çiftleri
    by_name: dict[str, set] = {}
    display: dict[str, str] = {}
    for schema, table in tables:
        key = table.lower()
        by_name.setdefault(key, set()).add((schema.lower() if schema else None, table.lower()))
        display.setdefault(key, table)

    # Bu tablolar için bağlantıdaki tüm veri setlerinin kuralları (tekilleştirilmiş)
    rules_by_name: dict[str, dict] = {}
    for ds in dataset_repo.list_all():
        if ds.conn_id != conn_id:
            continue
        key = _split_name(ds.base_table)[1].lower()
        if key not in by_name:
            continue
        bucket = rules_by_name.setdefault(key, {})
        for r in rls_repo.list_for(ds.dataset_id):
            bucket[r["rule_id"]] = r

    filtreler: list[dict] = []
    for key, bucket in rules_by_name.items():
        if not bucket:
            continue
        if len(by_name[key]) > 1:
            raise RLSAmbiguousError(key)
        filtreler += build_rls_filters(list(bucket.values()), user.user_id, display[key], attr_repo)
    return filtreler
