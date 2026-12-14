"""
crypto.py — bağlantı şifrelerini diskte şifreli tutmak için

NEDEN GEREKLİ: Servis her yeniden başladığında (systemctl restart), RAM'de
tutulan SQLAlchemy engine'leri (ve onların içindeki düz metin şifreleri)
kaybolur. SQLite için sorun değil (şifre gerekmiyor), ama PostgreSQL/MySQL/
MSSQL bağlantıları restart sonrası "yeniden bağlanın" hatası veriyordu —
kullanıcı şifreyi HER restart'ta elle tekrar girmek zorunda kalıyordu.

ÇÖZÜM: Şifre, Fernet (AES128-CBC + HMAC, simetrik şifreleme) ile şifrelenip
`connections.password_enc` kolonunda saklanır. Şifreleme anahtarı VERİTABANINDA
DEĞİL, ayrı bir ortam değişkeninde (DATALENS_DB_ENCRYPTION_KEY) tutulur — yani
biri sadece veritabanı dosyasını çalarsa şifreleri çözemez, sistemd servis
dosyasına (ya da .env'e) da erişmesi gerekir. Bu "encryption at rest" için
standart, makul bir yaklaşımdır (tam bir secrets vault kadar güçlü değildir,
ama tek-VPS'lik bir kurulum için doğru denge).

DİKKAT: DATALENS_DB_ENCRYPTION_KEY ortam değişkenini MUTLAKA sabit bir
değere ayarlayın (aşağıdaki gibi üretip .service dosyasına ekleyin).
Ayarlanmazsa süreç her başlatıldığında rastgele bir anahtar üretilir —
bu, restart sonrası önceden şifrelenmiş TÜM şifrelerin çözülemez hale
geleceği (yani JWT secret ile aynı sınıfta bir sorun) anlamına gelir.
Anahtar üretmek için: python3 -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
"""
from __future__ import annotations

import logging
import os
from functools import lru_cache

from cryptography.fernet import Fernet, InvalidToken

logger = logging.getLogger(__name__)


@lru_cache(maxsize=1)
def _get_fernet() -> Fernet:
    """
    Şifreleme nesnesini (Fernet) döner. Anahtar DATALENS_DB_ENCRYPTION_KEY ortam değişkeninden okunur.
    Anahtar yoksa her süreç için rastgele üretilir; bu durumda restart sonrası eski şifreler çözülemez.
    """
    # Anahtar veritabanında değil, ortam değişkeninde tutulur. Veritabanı dosyası tek başına şifreleri çözdürmez.
    key = os.environ.get("DATALENS_DB_ENCRYPTION_KEY", "").strip()
    if not key:
        # Faz 0.6: rastgele geçici anahtar üretilmez. Restart'ta önceki şifreler çözülemez
        # olur ve kayıtlı bağlantılar sessizce kırılır; bu yüzden açıkça hata veriyoruz.
        raise RuntimeError("DATALENS_DB_ENCRYPTION_KEY tanımlı değil")
    # Fernet anahtarı bayt olarak bekler; metin olarak gelirse bayta çevrilir.
    return Fernet(key.encode() if isinstance(key, str) else key)


def encrypt_password(plaintext: str | None) -> str | None:
    """None güvenle None döner (sqlite gibi şifresiz bağlantılar için)."""
    if not plaintext:
        return None
    return _get_fernet().encrypt(plaintext.encode()).decode()


def decrypt_password(ciphertext: str | None) -> str | None:
    """
    Çözülemezse (anahtar değişmiş, veri bozuk vb.) None döner — exception
    fırlatmaz, çünkü çağıran taraf zaten "engine kurulamadı" yoluna düşecek
    ve kullanıcıya net bir "yeniden bağlanın" mesajı gösterecek.
    """
    if not ciphertext:
        return None
    try:
        return _get_fernet().decrypt(ciphertext.encode()).decode()
    except InvalidToken:
        # Anahtar değişmiş ya da veri bozuk. Parola/şifreli metin ASLA loglanmaz; yalnız olay yazılır.
        logger.warning("Bağlantı parolası çözülemedi (anahtar değişmiş ya da kayıt bozuk olabilir)")
        return None
    except Exception as exc:  # beklenmeyen hata: yine None döner ama türü loglanır (teşhis için)
        logger.warning("Bağlantı parolası çözülürken beklenmeyen hata: %s", type(exc).__name__)
        return None
