# session.md — SuperBI Oturum Günlüğü

Kayıtlar tarih sırasıyla (eskiden yeniye). Eski `docs/SESSION.md` kayıtları birleştirildi (2026-10-25; yedek: `/root/yedekler/md-birlestirme-20261025/opt/superbi/docs/SESSION.md`). Eski kayıtlardaki "tek kaynak docs/" ifadesi 2026-10-25 kararıyla geçersizdir; `(eski kayıt)` ile işaretlidir.

---

## Temmuz 2026 (tarih tam bilinmiyor; eski kayıt, dosya mtime 12-13 Temmuz)

**Tamamlandı:**
- Bağlantı şifreleme (Fernet): PostgreSQL/MySQL/MSSQL parolaları şifreli saklanıyor, restart sonrası otomatik yeniden bağlanıyor. Yeni: `app/core/crypto.py`. Değişen: repository.py, sqlite_store.py, connections.py, deps.py. Gerçek PostgreSQL ile test edildi.
- Formül güvenliği: `expression_builder.py` `;` içeren formülleri açıkça reddediyor; sqlglot `==25.34.1` tam sürüm pin.

## 2026-08-16

**Tamamlandı:**
- SBX Kademe 1 — prototip → sunucu: lark LALR grammar, 4 dialekte SQL, fonksiyonlar IF, DIVIDE, ROUND, CONCAT, DATEDIFF, ISNULL, SUM/AVG/COUNT/MIN/MAX. Test 5/5.
- DIALECT_MAP güncellendi.

## 2026-08-27

**Tamamlandı:**
- SBX parantez önceliği düzeltmesi (`_p()`), 4 dialektte doğrulandı, deploy edildi (md5 `39a99468c2600a31012f002cd307edc6`).
- Rekabet analizi güncellendi.
- Türkçe NLQ tasarımı (Kademe 1) onaylandı.
- DuckDB PoC (600K satır cross-source JOIN, 873 ms). (task kaydından.)

## 2026-09-11

**Tamamlandı — Granularity + ilişki katmanı (backend, tam stack):**
1. `sqlite_store.py`: `table_profiles` + `datasets_relationships` tabloları.
2. `granularity_analyzer.py`: `discover_fk_relationships()`, `detect_grain()`, `classify_columns()`, `profile_table()`.
3. `app/api/analyze.py`: 3 endpoint.
4. AdventureWorks2022'de doğrulandı: 34 FK ilişkisi.

## 2026-09-14

**Tamamlandı:**
1. Dashboard yerleşim şablonları: 5 preset + Boş.
2. Granularity + ilişki katmanının frontend entegrasyonu.
3. Çok şemalı DB desteği: `schema.py`'ye `?schema=`, `sql_builder.py`'ye MSSQL TOP/OFFSET-FETCH.
4. "Analiz Et" DB-geneli + Sorgu Oluşturucu'da "Önerilen İlişkiler".

**Sonraki adımlar (o tarihte):** Kural tabanlı Türkçe NLQ (Top-N); dataset/widget şema doğrulaması; DuckDB ingest.

## 2026-09-15 (eski kayıt, task kaydından)

- Sunucuda doğrulandı: Fernet parola şifreleme ve `;` reddi. (Ayrı oturum notu bulunamadı; muhtemelen daha önce deploy edilmiş.)

## 2026-09-16 (eski kayıt)

**Tamamlandı:** Dokümantasyon senkronizasyonu. Sunucudaki `.md` dosyalarının kodun 3-4 hafta gerisinde kaldığı tespit edildi; beş dosya (CLAUDE, ARCHITECTURE, BACKLOG, TASKS, SESSION) yeniden yazıldı. Bu kayıtta `docs/` tek doğruluk kaynağı ilan edilmişti; 2026-10-25 kararıyla kök dizindeki set tek kaynak oldu.

**Sonraki adım (o tarihte):** Kural tabanlı Türkçe NLQ (Kademe 1), Top-N kalıbıyla.

## 2026-10-05 (eski kayıt, task kaydından)

- Granularity + ilişki katmanı frontend entegrasyonu ve DB-geneli "Analiz Et" (yukarıda 09-14 olarak da geçiyor).

## 2026-10-24 (task kaydından)

- `frontend/app.js` ve `api.js` JS yorum taraması: güvenlik ve hata bulguları. 🔴 maddeler `task.md` 🔜 bölümüne taşındı.

---

## 2026-10-25

**Yapılanlar:**
- Md denetimi: kök dizinde `architect.md`, `task.md`, `backlog.md`, `session.md` oluşturuldu (önceden yoktu); `CLAUDE.md` güncellendi.
- Md birleştirme: `docs/` altındaki eski set (ARCHITECTURE, TASKS, BACKLOG, SESSION, CLAUDE) kök dosyalara birleştirildi ve silindi; yedek `/root/yedekler/md-birlestirme-20261025/`. `docs/OKUBENI_*.md` kaldı. Kök `CLAUDE.md` içindeki `@docs/CLAUDE.md` importu kaldırıldı, içerik `CLAUDE.md`'ye taşındı.
- `/root/superbi` incelendi: yalnız `backend/sbx/` var; `grammar.lark` çalışma kopyasıyla aynı, `compiler.py` farklı (md5 uyuşmuyor). Canlı kaynak olarak kullanılmadı, değiştirilmedi.
- Konteyner durumu: `superbi` `Exited (0)` (2026-10-23 02:48). `/opt/autosleep/ek_projeler.py` kaydı nedeniyle AutoSleep kaynaklı; hata sayılmadı.
- `docs/TASKS.md` içindeki 2026-10-24 yorum taramasından gelen bulgular `task.md` 🔜 bölümüne taşındı (3 madde 🔴).

**Kararlar / neden:**
- Md seti tek kaynak: kök dizindeki beş dosya. Proje md kuralı kök dizini istiyor.
- Kod, `.env`, servis ve git durumuna dokunulmadı.

**Açık sorunlar:**
- Çalışma ağacında 43 commit'lenmemiş dosya; son commit 2026-10-05.
- Kök dizinde yama betikleri (`apply_*.py`, `patch_*.py`) ve 0 baytlık dosyalar birikmiş.

**Sıradaki adım:**
- Güvenlik maddelerinin (🔴) düzeltilmesi, ayrı oturumda ve kullanıcı onayıyla.
- Commit/temizlik kararı.


## 2026-11-08 — Güvenlik fazı 0.1–0.6 ve yetki altyapısı

**Değişenler:**
- Faz 0.1–0.2 (SQLite): `app/core/sqlite_policy.py` (yeni). SQLite yolu yalnız `DATALENS_SQLITE_ROOT` altında, var olan, metadata olmayan dosyalara izin verir; salt okunur (`mode=ro`) açılır. Kök tanımsızsa SQLite kapalı. `connector_registry._build_url` SQLite dalında politikadan geçer (reconnect dahil). Bağlantı POST/DELETE yalnız admin; silmede sahip kontrolü kaldırıldı.
- Faz 0.3 (kayıt): açık kayıt kapalı (`DATALENS_ALLOW_REGISTER=true` ile açılır; boş sistemde bootstrap açık). Yeni `POST /api/users` (yalnız admin; rol admin|viewer).
- Faz 0.4 (SSRF): `app/core/host_policy.py`. Loopback, link-local (169.254.169.254), unspecified, multicast, reserved reddedilir. `DATALENS_ALLOWED_DB_HOSTS` tanımlıysa yalnız listedeki hostlar. Bağlantı hataları sabit mesajla döner; ham metin logda.
- Faz 0.5: bağlantı URL'si `URL.create` ile kurulur (escape).
- Faz 0.6: `app/core/startup_check.py`. `DATALENS_JWT_SECRET`, `DATALENS_DB_ENCRYPTION_KEY`, `DATALENS_DB` zorunlu; lifespan başında kontrol eder; yalnız değişken adlarını yazar. Rastgele anahtar ve `/tmp` varsayılanı kaldırıldı.
- Faz 0.7: `tests/security/run_all.sh` (pytest gerekmez).
- Faz 1.2–1.3 (aynı gün, branch zinciri): paylaşım (`shares`, `app/core/sharing.py`, `/api/shares`), RLS (`row_rules`, `user_attributes`, `app/core/rls.py`), dataset run.

**Testler:** Her madde için önce kırmızı görüldü. Kayıtlı sonuçlar: SQLite/rol 11/11; güvenlik 43 + yetki 6 geçti (`tests/test_yetki.py`).

**Yedekler:** `/root/yedekler/superbi.db.bak-20261108-0953`, `/root/yedekler/env.bak-20261108-1010`, `/root/yedekler/superbi-pre-commit-20261108-095127/`. Deploy öncesi katmanlar: `/root/yedekler/predeploy-20261108-1053`, `-1104`, `-1206`, `-1346`, `-1352` (her biri `env` ve `superbi.db`, 1352 ve 1255'te doğrulandı).

**Açık / dikkat:**
- Arayüz: viewer için bağlantı oluştur/sil düğmeleri ve açık kayıt formu hâlâ görünür olabilir (sunucu 403 döner). Yalnız UI işi.
- Canlı bağlantı kayıtlarından 4 tanesi `127.0.0.1` (mssql, mysql, oracle, postgresql), 1 tanesi host boş. Host politikası bunları reddeder.
- MSSQL `TrustServerCertificate=yes` sabit (MITM riski) — backlog.

## 2026-11-09 — Release `release/2026-11-09` canlıya alındı

**Kapsam:** Güvenlik ve yetki dalları (`policy`, `write`, `rls`, `roles`, `review`, `widget`, `dsschema`, `frontend`, `backend`, `oracle`, `quoting`, `doris`, `test-infra`, `integrate`) release'te birleşti. Release commit'i: `127c74d` (`Merge branch 'feat/integrate-doris-testinfra' into release/2026-11-09`).

**Değişenler (özet):**
- Paylaşım ve yetki: dataset/dashboard `read`/`write`; rol paylaşımı yalnız okuma; yetkisizde 404; editör rolü; yazma izni yalnız adı değiştirebilir (yapı sahibe kilitli); veri seti silinince kurallar silinir.
- Satır seviyesi güvenlik: kurallar `FilterDef` olarak eklenir; admin atlar; öznitelik eksikse 403; rol her istekte DB'den okunur (rol iptali anında geçerli).
- Gizli (off) kolon sızıntısı kapatıldı.
- `POST /api/datasets/{id}/run`: sahibin bağlantısı; alıcı SQL/tablo/bağlantı gönderemez; kolon alt kümesi. Widget'lar paylaşılan veri setini bu uçtan alır.
- Kaydedilmiş veri setleri: `schema_name` ve `calculated_fields` kalıcı (migration `add_column_if_missing`).
- Oracle: `quote_identifier` tek merkezden büyük harf. Küçük/karma harfli tırnaklı adlar desteklenmez.
- Doris sürücüsü (pymysql, port 9030, dialect doris); test altyapısı (`docker-compose.test.yml`, `tests/integration/` — env yoksa skip, `.github/workflows/ci.yml`, `Makefile`, `scripts/test.sh`).
- Frontend hijyeni: `frontend/csv_escape.js` (CSV formül enjeksiyonu; `index.html`'de `app.js`'ten önce), `installDriver` ve id yolları `encodeURIComponent`, `origClose` kaldırıldı, `world.json` ECharts 4.9.0 + SRI, `.bak` dosyaları temizlendi.
- Backend küçük bulgular: register `IntegrityError` → 409; granularity bozuk metinleri; pip `sys.executable -m pip` (bayraksız); NLQ ↔ analyze sözleşmesi (`normalize_table_profiles`, `sample`).

**Deploy:**
- Canlı imaj: `superbi:latest` (`94aaf4fa7cc3`), 2026-11-09 12:55 CET'de oluşturuldu, çalışıyor. Sağlık kontrolü ok.
- Geri dönüş imajı: `superbi:pre-merge-20261109-1255` (`aea21a0187d9`, 2026-11-08 13:52). Diğer etiketler: `superbi:pre-policy-20261108-1352`, `superbi:pre-review-20261108-1346`, `superbi:pre-rls-20261108-1206`, `superbi:pre-widget-20261108-1104`, `superbi:pre-release-20261108-1053`, `superbi:pre-security-20261108` (2026-10-18).
- Yedekler: `/root/yedekler/predeploy-20261109-1255/` (`env`, `superbi.db`); günlük yedek `/opt/superbi/backups/superbi_2026-11-09_030001.db.gz`.
- Canlı `.env`'de tanımlı değişken adları: `DATALENS_ALLOWED_DB_HOSTS`, `DATALENS_CORS_ORIGINS`, `DATALENS_DB`, `DATALENS_DB_ENCRYPTION_KEY`, `DATALENS_JWT_SECRET`. `DATALENS_ALLOW_REGISTER` ve `DATALENS_SQLITE_ROOT` tanımlı değil (varsayılan: kayıt kapalı, SQLite kapalı).

**Testler:** Integration testleri çalıştırılmadı (env yok). Release test sayısı bu kayda işlenmedi.

**Açık riskler:**
- Frontend `schema_name` ve `calculated_fields` göndermiyor ("Dataset Olarak Kaydet" payload'ı). Kaydedilmiş veri setinde şema ve hesaplanmış alan kaybolabilir.
- Tarayıcıda paylaşılan veri seti widget testi tamamlanmadı.
- Oracle ve Doris canlı doğrulama yok.
- Canlı `DATALENS_ALLOWED_DB_HOSTS` değeri doğrulanmadı; `127.0.0.1` kayıtları hâlâ olabilir.
- `architect.md` 2026-11-09 durumuna getirildi (bu kayıt); GitHub `main` eski, `release/2026-11-09` PR bekliyor.
- `DATALENS_JWT_SECRET` ve `DATALENS_DB_ENCRYPTION_KEY` yedeği: kaybolursa oturumlar ve kayıtlı parolalar kurtarılamaz (değerler md'de yok).

**Sıradaki adım:** Frontend payload'ına `schema_name` ve `calculated_fields` eklemek; ardından tarayıcıda paylaşılan veri seti widget testi.

## 2026-11-09 (öğleden sonra) — son durum
- Join'li sorgularda GROUP BY/ORDER BY kolonları base_table ile nitelendi (`e1f63c4`); canlıya alındı (yedek `/root/yedekler/predeploy-20261109-1414`, imaj `superbi:pre-join-20261109-1414`).
- "Dataset Olarak Kaydet": isim eşleşmesi yalnız kullanıcının kendi veri setleriyle yapılır (`f177f22`, frontend). Admin dahil kimse başkasının veri setini isimle sessizce güncellemez.
- Tarayıcı testi: admin ve viewer kaydetme akışı GEÇTİ (18/18). Viewer, yalnız bağlantısı olduğunda kaydedebilir; viewer bağlantı oluşturamadığı için normal arayüzde kaydetme yolu kapalıdır (bilinçli sınır).
- Release ve main eşit: `main` PR #4 ile `f177f22` içeriyor.

## 2026-11-19 — MSSQL sertifika doğrulaması
- `connector_registry.py`: MSSQL URL'sinde `TrustServerCertificate` artık varsayılan `no`; yalnız `DATALENS_MSSQL_TRUST_CERT=yes` ile `yes` (tam eşleşme; diğer değerler `no`). Önceki sabit `yes` MITM riski taşıyordu (Faz 0 kalıntısı).
- Test: `tests/security/test_mssql_cert.py` (önce kırmızı: varsayılan `yes` döndü; sonra yeşil). `run_all.sh` tüm güvenlik/yetki testleri geçti.
- Etki: Kendinden imzalı sertifika kullanan MSSQL bağlantıları `DATALENS_MSSQL_TRUST_CERT=yes` olmadan bağlanamaz. Canlıda MSSQL bağlantısı (`894d2704`) zaten bağlı veri seti var; deploy öncesi bu bağlantının sertifika durumu kontrol edilmeli.
- Not: `oracledb` requirements'ta yok (sunucuda kurulu); yerel test ortamında elle kurulmalı, `test_url_escape.py` Oracle testi için gerekir.
- Allowlist: canlı `.env`'de `DATALENS_ALLOWED_DB_HOSTS` tanımlı (değer: `postgres-ortak,mysql-ortak`); bu madde kapandı.

## 2026-11-19 — CI entegrasyon testleri
- `ci.yml` üç işe ayrıldı: `unit-security` (her push/PR), `integration-core` (PostgreSQL + MySQL, her push/PR), `integration-heavy` (MSSQL + Oracle, yalnız `workflow_dispatch`; birkaç GB RAM ve uzun açılış nedeniyle).
- Kırmızı bulgu: CI'daki güvenlik işi `oracledb` olmadan `test_url_escape.py` Oracle testinde başarısız oluyordu. Çözüm: `requirements-test.txt` (`-r requirements.txt` + psycopg2-binary, PyMySQL, oracledb); iki iş de bunu kurar.
- Yerel doğrulama (CI'yı birebir taklit, yalnız PG+MySQL konteynerleri): güvenlik paketi geçti; PostgreSQL 7/7, MySQL 8/8; MSSQL/Oracle env'i yoksa ATLANDI.
- Doğrulanmadı: `integration-heavy` (MSSQL ve Oracle XE yerelde RAM nedeniyle çalıştırılmadı). İlk elle tetiklemede görülecek.

## 2026-11-19 — Öneriler uygulandı
- Geri al/yinele mantığı `frontend/history.js` (PR #13); birim testi 11/11. Uçtan uca tarayıcı testi (Playwright, yerel): 17/17 (düğmeler, Ctrl+Z/Ctrl+Y, ileri dal temizleme, JS hatası yok). Betik repo dışında.
- Viewer bağlantı paylaşımı tasarım notu `docs/VIEWER_BAGLANTI_PAYLASIMI.md` (PR #14); kod yazılmadı, açık sorular bekliyor.
- Eski iki bağlantı ve bağlı iki veri seti silindi (yedek `/root/yedekler/legacy2-20261119-1628`). Silme uygulamanın repository sınıflarıyla yapıldı; şema değişikliği yok. Canlı DB: 0 veri seti, 0 bağlantı, 2 kullanıcı, 0 paylaşım, 0 kural.
- Konteyner AutoSleep ile uykuda (`Exited`); ilk istekte uyanır, deploy yapılmadı.
- Doris: sunucuda RAM yetersiz (≈3,8 GB boş); CI'da elle tetiklenen iş için onay bekliyor.

## 2026-11-25 — Viewer bağlantı paylaşımı: tablo seçici ve canlıya alma
- Tablo seçici (PR #20, merge `921dbfb`): alıcı paylaşılan bağlantıyı seçer, tablo listesi yalnız izinli tablolardan gelir, kolonlar `GET /api/connections/shared/{conn}/tables/{table}/columns` ile çekilir (izinli olmayan tablo 404). Paylaşılan bağlantıda önizleme ve doğrudan çalıştırma kapalı; veri seti kaydedilip Veri Setleri'nden çalıştırılır.
- Testler: `test_connection_share.py` 24/24, `shared_connections.test.js` 5/5, `scripts/test.sh security` geçti; CI `unit-security` ve `integration-core` yeşil.
- Yerel tarayıcı testi (Playwright): alıcı paylaşılan bağlantıyı görüyor, yalnız `sales` listeleniyor, `payroll` yok, seçince kolonlar yükleniyor.
- Canlı deploy: yedek `/root/yedekler/predeploy-viewer-20261125-093006/` (superbi.db sha256 `8aa0c2bb…`, `.env` izin 600). Sunucuda `/opt/superbi` `921dbfb`'ye ileri alındı, `superbi` konteyneri yeniden kuruldu. `connection_share_tables` canlı DB'de oluştu; health 200, paylaşılan uç girişsiz 401, `shared_connections.js` 200.
- Konteyner AutoSleep (`/opt/autosleep/autosleep.py`, `TIMEOUT=300`) ile yönetiliyor: 5 dk boşta kalırsa durdurulur, 19 Kasım'dan beri kapalıydı. Eşik değişikliği kararı açık.
- Açık kalanlar: dashboard widget yolu paylaşılan bağlantıda hâlâ `listColumns` kullanıyor; "Önerilen İlişkiler" ve analiz paylaşılan bağlantı için kapsam dışı.

## 2026-11-25 — AutoSleep SuperBI eşiği, md senkronu, v2 planı
- Canlıda SuperBI 5 gün (19 Kasım'dan beri) uykuda kaldı; deploy sonrası da boşta kalınca kapanıyordu. `/opt/autosleep/ek_projeler.py` içinde yalnız SuperBI'ye `zaman_asimi: 1800` (30 dk) eklendi; `autosleep.py` proje başına eşik okuyacak şekilde değişti. Genel eşik 5 dk; diğer siteler etkilenmedi.
- Yedek: `/root/yedekler/autosleep-20261125-zaman-asimi/` (iki dosya + SHA256SUMS). `/opt/autosleep` git deposunda, önceden commitlenmemiş başka değişiklikler vardı; onlara dokunulmadı.
- Konteyner `docker start superbi` ile açıldı (health 200). 30 dk dolmadan uyumadığı doğrulanmadı; sonraki AutoSleep günlüklerinde `superbi idle=` satırları izlenmeli.
- Doğrulama: `editor` rolü kod ve canlı DB'de zaten yok (`ROLES = admin, viewer`); LICENSE (Apache 2.0) repoda. Eski notlar bu nedenle kapatıldı.
- `GELISTIRME_GOREVLERI_v2.md` içeriği `backlog.md` "Faz planı" bölümüne taşındı; dosya repodan kaldırıldı (yedek repo dışında).

## 2026-11-25 — Kapasite: bellek sınırı ve DuckDB işletim kararları
- Ölçüm: RAM 11,9 GB toplam / 7,2 GB kullanılabilir; disk %93 (15 GB boş); Docker imajları 34 GB geri kazanılabilir. 16 GB yükseltme şimdilik gerekli görülmedi.
- `superbi` konteyneri `mem_limit` 384 MB → 2 GB (compose değişikliği, PR). Sunucuda yeniden oluşturma ile uygulanacak; önce `superbi.db` yedeği.
- DuckDB işletim kararları backlog.md'ye yazıldı: on-demand çalışma, ilk sürümde geçici mod, disk %85 eşiğinde reddetme, Docker imaj temizliği önkoşul.
- Docker imaj temizliği (34 GB) ayrıca incelenecek; geri dönüş etiketleri korunacak.

## 2026-11-26 — PostgreSQL bağlantı hatası: üretim imajında sürücü yok
- Belirti: PostgreSQL bağlantısı eklenemiyor. Ağ sağlam (`postgres-ortak:5432` TCP başarılı), izin listesi uygun, `postgres-ortak` sağlıklı.
- Kök neden: `psycopg2-binary`, `PyMySQL`, `oracledb` requirements.txt'te yorum satırıydı; üretim imajına girmiyordu. Sürücüler çalışan konteynere runtime'da kuruluyordu (`/api/drivers/{db_type}/install`) ve konteyner yeniden oluşturulunca kayboluyordu. 2026-11-25'teki iki yeniden oluşturma bu kayıpları tetiklemiş olabilir (eski imajların hiçbirinde de sürücü yoktu; kesin doğrulanamadı).
- Düzeltme: sürücüler requirements.txt'e eklendi (`oracledb>=2.0`, `psycopg2-binary>=2.9`, `PyMySQL>=1.1`). pyodbc (MSSQL) sistem ODBC sürücüsü gerektirdiği için eklenmedi.
- Test: `tests/security/test_runtime_drivers.py` önce kırmızı, sonra yeşil. Güvenlik paketi geçti.

## 2026-11-27 — Proje temizliği: çöp dosyalar ve sunucu kalıntıları
- Repodan kaldırıldı: `frontend/OKUBENI_FRONTEND.md` (public klasörde, güncel değil, referansı yok), `scripts/archive/` (8 uygulanmış yama betiği; git geçmişinde).
- Sunucu: kök dizindeki 0 baytlık `odoo_test`, `pbixdb`, `superbi.db` silindi; `/opt/superbi/venv` (136 MB, kullanılmıyordu) silindi; eski `superbi:pre-docs-20261119-0942` ve `superbi:pre-mssqlcert-20261119-1001` imaj etiketleri kaldırıldı. Hata: venv'i silmeden önce `superbi.service` biriminin bu venv'i kullandığı kontrol edilmedi; birim devre dışıydı, canlıya etkisi yok.
- Kazanç küçük: repo ~112 KB, sunucu ~480 MB (venv + imaj). Disk 22 → 23 GB boş.
- Doğrulama: `scripts/test.sh security` ve erişim testleri geçti (15 dosya).

## 2026-11-28 — Paylaşılan bağlantıda "Önerilen İlişkiler" pasif
- Backend zaten güvenli: analiz ve şema uç noktaları `_load_engine_for_owner` ile yalnız sahibe izin veriyor; alıcıya 404 dönüyor. Sorun yalnız arayüzdeydi: düğme açıktı ve tıklanınca anlamsız hata çıkıyordu.
- Değişiklik: `canSuggestRelationships` (shared_connections.js); paylaşılan bağlantıda düğme pasif, açıklama metni gösteriliyor (app.js). Test önce yazıldı ve kırmızıyken çalıştırıldı, sonra yeşile döndü.
- Doğrulama: tests/frontend 5 dosya geçti; app.js sözdizimi temiz. Canlı UI testi yapılmadı.

## 2026-11-30 — Canlı PR #28, README, CI secret ve temizlik kapanışı
- Canlı: PR #28 (paylaşılan bağlantıda "Önerilen İlişkiler" pasif) sunucuya alındı. Yedek `/root/yedekler/predeploy-20261130-0951/` (superbi.db sha256 + integrity ok, frontend kopyası). Yalnız `frontend/` değişti; konteyner yeniden kurulmadı. Canlıda `OKUBENI_FRONTEND.md` kaldırıldı (public md). Sunucu checkout `a85cb21` (main) ile hizalandı; konteyner `exited` (AutoSleep, beklenen).
- Yerel e2e (Chromium kuruldu): viewer akışı ve pasif düğme doğrulandı. Canlı tarayıcı testi için viewer hesabı bilgisi bekleniyor.
- README (PR #29): paylaşım özelliği, test bölümü, güncel proje ağacı. backlog.md: oturum token'ı için httpOnly çerez tasarım notu (uygulama yok).
- CI (PR #30): MSSQL SA parolası `DL_IT_MSSQL_SA_PASSWORD` GitHub Secret'a taşındı; `ci.yml` ve `test_mssql.py` açık metinden arındı. Manuel heavy çalıştırma (MSSQL + Oracle) secret ile başarılı. Yerel compose varsayılanı bilinçli kaldı; parola git geçmişinde duruyor.
- Temizlik: eski `/root/superbi/backend/sbx` kopyası silinmedi, `/root/yedekler/superbi-eski-sbx-20261130/` altında arşivlendi (canlı derleyiciyle 213 satır fark).
- Açık: eski iki test bağlantısının (`e03988d1`, `894d2704`) silinmesi; görev notundaki üç koşuldan (veri sahiplerine bilgi, yedek, Oracle/MSSQL kaynak kararı) yedek hazır, diğer ikisi bekliyor.

## 2026-12-14 — Güvenlik sertleştirme (deploy + nginx)

**Tamamlandı:**
- Formül `:` enjeksiyonu kapatıldı: formül metin sabitindeki `:` kaçırılıyor (`sql_builder.py`); SQLAlchemy `text()` bunu bağlama parametresi sanıp değeri sabitin içine yerleştiriyordu. Testler: `tests/security/test_formula_colon_injection.py`.
- Giriş koruması: `app/auth/login_limiter.py` — (IP + kullanıcı adı) başına 5, IP başına 20 başarısız deneme / 15 dk, 429 + Retry-After. Kullanıcı yoksa da scrypt çalışıyor (zamanlama sızıntısı kapandı). `X-Real-IP` yalnız yerel/özel eşten kabul edilir. Testler: `test_login_throttle.py`.
- Akış sorgusu senkron yapıldı (`stream_execute`, `stream_query`): async üreteç içindeki senkron DB çağrısı olay döngüsünü bloke ediyordu (yerel yeniden üretimde 2,04 sn gecikme, düzeltmeyle 0,01 sn).
- Sorgu önbelleği: üst sınır `DATALENS_CACHE_MAX_ENTRIES` (varsayılan 200), süresi dolanlar yazımda silinir. Testler: `test_stream_and_cache.py`.
- `decrypt_password` hataları loglanıyor (parola yazılmadan).
- Deploy (2026-12-14 12:13): sunucu yedeği `/root/yedekler/predeploy-20261214-1213`, imaj etiketi `superbi:pre-security-20261214-1213`. Patch md5 doğrulamasıyla aktarıldı; `docker compose up -d --build`; sağlık ve giriş sınırı doğrulandı.
- nginx (2026-12-14 12:19): yedek `/root/yedekler/nginx-20261214-1219`. `conf.d/superbi-ratelimit.conf` (zone superbi_login 10r/dk), `snippets/superbi-security-headers.conf` (HSTS max-age=86400, X-Frame-Options DENY, nosniff, Referrer-Policy, CSP Report-Only), `sites-enabled/superbi` (`server_tokens off`, `/api/auth/login` limit_req). `nginx -t` ve reload yapıldı.
- Birleştirme: fix dalı `origin/main` (16da7f3, çoklu seçim PR #54/#55) üzerine merge edildi (`d078a91`); GitHub `main` ve sunucu `main` `d078a91`e fast-forward. Uygulama kodu deploy edilenle birebir aynı.

**Açık:**
- CSP Report-Only: tarayıcı konsolunda ihlal kontrolü yapılıp `enforce` kararı verilecek.
- HSTS `max-age` birkaç gün sonra artırılabilir (şu an 86400).
- Sunucudaki `main`, 12:13:15'te `pull --ff-only` ile ilerlemişti; cron/timer/hook bulunamadı. Elle çalıştırıldığı varsayılıyor, doğrulanmadı.
- Push/merge yalnız kod için yapıldı; bu kayıt dosyaları `fix/guvenlik-sertlestirme` dalında ve henüz `main`de değil.

## 2026-12-14 — md denetimi (belge güncellemesi)

- task.md kodla/sunucuyla karşılaştırıldı: çoklu seçim filtresi canlıda (PR #54/#55), `/root/superbi/backend/sbx` arşivi ve eski iki bağlantının silinmesi kapalı olarak işaretlendi, canlı DB sayımı (2 bağlantı, 2 veri seti, 3 kullanıcı) eklendi. Önceki kopyalar `*.md.yedek-20261214`.
- Düzeltme: yukarıdaki kayıt "kayıt dosyaları main'de değil" diyordu; `4be766b` (kayıt commit'i) `main`'de, sunucu çalışma ağacı temiz. Konteyner `running` (AutoSleep ile uyuyabilir).

## 2026-12-15 — md denetimi (ikinci geçiş)

- Doğrulandı: `main` HEAD `4be766b`; konteyner `superbi` şu an `Exited (0)` (AutoSleep; 2026-12-14 kaydındaki "running" anlık durumdu), `restart: unless-stopped`; systemd `superbi` inactive. `/` diski %84 (bölüm büyütüldü). Yeni kod değişikliği yok.
- README'ye 2026-12-14 sertleştirme ve çoklu seçim notu eklendi. README'nin systemd bölümü hâlâ referans amaçlıdır (canlı kurulum Docker).

## 2026-12-14 — Native dashboard filtreleri (Aşama 1-3), kayıt 2026-12-30'da eklendi

- Canlıda: tekil seçim, veri seti bağlı widget'lar, `date_range` ve `multi_select` (PR #50/#51/#53/#54/#55). Tür `DashboardFilterIn.type` ile `select`, `multi_select`, `date_range`.
- Koşullar: `select` `=`; `multi_select` tek `IN` (boş/null atılır, 0 korunur); `date_range` `>= başlangıç` ve `< bitişin ertesi günü` (UTC). Taslaktaki `<=` yerine ertesi gün kullanıldı, çünkü zaman damgası kolonunda bitiş günü kaçıyordu (`docs/NATIVE_FILTRELER_TASARIM.md` §12).
- Veri seti `/run` filtre sınırı 5 → 10 (`DatasetRunIn.filters`); tarih aralığı 2 koşul üretir.
- Editör tür seçici (Tekil seçim, Çoklu seçim, Tarih aralığı); tür değişince filtre değeri sıfırlanır. Dışa/içe aktarma (`dashboard_io.js`) türü korur, bilinmeyen türü reddeder.
- Testler: `tests/frontend/widget_filters.test.js` (23), `tests/frontend/dashboard_io_filters.test.js` (10), `tests/unit/test_dashboard_filters.py` (9), `tests/access/test_dataset_run.py::test_filtre_sayisi_siniri`. Tarayıcı e2e betikleri git dışında, yerel `~/superbi-e2e2/` altında (`dashboard_filter_*_check.py`); yerel API 8011, proxy 8012.
- Geri dönüş etiketleri o gün `superbi:pre-daterange-20261214-1404` ve `superbi:pre-multiselect-20261214-1413` idi; 2026-12-30'da sunucuda yok (bkz. aşağıdaki kayıt).

## 2026-12-14/15 — Sunucu disk temizliği ve harici yedek, kayıt 2026-12-30'da eklendi

- Onayla silinenler: 7 eski `superbi:pre-deploy-*` etiketi ve Docker build cache (~990 MB). Diğer projelerin imaj ve volume'larına dokunulmadı; sahiplerinden onay alınmadan dokunulmayacak. Docker `reclaimable` değeri yanıltıcıdır: durmuş konteynerlerin imajları kullanılıyor sayılır.
- `superbi` imajlarının tar yedeği: `/root/yedekler/superbi-imajlar-20261215.tar` (86 MB), kopyası D: `YEDEK1T\superbi-imajlar\`; sha256 eşleşti.
- restic deposu (36 GB; etiketler `gece`, `dq-secrets`, `dq-docs`) D: `YEDEK1T\restic-repo`ya kopyalanıyor (WSL, `rsync --partial --no-times`). 2026-12-17'de aktarım kod 23 ile bitti; doğrulama ve `restic check` yapılmadı.
- `gece` saklama politikası 7/4/6'ya indirilip kullanıcı onayıyla 14/8/12'ye geri alındı; şu anki değer 14/8/12.
- Yerel `C:` diski %98 dolu (~5 GB boş), işlem yapılmadı.

## 2026-12-30 — md denetimi (üçüncü geçiş)

- GitHub `origin/main`, sunucu `/opt/superbi` ve yerel kopya `2ce0db9`; 10 md dosyasının sha256 özeti GitHub ile sunucuda aynı, sunucuda commit'siz değişiklik yok. Konteyner `Exited (0)` (AutoSleep).
- Bulunan sapmalar düzeltildi: `CLAUDE.md` "canlı kod `release/2026-11-09`" bilgisi; `architect.md` (filtreler, giriş sınırı, önbellek sınırı, deploy notu); `README.md` giriş sınırı ortam değişkenleri; `backlog.md` tarihi; tasarım notunun "taslak" durumu; `task.md` açık operasyon maddeleri.
- Sunucuda yalnız `superbi:latest` kalmış; 2026-12-14 geri dönüş etiketlerinin kaldırılma nedeni bilinmiyor.


## 2026-12-30 — CSP enforce ve HSTS 1 yıl

**Yapılanlar:**
- `/opt/superbi/frontend` (14 HTML/JS/CSS) tarandı: `0` inline `<script>`, `0` inline `on*=` handler, `0` `eval`/`new Function`.
- `app.js:2494` (`world.json` fetch) için `https://cdn.jsdelivr.net` adresi `connect-src` içine eklendi.
- `/etc/nginx/snippets/superbi-security-headers.conf` yedeklendi (`.yedek-20261230`), `Content-Security-Policy` enforce moduna alındı ve HSTS `max-age=31536000` yapıldı.
- `nginx -t` geçti (diğer sitelerden önceden var olan uyarılar: `ek-2-com-tr-https`, çift `nexmeet.powerbi.com.tr`), reload edildi ve `https://superbi.bidanismanlik.com.tr/` `HTTP/2 200` yanıtında yeni başlıklar doğrulandı.
- `backups/superbi_2026-12-30_030001.db.gz` `gzip -t` kontrolünden geçti.

## 2026-12-30 — DB geri yükleme testi ve restic kapsamı

**Yapılanlar:**
- `backups/superbi_2026-12-30_030001.db.gz` geçici dosyaya açıldı (`352 KB`), `PRAGMA integrity_check` → `ok`, 11 tablo doğrulandı (`users: 3`, `connections: 2`, `datasets: 2`, `dashboards: 2`, `datasets_relationships: 91`, `table_profiles: 107`, `query_history: 2`). Geçici dosya silindi.
- `/opt/yedek/restic_yedek.sh` kontrol edildi: `/opt/superbi/.env` (`DATALENS_DB_ENCRYPTION_KEY` dahil) zaten kapsamdaydı ancak `/opt/superbi/backups` eksikti (`-not -path '*/data/*'`).
- `/opt/yedek/restic_yedek.sh` yedeklenip (`.yedek-20261230-superbi`) `echo /opt/superbi/backups` eklendi (`bash -n` temiz). `task.md` güncellendi.

## 2026-12-30 — Çapraz filtreleme (Aşama 4), sunucudan GitHub'a alındı

- `feat/cross-filter` (`fb44f42`) ve `3589537` (CSP enforce, HSTS, geri yükleme testi) sunucuda `/opt/superbi` `main`ine doğrudan fast-forward ile girmişti, GitHub'da yoktu. Sunucudan yerel kopyaya `git fetch` ile alındı, PR ile `main`e birleştirildi.
- Doğrulama: `tests/frontend/*.test.js` 15 dosyanın hepsi geçti (çapraz filtre 10 test); `node --check` temiz. Tarayıcıda denenmedi.
- Not: `frontend/` nginx tarafından doğrudan sunulduğundan, konteyner yeniden kurulmadan bu frontend değişikliği canlıda etkin olabilir.
- Bu kodun deploy yedeği (`predeploy-*`) ve imaj etiketi alınmamıştı; geri dönüş için git geçmişi kullanılır.
