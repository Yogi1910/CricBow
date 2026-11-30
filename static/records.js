document.addEventListener("DOMContentLoaded", () => {
  const root = document.querySelector("[data-records]");
  if (!root) return;

  const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  /* ---------- Hero stage ---------- */
  const stage = root.querySelector("[data-rb-stage]");
  if (stage) {
    const slides = Array.from(stage.querySelectorAll("[data-slide]"));
    const dots = Array.from(stage.querySelectorAll("[data-dot]"));
    let current = 0;
    let timer = null;

    const syncAccent = (slide) => {
      const accent = slide?.dataset.accent;
      if (accent) stage.dataset.accent = accent;
    };

    const countUp = (slide) => {
      const num = slide.querySelector("[data-raw]");
      if (!num) return;
      const raw = num.dataset.raw;
      if (reduced || !/^\d+$/.test(raw)) return;
      const target = parseInt(raw, 10);
      const start = performance.now();
      const duration = 900;
      const tick = (now) => {
        const p = Math.min(1, (now - start) / duration);
        const eased = 1 - Math.pow(1 - p, 3);
        num.textContent = Math.round(target * eased).toLocaleString("en-US");
        if (p < 1) requestAnimationFrame(tick);
      };
      requestAnimationFrame(tick);
    };

    const show = (index) => {
      current = (index + slides.length) % slides.length;
      slides.forEach((slide, i) => {
        const on = i === current;
        slide.classList.toggle("is-on", on);
        slide.setAttribute("aria-hidden", on ? "false" : "true");
        slide.tabIndex = on ? 0 : -1;
      });
      dots.forEach((dot, i) => {
        dot.classList.remove("is-on");
        if (i === current) {
          void dot.offsetWidth;
          dot.classList.add("is-on");
        }
      });
      syncAccent(slides[current]);
      countUp(slides[current]);
    };

    const stop = () => {
      clearInterval(timer);
      timer = null;
    };
    const play = () => {
      if (reduced || timer) return;
      timer = setInterval(() => show(current + 1), 4600);
    };

    dots.forEach((dot, i) =>
      dot.addEventListener("click", () => {
        show(i);
        stop();
        play();
      })
    );

    if (reduced) stage.classList.add("is-static");
    stage.addEventListener("mouseenter", () => {
      stage.classList.add("is-paused");
      stop();
    });
    stage.addEventListener("mouseleave", () => {
      stage.classList.remove("is-paused");
      show(current);
      play();
    });
    stage.addEventListener("focusin", stop);
    stage.addEventListener("focusout", play);

    show(0);
    play();
  }

  /* ---------- Show all ---------- */
  root.querySelectorAll("[data-more]").forEach((button) => {
    const board = button.closest("[data-board]");
    const label = button.querySelector("[data-more-label]");
    const total = board.querySelectorAll("[data-row]").length;
    button.addEventListener("click", () => {
      const open = board.classList.toggle("is-open");
      button.setAttribute("aria-expanded", open ? "true" : "false");
      label.textContent = open ? "Show top 10" : `Show all ${total}`;
      if (!open) board.scrollIntoView({ block: "nearest" });
    });
  });

  /* ---------- Search ---------- */
  const input = root.querySelector("[data-rb-search]");
  const empty = root.querySelector("[data-rb-empty]");
  const groups = Array.from(root.querySelectorAll("[data-group]"));

  const runSearch = () => {
    const q = input.value.trim().toLowerCase();
    root.classList.toggle("is-searching", q.length > 0);
    let any = false;

    groups.forEach((group) => {
      let groupHits = 0;
      group.querySelectorAll("[data-board]").forEach((board) => {
        let hits = 0;
        board.querySelectorAll("[data-row]").forEach((row) => {
          const match =
            !q ||
            row.dataset.text.includes(q) ||
            board.id.replace(/-/g, " ").includes(q) ||
            board.querySelector("h3").textContent.toLowerCase().includes(q);
          row.classList.toggle("is-miss", !match);
          if (match) hits += 1;
        });
        board.classList.toggle("is-miss", hits === 0);
        groupHits += hits ? 1 : 0;
      });
      group.classList.toggle("is-miss", groupHits === 0);
      if (groupHits) any = true;
    });

    empty.hidden = any || !q;
  };

  if (input) {
    input.addEventListener("input", runSearch);
    input.addEventListener("keydown", (event) => {
      if (event.key === "Escape") {
        input.value = "";
        runSearch();
      }
    });

    document.addEventListener("keydown", (event) => {
      if (event.key !== "/" || event.metaKey || event.ctrlKey || event.altKey) return;
      const tag = (event.target && event.target.tagName) || "";
      if (tag === "INPUT" || tag === "TEXTAREA" || event.target?.isContentEditable) return;
      event.preventDefault();
      input.focus();
      input.select();
    });
  }

  /* ---------- Scroll spy ---------- */
  const links = new Map();
  root.querySelectorAll("[data-spy]").forEach((link) => links.set(link.dataset.spy, link));
  const targets = Array.from(root.querySelectorAll("[data-group], [data-board]"));
  let ticking = false;

  const spy = () => {
    ticking = false;
    const line = 160;
    let activeBoard = null;
    let activeGroup = null;

    targets.forEach((el) => {
      if (el.offsetParent === null) return;
      if (el.getBoundingClientRect().top <= line) {
        if (el.hasAttribute("data-group")) activeGroup = el;
        else activeBoard = el;
      }
    });

    links.forEach((link) => link.classList.remove("is-active"));
    if (activeGroup) links.get(activeGroup.id)?.classList.add("is-active");
    if (activeBoard && activeGroup && activeGroup.contains(activeBoard)) {
      links.get(activeBoard.id)?.classList.add("is-active");
    }
  };

  window.addEventListener(
    "scroll",
    () => {
      if (!ticking) {
        ticking = true;
        requestAnimationFrame(spy);
      }
    },
    { passive: true }
  );
  spy();

  /* ---------- Reveal + data bars ---------- */
  const revealEls = Array.from(root.querySelectorAll("[data-reveal]"));
  const barRows = Array.from(root.querySelectorAll(".rb-row[style*='--w']"));

  if (reduced) {
    revealEls.forEach((el) => el.classList.add("is-in"));
    barRows.forEach((el) => el.classList.add("is-bar-on"));
  } else if ("IntersectionObserver" in window) {
    root.classList.add("is-ready");
    const revealIo = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (!entry.isIntersecting) return;
          entry.target.classList.add("is-in");
          revealIo.unobserve(entry.target);
        });
      },
      { rootMargin: "0px 0px -8% 0px", threshold: 0.08 }
    );
    revealEls.forEach((el) => revealIo.observe(el));

    const barIo = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (!entry.isIntersecting) return;
          entry.target.classList.add("is-bar-on");
          barIo.unobserve(entry.target);
        });
      },
      { rootMargin: "0px 0px -5% 0px", threshold: 0.2 }
    );
    barRows.forEach((el) => barIo.observe(el));
  } else {
    revealEls.forEach((el) => el.classList.add("is-in"));
    barRows.forEach((el) => el.classList.add("is-bar-on"));
  }
});
