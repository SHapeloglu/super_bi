# backlog.md — SuperBI Fikirler ve Teknik Borç

Son güncelleme: 2026-12-14 (Superset karşılaştırması eklendi). Kaynak: eski `docs/BACKLOG.md` (2026-10-25 birleştirmesi). Burada yalnız planlanmamış maddeler; planlananlar `task.md` 🔜 bölümünde, tamamlananlar `task.md` ✅ bölümünde.

## Özellik fikirleri

### DuckDB ingest — incremental refresh
- **Kategori:** yeni özellik
- **Neden:** cross-DB JOIN için kaynak verinin yerelde tutulup kademeli yenilenmesi.
- **Notlar:** DuckDB PoC (600K satır, 873 ms, 27 MB) başarılı. memory_limit=1.5 GB, threads=2. SBX derleyici hedefi tek dialekt (duckdb). Incremental refresh delta yükleme stratejisi; DuckDB ingest ile birlikte tasarlanacak.
- **İşletim kararları (2026-11-25):**
  1. Yalnız gerektiğinde çalışır: ingest kullanıcı isteğiyle başlar, bitince bellek serbest kalır; sürekli çalışan DuckDB süreci yok.
  2. İlk sürüm geçici (ephemeral) mod: her ingest geçici dosyada yapılır, iş bitince silinir. Kalıcı (persisted) mod disk kararı netleşince gelir.
  3. Disk koruması: disk doluluğu %85'i geçerse yeni ingest başlatılmaz (uyarı ve reddetme). Uyarı kanalı (e-posta/log) ayrıca seçilecek.
  4. Bellek: `superbi` konteyneri `mem_limit` 2 GB (2026-11-25); DuckDB `memory_limit` 1.5 GB, konteyner içinde pay bırakır.
  5. Ön koşul: disk temizliği (kullanılmayan Docker imajları) yapılmadan ingest açılmaz; geri dönüş etiketli imajlar korunur.

### Excel / CSV / JSON dosya kaynağı
- **Kategori:** yeni özellik
- **Neden:** veri kaynağı olarak dosya desteği; veritabanı dışı kullanıcılar.
- **Notlar:** DuckDB ingest ile birlikte tasarlanabilir. Dosya kaynağı SQLite politikasından (`DATALENS_SQLITE_ROOT`) bağımsız ayrı bir giriş yolu olmalı.

### SBX Kademe 2 ve 3
- **Kategori:** yeni özellik
- **Neden:** measure + dashboard filtre bağlamı (Kademe 2); VAR/RETURN (Kademe 3, opsiyonel).
- **Notlar:** Kademe 1 tamam; sqlglot sürüm sabiti dikkate alınmalı.

### Frontend SBX editörü
- **Kategori:** iyileştirme
- **Neden:** alan listesi ve sözdizimi renklendirme (syntax highlighting).

### Görsel ilişki editörü
- **Kategori:** yeni özellik
- **Neden:** "Önerilen İlişkiler" listesinin node-link diyagram hali.

### Native kolon açıklamaları → LLM bağlamı
- **Kategori:** araştırma (düşük öncelik)
- **Neden:** MS_Description, Oracle COL_COMMENTS, pg_description, COLUMN_COMMENT.
- **Notlar:** yalnız LLM bağlamı için; granularity tespitine girdi olmayacak. Kural tabanlı NLQ ve BYOK LLM fallback'ten sonra.

### RLS kurallarının UI'da yönetimi
- **Kategori:** iyileştirme
- **Neden:** kurallar (`row_rules`) ve kullanıcı öznitelikleri (`user_attributes`) şu an yalnız API ile yönetiliyor (`/api/datasets/{id}/rules`, `/api/users/{id}/attributes/{key}`).
- **Notlar:** admin-only öznitelik ayarı zaten API'de. UI için veri seti detayında kural listesi ve öznitelik formu gerekir. Kural değeri (`value_json`) ve öznitelik adı (`attr_name`) birlikte doğrulanmalı.

### Dashboard satır kuralları
- **Kategori:** yeni özellik
- **Neden:** RLS şu an yalnız veri seti seviyesinde. Dashboard'a paylaşılan widget'lar veri setinin kurallarını miras alır; dashboard seviyesinde ek kural yok.
- **Notlar:** tasarım kararı gerekir (dashboard kuralı veri seti kuralının üstüne mi biner, yoksa ayrı mı?). Mevcut `FilterDef` akışına eklenebilir.

### Oracle küçük harf / karma harfli tırnaklı adlar
- **Kategori:** teknik borç
- **Neden:** `quote_identifier` Oracle'da tüm adları büyük harfe çeviriyor; küçük/karma harfli tırnaklı adı olan tablolar/kolonlar yanlış adla sorgulanır.
- **Notlar:** şu an desteklenmiyor (bilinen sınır). Çözüm: tabloların gerçek adını `ALL_TAB_COLUMNS` / `ALL_TABLES` üzerinden eşleyip kesin adla tırnaklamak. Canlı Oracle ile doğrulanmadı (`task.md` 🔜).

### Oracle join GROUP BY / ORDER BY tablo nitelemesi
- **Kategori:** teknik borç (belirsizlik riski)
- **Neden:** join sorgularında GROUP BY / ORDER BY ifadelerindeki kolon adı tablo nitelemesi olmadan yazılırsa aynı adlı kolonlarda belirsizlik hatası veya yanlış tablo eşleşmesi riski var.
- **Notlar:** `sql_builder` üretimi için tablo öneki tutarlılığı doğrulanmalı. Canlı Oracle yok; integration testi (`tests/integration/test_oracle.py`) çalıştırılmadı.

### MSSQL `TrustServerCertificate` (MITM) — kapandı
- **Kategori:** güvenlik (teknik borç)
- **Durum:** Varsayılan artık `no`; yalnız `DATALENS_MSSQL_TRUST_CERT=yes` ile `yes` (commit `5cbb9fc`, test `tests/security/test_mssql_cert.py`). Kaynak: `app/core/connector_registry.py`.
- **Kalan:** Kendinden imzalı sertifikalı MSSQL bağlantıları için ortak DB sertifikası kurulumu gerekebilir.

### PyPI / npm bağımlılık sabitleme
- **Kategori:** teknik borç
- **Neden:** `requirements.txt` çoğu paketi aralıkla veriyor (`fastapi>=0.110,<1.0`, `cryptography>=42.0,<50.0`); kilit dosyası (lock) yok. Yalnız `sqlglot==25.34.1` tam sürüme sabit.
- **Notlar:** tekrarlanabilir kurulum için tam sürüm sabiti veya lock dosyası. Sqlglot sabiti değişmez. Frontend tarafında paket yöneticisi yok (CDN'den yükleme); sürüm sabiti yalnız CDN URL'lerinde.

### SRI for ECharts 6 (cdnjs)
- **Kategori:** güvenlik (teknik borç)
- **Neden:** `frontend/index.html` ECharts 6.0.0'ı cdnjs'ten `integrity` özniteliği olmadan yüklüyor. CDN ele geçirilirse kötü kod çalışır.
- **Notlar:** world.json (ECharts 4.9.0) zaten SRI ile yükleniyor (2026-11-09). ECharts 6 için aynı SRI hash'i üretilmeli; `crossorigin` özniteliği de eklenmeli.

### Calc alanlarının frontend'e taşınması — kapandı
- **Kategori:** teknik borç
- **Durum:** `dataset_payload.js` `schema_name` ve `calculated_fields` gönderiyor (2026-11-09); test `tests/frontend/dataset_payload.test.js`.

### Native dashboard filtreleri ve çapraz filtreleme
- **Kategori:** yeni özellik
- **Neden:** Superset'in en çok kullanılan özelliği; gösterim modunda tek filtreyle birden çok widget'ı yönetmek. SuperBI'de filtre yok.
- **Notlar:** Dashboard seviyesinde filtre tanımı (tekil seçim, çoklu seçim, tarih aralığı). Her filtre, widget'ların veri ayarındaki kolona eşlenir. Çapraz filtreleme: grafiğe tıklama diğer widget'ları filtreler. Büyüklük L. Karar gerekli: varsayılan kapsam tüm widget'lar mı; eşleme UI'da nasıl yapılır.

### Zamanlanmış raporlar ve eşik uyarıları
- **Kategori:** yeni özellik
- **Neden:** Faz 3.2 (zamanlanmış yenileme) bunun ilk adımı; kullanıcı raporu kendisi açmadan veri alabilmeli.
- **Notlar:** İlk sürüm CSV/XLSX e-postası ve "değer X'i geçerse bildir" uyarısı. Zamanlayıcı konteyner içinde (Celery/Redis yok, Faz 3.1 kararı). PNG için headless tarayıcı gerekir ve RAM'i zorlar; ikinci sürüm. Karar gerekli: SMTP sağlayıcısı ve gönderen adresi.

### Gösterge (gauge), pivot ve ısı haritası grafikleri
- **Kategori:** yeni özellik
- **Neden:** Superset'te var, SuperBI'de yok. Gösterge tek değer ve üst sınır ile kolay (S). Pivot ve ısı haritası iki boyutlu veri modeli ister (M).
- **Notlar:** Gösterge için üst sınır ayarı yeterli. Pivot için satır, sütun, değer ve toplama seçimi gerekir.

### Dashboard JSON içe aktarmada bağlantı eşleme
- **Kategori:** iyileştirme
- **Neden:** Şu an JSON'daki `conn_id` değerleri başka kurulumda geçersiz; kullanıcı yalnız uyarı görüyor.
- **Notlar:** İçe aktarma sırasında grafik başına bağlantı seçimi ya da toplu eşleme. Küçük-orta iş (S–M).

## Teknik borç

### Rekabet ve pazar araştırması
- **Kategori:** araştırma
- **Notlar:** Metabase, Superset, Lightdash, WrenAI, Vanna karşılaştırması aşağıdaki "Rekabet notları" bölümünde. Yeni bulgu yoksa ek iş yok.

### Production kapasite kararı
- **Kategori:** teknik borç
- **Neden:** VPS 7.8 GB RAM (kayıt 2026-09-16), swap dolu; DuckDB ingest öncesi RAM yükseltme veya ayrı VPS kararı. 2026-11-09 itibarıyla güncel değer ölçülmedi.

### Undo/Redo uçtan uca testi — kapandı
- **Kategori:** teknik borç
- **Durum:** 2026-11-19 tarayıcı testi 17/17 geçti (Ctrl+Z/Ctrl+Y, ileri dal temizleme, JS hatası yok). Betik repo dışında; CI'ya eklenmedi.

## Dokümantasyon / Repo

- [x] docs/ klasörü + README.md GitHub'a eklendi (tarih belirsiz; bkz. task.md ✅).
- [x] LICENSE: Apache 2.0, repoda ve README'de (2026-11-25 onaylandı).
- [ ] README.md: NLQ, analyze, granularity, paylaşım/RLS, Doris ve test altyapısı bölümleri yok (bkz. task.md 🔜).

## Rekabet notları (referans, aksiyon değil)

- **Lightdash:** dbt'ye kilitli; SuperBI'nin "dbt'siz formül" konumu benzersiz.
- **Superset:** çekirdekte native NLQ / text-to-SQL yok (SIP-166 hâlâ öneri aşamasında).
- **Metabase:** NLQ (Metabot, BYOK) ve otomatik veri profilleme (X-rays) mevcut ve iyi durumda. SuperBI'nin gerçek fark noktaları: (1) SBX hâlâ DAX seviyesinde formül dili; (2) Türkçe öncelikli NLQ tasarımı; (3) NLQ çıktısının SBX hesaplanmış alanlarıyla entegre çalışması; (4) DuckDB ile gerçek cross-database JOIN.
- **Qlik:** self-hosted'i fiilen terk ediyor. **Power BI:** tamamen bulut.
- **WrenAI:** governed / plan-first NLQ. **Vanna AI:** FastAPI + Claude entegrasyon örneği. **Metabase Metabot / X-rays** ve **Superset SIP-166** yukarıdaki notların kaynağı.

## İptal edilenler

- SQLite frontend connector — gereksiz, talep gelmedi.

## Ekleme Şablonu

```markdown
### Başlık
- **Kategori:** yeni özellik / iyileştirme / teknik borç / güvenlik (teknik borç) / araştırma
- **Neden:** kısa gerekçe
- **Notlar:** büyüklük, bağımlılıklar, riskler
```

### Viewer kendi veri seti için bağlantı — uygulandı (ilk dilim)
- **Kategori:** ürün kararı alındı
- **Durum:** Seçenek B'nin sınırlı hali uygulandı: `use` izni + admin'in seçtiği tablo listesi, alıcı tablo seçici (PR #18, #19, #20; canlıda 2026-11-25). Tasarım: `docs/VIEWER_BAGLANTI_PAYLASIMI.md`.
- **Kalan:** dashboard widget yolu paylaşılan bağlantıda hâlâ eski kolon ucunu kullanıyor; analiz paylaşılan bağlantı için kapsam dışı (sahibe ait). "Önerilen İlişkiler" paylaşılan bağlantıda pasif ve açıklamalı (2026-11-28, PR bekliyor).

## Faz planı (GELISTIRME_GOREVLERI_v2'den taşındı, 2026-11-25)

Eski v2 dosyası kaldırıldı; tek kaynak bu dosya ve `task.md`.

### Faz 2 — Semantik model katmanı (başlanmadı)
- **2.1 İlişki modeli:** granularity/FK sonuçlarından kalıcı ilişki tanımı; ilişki editörünün (4.3) veri modeli.
- **2.2 Measure tanımları:** kayıtlı, adlandırılmış ölçüler (SBX üzerinde).
- **2.3 CALCULATE benzeri filtre bağlamı (Kademe 2):** ölçüye filtre bağlamı uygulama.
- **2.4 Zaman zekâsı:** önceki dönem, yıl başına kümülatif gibi hesaplar.
- **2.5 Doğrulama:** her kademe için gerçek veriyle test (sayılar kaynak sorguyla eşleşmeli).

### Faz 3 — Ölçek ve operasyon
- **3.1 Redis (ertelendi):** çoklu worker ihtiyacı doğana kadar eklenmez (konteyner 384 MB).
- **3.2 Zamanlanmış yenileme:** cron ifadesiyle veri seti sonucunun yenilenmesi, cache'te görünmesi.
- **3.3 Gözlemlenebilirlik:** sorgu süresi ve hata sayısı logu; 5 saniyeyi aşan sorgular için uyarı.
- **3.4 Yedekleme:** `scripts/backup.sh` günlük cron ile çalışıyor; haftalık geri yükleme testi ve anahtar yedeği yeri eksik.
- **3.5 Dağıtım:** şema sürüm tablosu ve sıralı migration'lar (şu an `add_column_if_missing` ad hoc).

### Faz 4 — Embedding ve kullanıcı deneyimi (başlanmadı)
- **4.1 Embedding:** imzalı, kısa ömürlü token (`exp`, `dashboard_id`, RLS öznitelikleri); `frame-ancestors` ve CSP ile çerçeveleme kısıtı; token iptali.
- **4.2 NLQ:** kural tabanlı iskelet var (`app/services/nlq/`); kabul: Top-N ve toplama kalıpları gerçek veriyle test edilir.
- **4.3 İlişki editörü:** 2.1 modelinin görseli; önce 2.1.
- **4.4 Belgeler:** README güncellemesi (task.md 🔜).

## Tasarım notu: oturum token'ı (localStorage → httpOnly çerez)
- **Durum:** Seçenek A uygulandı (`feat/session-cookie`). Token artık `localStorage`'da değil; sunucu `sb_session` httpOnly çerezi yazar. Eski `sb_token` kaydı açılışta silinir.
- **Seçenek A (önerilen):** Sunucu `httpOnly; Secure; SameSite=Strict` çerez verir, frontend token'ı hiç görmez. Değişiklik: `auth.py` (login/logout çerez), `deps.py` (Authorization yerine çerezden okuma, Bearer geriye dönük uyumlu kalabilir), `api.js` (`credentials: "include"`), CSRF koruması (çift gönderim belirteci veya SameSite + yalnız JSON), çıkışta çerez silme.
- **Seçenek B:** Mevcut yapıyı koru, CSP ekle (`script-src` sıkı) — XSS yüzeyini azaltır ama token'ı korumaz.
- **Önkoşul:** Canlıda nginx ve `/api/` aynı alan adında; çerez alanı tek host. Test: yeni `tests/security/` dosyası (çerez bayrakları, CSRF reddi, çıkış sonrası token geçersizliği).
- **Uygulama notları:** CSRF için çerezle yapılan yazma isteklerinde `X-SuperBI-Istemci: web` başlığı zorunlu (`deps.py`). Bearer istekleri bu başlık olmadan çalışır (API istemcileri, testler). `GET /api/auth/me` ve `POST /api/auth/logout` eklendi. Tarayıcı e2e testi: giriş, yenileme, çıkış; sorgu ekranındaki yazma isteği yalnız birim testiyle doğrulandı.
