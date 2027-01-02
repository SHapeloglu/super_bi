/**
 * nlq_ask.js birim testi. Çalıştırma: node tests/frontend/nlq_ask.test.js
 */
const assert = require("node:assert/strict");
const { runBodyFromPlan, mount } = require("../../frontend/nlq_ask.js");

const tests = [];
function check(name, fn) { tests.push([name, fn]); }

check("çalıştırma gövdesinden _meta atılır, önbelleğe alınmadan canlı çalışır", () => {
  const plan = { conn_id: "c1", base_table: "Product", fields: { Name: "group" }, sample: 5, _meta: { nlq_raw_text: "x" } };
  const body = runBodyFromPlan(plan);
  assert.equal("_meta" in body, false);
  assert.equal(body.commit, false);
  assert.equal(body.mode, "memory");
  assert.equal(body.sample, 5);
  assert.equal(body.base_table, "Product");
});

check("planın kendisi değiştirilmez", () => {
  const plan = { conn_id: "c1", _meta: {} };
  runBodyFromPlan(plan);
  assert.ok("_meta" in plan);
});

check("boş plan güvenli gövde döner", () => {
  assert.deepEqual(runBodyFromPlan(null), { commit: false, mode: "memory" });
});

/** Minimal DOM taklidi: el() öğeleri, çocukları ve tıklama dinleyicilerini tutar. */
function fakeEl(tag, attrs = {}, children = []) {
  const node = { tag, attrs, children: [], listeners: {}, value: "", disabled: false };
  node.appendChild = (c) => { node.children.push(c); return c; };
  node.addEventListener = (ev, fn) => { node.listeners[ev] = fn; };
  node.click = () => node.listeners.click();
  for (const c of [].concat(children)) if (c !== undefined && c !== null) node.children.push(c);
  return node;
}

function flush() { return new Promise((r) => setTimeout(r, 0)); }

/** Kutuyu kurar, soruyu yazar, Sor düğmesine basar ve sonuçları bekler. */
async function ask(question, api) {
  const container = fakeEl("div");
  mount(container, { el: fakeEl, api, toast() {}, getConnId: () => "c1", isShared: () => false });
  const card = container.children[0];
  const row = card.children[1];
  const input = row.children[0];
  const askBtn = row.children[1];
  const out = card.children[2];
  input.value = question;
  askBtn.click();
  await flush();
  await flush();
  return out;
}

check("anlaşılmayan soruda sorgu çalıştırılmaz, sunucunun açıklaması gösterilir", async () => {
  const calls = [];
  const api = {
    nlqPlan: async (b) => { calls.push(["plan", b]); return { success: false, message: "anlayamadım" }; },
    runQuery: async () => { calls.push(["run"]); return {}; },
  };
  const out = await ask("selam", api);
  assert.deepEqual(calls.map((c) => c[0]), ["plan"]);
  assert.deepEqual(calls[0][1], { conn_id: "c1", question: "selam" });
  assert.equal(out.children[0].children[0], "anlayamadım");
});

check("anlaşılan soruda plan (_meta'sız) mevcut /run yoluyla çalışır ve tablo çizilir", async () => {
  const runs = [];
  const api = {
    nlqPlan: async () => ({
      success: true, message: "En çok 5 kayıt.", sql: "SELECT 1",
      plan: { conn_id: "c1", base_table: "Product", sample: 5, _meta: { x: 1 } },
    }),
    runQuery: async (b) => { runs.push(b); return { columns: ["Name"], rows: [["Bisiklet"], [null]], row_count: 2, exec_ms: 3 }; },
  };
  const out = await ask("en çok satan 5 ürün", api);
  assert.equal(runs.length, 1);
  assert.equal("_meta" in runs[0], false);
  assert.equal(runs[0].commit, false);
  assert.equal(runs[0].mode, "memory");
  const table = out.children.find((c) => c.tag === "table");
  assert.ok(table, "sonuç tablosu çizilmeli");
  const bodyRows = table.children.find((c) => c.tag === "tbody").children;
  assert.equal(bodyRows.length, 2);
  assert.equal(bodyRows[1].children[0].children[0], "NULL");
});

(async () => {
  let passed = 0;
  for (const [name, fn] of tests) {
    await fn();
    passed++;
  }
  console.log(`nlq_ask: ${passed} test geçti`);
})().catch((e) => { console.error(e); process.exit(1); });
