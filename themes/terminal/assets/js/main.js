// Terminal theme - interactive terminal enhancements
(() => {
  "use strict";

  const $ = (sel, root = document) => root.querySelector(sel);
  const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));

  // ── UTC Terminal Clock ──
  const clock = $("[data-term-clock]");
  if (clock) {
    const updateTime = () => {
      const now = new Date();
      clock.textContent = now.toISOString().slice(11, 19);
    };
    updateTime();
    setInterval(updateTime, 1000);
  }

  // ── Code block copy buttons ──
  $$(".code-block").forEach((block) => {
    const head = $(".code-head", block);
    const code = $("pre", block);
    if (!head || !code || !navigator.clipboard) return;
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "term-code-copy";
    btn.textContent = "[COPY]";
    btn.addEventListener("click", async () => {
      try {
        await navigator.clipboard.writeText(code.innerText.replace(/\n$/, ""));
        btn.textContent = "[COPIED]";
      } catch {
        btn.textContent = "[FAILED]";
      }
      setTimeout(() => { btn.textContent = "[COPY]"; }, 2000);
    });
    head.appendChild(btn);
  });

  // ── Highlight active TOC section ──
  const tocLinks = $$(".term-toc a");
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

  // ── Keyboard shortcut: "/" to focus search ──
  const searchLink = $$(".terminal-nav a").find((a) => /\/search\/?$/.test(a.pathname));
  addEventListener("keydown", (e) => {
    const typing = /^(INPUT|TEXTAREA|SELECT)$/.test(document.activeElement?.tagName) || document.activeElement?.isContentEditable;
    if (e.key === "/" && !typing && !e.metaKey && !e.ctrlKey && !e.altKey) {
      const field = $("#q");
      e.preventDefault();
      if (field) field.focus();
      else if (searchLink) location.href = searchLink.href;
    }
  });
})();
