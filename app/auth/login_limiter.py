"""
Giriş denemesi sınırlayıcı (kaba kuvvet koruması).

Bellek içi, süreç başına çalışır (uvicorn tek worker). Başarısız denemeler kayan bir pencerede sayılır:
  - (istemci IP, kullanıcı adı) çifti başına en fazla DATALENS_LOGIN_MAX_FAILS (varsayılan 5),
  - istemci IP başına en fazla DATALENS_LOGIN_MAX_FAILS_PER_IP (varsayılan 20).
Pencere DATALENS_LOGIN_WINDOW_SECONDS (varsayılan 900 sn = 15 dk). Sınır aşılınca giriş 429 ile reddedilir.

Anahtar kullanıcı adı TEK BAŞINA değildir: saldırgan başkasının hesabını kilitleyemesin (hizmet engelleme).
Başarılı girişte o (IP, kullanıcı) sayacı sıfırlanır.
Konteyner yeniden başlarsa sayaçlar sıfırlanır; nginx limit_req ikinci katman olarak önerilir.
"""
from __future__ import annotations

import ipaddress
import os
import threading
import time
from collections import deque

from fastapi import Request

_TRUSTED_PROXY_NETS = tuple(ipaddress.ip_network(n) for n in (
    "10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "fc00::/7",
))
_MAX_KEYS = 10_000  # bellek şişmesin: bu sayı aşılırsa süresi dolan kayıtlar silinir


def _int_env(name: str, default: int) -> int:
    try:
        v = int(os.environ.get(name, "").strip() or default)
    except ValueError:
        return default
    return v if v > 0 else default


def client_ip(req: Request) -> str:
    """İstemci IP'si. Bağlantı yerel/özel adresten (nginx) geliyorsa X-Real-IP'ye güvenilir; aksi halde doğrudan eş adres."""
    peer = req.client.host if req.client else ""
    try:
        peer_ip = ipaddress.ip_address(peer)
        # Yalnız yerel ve RFC1918/ULA ağlar güvenilir vekildir. (ipaddress.is_private belge/test aralıklarını da
        # kapsar; bu yüzden küme açıkça yazıldı.)
        trusted = peer_ip.is_loopback or any(peer_ip in net for net in _TRUSTED_PROXY_NETS if peer_ip.version == net.version)
    except ValueError:
        trusted = False
    if trusted:
        real = req.headers.get("x-real-ip", "").strip()
        try:
            return str(ipaddress.ip_address(real))
        except ValueError:
            pass
    return peer or "bilinmiyor"


class LoginLimiter:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._fails: dict[tuple, deque] = {}

    # Ayarlar her çağrıda okunur: test ve çalışma anında env ile değişebilir.
    @staticmethod
    def _window() -> int:
        return _int_env("DATALENS_LOGIN_WINDOW_SECONDS", 900)

    @staticmethod
    def _max_user() -> int:
        return _int_env("DATALENS_LOGIN_MAX_FAILS", 5)

    @staticmethod
    def _max_ip() -> int:
        return _int_env("DATALENS_LOGIN_MAX_FAILS_PER_IP", 20)

    def _prune(self, key: tuple, now: float) -> deque:
        q = self._fails.get(key)
        if q is None:
            return deque()
        w = self._window()
        while q and now - q[0] > w:
            q.popleft()
        if not q:
            self._fails.pop(key, None)
        return q

    def retry_after(self, ip: str, username: str) -> int:
        """Engelliyse kaç saniye sonra tekrar denenebileceği; engel yoksa 0."""
        now = time.time()
        uname = username.strip().lower()
        with self._lock:
            wait = 0
            for key, limit in ((("u", ip, uname), self._max_user()), (("ip", ip), self._max_ip())):
                q = self._prune(key, now)
                if len(q) >= limit:
                    wait = max(wait, int(q[0] + self._window() - now) + 1)
            return wait

    def record_failure(self, ip: str, username: str) -> None:
        now = time.time()
        uname = username.strip().lower()
        with self._lock:
            if len(self._fails) > _MAX_KEYS:
                for k in list(self._fails):
                    self._prune(k, now)
            for key in (("u", ip, uname), ("ip", ip)):
                self._fails.setdefault(key, deque()).append(now)

    def record_success(self, ip: str, username: str) -> None:
        with self._lock:
            self._fails.pop(("u", ip, username.strip().lower()), None)

    def reset(self) -> None:
        with self._lock:
            self._fails.clear()


limiter = LoginLimiter()
