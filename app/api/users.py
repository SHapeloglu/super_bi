"""
/api/users — kullanıcı yönetimi (yalnız admin): listele, oluştur, rol değiştir, parola sıfırla.
Roller: admin (her şey + kullanıcı yönetimi), editor (veri seti/pano oluşturur ve düzenler),
viewer (yalnız görür ve çalıştırır). Rol her istekte veritabanından okunur (deps.get_current_user).
"""
from typing import Literal

import re

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from app.auth.user_repository import UserRepository
from app.deps import get_user_repo, require_role, get_current_user, get_attr_repo

router = APIRouter()

RoleName = Literal["admin", "editor", "viewer"]


class UserCreate(BaseModel):
    username: str = Field(min_length=3, max_length=64)
    password: str = Field(min_length=8, max_length=256)
    role: RoleName = "viewer"


class UserRoleIn(BaseModel):
    role: RoleName


class PasswordResetIn(BaseModel):
    password: str = Field(min_length=8, max_length=256)


def _user_out(u) -> dict:
    # Parola hash'i asla istemciye dönmez.
    return {
        "user_id": u.user_id,
        "username": u.username,
        "role": u.role,
        "created_at": u.created_at,
        "last_login": u.last_login,
    }


@router.get("")
def list_users(
    current = Depends(require_role("admin")),
    repo: UserRepository = Depends(get_user_repo),
):
    """Tüm kullanıcıları listeler (yalnız admin)."""
    return [_user_out(u) for u in repo.list_all()]


@router.post("", status_code=201)
def create_user(
    body: UserCreate,
    # Faz 0.3: kullanıcı oluşturmak yalnız admin işi.
    current = Depends(require_role("admin")),
    repo: UserRepository = Depends(get_user_repo),
):
    """Yeni kullanıcı oluşturur (201). Kullanıcı adı alınmışsa 409 döner. Yalnız admin."""
    try:
        user = repo.create(body.username, body.password, role=body.role)
    except ValueError as e:
        raise HTTPException(status_code=409, detail=str(e))
    return {"user_id": user.user_id, "username": user.username, "role": user.role}


@router.patch("/{user_id}")
def update_user_role(
    user_id: str,
    body: UserRoleIn,
    current = Depends(require_role("admin")),
    repo: UserRepository = Depends(get_user_repo),
):
    """Kullanıcının rolünü değiştirir (yalnız admin).

    Kendi rolünü değiştiremez (kilitlenmeyi önler). Sistemdeki son admin düşürülemez.
    """
    target = repo.get_by_id(user_id)
    if target is None:
        raise HTTPException(status_code=404, detail="Kullanıcı bulunamadı")
    if user_id == current.user_id:
        raise HTTPException(status_code=400, detail="Kendi rolünüzü değiştiremezsiniz")
    if target.role == "admin" and body.role != "admin" and repo.count_admins() <= 1:
        raise HTTPException(status_code=409, detail="Son yönetici rolü düşürülemez")
    repo.update_role(user_id, body.role)
    return {"user_id": user_id, "role": body.role, "msg": "Rol güncellendi"}


@router.post("/{user_id}/password")
def reset_user_password(
    user_id: str,
    body: PasswordResetIn,
    current = Depends(require_role("admin")),
    repo: UserRepository = Depends(get_user_repo),
):
    """Kullanıcının parolasını admin tarafından sıfırlar (yalnız admin). Yeni parola hash'lenerek yazılır."""
    if repo.get_by_id(user_id) is None:
        raise HTTPException(status_code=404, detail="Kullanıcı bulunamadı")
    repo.set_password(user_id, body.password)
    return {"user_id": user_id, "msg": "Parola sıfırlandı"}


class AttributeIn(BaseModel):
    """Kullanıcı özniteliği değeri (ör. department = 'sales')."""
    value: str = Field(min_length=1, max_length=256)


@router.put("/{user_id}/attributes/{key}")
def set_attribute(
    user_id: str,
    key: str,
    body: AttributeIn,
    current = Depends(get_current_user),
    attr_repo = Depends(get_attr_repo),
    user_repo = Depends(get_user_repo),
):
    """Kullanıcı özniteliğini ayarlar (yalnız admin). Satır kuralları bu değeri kullanır."""
    if current.role != "admin":
        raise HTTPException(status_code=403, detail="Öznitelikleri yalnız admin ayarlayabilir")
    if not re.fullmatch(r"[a-z_][a-z0-9_]{0,63}", key):
        raise HTTPException(status_code=400, detail="Geçersiz öznitelik anahtarı")
    if user_repo.get_by_id(user_id) is None:
        raise HTTPException(status_code=404, detail="Kullanıcı bulunamadı")
    attr_repo.set(user_id, key, body.value)
    return {"user_id": user_id, "key": key, "msg": "Öznitelik kaydedildi"}
