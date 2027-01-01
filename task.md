# task.md — SuperBI Görevler

Son güncelleme: 2026-12-30 (açık operasyon maddeleri eklendi). Kaynak: 2026-10-24 yorum taraması, 2026-10-25 md birleştirmesi, 2026-11-08/09 güvenlik fazı ve release. Bu dosyadaki tarih çelişkileri (eski kayıtlarda) düzeltilmedi; güncel durum en yeni bölümdedir.

## 🔜 Sıradaki

### Eksikler (Superset karşılaştırması, 2026-12-14; ayrıntı backlog.md)
- [x] Yedek geri yükleme testi (2026-12-30): `superbi_2026-12-30_030001.db.gz` açıldı (`352 KB`), `PRAGMA integrity_check = ok`, 11 tablo sağlam. `DATALENS_DB_ENCRYPTION_KEY` `.env` içinde ve restic kapsamında (`find /opt -maxdepth 3 -name .env`). `/opt/superbi/backups` da `restic_yedek.sh` yol listesine eklendi (yedek `.yedek-20261230-superbi`). Kalan: ilk gece (`2026-12-31 04:30` sonrası) snapshot'ta görünürlüğü doğrula ve haftalık rutine bağla.
- [ ] Şema migration tablosu: `add_column_if_missing` yerine sürüm tablosu ve sıralı migration (Faz 3.5).
- [ ] Native dashboard filtreleri — kalan: filtre değerlerinin kalıcılığı, join tablosu kolonlarında filtre, tarih ön ayarları. Tekil seçim, veri seti bağlı widget'lar, tarih aralığı ve çoklu seçim canlıda (2026-12-14, PR #50/#51/#53/#54/#55; kodda `multi_select` doğrulandı); ayrıntı `docs/NATIVE_FILTRELER_TASARIM.md` §11-12. Çapraz filtreleme (Aşama 4) kodda ve sunucu çalışma ağacında (`fb44f42`, 2026-12-30; nginx `frontend/`i doğrudan sunduğundan etkin olabilir); tarayıcıda doğrulanmadı, ayrıntı §14.
- [ ] RLS kurallarının admin UI'da yönetimi.
- [ ] Zamanlanmış CSV/XLSX raporları ve eşik uyarısı: SMTP sağlayıcısı kararı bekliyor. PNG sonra.
- [ ] Semantik katman: kayıtlı ölçüler, filtre bağlamı, zaman karşılaştırması (Faz 2).
- [ ] Gömme (imzalı token, frame-ancestors, CSP) (Faz 4.1); RLS UI'dan sonra.
- [ ] Gösterge (gauge) grafik türü; pivot ve ısı haritası iki boyutlu veri modeli gerektirir.
- [ ] README ve belgelerde yeni özellikler (XLSX, JSON aktarımı, huni, drill-down).
- [ ] Dosyadan veri seti (Excel/CSV, `/api/uploads`): ilk sürüm PR ile eklendi; yükleme `DATALENS_SQLITE_ROOT` gerektirir. Kalan: bağlantı silinince `_uploads/` dosyasını temizleme, kolon tipini kullanıcının değiştirebilmesi, xlsx çok sayfa seçimi.

### Operasyon: yedek (2026-12-30)
- [ ] restic deposunun (`/root/yedekler/restic-repo`) D: `YEDEK1T\restic-repo` kopyası doğrulanacak: son rsync kod 23 ile bitti (4 dosyada rename hatası), doğrulama geçişi SSH kopmasıyla yarım kaldı, `restic check` çalıştırılmadı. Doğrulanmadan sunucudaki yedekler silinmez.
- [ ] `gece` saklama politikası şu an `--keep-daily 14 --keep-weekly 8 --keep-monthly 12` (`/opt/yedek/restic_yedek.sh`). 7/4/6'ya indirme, kopya doğrulandıktan sonra kullanıcı onayıyla.
- [ ] `dq-secrets` (35) ve `dq-docs` (33) snapshot'larının saklama süresi dq projesi sahibinin kararı; bekliyor.

### Güvenlik ve yetki (2026-11-09 açık kalanlar)
- [x] Güvenlik sertleştirme (2026-12-14, `session.md` aynı tarih): formül `:` enjeksiyonu, giriş hız sınırı + kullanıcı adı zamanlama düzeltmesi, akış bloklaması, önbellek üst sınırı, nginx güvenlik başlıkları, `/api/auth/login` istek sınırı. Canlıda.
- [x] CSP (2026-12-30): Frontend tarandı (0 inline script/handler/eval). `app.js:2494` `world.json` için `cdn.jsdelivr.net` kullandığından `connect-src 'self' https://cdn.jsdelivr.net` eklenerek `Content-Security-Policy` (enforce) moduna geçildi (`snippets/superbi-security-headers.conf`, yedek `.yedek-20261230`). Canlı `HTTP/2 200` doğrulandı.
- [x] HSTS (2026-12-30): `max-age=86400` → `max-age=31536000` yapıldı, `nginx -t` + reload ve canlı `HTTP/2 200` doğrulandı.
- [ ] Sunucudaki `main`'in 2026-12-14 12:13'te `pull --ff-only` ile ilerlemesinin kaynağı doğrulanacak (cron/timer/hook bulunamadı). Güvenlik commit'leri `7aad394` ve `d078a91` için kalıcı olup olmayacağına dair karar kaydı yok.
- [ ] 2026-12-14 ~12:19 CET'te canlıda 127.0.0.1 üzerinden 14 isteklik 429 dizisinin kaynağı bulunamadı (repo testlerinde canlıya HTTP isteği yok).
- [ ] Sunucuda yalnız `superbi:latest` kalmış (2026-12-30); 2026-12-14 geri dönüş etiketlerinin (`pre-security`, `pre-multiselect`, `pre-daterange`) kim tarafından kaldırıldığı bilinmiyor. Tar yedeği `/root/yedekler/superbi-imajlar-20261215.tar` mevcut.
- [x] Frontend `schema_name` ve `calculated_fields` gönderiyor (`dataset_payload.js`, 2026-11-09).
- [x] Paylaşılan veri seti senaryosu (2026-11-25, yerel API): alıcı paylaşılan listeyi görüyor; izinli tablo kolonu 200, izinsiz tablo kolonu ve şema listesi 404; izinli tablo üzerinde veri seti kurulup çalıştı (200); izinsiz tablo ile veri seti 403. Tarayıcı (widget UI) testi hâlâ açık.
- [x] Viewer UI: bağlantı formu ve yetkisiz düğmeler gizlendi (`role_gating.js`, 2026-11-09).
- [x] Eski bağlantılar (2026-11-19): kalan 2 bağlantı (Oracle `e03988d1`, MSSQL `894d2704`) ve bağlı 2 veri seti (`ffc31fa6`, `e076fd42`; sahip viewer hesabı) silindi; yedek `/root/yedekler/legacy2-20261119-1628`. Silme uygulamanın repository sınıflarıyla yapıldı (paylaşım ve RLS kayıtları dahil). Canlı DB (2026-11-19): 0 veri seti, 0 bağlantı, 2 kullanıcı. Güncel (2026-12-14 sunucu sayımı): 2 bağlantı (postgresql: `postgres-ortak`, `dq-postgres`), 2 veri seti (`predictions`, `DWH sağlık kayıtları`), 3 kullanıcı (apache admin hesabı 2026-12-07'de eklendi). `DATALENS_ALLOWED_DB_HOSTS` konteynerde tanımlı.
- [x] Release `main`'e PR ile alındı (PR #1–#6).

### Test ve canlı doğrulama
- [x] CI (2026-11-19): `ci.yml` üç işe ayrıldı: `unit-security` (her push/PR; `requirements-test.txt`), `integration-core` (PostgreSQL + MySQL; her push/PR), `integration-heavy` (MSSQL + Oracle; yalnız elle tetiklenir). Yerelde unit-security ve integration-core birebir denendi (PG 7/7, MySQL 8/8, güvenlik paketi geçti). integration-heavy yerelde denenmedi (RAM); ilk GitHub Actions çalıştırmasında doğrulanacak.
- [x] MSSQL ve Oracle entegrasyon testleri GitHub Actions'ta geçti (2026-11-19, `integration-heavy`, `workflow_dispatch`, `fix/ci-heavy-gpg`, run 44518776450). İlk denemede ODBC deposu gpg adımı etkileşimli onay istediği için düştü; `--batch --yes` ile düzeltildi.
- [ ] Oracle canlı doğrulama yok (identifier kuralı tek merkezden büyük harf; küçük/karma harfli tırnaklı adlar desteklenmez).
- [x] Doris canlı doğrulama (sürücü pymysql, port 9030, dialect doris): CI run 44556940649, 9 geçti (PR #16).
- [x] Undo/redo uçtan uca testi (2026-11-19): Playwright ile yerel gerçek akış, 17/17 kontrol (düğmeler, Ctrl+Z/Ctrl+Y, ileri dal temizleme, JS hatası yok). Test betiği repo dışında (`/home/yeliz/superbi-e2e/undo_e2e.py`); CI'ya eklenmedi (Chromium yolu yerele özel).
- [ ] README.md güncellemesi: NLQ motoru, analyze API, granularity, paylaşım/RLS, Doris ve test altyapısı README'de yok.

### Çalışma düzeni
- [x] SuperBI AutoSleep eşiği 30 dk (2026-11-25, `ek_projeler.py` `zaman_asimi`); diğer siteler genel 5 dk eşiğinde kaldı.
- [x] Dashboard manuel bağlama (`renderManualBinding`, grafik formu) yalnız sahibin bağlantılarını listeler ve sahip uçlarını kullanır; alıcı paylaşılan bağlantıyı bu yoldan göremez. Alıcının widget'ı veri seti üzerinden çalışır (kapsam kararı; kod değişmedi).
- [x] `/opt/superbi` çalışma ağacı temiz; eski yama betikleri 2026-11-27'de repodan kaldırıldı (git geçmişinde).
- [x] `/root/superbi/backend/sbx/` eski kopya: silinmedi, `/root/yedekler/superbi-eski-sbx-20261130/` altında arşivlendi (2026-11-30). `/root/superbi/` içinde yalnız boş şablon md'ler (2026-11-08) ve `backend/sbx` kaldı; git deposu (commit yok), canlıyla ilgisi yok.
- [x] Kök dizinde 0 baytlık `superbi.db`, `pbixdb`, `odoo_test` — 2026-11-27'de sunucudan silindi (gerçek DB `data/superbi.db`).

### Frontend (kalan)
- [ ] Oturum token'ı `localStorage` (`sb_token`) — XSS olursa okunur (risk düşük).

### Sonraki sıra (öncelik sırasıyla; ayrıntı backlog.md)
- [ ] Kural tabanlı Türkçe NLQ (Kademe 1, LLM yok): `app/services/nlq/` altında kod var; ilk kalıp Top-N. Hangi kalıbın bittiği doğrulanmalı.
- [ ] DuckDB ingest — cross-DB JOIN, incremental refresh. İşletim kararları backlog.md'de (on-demand, geçici mod, disk %85 eşiği); önkoşul: Docker imaj temizliği (onay bekliyor).
- [ ] Excel/CSV/JSON dosya kaynağı.
- [ ] Production VPS kapasite kararı (RAM yükseltme veya ayrı VPS).

## 🚧 Devam Eden

- [ ] Yok. (Güvenlik fazı 0.1–0.6 ve Faz 1.2/1.3 tamam; açık kalanlar yukarıda.)

## ✅ Tamamlanan

### 2026-11-09
- [x] Release `release/2026-11-09` (`127c74d`) canlıya alındı; sağlık kontrolü ok. Yedekler ve imaj etiketleri `session.md` 2026-11-09 kaydında.
- [x] Doris sürücüsü (pymysql, port 9030, dialect doris) ve test altyapısı (`docker-compose.test.yml`, `tests/integration/`, `.github/workflows/ci.yml`, `Makefile`, `scripts/test.sh`) release'e entegre (canlı doğrulama PR #16 ile tamamlandı).
- [x] Frontend hijyeni: CSV formül enjeksiyonu (`frontend/csv_escape.js`, `index.html`'de `app.js`'ten önce), `installDriver` ve id yolları `encodeURIComponent`, `origClose` kaldırıldı, `world.json` ECharts 4.9.0 + SRI, `.bak` dosyaları temizlendi, Ctrl+Z dinleyici düzeltmesi.
- [x] Backend küçük bulgular: register `IntegrityError` → 409; granularity bozuk metinleri düzeltildi; pip `sys.executable -m pip` (bayraksız); NLQ ↔ analyze sözleşmesi (`normalize_table_profiles`, `sample`).
- [x] Kaydedilmiş veri setleri: `schema_name` ve `calculated_fields` kalıcı (`datasets.py`, migration `add_column_if_missing`). Frontend gönderimi açık (bkz. 🔜).
- [x] Driver kurulumu (`POST /api/drivers/{db_type}/install`): kodda admin kontrolü var (`drivers.py`); canlı doğrulanmadı.
- [x] Oracle identifier tutarlılığı: `quote_identifier` tek merkezden büyük harf.
- [x] Dataset/widget: `POST /api/datasets/{id}/run` (sahibin bağlantısıyla; alıcı SQL/tablo/bağlantı gönderemez; kolon alt kümesi). Widget'lar paylaşılan veri setini bu uçtan alıyor.
- [x] Faz 1.3 RLS: `row_rules`, `user_attributes`, `app/core/rls.py`; kurallar `FilterDef` olarak sorguya eklenir; admin atlar; öznitelik eksikse 403; `PUT /api/users/{id}/attributes/{key}` (admin).
- [x] Güvenlik incelemesi düzeltmeleri: gizli (off) kolon sızıntısı kapatıldı; rol her istekte DB'den okunuyor (rol iptali); yazma izni yalnız adı değiştirebilir (yapı sahibe kilitli); veri seti silinince kurallar silinir; öznitelik doğrulaması.
- [x] Faz 1.2 paylaşım: `shares` tablosu, `app/core/sharing.py`, `/api/shares`; dataset/dashboard read/write; rol paylaşımı yalnız okuma; yetkisizde 404; editör rolü.
- [x] Güvenlik Faz 0.1–0.6 (2026-11-08): SQLite politikası (`sqlite_policy.py`, `DATALENS_SQLITE_ROOT`); bağlantı yalnız admin; açık kayıt kapalı (`DATALENS_ALLOW_REGISTER`); `POST /api/users` (admin); host politikası (`host_policy.py`, `DATALENS_ALLOWED_DB_HOSTS`, loopback/link-local engelli); URL.create ile escape; zorunlu sırlar (`startup_check.py`); hata mesajları sabit.
- [x] MSSQL sertifika doğrulaması (2026-11-19): varsayılan `TrustServerCertificate=no`; yalnız `DATALENS_MSSQL_TRUST_CERT=yes` ile kapatılır. Test: `tests/security/test_mssql_cert.py`. Kendinden imzalı sertifikalı MSSQL bağlantıları için bu değişken gerekir.
- [x] Güvenlik ve yetki testleri: `tests/security/run_all.sh`, `tests/access/`, `tests/test_yetki.py` (sürüm öncesi kırmızı-yeşil akışıyla).
- [x] 2026-11-09 — md seti (kök beş dosya) 2026-11-09 durumuna getirildi (`docs/md-2026-11-09` branch).

### 2026-10-27 — #212 yetki/hata bulguları
- [x] `get_analysis_results` sahiplik kontrolü (zaten vardı; testle doğrulandı).
- [x] `/commit` sahiplik: `QueryExecutor.commit` `user_id` karşılaştırıyor.
- [x] İlk-admin yarışı: rol INSERT içinde atomik (`CASE WHEN COUNT(*)=0`).
- [x] Cache isabetinde `commit=True` kalıcılaştırılıyor.
- [x] `/api/health` yol sızıntısı kapalı; `VisitError` `compile_sbx` içinde `SBXError`'a çevriliyor.
- [x] `UserRepository.count()` kullanılıyor (`auth.py` ilk-kullanıcı kontrolü); "kaldırılabilir" notu geçersiz.

### 2026-10-25 — Md birleştirme ve denetim
- [x] Küçük harfli set (`architect.md`, `CLAUDE.md`, `backlog.md`, `session.md`, `task.md`) tek kaynak; eski `docs/` set taşınıp silindi; `docs/OKUBENI_*.md` kaldı.
- [x] Kök `CLAUDE.md` içindeki `@docs/CLAUDE.md` importu kaldırıldı; içerik `CLAUDE.md`'ye alındı.

### 2026-10-24 — Yorum taraması
- [x] `frontend/app.js` / `api.js` yorum taraması; bulgular bu dosyanın ilgili bölümlerine dağıtıldı.

### 2026-10-05 / 2026-09-14
- [x] Granularity + ilişki katmanı frontend entegrasyonu; "Analiz Et" DB-geneli (tüm kullanıcı şemaları, sistem hariç). (Tarih çelişkisi: 09-14 kaydında da geçiyor.)
- [x] Dashboard şablonları (5 preset + Boş; "+ Yeni Dashboard" ve "Şablon Uygula").
- [x] Sorgu Oluşturucu şema seçici (`?schema=`); MSSQL TOP/OFFSET-FETCH + şema-qualified FROM; "Önerilen İlişkiler".

### 2026-09-11
- [x] Granularity + ilişki katmanı backend (AdventureWorks2022'de 34 FK ilişkisi doğrulandı).

### 2026-08-27
- [x] DuckDB PoC (600K satır cross-source JOIN, 873 ms, 27 MB).
- [x] SBX parantez önceliği (`_p()`) düzeltmesi deploy edildi (4 dialekt; md5 `39a99468…`).
- [x] Rekabet analizi (Metabase/Superset/Lightdash) güncellendi.

### 2026-08-16
- [x] SBX Kademe 1 (grammar + compiler + 17 fonksiyon, 4 dialekt; 5/5 senaryo); DIALECT_MAP güncellendi.

### Tarih belirsiz / Temmuz 2026
- [x] `docs/` klasörü + README.md GitHub'a push edildi (repo: `SHapeloglu/super_bi`).
- [x] Bağlantı parolalarının Fernet ile şifrelenmesi ve restart sonrası otomatik yeniden bağlanma (`app/core/crypto.py`, `password_enc`); hesaplanmış alan formüllerinde `;` reddi; sqlglot `==25.34.1` tam sürüm pin. Sunucuda doğrulandı 2026-09-15.

### 2026-12-14 — XLSX, widget tam ekran, huni, drill-down, JSON aktarımı
- [x] Widget başına gerçek `.xlsx` dışa aktarma (`xlsx_export.js`, bağımlılıksız) ve `⤢` tam ekran (PR #45, canlı 2026-12-13 23:02 yedek zamanıyla).
- [x] Huni grafiği, grafik etiketine tıklayınca ham satır penceresi (drill-to-detail), dashboard JSON dışa/içe aktarma (`dashboard_io.js`) (PR #46, canlı 2026-12-14).

## Çalışma notları

- Yedek ve deploy ayrıntıları: `session.md`.
- Planlanmamış fikirler ve teknik borç: `backlog.md`.
- [x] **(2026-11-19'da yapıldı; 2026-12-14 sunucuda bu iki kimlik yok) Eski iki bağlantı ve bağlı veri setlerinin silinmesi:** Bağlantılar `e03988d1` (Oracle, XEPDB1) ve `894d2704` (MSSQL, AdventureWorks2022) — ikisi de `127.0.0.1` host'lu ve çalışmıyor; bağlı veri setleri `ds_employees` (`ffc31fa6`) ve `ds_SalesOrderDetail` (`e076fd42`). Ön koşullar: (1) veri sahiplerine bilgi verilmesi, (2) silme öncesi yedek (`legacy-cleanup-*` örneğindeki gibi), (3) Oracle/MSSQL için kaynak kararı (silmek mi, yeniden kurmak mı). Silme, bu üç koşul sağlanmadan yapılmaz.
- [x] Viewer bağlantı paylaşımı, ilk dilim (`feat/viewer-connection-share`): `use` izni + tablo listesi, 19 kontrol (`tests/access/test_connection_share.py`). Alıcı tablo seçici ve kolon ucu PR #20 ile `main`e girdi, `superbi` canlıda (2026-11-25). Açık: dashboard widget yolu, analiz/ilişki önerileri paylaşılan bağlantı için.
