// Item ze screena albo z Ctrl+C w grze -> tekst do pytania w "Zapytaj w Claude".
// OCR działa w przeglądarce (tesseract.js z vendor/tesseract), nic nie jest nigdzie wysyłane.
(() => {
  const $ = (id) => document.getElementById(id);
  const V = "vendor/tesseract/";
  let workerPromise = null;

  function loadScript(src) {
    return new Promise((res, rej) => {
      const s = document.createElement("script");
      s.src = src; s.onload = res; s.onerror = () => rej(new Error("Nie udało się wczytać " + src));
      document.head.appendChild(s);
    });
  }

  function getWorker() {
    if (!workerPromise) {
      workerPromise = (async () => {
        if (!window.Tesseract) await loadScript(V + "tesseract.min.js");
        const base = new URL(V, location.href).href;
        return Tesseract.createWorker("eng", 1, {
          workerPath: base + "worker.min.js",
          corePath: base,
          langPath: base,
          gzip: true,
          logger: (m) => {
            if (m.status === "recognizing text") status(`Odczytuję tekst… ${Math.round(m.progress * 100)}%`);
            else if (m.status && m.status.includes("loading")) status("Wczytuję czytnik tekstu (tylko za pierwszym razem)…");
          },
        });
      })();
      workerPromise.catch(() => { workerPromise = null; });
    }
    return workerPromise;
  }

  function status(t) { const el = $("itemStatus"); el.hidden = !t; el.textContent = t || ""; }

  // Skala szarości + powiększenie małych obrazów poprawia odczyt czcionki z PoE
  async function prepare(file) {
    const url = URL.createObjectURL(file);
    try {
      const img = await new Promise((res, rej) => { const i = new Image(); i.onload = () => res(i); i.onerror = rej; i.src = url; });
      const scale = img.width < 1200 ? 2 : 1;
      const c = document.createElement("canvas");
      c.width = img.width * scale; c.height = img.height * scale;
      const ctx = c.getContext("2d");
      ctx.imageSmoothingQuality = "high";
      ctx.drawImage(img, 0, 0, c.width, c.height);
      const d = ctx.getImageData(0, 0, c.width, c.height);
      for (let p = 0; p < d.data.length; p += 4) {
        const g = 0.299 * d.data[p] + 0.587 * d.data[p + 1] + 0.114 * d.data[p + 2];
        d.data[p] = d.data[p + 1] = d.data[p + 2] = g;
      }
      ctx.putImageData(d, 0, 0);
      $("itemPreview").src = url; $("itemPreview").hidden = false;
      return c;
    } catch (e) { URL.revokeObjectURL(url); throw e; }
  }

  // Usuwa śmieci z OCR (pasek telefonu, pojedyncze znaki) i ujednolica wielkość liter
  function clean(text) {
    return text.split("\n")
      .map((l) => l.replace(/[|_~»«]+/g, " ").replace(/\s+/g, " ").trim())
      .filter((l) => (l.match(/[A-Za-z]/g) || []).length >= 4)
      .filter((l) => !/^\d{1,2}:\d{2}/.test(l) && !/https?:|www\.|\.gg\/|\.com/i.test(l))
      .map((l) => (l === l.toUpperCase() ? l.toLowerCase().replace(/(^|[\s(+-])([a-z])/g, (m, a, b) => a + b.toUpperCase()) : l))
      .join("\n");
  }

  async function fromImage(file) {
    if (!file || !file.type.startsWith("image/")) return;
    status("Przygotowuję obraz…");
    try {
      const canvas = await prepare(file);
      const w = await getWorker();
      const { data } = await w.recognize(canvas);
      const text = clean(data.text);
      $("itemText").value = text;
      status(text ? "Gotowe. Sprawdź tekst i popraw, jeśli coś się źle odczytało." : "Nie udało się odczytać tekstu. Spróbuj wyciąć sam tooltip itemu albo wklej tekst z gry (Ctrl+C).");
    } catch (e) {
      status("Błąd odczytu: " + e.message);
    }
  }

  $("itemFile").addEventListener("change", (e) => { fromImage(e.target.files[0]); e.target.value = ""; });
  $("itemDrop").addEventListener("dragover", (e) => { e.preventDefault(); e.currentTarget.classList.add("over"); });
  $("itemDrop").addEventListener("dragleave", (e) => e.currentTarget.classList.remove("over"));
  $("itemDrop").addEventListener("drop", (e) => {
    e.preventDefault(); e.currentTarget.classList.remove("over");
    fromImage(e.dataTransfer.files[0]);
  });
  // Ctrl+V: obraz (np. po Win+Shift+S) albo tekst skopiowany z gry Ctrl+C
  document.addEventListener("paste", (e) => {
    if ($("chat").classList.contains("active") === false) return;
    const items = [...(e.clipboardData || {}).items || []];
    const img = items.find((i) => i.type.startsWith("image/"));
    if (img) { e.preventDefault(); fromImage(img.getAsFile()); }
  });
  $("itemClear").addEventListener("click", () => {
    $("itemText").value = ""; $("itemPreview").hidden = true; status("");
  });

  window.poeItemText = () => $("itemText").value.trim();
})();
