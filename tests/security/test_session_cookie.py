"""
Oturum çerezi güvenlik testleri.

  - Giriş ve kayıt oturum çerezini httpOnly; Secure; SameSite=Strict olarak yazar.
  - Çıkış çerezi siler.
  - Authorization başlığı çereze göre önceliklidir (API istemcileri etkilenmez).
  - Çerezle yapılan yazma (POST/PUT/DELETE) isteklerinde X-SuperBI-Istemci başlığı zorunludur (CSRF).
  - Güvenli metodlar (GET) ve Bearer istekleri CSRF başlığı olmadan çalışmaya devam eder.

Çalıştırma:
  python tests/security/test_session_cookie.py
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

from fastapi import HTTPException, Response  # noqa: E402
from starlette.requests import Request  # noqa: E402

from app import deps  # noqa: E402
from app.api import auth  # noqa: E402
from app.auth.jwt_core import create_token  # noqa: E402

KULLANICI = SimpleNamespace(user_id="u-1", username="ali", role="viewer", token_version=0)


class _Repo:
    """UserRepository taklidi: authenticate ve get_by_id."""

    def authenticate(self, username, password):
        return KULLANICI if password == "dogru" else None

    def get_by_id(self, user_id):
        return KULLANICI if user_id == KULLANICI.user_id else None


def _istek(method="GET", headers=None):
    """Starlette Request taklidi; app.state.user_repo test deposudur."""
    basliklar = [(k.lower().encode(), v.encode()) for k, v in (headers or {}).items()]
    scope = {
        "type": "http",
        "method": method,
        "headers": basliklar,
        "app": SimpleNamespace(state=SimpleNamespace(user_repo=_Repo())),
    }
    return Request(scope)


def _cerez(token):
    return {"cookie": f"{deps.SESSION_COOKIE}={token}"}


def _set_cookie(resp: Response) -> str:
    return resp.headers["set-cookie"]


def test_giris_oturum_cerezi_guvenli_bayraklarla_yazilir():
    resp = Response()
    sonuc = auth.login(SimpleNamespace(username="ali", password="dogru"), _istek("POST"), resp, _Repo())
    cerez = _set_cookie(resp)
    assert cerez.startswith(f"{deps.SESSION_COOKIE}="), cerez
    assert "HttpOnly" in cerez
    assert "Secure" in cerez
    assert "samesite=strict" in cerez.lower()
    assert "Path=/" in cerez
    # API istemcileri için token cevapta hâlâ var.
    assert sonuc.access_token


def test_kayit_oturum_cerezi_yazar():
    class _YeniRepo(_Repo):
        def count(self):
            return 0

        def create(self, username, password, role=None):
            return KULLANICI

    resp = Response()
    auth.register(SimpleNamespace(username="ali", password="dogru"), resp, _YeniRepo())
    assert "HttpOnly" in _set_cookie(resp)


def test_cikis_cerezi_siler():
    resp = Response()
    auth.logout(resp)
    cerez = _set_cookie(resp)
    assert cerez.startswith(f"{deps.SESSION_COOKIE}="), cerez
    assert "max-age=0" in cerez.lower() or "expires=" in cerez.lower(), cerez


def test_authorization_basligi_cerezden_once_gelir():
    token_baslik = create_token("u-1", "ali", "viewer")
    from fastapi.security import HTTPAuthorizationCredentials

    istek = _istek("GET", _cerez("cerez-degeri"))
    creds = HTTPAuthorizationCredentials(scheme="Bearer", credentials=token_baslik)
    token, cerezden = deps._belirtec_al(istek, creds)
    assert token == token_baslik and cerezden is False


def test_cerez_kullanilir_basliksa():
    istek = _istek("GET", _cerez("cerez-degeri"))
    token, cerezden = deps._belirtec_al(istek, None)
    assert token == "cerez-degeri" and cerezden is True


def test_cerezle_yazma_csrf_basligi_olmadan_403():
    token = create_token("u-1", "ali", "viewer")
    istek = _istek("POST", _cerez(token))
    try:
        deps.get_current_user(istek, None)
    except HTTPException as e:
        assert e.status_code == 403, e.status_code
        return
    raise AssertionError("CSRF başlığı olmadan çerezli POST kabul edildi")


def test_cerezle_yazma_csrf_basligiyla_kabul():
    token = create_token("u-1", "ali", "viewer")
    istek = _istek("POST", {**_cerez(token), "x-superbi-istemci": "web"})
    kullanici = deps.get_current_user(istek, None)
    assert kullanici.user_id == "u-1" and kullanici.role == "viewer"


def test_cerezle_get_csrf_basligi_gerektirmez():
    token = create_token("u-1", "ali", "viewer")
    istek = _istek("GET", _cerez(token))
    assert deps.get_current_user(istek, None).user_id == "u-1"


def test_bearer_yazma_csrf_basligi_gerektirmez():
    from fastapi.security import HTTPAuthorizationCredentials

    token = create_token("u-1", "ali", "viewer")
    istek = _istek("POST", {})
    creds = HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)
    assert deps.get_current_user(istek, creds).user_id == "u-1"


def test_optional_csrf_basliksiz_cerezle_none():
    token = create_token("u-1", "ali", "viewer")
    istek = _istek("PUT", _cerez(token))
    assert deps.get_current_user_optional(istek, None) is None


def test_cerezsiz_istek_401():
    try:
        deps.get_current_user(_istek("GET", {}), None)
    except HTTPException as e:
        assert e.status_code == 401, e.status_code
        return
    raise AssertionError("kimliksiz istek kabul edildi")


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
