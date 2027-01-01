"""
Dosyadan veri seti — ayrıştırma ve yükleme uç noktası testleri.

Kapsam:
  - Türkçe CSV (noktalı virgül, Windows-1254, 1.234,56, dd.mm.yyyy) ve xlsx ayrıştırması
  - Kolon adı temizliği: SQL enjeksiyonu ve çakışma güvenliği
  - Zip bombası, boyut, biçim, yetki (viewer 403), kök tanımsızken 503
  - Hücre değerlerinin parametreli yazılması; yüklenen verinin bağlantı üzerinden sorgulanabilmesi

Çalıştırma (pytest gerektirmez):
  SUPERBI_PYTHON=venv/bin/python sh scripts/test.sh security
  veya: venv/bin/python tests/security/test_upload_import.py
Geçici dizinler kullanılır; canlı veri tabanına dokunulmaz.
"""
from __future__ import annotations

import datetime as dt
import io
import os
import sqlite3
import sys
import tempfile
import traceback
import zipfile
from types import SimpleNamespace

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from app.services import file_import as fi  # noqa: E402


def _env(**kv):
    class _Ctx:
        def __enter__(self):
            self._old = {k: os.environ.get(k) for k in kv}
            for k, v in kv.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v
        def __exit__(self, *a):
            for k, v in self._old.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v
    return _Ctx()


def _col(table, name):
    return next(c for c in table.columns if c.name == name)


# ── Ayrıştırma ────────────────────────────────────────────────────

def test_turkce_csv_tipleri():
    data = ("Satış Tarihi;Bölge;Satış Tutarı;Adet;Oran\n"
            "31.12.2026;İstanbul;1.234,56;3;0,15\n"
            "01.01.2027;Ankara;987,10;1;0,5\n").encode("cp1254")
    t = fi.parse_upload("satislar.csv", data)
    assert t.table == "satislar" and t.row_count == 2
    assert _col(t, "satis_tarihi").type == "date"
    assert _col(t, "satis_tarihi").values == ["2026-12-31", "2027-01-01"]
    assert _col(t, "bolge").values == ["İstanbul", "Ankara"]
    assert _col(t, "satis_tutari").type == "real"
    assert _col(t, "satis_tutari").values == [1234.56, 987.1]
    assert _col(t, "adet").type == "integer"
    assert _col(t, "oran").values == [0.15, 0.5]
    assert _col(t, "satis_tutari").label == "Satış Tutarı"


def test_utf8_bom_ve_virgul_ayraci():
    t = fi.parse_upload("a.csv", "\ufeffid,ad,tutar\n1,Ali,3.5\n2,Veli,4\n".encode("utf-8"))
    assert [c.name for c in t.columns] == ["id", "ad", "tutar"]
    assert _col(t, "id").type == "integer"
    assert _col(t, "tutar").values == [3.5, 4.0]


def test_binlik_nokta_turkce_kabul_edilir():
    t = fi.parse_upload("b.csv", b"tutar\n1.234\n12.345\n")
    assert _col(t, "tutar").values == [1234, 12345]


def test_xlsx_tarih_ve_sayi():
    import openpyxl
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["Tarih", "Ürün Adı", "Fiyat", "2025"])
    ws.append([dt.datetime(2026, 3, 1), "Kalem A", 12.5, 1])
    ws.append([dt.datetime(2026, 3, 2), "Kalem B", 7, None])
    bio = io.BytesIO()
    wb.save(bio)
    t = fi.parse_upload("urunler.xlsx", bio.getvalue())
    assert _col(t, "tarih").type == "date" and _col(t, "tarih").values[0] == "2026-03-01"
    assert _col(t, "urun_adi").values == ["Kalem A", "Kalem B"]
    assert _col(t, "fiyat").type == "real"
    assert _col(t, "k_2025").type == "integer" and _col(t, "k_2025").values == [1, None]


def test_gecersiz_tarih_metin_kalir():
    t = fi.parse_upload("t.csv", b"tarih\n31.02.2026\n01.01.2026\n")
    assert _col(t, "tarih").type == "text"


def test_karisik_sayi_bicimi_metin_olur():
    # Hem Türkçe ondalık hem İngilizce nokta aynı kolonda: tek yoruma zorlanmaz, metin kalır.
    t = fi.parse_upload("k.csv", b"x;y\n1,5;a\n2.25;b\n")
    assert _col(t, "x").type == "text"


# ── Kolon adı güvenliği ───────────────────────────────────────────

def test_kolon_adi_sql_enjeksiyonu_temizlenir():
    t = fi.parse_upload("e.csv", b'"; DROP TABLE x; --";"a""b"\n1;2\n')
    names = [c.name for c in t.columns]
    for n in names:
        assert all(ch.isalnum() or ch == "_" for ch in n), n
        assert n[0].isalpha() or n[0] == "_", n
    assert len(set(names)) == len(names)


def test_kolon_adi_cakisma_ve_bos_baslik():
    t = fi.parse_upload("c.csv", b"Ad;Ad;;ad\n1;2;3;4\n")
    assert [c.name for c in t.columns] == ["ad", "ad_2", "kolon_3", "ad_3"]


def test_tablo_adi_yol_bileseni_icermez():
    t = fi.parse_upload("../../etc/passwd.csv", b"a\n1\n")
    assert t.table == "passwd"


# ── Sınırlar ve reddedilen girdiler ──────────────────────────────

def _expect_reject(name, data, contains=None):
    try:
        fi.parse_upload(name, data)
    except fi.FileImportError as e:
        if contains:
            assert contains in str(e), str(e)
        return
    raise AssertionError(f"kabul edilmemeliydi: {name}")


def test_reddedilen_girdiler():
    _expect_reject("x.csv", b"")
    _expect_reject("x.csv", b"a;b\n")
    _expect_reject("x.exe", b"a,b\n1,2\n", "Yalnız")
    _expect_reject("x.xlsx", b"PK\x03\x04garbage", "bozuk")
    _expect_reject("x.xlsx", b"this is not zip at all", "biçiminde değil")
    _expect_reject("x.csv", b"a,b\n1,2,3\n", "fazla hücre")
    _expect_reject("x.csv", b"a\n" + b"1\n" * (fi.MAX_ROWS + 1), "Satır sayısı")


def test_zip_bombasi_reddedilir():
    # 20 MB sıfır: sıkıştırma oranı çok yüksek; açılmadan reddedilmeli.
    bio = io.BytesIO()
    with zipfile.ZipFile(bio, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("xl/worksheets/sheet1.xml", b"\x00" * (20 * 1024 * 1024))
    _expect_reject("bomba.xlsx", bio.getvalue(), "şüpheli")


def test_dosya_boyutu_siniri():
    _expect_reject("buyuk.csv", b"a\n" + b"1\n" * (fi.MAX_FILE_BYTES // 2 + 10), "boyutu")


def test_kolon_adi_alfabe_disi_karakterlerde_bos_kalmaz():
    assert fi.safe_identifier("★★★", set(), fallback="kolon_1") == "kolon_1"
    assert fi.safe_identifier("Ürün-Kodu (TL)", set()) == "urun_kodu_tl"


# ── Yükleme uç noktası ────────────────────────────────────────────

def _make_client(root_env: str | None, role: str = "editor"):
    """Yalnız /api/uploads yönlendiricisini içeren minimal uygulama. Kimlik ve depolar test için enjekte edilir."""
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from app.api import uploads
    from app.deps import get_current_user, get_registry, get_repo
    from app.core.connector_registry import ConnectorRegistry
    from app.core.repository import ConnectionRepository
    from app.db.sqlite_store import SQLiteStore

    store = SQLiteStore(":memory:")
    repo = ConnectionRepository(store)
    registry = ConnectorRegistry()
    app = FastAPI()
    app.include_router(uploads.router, prefix="/api/uploads")
    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(user_id="u1", role=role)
    app.dependency_overrides[get_registry] = lambda: registry
    app.dependency_overrides[get_repo] = lambda: repo
    return TestClient(app), repo, registry


def _upload(client, name, data):
    return client.post("/api/uploads", files={"file": (name, data, "application/octet-stream")})


def test_yukleme_kok_tanimsizken_503():
    with _env(DATALENS_SQLITE_ROOT=None):
        client, _, _ = _make_client(None)
        r = _upload(client, "a.csv", b"a\n1\n")
        assert r.status_code == 503, r.text


def test_yukleme_basarili_ve_sorgulanabilir():
    with tempfile.TemporaryDirectory() as root, _env(DATALENS_SQLITE_ROOT=root):
        client, repo, registry = _make_client(root)
        csv = "Bölge;Satış\nİzmir;10,5\n\"'); DROP TABLE x; --\";7,25\n".encode("cp1254")
        r = _upload(client, "satis.csv", csv)
        assert r.status_code == 201, r.text
        body = r.json()
        assert body["table"] == "satis" and body["row_count"] == 2
        assert [c["type"] for c in body["columns"]] == ["text", "real"]

        # Dosya kök altındaki _uploads klasöründe ve kayıt sahibi yükleyen kullanıcı.
        path = os.path.join(root, "_uploads", f"{body['conn_id']}.sqlite")
        assert os.path.isfile(path)
        meta = repo.get_or_raise(body["conn_id"])
        assert meta.owner_id == "u1" and meta.db_type == "sqlite"
        assert not os.path.isabs(meta.database)

        # Bağlantı üzerinden sorgu: değer parametreli yazıldığı için metin olarak durur.
        eng = registry.get_engine(body["conn_id"], "sqlite", {"database": meta.database})
        with eng.connect() as c:
            rows = c.exec_driver_sql('SELECT "bolge", "satis" FROM "satis" ORDER BY rowid').fetchall()
        assert tuple(rows[0]) == ("İzmir", 10.5), rows
        assert tuple(rows[1]) == ("'); DROP TABLE x; --", 7.25), rows
        registry.remove_engine(body["conn_id"])


def test_yukleme_viewer_403():
    with tempfile.TemporaryDirectory() as root, _env(DATALENS_SQLITE_ROOT=root):
        client, _, _ = _make_client(root, role="viewer")
        assert _upload(client, "a.csv", b"a\n1\n").status_code == 403


def test_yukleme_boyut_siniri_413():
    with tempfile.TemporaryDirectory() as root, _env(DATALENS_SQLITE_ROOT=root):
        client, _, _ = _make_client(root)
        big = b"a\n" + b"1\n" * (fi.MAX_FILE_BYTES // 2 + 100)
        assert _upload(client, "b.csv", big).status_code == 413


def test_yukleme_gecersiz_dosya_422_ve_iz_birakmaz():
    with tempfile.TemporaryDirectory() as root, _env(DATALENS_SQLITE_ROOT=root):
        client, _, _ = _make_client(root)
        assert _upload(client, "x.exe", b"a\n1\n").status_code == 422
        assert _upload(client, "x.xlsx", b"PK\x03\x04bozuk").status_code == 422
        upload_dir = os.path.join(root, "_uploads")
        assert not os.path.isdir(upload_dir) or os.listdir(upload_dir) == []


def test_yol_gecisi_dosya_adinda_etkisiz():
    with tempfile.TemporaryDirectory() as root, _env(DATALENS_SQLITE_ROOT=root):
        client, _, _ = _make_client(root)
        r = _upload(client, "../../../tmp/evil.csv", b"a\n1\n")
        assert r.status_code == 201, r.text
        assert r.json()["name"] == "evil.csv"
        parent = os.path.dirname(root)
        assert not any(f.startswith("evil") for f in os.listdir(parent))


if __name__ == "__main__":
    TESTS = [v for k, v in dict(globals()).items() if k.startswith("test_") and callable(v)]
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
