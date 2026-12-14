"""
Giriş kaba kuvvet koruması ve kullanıcı adı zamanlama sızıntısı.

  - Art arda başarısız girişte (IP + kullanıcı adı) 429 + Retry-After döner; doğru parola da engelli kalır.
  - Başka kullanıcı adı / başka IP etkilenmez (başkasının hesabını kilitleyerek hizmet engelleme yapılamaz).
  - IP başına toplam başarısız deneme sınırı vardır.
  - Başarılı giriş (IP, kullanıcı) sayacını sıfırlar.
  - X-Real-IP yalnız özel/yerel eşten (nginx) gelirse kabul edilir; internetten gelen istek başlıkla IP uyduramaz.
  - Kullanıcı yoksa da scrypt çalışır (yanıt süresinden kullanıcı adı anlaşılmaz).

Çalıştırma:
  python tests/security/test_login_throttle.py
"""
from __future__ import annotations

import os
import sys
import traceback
from types import SimpleNamespace

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

os.environ.setdefault("DATALENS_JWT_SECRET", "yalnizca-test-icin-sir")
os.environ["DATALENS_LOGIN_MAX_FAILS"] = "5"
os.environ["DATALENS_LOGIN_MAX_FAILS_PER_IP"] = "8"
os.environ["DATALENS_LOGIN_WINDOW_SECONDS"] = "900"

from fastapi import HTTPException, Response  # noqa: E402
from starlette.requests import Request  # noqa: E402

from app.api import auth  # noqa: E402
from app.auth import user_repository  # noqa: E402
from app.auth.login_limiter import client_ip, limiter  # noqa: E402

KULLANICI = SimpleNamespace(user_id="u-1", username="ali", role="viewer", token_version=0)


class _Repo:
    def authenticate(self, username, password):
        return KULLANICI if (username == "ali" and password == "dogru") else None


def _istek(peer="203.0.113.7", headers=None):
    basliklar = [(k.lower().encode(), v.encode()) for k, v in (headers or {}).items()]
    return Request({"type": "http", "method": "POST", "headers": basliklar, "client": (peer, 5555)})


def _giris(kullanici, parola, peer="203.0.113.7", headers=None):
    return auth.login(SimpleNamespace(username=kullanici, password=parola), _istek(peer, headers), Response(), _Repo())


def _kod(fn):
    try:
        fn()
        return 200
    except HTTPException as e:
        return e.status_code


def _temiz():
    limiter.reset()


def test_bes_hatadan_sonra_429_ve_dogru_parola_da_engelli():
    _temiz()
    for _ in range(5):
        assert _kod(lambda: _giris("ali", "yanlis")) == 401
    assert _kod(lambda: _giris("ali", "dogru")) == 429
    try:
        _giris("ali", "dogru")
    except HTTPException as e:
        assert int(e.headers["Retry-After"]) > 0


def test_baska_ip_etkilenmez():
    _temiz()
    for _ in range(5):
        _kod(lambda: _giris("ali", "yanlis", peer="203.0.113.7"))
    assert _kod(lambda: _giris("ali", "dogru", peer="198.51.100.9")) == 200


def test_baska_kullanici_adi_ayni_ipden_engellenmez():
    _temiz()
    for _ in range(5):
        _kod(lambda: _giris("ali", "yanlis"))
    # 'ali' engelli; 'veli' için sayaç ayrı (IP toplamı henüz 8'in altında)
    assert _kod(lambda: _giris("veli", "yanlis")) == 401


def test_ip_basina_toplam_sinir():
    _temiz()
    for i in range(8):
        assert _kod(lambda: _giris(f"u{i}", "yanlis")) == 401
    assert _kod(lambda: _giris("yepyeni", "yanlis")) == 429


def test_basarili_giris_sayaci_sifirlar():
    _temiz()
    for _ in range(4):
        _kod(lambda: _giris("ali", "yanlis"))
    assert _kod(lambda: _giris("ali", "dogru")) == 200
    for _ in range(4):
        assert _kod(lambda: _giris("ali", "yanlis")) == 401  # sayaç baştan başladı; hâlâ 5'in altında


def test_kullanici_adi_buyuk_kucuk_harf_ayni_sayilir():
    _temiz()
    for ad in ("ALI", "Ali", "ali", "aLi", "ALi"):
        _kod(lambda ad=ad: _giris(ad, "yanlis"))
    assert _kod(lambda: _giris("ali", "dogru")) == 429


def test_x_real_ip_yalniz_ozel_esten_kabul_edilir():
    # nginx (özel/yerel eş): başlıktaki gerçek istemci IP'si kullanılır
    assert client_ip(_istek("172.18.0.1", {"X-Real-IP": "198.51.100.20"})) == "198.51.100.20"
    assert client_ip(_istek("127.0.0.1", {"X-Real-IP": "198.51.100.21"})) == "198.51.100.21"
    # internetten doğrudan gelen istek başlıkla IP uyduramaz
    assert client_ip(_istek("8.8.8.8", {"X-Real-IP": "10.0.0.1"})) == "8.8.8.8"
    # belge/test aralığı (203.0.113.0/24) güvenilir vekil sayılmaz
    assert client_ip(_istek("203.0.113.7", {"X-Real-IP": "10.0.0.1"})) == "203.0.113.7"
    # bozuk başlık yok sayılır
    assert client_ip(_istek("172.18.0.1", {"X-Real-IP": "bozuk"})) == "172.18.0.1"


def test_kullanici_yoksa_da_scrypt_calisir():
    cagrilar = []
    gercek = user_repository._verify_password

    class _Depo:
        def fetchone(self, *a, **k):
            return None

        def execute(self, *a, **k):  # pragma: no cover
            raise AssertionError("kullanıcı yokken yazma olmamalı")

    def _izle(parola, hash_):
        cagrilar.append(hash_)
        return gercek(parola, hash_)

    user_repository._verify_password = _izle
    try:
        sonuc = user_repository.UserRepository(_Depo()).authenticate("yok-boyle-biri", "x")
    finally:
        user_repository._verify_password = gercek
    assert sonuc is None
    assert len(cagrilar) == 1, "kullanıcı yokken de scrypt (sahte hash ile) çalışmalı"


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
