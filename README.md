# SuperBI


> **Güncelleme (2026-12-15):** 2026-12-14'te canlıya alınan sertleştirmeler: giriş denemesi sınırı (`app/auth/login_limiter.py`; IP+kullanıcı başına 5, IP başına 20 başarısız deneme / 15 dk, 429), formül metin sabitlerinde `:` kaçırma, sorgu önbelleği üst sınırı `DATALENS_CACHE_MAX_ENTRIES` (varsayılan 200), nginx'te `/api/auth/login` hız sınırı ve güvenlik başlıkları (CSP şimdilik Report-Only). Filtrelerde çoklu seçim canlıdır. `superbi` konteyneri AutoSleep ile uyur (`Exited (0)` normaldir). Ayrıntı: `session.md`.
> **Durum notu (2026-10-25 denetimi):** Canlı kurulum **Docker**'dır (`docker-compose.yml`, konteyner `superbi`, `127.0.0.1:8000`, `./data → /data`; AutoSleep ile uyur). systemd birimi pasiftir. Kodda README'de anlatılmayan parçalar vardır: `/api/analyze` (`app/api/analyze.py`), `granularity_analyzer.py`, `app/services/nlq/` (henüz hiçbir yerde içe aktarılmıyor) ve `DATALENS_JWT_EXPIRE_MINUTES` ortam değişkeni.

Self-hosted, full-stack **Business Intelligence** platformu — Power BI / Qlik Sense'e açık kaynak, kendi sunucunuzda barındırılan bir alternatif.

Verileriniz hiçbir zaman sizin altyapınızdan çıkmaz. Oracle, MSSQL, MySQL ve PostgreSQL kaynaklarınıza doğrudan bağlanır, DAX'a benzer bir ifade diliyle (**SBX**) hesaplanmış alanlar/metrikler tanımlamanızı sağlar ve sonucu ECharts ile görselleştirir.

---

## Neden SuperBI?

Kurumsal BI araçları iki uçta kutuplaşmış durumda:

- **Power BI / Qlik Sense (ücretli):** Kullanımı kolay ama veriniz bulutta (Power BI) ya da self-hosted seçenek fiilen terk ediliyor (Qlik Cloud'a geçiş).
- **Metabase / Superset (açık kaynak):** Self-hosted ama DAX benzeri bir ifade dili yok — Power BI'dan gelen kullanıcılar sıfırdan SQL öğrenmek zorunda.

**SuperBI bu ikisinin arasındaki boşluğu dolduruyor:** tamamen self-hosted, ama Excel/DAX sözdizimine yakın bir formül dili (SBX) sunuyor.

## Özellikler

- 🔌 **Çoklu veritabanı desteği** — Oracle, MSSQL, MySQL, PostgreSQL (SQLite metadata deposu olarak dahili)
- 🔐 **Şifreli bağlantı yönetimi** — bağlantı parolaları Fernet ile şifrelenip saklanır, servis yeniden başlatıldığında otomatik yeniden bağlanır
- 🧮 **SBX (SuperBI Expression Language)** — Excel/DAX benzeri sözdizimiyle hesaplanmış alan tanımlama: `IF([Kar] > 0, 'Pozitif', 'Negatif')`, `DIVIDE([Kar], [Satış], 0)`
- 🛡️ **Güvenli formül derleme** — kullanıcı formülleri whitelist tabanlı AST doğrulamasından geçer (blacklist değil); SQL injection'a kapalı
- 🔗 **Görsel sorgu oluşturucu** — tablo/kolon seçimi, JOIN, filtre, gruplama, sıralama; SQL yazmadan sorgu kurma
- 📊 **Dashboard ve görselleştirme** — Apache ECharts tabanlı grafikler
- 📜 **Sorgu geçmişi ve önbellek** — çalıştırılan sorgular gruplanır, istatistikleri tutulur, sonuç önbellekleme desteklenir
- 🔎 **Tablo granularity ve ilişki keşfi** (`/api/analyze`) — grain tespiti, sütun sınıflandırma, PK/FK ilişkileri ve orphan testiyle istatistiksel ilişki çıkarımı (`granularity_analyzer.py`). Doğal dil sorgu katmanı (`app/services/nlq/`) kodu var ama henüz hiçbir yerde içe aktarılmıyor.
- 🌐 **Dialect-agnostic SQL üretimi** — `sqlglot` ile tek bir sorgu tanımı, hedef veritabanına göre doğru SQL'e derlenir (Oracle'da `FETCH FIRST`, MSSQL'de `TOP`/`OFFSET-FETCH` vb.)
- 👥 **Roller ve paylaşım** — `admin` ve `viewer` rolleri; dataset ve dashboard'lar kullanıcıya ya da role `read` / `write` izniyle paylaşılır (rol paylaşımı yalnız okuma)
- 🤝 **Bağlantı paylaşımı (viewer)** — sahip bağlantıyı alıcıya `use` izniyle ve izinli tablo listesiyle paylaşır; alıcı sunucu adresi, kimlik bilgisi, şema listesi veya serbest SQL görmez, yalnız izinli tabloları kullanır (PR #20, #28)
- 🧱 **Satır bazlı güvenlik (RLS)** — veri setine kolon/operatör/değer veya kullanıcı özniteliğine bağlı kurallar; admin atlar, öznitelik eksikse erişim reddedilir
- 🧪 **Apache Doris (deneysel)** — MySQL protokolü üzerinden (port 9030); canlı Doris ile doğrulanmadı

## Mimari

```
┌────────────────────────────────────────────────────────┐
│                     Frontend (Vanilla JS)                │
│              index.html · app.js · api.js                │
└──────────────────────────┬──────────────────────────────┘
                            │ REST API
┌──────────────────────────▼───────────────────────────────┐
│                    FastAPI Backend (app/)                │
│                                                            │
│  api/        auth · connections · datasets · dashboard    │
│              drivers · history · query · schema           │
│                                                            │
│  services/   sql_builder      → sorgu inşası               │
│              expression_builder → formül doğrulama (SBX+SQL)│
│              sbx_compiler      → SBX → SQL derleyici (lark) │
│              query_executor    → sorgu çalıştırma           │
│                                                            │
│  core/       connector_registry → DB bağlantı havuzu       │
│              crypto             → Fernet şifreleme         │
│              repository         → metadata CRUD            │
│                                                            │
│  auth/       JWT tabanlı kimlik doğrulama                  │
│  db/         SQLite metadata deposu                        │
└──────┬──────────┬──────────┬──────────┬────────────────────┘
       │          │          │          │
   ┌───▼───┐  ┌───▼───┐  ┌───▼───┐  ┌───▼───┐
   │Oracle │  │ MSSQL │  │ MySQL │  │Postgre│
   │  XE   │  │       │  │       │  │  SQL  │
   └───────┘  └───────┘  └───────┘  └───────┘
```

Detaylı mimari notları için [`architect.md`](architect.md) dosyasına bakın.

## SBX — SuperBI Expression Language

Power BI'daki DAX'a, Excel'deki formül sözdizimine benzer bir ifade dili. Kullanıcı arayüzünde hesaplanmış alan tanımlarken şu şekilde yazılır:

```
IF([Kar] > 0, 'Pozitif', 'Negatif')
DIVIDE([Kar], [Satış], 0)
ROUND([Fiyat] * 1.20, 2)
[Ad] & ' ' & [Soyad]
SUM([Satış])
```

Bu ifadeler `lark` ile ayrıştırılıp `sqlglot` ile hedef veritabanı dialect'ine (Oracle/MSSQL/MySQL/PostgreSQL) derlenir. Desteklenen fonksiyonlar: `IF`, `DIVIDE`, `ROUND`, `CONCAT`, `DATEDIFF`, `ISNULL`, `SUM`/`AVG`/`COUNT`/`MIN`/`MAX`, `UPPER`/`LOWER`/`ABS`/`LEN`/`TRIM`/`COALESCE`.

**Güvenlik modeli:** Formüller çalıştırılmadan önce whitelist tabanlı bir AST doğrulamasından geçer — izin verilmeyen hiçbir SQL yapısı (subquery, DDL, vb.) formüle giremez.

> SBX şu an **Kademe 1** aşamasında: satır bazlı hesaplamalar için tam işlevsel. Dashboard filtrelerine duyarlı "measure" kavramı (DAX'taki `CALCULATE` benzeri context manipülasyonu) yol haritasında.

## Kurulum

### Gereksinimler

- Python 3.10+
- Bir veya daha fazla hedef veritabanı (Oracle/MSSQL/MySQL/PostgreSQL) — opsiyonel, sadece SQLite ile de çalışır

### Adımlar

```bash
git clone https://github.com/SHapeloglu/super_bi.git
cd super_bi
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

Testleri çalıştırmak için ek sürücüler: `pip install -r requirements-test.txt` (`make test`, `scripts/test.sh`). Entegrasyon testleri için `docker compose -f docker-compose.test.yml up -d --wait postgres mysql` ile PostgreSQL ve MySQL'i başlatın.

Gerekli ortam değişkenlerini ayarlayın (örnek `systemd` servis dosyası aşağıda):

```bash
export DATALENS_DB=/opt/superbi/data/superbi.db
export DATALENS_JWT_SECRET=$(python3 -c "import secrets; print(secrets.token_hex(32))")
export DATALENS_CORS_ORIGINS=https://your-domain.com
export DATALENS_DB_ENCRYPTION_KEY=$(python3 -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())")
```

> ⚠️ `DATALENS_DB_ENCRYPTION_KEY`'i güvenli bir yerde yedekleyin. Bu anahtar kaybolursa, önceden şifrelenmiş tüm PostgreSQL/MySQL/MSSQL bağlantı parolaları geri getirilemez hale gelir.

Çalıştırın:

```bash
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

### Production (Docker Compose + Nginx)

Canlı kurulum Docker Compose ile çalışır: `docker compose up -d --build` (konteyner `superbi`, `127.0.0.1:8000`). Aşağıdaki systemd birimi eski kurulumdan kalmadır; referans olarak tutulmuştur.

```ini
# /etc/systemd/system/superbi.service
[Unit]
Description=SuperBI FastAPI Backend
After=network.target

[Service]
Type=simple
User=root
WorkingDirectory=/opt/superbi
Environment="DATALENS_DB=/opt/superbi/data/superbi.db"
Environment="DATALENS_JWT_SECRET=..."
Environment="DATALENS_CORS_ORIGINS=https://your-domain.com"
Environment="DATALENS_DB_ENCRYPTION_KEY=..."
ExecStart=/opt/superbi/venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000
Restart=always
RestartSec=3

[Install]
WantedBy=multi-user.target
```

```bash
systemctl daemon-reload
systemctl enable --now superbi
```

Nginx ile reverse proxy + Let's Encrypt TLS önerilir.

## Veritabanı Bağlantısı Ekleme

Opsiyonel driver'lar (`psycopg2`, `PyMySQL`, `pyodbc`) lazy kurulur — gerektiğinde `/api/drivers/{db_type}/install` endpoint'i üzerinden veya elle:

```bash
pip install psycopg2-binary PyMySQL pyodbc
```

MSSQL bağlantı dizesi ODBC Driver 18 gerektirir:
```
?driver=ODBC+Driver+18+for+SQL+Server&TrustServerCertificate=no
```
Sunucu sertifikası varsayılan olarak doğrulanır. Kendinden imzalı sertifika kullanan bir MSSQL için `DATALENS_MSSQL_TRUST_CERT=yes` ayarlanabilir (MITM riskini kabul ederek).

## Testler

```bash
sh scripts/test.sh security      # güvenlik ve yetki testleri; ortam değişkeni gerektirmez
sh scripts/test.sh integration   # PostgreSQL/MySQL entegrasyonu; her DB için DATALENS_IT_*_URL gerekir
node tests/frontend/shared_connections.test.js   # frontend birim testleri (her biri ayrı çalıştırılır)
```

Frontend testleri `scripts/test.sh` içinde yer almaz; ayrı çalıştırılır. MSSQL ve Oracle entegrasyon testleri elle tetiklenen `integration-heavy` işinde koşar (CI).

## Proje Yapısı

```
super_bi/
├── app/
│   ├── api/              # REST endpoint'leri (auth, connections (+ /shared), datasets, dashboard, query, schema, shares, drivers, history, analyze)
│   ├── auth/              # JWT kimlik doğrulama
│   ├── core/              # connector_registry, crypto, repository, conn_share (bağlantı paylaşımı), rls, sharing
│   ├── db/                # SQLite metadata store
│   ├── models/            # Pydantic şemaları
│   ├── services/          # sql_builder, expression_builder, sbx_compiler, query_executor, granularity_analyzer
│   │   └── nlq/           # Doğal dil sorgu (Top-N planı); henüz içe aktarılmıyor
│   └── main.py            # FastAPI giriş noktası
├── frontend/               # Vanilla HTML/CSS/JS + ECharts
├── scripts/                # Yedekleme betikleri
├── docs/                   # Ek belgeler (OKUBENI_*.md)
├── architect.md / task.md / backlog.md / session.md / CLAUDE.md   # Çalışma md'leri
└── requirements.txt
```

## Yol Haritası

Güncel durum için [`task.md`](task.md) ve [`backlog.md`](backlog.md) dosyalarına bakın. Öne çıkanlar:

- [ ] **DuckDB tabanlı in-memory ilişkisel model katmanı** — farklı kaynaklardan (örn. Oracle + MySQL) gelen veri setlerini tek bir motor üzerinde ilişkilendirme
- [ ] Incremental (delta) veri yenileme
- [ ] Excel/CSV/JSON dosya kaynağı desteği
- [ ] Frontend SBX editörü (syntax highlighting)
- [ ] SBX Kademe 2 — dashboard filtrelerine duyarlı measure'lar

## Güvenlik Notları

- Bağlantı parolaları Fernet ile şifrelenip saklanır (bkz. [`docs/OKUBENI_ENCRYPTION.md`](docs/OKUBENI_ENCRYPTION.md))
- Hesaplanmış alan formülleri whitelist tabanlı AST doğrulamasından geçer, `sqlglot` sürümü kasıtlı olarak sabitlenmiştir (bkz. [`docs/OKUBENI_FIX.md`](docs/OKUBENI_FIX.md))
- `sqlglot` sürümünü yükseltmeden önce `expression_builder.py`'nin güvenlik testlerini mutlaka yeniden çalıştırın
- Roller: `admin` (tam yetki) ve `viewer`; bağlantı oluşturma ve silme yalnız admin
- Açık kayıt kapalıdır; yeni kullanıcıyı admin `POST /api/users` ile ekler (`DATALENS_ALLOW_REGISTER=true` ile açılabilir)
- SQLite bağlantıları yalnız `DATALENS_SQLITE_ROOT` altında ve salt okunur açılır; uygulama metadata DB'si bağlantı olarak kullanılamaz
- Veritabanı host'ları `DATALENS_ALLOWED_DB_HOSTS` ile sınırlandırılabilir; tanımsızsa loopback ve link-local adresler (ör. `169.254.169.254`) engellenir
- Zorunlu ortam değişkenleri: `DATALENS_JWT_SECRET`, `DATALENS_DB_ENCRYPTION_KEY`, `DATALENS_DB` (tanımsızsa uygulama başlamaz)
- Giriş denemesi sınırı (isteğe bağlı ayar): `DATALENS_LOGIN_MAX_FAILS` (IP+kullanıcı başına, varsayılan 5), `DATALENS_LOGIN_MAX_FAILS_PER_IP` (IP başına, varsayılan 20), `DATALENS_LOGIN_WINDOW_SECONDS` (pencere, varsayılan 900). Aşılınca giriş 429 döner. `X-Real-IP` yalnız yerel/özel adresten gelen eşten (ters vekil) kabul edilir.

## Teknoloji Yığını

| Katman | Teknoloji |
|---|---|
| Backend | FastAPI, SQLAlchemy 2.x, Pydantic 2.x |
| Kimlik doğrulama | PyJWT |
| Şifreleme | `cryptography` (Fernet) |
| Formül dili | `lark` (LALR parser) + `sqlglot==25.34.1` |
| Frontend | Vanilla HTML/CSS/JS |
| Görselleştirme | Apache ECharts |
| Metadata deposu | SQLite |
| Veri kaynakları | Oracle, MSSQL, MySQL, PostgreSQL |
| Deployment | systemd, Nginx, Let's Encrypt |

## Katkıda Bulunma

Bu proje aktif geliştirme aşamasındadır. Issue ve PR'lar memnuniyetle karşılanır.

## Lisans

Apache License 2.0 — ayrıntılar için [`LICENSE`](LICENSE) dosyasına bakın.
