(function () {
  "use strict";

  const toastEl = document.getElementById("toast");
  let toastTimer = null;

  function showToast(msg) {
    toastEl.textContent = msg;
    toastEl.classList.add("show");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => toastEl.classList.remove("show"), 2000);
  }

  async function copyText(text, btn) {
    try {
      await navigator.clipboard.writeText(text);
    } catch {
      const ta = document.createElement("textarea");
      ta.value = text;
      ta.style.position = "fixed";
      ta.style.opacity = "0";
      document.body.appendChild(ta);
      ta.select();
      document.execCommand("copy");
      document.body.removeChild(ta);
    }
    showToast("已复制到剪贴板");
    if (btn) {
      const prev = btn.textContent;
      btn.classList.add("copied");
      btn.textContent = "已复制 ✓";
      setTimeout(() => {
        btn.classList.remove("copied");
        btn.textContent = prev;
      }, 1500);
    }
  }

  // Copy buttons inside obsidian terminal cards
  document.querySelectorAll(".code-copy-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      const card = btn.closest(".terminal-card");
      const body = card ? card.querySelector(".terminal-body") : null;
      if (body) copyText(body.textContent.trim(), btn);
    });
  });

  // Live chapter & FAQ search + hot tags
  const searchInput = document.getElementById("guide-search");
  const searchStat = document.getElementById("guide-search-stat");
  const chapters = Array.from(document.querySelectorAll(".guide-chapter"));
  const tocLinks = Array.from(document.querySelectorAll("#toc-list a"));

  function runSearch(query) {
    const q = query.trim().toLowerCase();
    let visible = 0;

    chapters.forEach((ch) => {
      const match = !q || ch.textContent.toLowerCase().includes(q);
      ch.classList.toggle("is-hidden", !match);
      if (match) visible += 1;
      if (q && ch.id === "ch-faq") {
        ch.querySelectorAll(".faq-item").forEach((item) => {
          if (item.textContent.toLowerCase().includes(q)) item.open = true;
        });
      }
    });

    tocLinks.forEach((link) => {
      const targetId = link.getAttribute("href").slice(1);
      const ch = document.getElementById(targetId);
      link.parentElement.style.display = ch && ch.classList.contains("is-hidden") ? "none" : "";
    });

    searchStat.textContent = `${visible} / ${chapters.length} 章`;
  }

  if (searchInput) {
    searchInput.addEventListener("input", () => runSearch(searchInput.value));
  }

  document.querySelectorAll("[data-hot]").forEach((tag) => {
    tag.addEventListener("click", () => {
      if (!searchInput) return;
      const val = tag.dataset.hot;
      searchInput.value = searchInput.value === val ? "" : val;
      runSearch(searchInput.value);
    });
  });

  // Scrollspy for TOC
  if ("IntersectionObserver" in window && chapters.length) {
    const observer = new IntersectionObserver(
      (entries) => {
        const visibleEntry = entries
          .filter((e) => e.isIntersecting)
          .sort((a, b) => a.boundingClientRect.top - b.boundingClientRect.top)[0];
        if (!visibleEntry) return;
        const id = visibleEntry.target.id;
        tocLinks.forEach((a) => {
          a.classList.toggle("active", a.getAttribute("href") === `#${id}`);
        });
      },
      { rootMargin: "-90px 0px -65% 0px", threshold: 0.01 }
    );
    chapters.forEach((ch) => observer.observe(ch));
  }
})();
