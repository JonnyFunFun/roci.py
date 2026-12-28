// Client-side search over the search.json index Rocinante writes at build time.
(() => {
  "use strict";

  const input = document.getElementById("q");
  const results = document.getElementById("search-results");
  const status = document.getElementById("search-status");
  if (!input || !results) return;

  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
  const reEsc = (s) => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  const fold = (s) => String(s ?? "").normalize("NFKD").replace(/[̀-ͯ]/g, "").toLowerCase();

  let index = null;
  const load = fetch(input.dataset.index)
    .then((r) => { if (!r.ok) throw new Error(r.status); return r.json(); })
    .then((data) => {
      index = data.map((d) => ({ ...d, _title: fold(d.title), _tags: fold(d.tags.join(" ")), _summary: fold(d.summary), _text: fold(d.text) }));
    })
    .catch(() => { status.textContent = "Couldn't load the search index. Try the ship's log instead."; });

  const highlight = (text, terms) => {
    let out = esc(text);
    terms.forEach((t) => { out = out.replace(new RegExp(`(${reEsc(esc(t))})`, "gi"), "<mark>$1</mark>"); });
    return out;
  };

  // Show a window of the body text around the first hit when the summary doesn't contain it.
  const snippet = (doc, terms) => {
    const hits = terms.map((t) => doc._text.indexOf(t)).filter((i) => i >= 0);
    if (!hits.length || terms.some((t) => doc._summary.includes(t))) return doc.summary;
    const at = Math.min(...hits);
    const start = Math.max(0, at - 80);
    return (start > 0 ? "…" : "") + doc.text.slice(start, start + 220).trim() + "…";
  };

  const search = (q) => {
    const terms = fold(q).split(/\s+/).filter(Boolean);
    if (!terms.length) return [];
    const scored = [];
    for (const d of index) {
      let score = 0;
      let all = true;
      for (const t of terms) {
        const s = (d._title.includes(t) ? 10 : 0) + (d._tags.includes(t) ? 6 : 0) + (d._summary.includes(t) ? 3 : 0) + (d._text.includes(t) ? 1 : 0);
        if (!s) { all = false; break; }
        score += s;
      }
      if (all) scored.push([score, d]);
    }
    return scored.sort((a, b) => b[0] - a[0] || String(b[1].date).localeCompare(String(a[1].date))).map(([, d]) => ({ d, terms }));
  };

  const render = (q) => {
    if (!index) return;
    const hits = search(q);
    if (!q.trim()) {
      status.textContent = `${index.length} documents indexed. Start typing.`;
      results.innerHTML = "";
      return;
    }
    status.textContent = hits.length ? `${hits.length} contact${hits.length === 1 ? "" : "s"} on sensors` : `No contacts for “${q}”. Try fewer or shorter words.`;
    results.innerHTML = hits.slice(0, 50).map(({ d, terms }) => `
      <article class="log-entry">
        <div class="log-entry__stamp">${d.date ? `<time>${esc(d.date.replaceAll("-", "."))}</time>` : ""}<span class="log-entry__burn">${d.kind === "post" ? "log entry" : "page"}</span></div>
        <div class="log-entry__body">
          <h3 class="log-entry__title"><a href="${esc(d.url)}">${highlight(d.title, terms)}</a></h3>
          <p class="log-entry__summary">${highlight(snippet(d, terms), terms)}</p>
        </div>
      </article>`).join("");
  };

  let timer;
  input.addEventListener("input", () => {
    clearTimeout(timer);
    timer = setTimeout(() => {
      const url = new URL(location.href);
      input.value ? url.searchParams.set("q", input.value) : url.searchParams.delete("q");
      history.replaceState(null, "", url);
      render(input.value);
    }, 120);
  });

  const initial = new URLSearchParams(location.search).get("q");
  if (initial) input.value = initial;
  load.then(() => render(input.value));
})();
