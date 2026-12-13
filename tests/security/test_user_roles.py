"""
Üç rollü model (admin / editor / viewer) ve kullanıcı yönetimi regresyon testleri.

  1. Repo: geçersiz rol reddedilir; list_all parola hash'i döndürmez (API çıktısında da yok).
  2. Kullanıcı yönetimi uçları yalnız admin'dir (viewer ve editor 403).
  3. Rol değişikliği: kendi rolünü değiştiremez; son admin düşürülemez; olmayan kullanıcı 404.
  4. Parola sıfırlama: yeni parola çalışır, eski parola çalışmaz.
  5. Dataset ve pano yazma uçları (create/update/delete) viewer için 403, editor ve admin için geçer.
     Testler fonksiyonları doğrudan değil, FastAPI'nin bağladığı Depends zinciri üzerinden kontrol eder.

Çalıştırma:
  cd <repo> && venv/bin/python tests/security/test_user_roles.py
"""
from __future__ import annotations

import inspect
import os
import sys
import traceback
from types import SimpleNamespace

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
os.environ.setdefault("DATALENS_JWT_SECRET", "yalnizca-test-icin-sir-2")

from fastapi import HTTPException  # noqa: E402

from app.db.sqlite_store import SQLiteStore  # noqa: E402
from app.auth.user_repository import UserRepository  # noqa: E402
from app.api import users as users_api  # noqa: E402
from app.api import datasets as ds_api  # noqa: E402
from app.api import dashboard as dash_api  # noqa: E402


def _status(fn):
    try:
        fn()
    except HTTPException as e:
        return e.status_code
    return 200


def _u(uid, role):
    return SimpleNamespace(user_id=uid, username=uid, role=role)


def _repo():
    store = SQLiteStore(":memory:")
    repo = UserRepository(store)
    admin = repo.create("kok", "guclu-sifre-1", role="admin")
    editor = repo.create("edt", "guclu-sifre-1", role="editor")
    viewer = repo.create("vw", "guclu-sifre-1", role="viewer")
    return repo, admin, editor, viewer


def _guard(endpoint, name="current"):
    """Endpoint'in `current` parametresine bağlı Depends callable'ı (require_role/_check)."""
    default = inspect.signature(endpoint).parameters[name].default
    return default.dependency


# ── 1. Repo ───────────────────────────────────────────────────────

def test_gecersiz_rol_reddedilir():
    repo, *_ = _repo()
    try:
        repo.create("yeni", "guclu-sifre-1", role="superuser")
    except ValueError:
        assert repo.get_by_username("yeni") is None, "geçersiz rolle kullanıcı yazıldı"
        return
    raise AssertionError("geçersiz rol kabul edildi")


def test_editor_olusturulabilir():
    repo, *_ = _repo()
    u = repo.create("ali_ed", "guclu-sifre-1", role="editor")
    assert u.role == "editor"


def test_liste_parola_hashi_icermez():
    repo, *_ = _repo()
    out = users_api.list_users(current=_u("kok", "admin"), repo=repo)
    assert len(out) == 3, out
    for row in out:
        assert "password_hash" not in row and "password" not in row, row
        assert set(row) == {"user_id", "username", "role", "created_at", "last_login"}, row


# ── 2. Kullanıcı yönetimi yalnız admin ────────────────────────────

def test_kullanici_uclari_yalniz_admin():
    # Dört kullanıcı ucunun bağımlılığı (require_role("admin")) editor ve viewer'ı 403 ile reddeder.
    for ep in (users_api.list_users, users_api.create_user,
               users_api.update_user_role, users_api.reset_user_password):
        guard = _guard(ep)
        assert _status(lambda: guard(current=_u("x", "editor"))) == 403, ep.__name__
        assert _status(lambda: guard(current=_u("x", "viewer"))) == 403, ep.__name__
        assert _status(lambda: guard(current=_u("x", "admin"))) == 200, ep.__name__


# ── 3. Rol değişikliği kuralları ──────────────────────────────────

def test_kendi_rolunu_degistiremez():
    repo, admin, *_ = _repo()
    body = users_api.UserRoleIn(role="viewer")
    assert _status(lambda: users_api.update_user_role(admin.user_id, body,
                                                     current=_u(admin.user_id, "admin"), repo=repo)) == 400
    assert repo.get_by_id(admin.user_id).role == "admin"


def test_son_admin_dusurulemez():
    repo, admin, *_ = _repo()
    other = repo.create("yonetici2", "guclu-sifre-1", role="admin")
    body = users_api.UserRoleIn(role="viewer")
    # İki admin varken biri düşürülebilir.
    assert _status(lambda: users_api.update_user_role(other.user_id, body,
                                                     current=_u(admin.user_id, "admin"), repo=repo)) == 200
    assert repo.get_by_id(other.user_id).role == "viewer"
    # Artık tek admin var: onu düşürmeye çalışmak 409 döner (kendi rolü olmayan bir çağıran için).
    assert repo.count_admins() == 1
    assert _status(lambda: users_api.update_user_role(admin.user_id, body,
                                                     current=_u("baska", "admin"), repo=repo)) == 409
    assert repo.get_by_id(admin.user_id).role == "admin"


def test_olmayan_kullanici_404():
    repo, admin, *_ = _repo()
    body = users_api.UserRoleIn(role="editor")
    assert _status(lambda: users_api.update_user_role("yok", body,
                                                     current=_u(admin.user_id, "admin"), repo=repo)) == 404


def test_rol_editor_yapilabilir():
    repo, admin, editor, viewer = _repo()
    body = users_api.UserRoleIn(role="editor")
    assert _status(lambda: users_api.update_user_role(viewer.user_id, body,
                                                     current=_u(admin.user_id, "admin"), repo=repo)) == 200
    assert repo.get_by_id(viewer.user_id).role == "editor"


# ── 4. Parola sıfırlama ───────────────────────────────────────────

def test_parola_sifirlama_yeni_parolayla_calisir():
    repo, admin, editor, viewer = _repo()
    body = users_api.PasswordResetIn(password="yeni-parola-9")
    assert _status(lambda: users_api.reset_user_password(viewer.user_id, body,
                                                        current=_u(admin.user_id, "admin"), repo=repo)) == 200
    assert repo.authenticate("vw", "yeni-parola-9") is not None, "yeni parola çalışmadı"
    assert repo.authenticate("vw", "guclu-sifre-1") is None, "eski parola hâlâ çalışıyor"


def test_olmayan_kullanici_parola_sifirlayamaz():
    repo, admin, *_ = _repo()
    body = users_api.PasswordResetIn(password="yeni-parola-9")
    assert _status(lambda: users_api.reset_user_password("yok", body,
                                                        current=_u(admin.user_id, "admin"), repo=repo)) == 404


# ── 5. Dataset ve pano yazma yetkisi ──────────────────────────────

def test_dataset_ve_pano_yazma_bagimliligi_viewer_reddeder():
    targets = [ds_api.create_dataset, ds_api.update_dataset, ds_api.delete_dataset,
               dash_api.create_dashboard, dash_api.update_dashboard, dash_api.delete_dashboard]
    for ep in targets:
        guard = _guard(ep)
        assert _status(lambda: guard(current=_u("v", "viewer"))) == 403, ep.__name__


def test_dataset_ve_pano_yazma_bagimliligi_editor_ve_admin_kabul():
    targets = [ds_api.create_dataset, ds_api.update_dataset, ds_api.delete_dataset,
               dash_api.create_dashboard, dash_api.update_dashboard, dash_api.delete_dashboard]
    for ep in targets:
        guard = _guard(ep)
        assert _status(lambda: guard(current=_u("e", "editor"))) == 200, ep.__name__
        assert _status(lambda: guard(current=_u("a", "admin"))) == 200, ep.__name__


def test_okuma_ve_calistirma_viewer_icin_acik():
    # Okuma uçları get_current_user kullanır; viewer rolü engellenmez.
    for ep in (ds_api.list_datasets, ds_api.get_dataset, ds_api.run_dataset,
               dash_api.list_dashboards, dash_api.get_dashboard):
        guard = _guard(ep)
        assert guard is not None
        assert getattr(guard, "__name__", "") == "get_current_user", (ep.__name__, guard)


# ── 6. Parola sıfırlanınca eski oturumlar düşer ───────────────────

def _req(repo):
    """get_current_user için minimal istek: yalnız app.state.user_repo ve çerez/başlık alanları."""
    return SimpleNamespace(app=SimpleNamespace(state=SimpleNamespace(user_repo=repo)),
                           cookies={}, headers={}, method="GET")


def _bearer(token):
    from fastapi.security import HTTPAuthorizationCredentials
    return HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)


def test_token_surumu_claim_olarak_tasinir():
    from app.auth.jwt_core import create_token, parse_token
    data = parse_token(create_token("u1", "ali", "viewer", 3))
    assert data.token_version == 3, data
    # Eski token (tv yok) 0 sayılır.
    assert parse_token(create_token("u1", "ali", "viewer")).token_version == 0


def test_parola_sifirlama_eski_oturumu_dusurur():
    from app import deps
    from app.auth.jwt_core import create_token
    repo, admin, editor, viewer = _repo()
    old_token = create_token(viewer.user_id, viewer.username, viewer.role, viewer.token_version)
    # Sıfırlamadan önce oturum geçerli.
    assert deps.get_current_user(_req(repo), _bearer(old_token)).user_id == viewer.user_id
    users_api.reset_user_password(viewer.user_id, users_api.PasswordResetIn(password="yeni-parola-9"),
                                  current=_u(admin.user_id, "admin"), repo=repo)
    # Sıfırlamadan sonra eski token 401 alır.
    assert _status(lambda: deps.get_current_user(_req(repo), _bearer(old_token))) == 401
    # Yeni parolayla açılan yeni oturum çalışır.
    fresh = repo.authenticate("vw", "yeni-parola-9")
    new_token = create_token(fresh.user_id, fresh.username, fresh.role, fresh.token_version)
    assert deps.get_current_user(_req(repo), _bearer(new_token)).user_id == viewer.user_id


def test_rol_degisikligi_oturumu_dusurmez():
    from app import deps
    from app.auth.jwt_core import create_token
    repo, admin, editor, viewer = _repo()
    tok = create_token(viewer.user_id, viewer.username, viewer.role, viewer.token_version)
    repo.update_role(viewer.user_id, "editor")
    data = deps.get_current_user(_req(repo), _bearer(tok))
    assert data.role == "editor", "rol DB'den okunmadı"


# ── Çalıştırıcı ───────────────────────────────────────────────────

def main() -> int:
    tests = [(n, f) for n, f in sorted(globals().items()) if n.startswith("test_") and callable(f)]
    failed = 0
    for name, fn in tests:
        try:
            fn()
            print(f"PASS {name}")
        except Exception:
            failed += 1
            print(f"FAIL {name}")
            traceback.print_exc()
    print(f"{len(tests) - failed}/{len(tests)} geçti")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
