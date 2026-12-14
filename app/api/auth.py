"""
/api/auth — kayıt + giriş
YENİDEN OLUŞTURULDU: main.py'nin eski (auth öncesi) versiyonunda bu router
hiç include edilmemişti — ama get_current_user JWT bekliyor, dolayısıyla
token üretecek bir login endpoint'i olmak zorunda. Bu dosya o eksikliği
kapatmak için eklendi.

İlk kullanıcı otomatik admin olur (bootstrap) — sıfırdan kurulan bir
sistemde giriş yapacak hiç kimse olmaması sorununu çözer. Sonraki kayıtlar
'viewer' rolüyle açılır, admin gerekirse sonradan DB'de rolünü değiştirir.
"""
import os

from fastapi import APIRouter, Depends, HTTPException, Request, Response

from app.auth.jwt_core import create_token, token_suresi_saniye
from app.auth.login_limiter import client_ip, limiter
from app.auth.user_repository import UserRepository
from app.deps import SESSION_COOKIE, get_current_user, get_user_repo
from app.models.schemas import TokenResponse, UserLogin, UserRegister

router = APIRouter()


def _oturum_cerezi_yaz(response: Response, token: str) -> None:
    """Oturum belirteci httpOnly çereze yazılır: JS okuyamaz, HTTPS üzerinden gider, çapraz-site istekte gönderilmez."""
    response.set_cookie(
        key=SESSION_COOKIE,
        value=token,
        max_age=token_suresi_saniye(),
        path="/",
        httponly=True,
        secure=True,
        samesite="strict",
    )


def _oturum_cerezini_sil(response: Response) -> None:
    response.delete_cookie(key=SESSION_COOKIE, path="/", httponly=True, secure=True, samesite="strict")


def _registration_open(repo: UserRepository) -> bool:
    """Kayıt açık mı? Boş sistemde (bootstrap) her zaman; aksi halde yalnız DATALENS_ALLOW_REGISTER=true ise."""
    if repo.count() == 0:
        return True
    return os.environ.get("DATALENS_ALLOW_REGISTER", "false").strip().lower() == "true"


@router.get("/registration")
def registration_status(repo: UserRepository = Depends(get_user_repo)):
    """Arayüz için: kayıt formu gösterilsin mi? Kimlik gerektirmez; yalnız açık/kapalı bilgisi döner."""
    return {"open": _registration_open(repo)}


@router.post("/register", response_model=TokenResponse, status_code=201)
def register(
    body: UserRegister,
    response: Response,
    repo: UserRepository = Depends(get_user_repo),
):
    # İlk kayıt admin olur (ilk kurulumda giriş yapacak kimse kalmasın diye). Rol, kaydın eklendiği
    # tek SQL içinde belirlenir (repo.create); bu sayede aynı anda gelen iki ilk kayıt da admin olamaz.
    """
    Yeni kullanıcı kaydı (201). İlk kullanıcı admin, sonrakiler viewer rolüyle açılır. Kullanıcı adı alınmışsa 409 döner.
    Başarılıysa oturum çerezi yazılır ve token cevapta da döner (API istemcileri için); ayrıca giriş yapılması gerekmez.
    """
    # Faz 0.3: açık kayıt varsayılan olarak kapalı. Sistemde kullanıcı varken yeni kayıt yalnız
    # DATALENS_ALLOW_REGISTER=true ise kabul edilir; yeni kullanıcıyı admin POST /api/users ile ekler.
    # Boş sistemde (bootstrap) ilk kayıt her zaman açıktır.
    if not _registration_open(repo):
        raise HTTPException(status_code=403, detail="Kayıt kapalı; kullanıcıyı yönetici oluşturmalı")

    try:
        user = repo.create(body.username, body.password)
    except ValueError as e:
        raise HTTPException(status_code=409, detail=str(e))

    # JWT token: kullanıcı kimliği, adı ve rolünü taşır. Tarayıcı çerezle, API istemcisi Authorization başlığıyla kullanır.
    token = create_token(user.user_id, user.username, user.role, user.token_version)
    _oturum_cerezi_yaz(response, token)
    return TokenResponse(access_token=token, role=user.role, user_id=user.user_id)


@router.post("/login", response_model=TokenResponse)
def login(
    body: UserLogin,
    request: Request,
    response: Response,
    repo: UserRepository = Depends(get_user_repo),
):
    """Kullanıcı adı ve şifreyle giriş yapar. Başarılıysa oturum çerezi yazılır ve token döner; hatalıysa 401 döner.
    Art arda başarısız denemelerde (IP + kullanıcı adı, ve IP başına) 429 döner (kaba kuvvet koruması)."""
    ip = client_ip(request)
    bekle = limiter.retry_after(ip, body.username)
    if bekle > 0:
        raise HTTPException(
            status_code=429,
            detail="Çok fazla başarısız giriş denemesi; daha sonra tekrar deneyin",
            headers={"Retry-After": str(bekle)},
        )
    user = repo.authenticate(body.username, body.password)
    # Kullanıcı adı yanlış ya da şifre yanlışsa aynı mesaj döner; böylece hangi kullanıcı adlarının var olduğu anlaşılmaz.
    if user is None:
        limiter.record_failure(ip, body.username)
        raise HTTPException(status_code=401, detail="Kullanıcı adı veya şifre hatalı")
    limiter.record_success(ip, body.username)

    token = create_token(user.user_id, user.username, user.role, user.token_version)
    _oturum_cerezi_yaz(response, token)
    return TokenResponse(access_token=token, role=user.role, user_id=user.user_id)


@router.post("/logout")
def logout(response: Response):
    """Oturum çerezini siler. Kimlik gerektirmez; çerez zaten yoksa da güvenle çağrılabilir."""
    _oturum_cerezini_sil(response)
    return {"ok": True}


@router.get("/me")
def me(current=Depends(get_current_user)):
    """Oturumdaki kullanıcının kimliği ve rolü. Arayüz açılışta oturumun hâlâ geçerli olup olmadığını bununla anlar."""
    return {"user_id": current.user_id, "username": current.username, "role": current.role}
