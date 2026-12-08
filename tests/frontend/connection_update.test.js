/**
 * api.updateConnection testi: PUT isteği doğru yola gider, gövdeyi aynen taşır ve oturum çerezini same-origin ile gönderir.
 * Çalıştırma: node tests/frontend/connection_update.test.js
 * api.js bir ES modülü olduğu için kaynağı data: URL ile içe aktarırız (paket dosyası yok).
 */
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");

const src = fs.readFileSync(path.join(__dirname, "../../frontend/api.js"), "utf8");

(async () => {
  const mod = await import("data:text/javascript;base64," + Buffer.from(src).toString("base64"));
  const api = mod.createApiClient("http://sunucu");

  const cagrilar = [];
  global.fetch = async (url, opts) => {
    cagrilar.push({ url, opts });
    return { ok: true, status: 200, text: async () => "{\"conn_id\":\"c-1\",\"status\":\"updated\"}" };
  };

  const govde = { db_type: "postgresql", host: "yeni-host", port: 5432, database: "dwhmonitor", user: null, password: null };
  const sonuc = await api.updateConnection("c-1/özel", govde);

  assert.equal(cagrilar.length, 1);
  assert.equal(cagrilar[0].url, "http://sunucu/api/connections/c-1%2F%C3%B6zel");
  assert.equal(cagrilar[0].opts.method, "PUT");
  assert.deepEqual(JSON.parse(cagrilar[0].opts.body), govde);
  assert.equal(cagrilar[0].opts.credentials, "same-origin");
  assert.equal(cagrilar[0].opts.headers["X-SuperBI-Istemci"], "web");
  assert.equal(cagrilar[0].opts.headers["Authorization"], undefined);
  assert.equal(sonuc.status, "updated");

  console.log("PASS PUT /api/connections/{id} gövdesi ve başlıkları doğru");
  console.log("\n1 kontrol geçti");
})().catch((e) => {
  console.error(e);
  process.exit(1);
});
