// Expanse theme — small, dependency-free enhancements. The site works without any of this.
(() => {
  "use strict";

  const $ = (sel, root = document) => root.querySelector(sel);
  const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));
  const reducedMotion = matchMedia("(prefers-reduced-motion: reduce)").matches;

  // ── Ship time + stardate (TNG-era formula; negative because we're early) ──
  const shipTime = $("[data-shiptime]");
  const stardateEl = $("[data-stardate]");
  const stardate = (d) => {
    const y = d.getUTCFullYear();
    const start = Date.UTC(y, 0, 1);
    const leap = (y % 4 === 0 && y % 100 !== 0) || y % 400 === 0;
    return 1000 * (y - 2323) + (1000 * (d - start)) / ((leap ? 366 : 365) * 864e5);
  };
  const tick = () => {
    const now = new Date();
    if (shipTime) shipTime.textContent = now.toISOString().slice(11, 19);
    if (stardateEl) stardateEl.textContent = stardate(now).toFixed(2);
  };
  tick();
  setInterval(tick, 1000);

  // ── Toast ──
  const toastEl = $(".toast");
  let toastTimer;
  const toast = (msg, ms = 3200) => {
    if (!toastEl) return;
    toastEl.textContent = msg;
    toastEl.hidden = false;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => (toastEl.hidden = true), ms);
  };

  // ── Copy buttons on code blocks ──
  $$(".code-block").forEach((block) => {
    const head = $(".code-head", block);
    const code = $("pre", block);
    if (!head || !code || !navigator.clipboard) return;
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "code-copy";
    btn.textContent = "Copy";
    btn.addEventListener("click", async () => {
      try {
        await navigator.clipboard.writeText(code.innerText.replace(/\n$/, ""));
        btn.textContent = "Copied";
        btn.dataset.state = "done";
      } catch {
        btn.textContent = "Copy failed";
      }
      setTimeout(() => { btn.textContent = "Copy"; delete btn.dataset.state; }, 1800);
    });
    head.appendChild(btn);
  });

  // ── Reading progress: the drive plume burns across the top as you read ──
  const plume = $("[data-plume]");
  const prose = $(".prose");
  if (plume && prose) {
    let queued = false;
    const update = () => {
      queued = false;
      // 0 at the top of the page, 1 once the end of the article is on screen.
      const end = prose.getBoundingClientRect().bottom + scrollY - innerHeight;
      const p = end > 0 ? Math.min(1, Math.max(0, scrollY / end)) : 1;
      plume.style.setProperty("--p", p.toFixed(4));
      plume.style.setProperty("--lit", p > 0.005 && p < 0.999 ? "1" : "0");
    };
    addEventListener("scroll", () => { if (!queued) { queued = true; requestAnimationFrame(update); } }, { passive: true });
    addEventListener("resize", update);
    update();
  }

  // ── Highlight the current section in the table of contents ──
  const tocLinks = $$(".toc a");
  if (tocLinks.length && "IntersectionObserver" in window) {
    const byId = new Map(tocLinks.map((a) => [decodeURIComponent(a.hash.slice(1)), a]));
    const headings = [...byId.keys()].map((id) => document.getElementById(id)).filter(Boolean);
    const visible = new Set();
    const io = new IntersectionObserver((entries) => {
      entries.forEach((e) => (e.isIntersecting ? visible.add(e.target) : visible.delete(e.target)));
      const current = headings.find((h) => visible.has(h));
      if (!current) return;
      tocLinks.forEach((a) => a.removeAttribute("aria-current"));
      byId.get(current.id)?.setAttribute("aria-current", "true");
    }, { rootMargin: "0px 0px -70% 0px" });
    headings.forEach((h) => io.observe(h));
  }

  // ── Keyboard: "/" jumps to search ──
  const searchLink = $$(".nav a").find((a) => /\/search\/?$/.test(a.pathname));
  addEventListener("keydown", (e) => {
    const typing = /^(INPUT|TEXTAREA|SELECT)$/.test(document.activeElement?.tagName) || document.activeElement?.isContentEditable;
    if (e.key === "/" && !typing && !e.metaKey && !e.ctrlKey && !e.altKey) {
      const field = $("#q");
      e.preventDefault();
      if (field) field.focus();
      else if (searchLink) location.href = searchLink.href;
    }
  });

  // ── ↑ ↑ ↓ ↓ ← → ← → B A: red alert. Escape stands down. ──
  const konami = ["ArrowUp", "ArrowUp", "ArrowDown", "ArrowDown", "ArrowLeft", "ArrowRight", "ArrowLeft", "ArrowRight", "b", "a"];
  const alertLabel = $("[data-alert-label]");
  const normalLabel = alertLabel?.textContent;
  let pos = 0;
  const setRedAlert = (on) => {
    document.body.classList.toggle("red-alert", on);
    if (alertLabel) alertLabel.textContent = on ? "Red alert — all hands to battle stations" : normalLabel;
    toast(on ? "Red alert! Shields up. (Esc to stand down)" : "Standing down from red alert.");
  };
  addEventListener("keydown", (e) => {
    if (e.key === "Escape" && document.body.classList.contains("red-alert")) return setRedAlert(false);
    const key = e.key.length === 1 ? e.key.toLowerCase() : e.key;
    pos = key === konami[pos] ? pos + 1 : key === konami[0] ? 1 : 0;
    if (pos === konami.length) {
      pos = 0;
      setRedAlert(!document.body.classList.contains("red-alert"));
    }
  });

  // ── For the folks who open devtools first ──
  if (!reducedMotion) {
    console.log(
      "%c◉ INCOMING TRANSMISSION%c\nOye, kopeng! Reading the source? Respect.\nThis site is built with Rocinante, a little Python static site generator.\nTry the Konami code. Remember the Cant.",
      "color:#ff7b3a;font:600 14px monospace;letter-spacing:.1em", "color:#a3abca;font:12px monospace"
    );
  }
})();
