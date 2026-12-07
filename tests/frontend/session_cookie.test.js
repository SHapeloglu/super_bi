/**
 * api.js oturum çerezi testi: istemci token göndermez, çerezi same-origin ile taşır ve
 * CSRF başlığını her istekte ekler. Çalıştırma: node tests/frontend/session_cookie.test.js
 * api.js bir ES modülü olduğu için kaynağı data: URL ile içe aktarırız (paket dosyası yok).
 */
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");

const src = fs.readFileSync(path.join(__dirname, "../../frontend/api.js"), "utf8");

let passed = 0;
async function check(name, fn) {
  await fn();
  passed++;
  console.log("PASS", name);
}

// Her istekte fetch çağrısını kaydeder; cevap gövdesi "{}" döner.
function fetchKaydi() {
  const cagrilar = [];
  global.fetch = async (url, opts) => {
    cagrilar.push({ url, opts });
    return { ok: true, status: 200, text: async () => "{}" };
  };
  return cagrilar;
}

(async () => {
  const mod = await import("data:text/javascript;base64," + Buffer.from(src).toString("base64"));
  const api = mod.createApiClient("http://sunucu");

  await check("login çerez taşır, Authorization göndermez, CSRF başlığı ekler", async () => {
    const c = fetchKaydi();
    await api.login("ali", "parola");
    assert.equal(c.length, 1);
    assert.equal(c[0].opts.credentials, "same-origin");
    assert.equal(c[0].opts.headers["X-SuperBI-Istemci"], "web");
    assert.equal(c[0].opts.headers["Authorization"], undefined);
    assert.equal(c[0].url, "http://sunucu/api/auth/login");
  });

  await check("me GET isteği çerezle çalışır", async () => {
    const c = fetchKaydi();
    await api.me();
    assert.equal(c[0].opts.method, "GET");
    assert.equal(c[0].opts.credentials, "same-origin");
    assert.equal(c[0].url, "http://sunucu/api/auth/me");
  });

  await check("logout POST isteği atar", async () => {
    const c = fetchKaydi();
    await api.logout();
    assert.equal(c[0].opts.method, "POST");
    assert.equal(c[0].url, "http://sunucu/api/auth/logout");
  });

  await check("yazma isteklerinde de CSRF başlığı bulunur", async () => {
    const c = fetchKaydi();
    await api.previewSql({ sql: "select 1" });
    assert.equal(c[0].opts.method, "POST");
    assert.equal(c[0].opts.headers["X-SuperBI-Istemci"], "web");
    assert.equal(c[0].opts.headers["Authorization"], undefined);
  });

  console.log(`\n${passed} kontrol geçti`);
})().catch((e) => {
  console.error(e);
  process.exit(1);
});
