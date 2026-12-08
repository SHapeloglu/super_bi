"""
Bağlantı güncelleme testleri (PUT /api/connections/{conn_id}).

  - Yalnız bağlantının sahibi güncelleyebilir; başkasınınki 404.
  - conn_id ve bağlantı tipi değişmez; tip değişikliği 400.
  - Gönderilmeyen alanlar (ör. şema adı) korunur.
  - Parola boşsa kayıtlı parola korunur; doluysa yeni parola şifrelenerek kaydedilir.
  - Yeni ayarlarla test başarısızsa hiçbir kayıt değişmez.

Çalıştırma:
  python tests/security/test_connection_update.py
"""
from __future__ import annotations

import os
import sys
import traceback
from types import SimpleNamespace

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from cryptography.fernet import Fernet  # noqa: E402
from fastapi import HTTPException  # noqa: E402

os.environ.setdefault("DATALENS_DB_ENCRYPTION_KEY", Fernet.generate_key().decode())

from app.api import connections  # noqa: E402
from app.core.crypto import decrypt_password, encrypt_password  # noqa: E402
from app.core.repository import ConnectionMeta  # noqa: E402
from app.models.schemas import ConnectionUpdate  # noqa: E402

SAHIP = SimpleNamespace(user_id="admin-1", role="admin")


class _Repo:
    """ConnectionRepository taklidi: get_owned_or_raise ve save."""

    def __init__(self, meta: ConnectionMeta):
        self.meta = meta
        self.kaydedilen: list[ConnectionMeta] = []

    def get_owned_or_raise(self, conn_id, owner_id):
        if self.meta is None or self.meta.conn_id != conn_id or self.meta.owner_id != owner_id:
            raise KeyError(conn_id)
        return self.meta

    def save(self, meta):
        self.kaydedilen.append(meta)


class _Registry:
    """ConnectorRegistry taklidi: engine kurma ve test sonucu kontrolü."""

    def __init__(self, test_sonucu=(True, "ok")):
        self.test_sonucu = test_sonucu
        self.params: list[dict] = []
        self.silinen: list[str] = []

    def driver_installed(self, db_type):
        return True

    def get_engine(self, conn_id, db_type, params):
        self.params.append(params)
        return SimpleNamespace(conn_id=conn_id)

    def test_connection(self, engine):
        return self.test_sonucu

    def remove_engine(self, conn_id):
        self.silinen.append(conn_id)


def _mevcut(**ek) -> ConnectionMeta:
    alanlar = dict(
        conn_id="c-1", db_type="postgresql", host="eski-host", database="dwhmonitor",
        owner_id="admin-1", port=5432, user="superbi_ro",
        password_enc=encrypt_password("eski-parola"), schema_name="monitor", name="c-1",
    )
    alanlar.update(ek)
    return ConnectionMeta(**alanlar)


def _guncelle(meta, body, registry=None):
    repo = _Repo(meta)
    reg = registry or _Registry()
    sonuc = connections.update_connection("c-1", body, SAHIP, reg, repo)
    return sonuc, repo, reg


def test_sahip_guncelleyebilir_kimlik_korunur():
    sonuc, repo, _ = _guncelle(_mevcut(), ConnectionUpdate(host="yeni-host"))
    assert sonuc.conn_id == "c-1" and sonuc.status == "updated"
    kayit = repo.kaydedilen[0]
    assert kayit.conn_id == "c-1" and kayit.db_type == "postgresql"
    assert kayit.host == "yeni-host"


def test_baska_kullanici_404():
    meta = _mevcut(owner_id="baska-admin")
    try:
        _guncelle(meta, ConnectionUpdate(host="x"))
    except HTTPException as e:
        assert e.status_code == 404, e.status_code
        return
    raise AssertionError("başkasının bağlantısı güncellendi")


def test_baglanti_tipi_degistirilemez():
    try:
        _guncelle(_mevcut(), ConnectionUpdate(db_type="mysql"))
    except HTTPException as e:
        assert e.status_code == 400, e.status_code
        return
    raise AssertionError("bağlantı tipi değiştirildi")


def test_gonderilmeyen_sema_korunur():
    _, repo, _ = _guncelle(_mevcut(schema_name="monitor"), ConnectionUpdate(host="yeni-host"))
    assert repo.kaydedilen[0].schema_name == "monitor"


def test_bos_parola_eski_parolayi_korur():
    _, repo, reg = _guncelle(_mevcut(), ConnectionUpdate(host="yeni-host"))
    kayit = repo.kaydedilen[0]
    assert decrypt_password(kayit.password_enc) == "eski-parola"
    assert reg.params[0]["password"] == "eski-parola"


def test_yeni_parola_sifrelenip_kaydedilir():
    from pydantic import SecretStr

    body = ConnectionUpdate(password=SecretStr("yeni-parola"))
    _, repo, _ = _guncelle(_mevcut(), body)
    assert decrypt_password(repo.kaydedilen[0].password_enc) == "yeni-parola"


def test_test_basarisizsa_kayit_degismez():
    reg = _Registry(test_sonucu=(False, "kimlik dogrulama basarisiz"))
    try:
        _guncelle(_mevcut(), ConnectionUpdate(host="yeni-host"), registry=reg)
    except HTTPException as e:
        assert e.status_code == 400 and "kimlik" in str(e.detail), e.detail
        assert reg.silinen == ["c-1", "c-1"], reg.silinen
        return
    raise AssertionError("başarısız test ile kayıt yapıldı")


TESTS = [v for k, v in list(globals().items()) if k.startswith("test_") and callable(v)]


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
