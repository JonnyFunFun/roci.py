// Paper theme - minimal, dependency-free interactive enhancements
(() => {
  "use strict";

  const $ = (sel, root = document) => root.querySelector(sel);
  const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));

  // ── Code block copy buttons ──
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
        btn.textContent = "Failed";
      }
      setTimeout(() => { btn.textContent = "Copy"; delete btn.dataset.state; }, 2000);
    });
    head.appendChild(btn);
  });

  // ── Highlight active TOC section ──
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

  // ── Keyboard shortcut: "/" to focus search ──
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
})();
