// Samotest strony: otwiera każdą stronę i każdy prowadnik we wszystkich widokach,
// nakładkę i okno zgłoszeń. Pada na każdym błędzie JavaScript.
// Uruchom: node tests/smoke.mjs  (sam startuje serwer na wolnym porcie)
import http from "node:http";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { chromium } from "playwright";

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const TYPES = { ".html": "text/html; charset=utf-8", ".js": "text/javascript", ".json": "application/json", ".css": "text/css", ".webp": "image/webp", ".png": "image/png", ".svg": "image/svg+xml" };
const srv = http.createServer((req, res) => {
  let p = decodeURIComponent(new URL(req.url, "http://x").pathname).replace(/^\/poe-crafting/, "");
  if (p.endsWith("/")) p += "index.html";
  const f = path.join(ROOT, p);
  if (!f.startsWith(ROOT) || !fs.existsSync(f) || fs.statSync(f).isDirectory()) { res.writeHead(404); res.end(); return; }
  res.writeHead(200, { "Content-Type": TYPES[path.extname(f)] || "application/octet-stream" });
  fs.createReadStream(f).pipe(res);
});
await new Promise((r) => srv.listen(0, r));
const URL0 = `http://localhost:${srv.address().port}/poe-crafting/`;

const fails = [];
let checks = 0;
const ok = (cond, msg) => { checks++; if (!cond) fails.push(msg); };
const browser = await chromium.launch(process.env.CHROME ? { executablePath: process.env.CHROME } : {});
const ctx = await browser.newContext({ viewport: { width: 1280, height: 900 } });
// zewnętrzne zasoby (fonty, Firestore) nie są potrzebne do testu; Firestore podstawiamy
const posted = [];
await ctx.route(/^https:\/\/(?!localhost)/, async (route) => {
  const u = route.request().url();
  if (u.includes("firestore.googleapis.com")) {
    if (route.request().method() === "POST") { posted.push(route.request().postDataJSON()); return route.fulfill({ json: { name: "x/y" } }); }
    return route.fulfill({ json: { documents: [{ name: "a/b/test1", fields: { opis: { stringValue: "Test" }, status: { stringValue: "nie-blad" }, odpowiedz: { stringValue: "Odp" }, createdAt: { stringValue: "2026-12-15T10:00:00Z" } } }] } });
  }
  return route.fulfill({ status: 204, body: "" });
});

async function open(url, name) {
  const page = await ctx.newPage();
  const errs = [];
  page.on("pageerror", (e) => errs.push(e.message));
  page.on("console", (m) => { if (m.type() === "error" && !/Failed to load resource/.test(m.text())) errs.push(m.text()); });
  await page.goto(URL0 + url);
  await page.waitForLoadState("networkidle");
  page.check = (label) => { ok(!errs.length, `${name}${label ? " / " + label : ""}: ${errs.join(" | ")}`); errs.length = 0; };
  return page;
}

// strona główna, każda zakładka
{
  const p = await open("", "Strona główna");
  for (const t of await p.$$eval(".tab[data-tab]", (b) => b.map((x) => x.dataset.tab))) { await p.click(`.tab[data-tab="${t}"]`); await p.waitForTimeout(150); p.check(t); }
  // okno zgłoszenia
  await p.click(".poebug");
  ok(await p.isVisible(".poebugd"), "Zgłoś błąd: okno się nie otwiera");
  await p.waitForSelector(".poebugd li");
  ok((await p.textContent(".poebugd ul")).includes("Odp"), "Zgłoś błąd: brak odpowiedzi na liście");
  await p.fill(".poebugd textarea", "test zgłoszenia");
  await p.click(".poebugd button.pri");
  await p.waitForFunction(() => /Dzięki/.test(document.querySelector(".poebugd .st").textContent));
  const f = posted[0] && posted[0].fields;
  ok(f && f.opis.stringValue === "test zgłoszenia" && f.status.stringValue === "nowe" && f.gdzie.stringValue.length > 0, "Zgłoś błąd: złe pola zgłoszenia " + JSON.stringify(f));
  p.check("zgłoszenie");
  await p.close();
}
// lista prowadników
const guides = JSON.parse(fs.readFileSync(path.join(ROOT, "kampania/guides/index.json"), "utf8"));
{
  const p = await open("kampania/", "Lista prowadników");
  ok((await p.content()).includes(guides[0].build), "Lista prowadników: brak prowadnika na liście");
  p.check();
  await p.close();
}
// każdy prowadnik: trasa (każdy akt), gemy, drzewko, ekwipunek; nakładka i wspólny postęp
for (const g of guides) {
  const p = await open(`kampania/prowadnik.html?g=${g.id}`, g.id);
  ok((await p.textContent("#title")) === g.build, `${g.id}: zły tytuł`);
  const acts = await p.$$("#tabs .tab");
  ok(acts.length === g.acts, `${g.id}: ${acts.length} zakładek aktów, a w index.json ${g.acts}`);
  for (let i = 0; i < acts.length; i++) { await p.click(`#tabs .tab >> nth=${i}`); ok(await p.$$eval("#route .st", (x) => x.length) > 0, `${g.id}: pusty akt ${i + 1}`); }
  p.check("trasa");
  for (const v of ["gems", "tree", "gear"]) {
    if (!(await p.isVisible(`.vw[data-v="${v}"]`))) continue;
    await p.click(`.vw[data-v="${v}"]`); await p.waitForTimeout(v === "tree" ? 800 : 150); p.check(v);
  }
  await p.click('.vw[data-v="route"]');
  const o = await open(`kampania/nakladka.html?g=${g.id}`, g.id + " nakładka");
  ok(await o.$$eval(".st", (x) => x.length) > 0, `${g.id}: pusta nakładka`);
  await o.keyboard.press("Space");
  await p.waitForTimeout(200);
  ok(/^1 z /.test(await p.textContent("#cnt")), `${g.id}: odhaczenie w nakładce nie widać w prowadniku`);
  await o.keyboard.press("Backspace");
  o.check(); p.check("po nakładce");
  await o.close(); await p.close();
}
await browser.close(); srv.close();
console.log(`${checks} sprawdzeń, ${fails.length} błędów`);
if (fails.length) { console.log(fails.map((f) => "✗ " + f).join("\n")); process.exit(1); }
