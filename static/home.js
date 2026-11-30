document.addEventListener("DOMContentLoaded", () => {
  const root = document.querySelector("[data-home]");
  if (!root) return;

  const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const finePointer = window.matchMedia("(hover: hover) and (pointer: fine)").matches;

  /* ---------- Reveal on scroll (content stays visible if JS never runs) ---------- */
  const revealEls = Array.from(root.querySelectorAll("[data-reveal]"));
  if (reduced || !("IntersectionObserver" in window)) {
    revealEls.forEach((el) => el.classList.add("is-in"));
  } else {
    root.classList.add("is-ready");
    const io = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (!entry.isIntersecting) return;
          entry.target.classList.add("is-in");
          io.unobserve(entry.target);
        });
      },
      { rootMargin: "0px 0px -8% 0px", threshold: 0.08 }
    );
    revealEls.forEach((el, i) => {
      // Stagger siblings inside a grid slightly
      if (el.classList.contains("hm-tile")) el.style.transitionDelay = `${(i % 3) * 70}ms`;
      io.observe(el);
    });
  }

  /* ---------- Count-up numbers ---------- */
  const countEls = Array.from(root.querySelectorAll("[data-count]"));
  const runCount = (el) => {
    const raw = el.dataset.count;
    if (!/^\d+$/.test(raw)) return;
    const target = parseInt(raw, 10);
    const duration = 1100;
    const start = performance.now();
    const tick = (now) => {
      const p = Math.min(1, (now - start) / duration);
      const eased = 1 - Math.pow(1 - p, 4);
      el.textContent = Math.round(target * eased).toLocaleString("en-US");
      if (p < 1) requestAnimationFrame(tick);
    };
    requestAnimationFrame(tick);
  };

  if (!reduced && "IntersectionObserver" in window) {
    const countIo = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (!entry.isIntersecting) return;
          runCount(entry.target);
          countIo.unobserve(entry.target);
        });
      },
      { threshold: 0.4 }
    );
    countEls.forEach((el) => {
      if (/^\d+$/.test(el.dataset.count)) el.textContent = "0";
      countIo.observe(el);
    });
  }

  /* ---------- Cursor spotlight on desk tiles ---------- */
  if (finePointer && !reduced) {
    root.querySelectorAll("[data-spot]").forEach((tile) => {
      tile.addEventListener("pointermove", (event) => {
        const rect = tile.getBoundingClientRect();
        tile.style.setProperty("--mx", `${event.clientX - rect.left}px`);
        tile.style.setProperty("--my", `${event.clientY - rect.top}px`);
      });
    });
  }

  /* ---------- Player search with suggestions ---------- */
  const form = root.querySelector("[data-hm-search]");
  const input = root.querySelector("[data-hm-input]");
  const list = root.querySelector("[data-hm-suggest]");

  if (form && input && list) {
    let items = [];
    let active = -1;
    let timer = null;
    let seq = 0;

    const close = () => {
      list.hidden = true;
      list.textContent = "";
      items = [];
      active = -1;
      input.setAttribute("aria-expanded", "false");
      input.removeAttribute("aria-activedescendant");
    };

    const setActive = (index) => {
      items.forEach((li, i) => li.setAttribute("aria-selected", i === index ? "true" : "false"));
      active = index;
      if (index >= 0) input.setAttribute("aria-activedescendant", items[index].id);
      else input.removeAttribute("aria-activedescendant");
    };

    const choose = (name) => {
      input.value = name;
      close();
      form.submit();
    };

    const render = (names, query) => {
      list.textContent = "";
      items = names.map((name, i) => {
        const li = document.createElement("li");
        li.id = `hm-opt-${i}`;
        li.setAttribute("role", "option");
        li.setAttribute("aria-selected", "false");
        const at = name.toLowerCase().indexOf(query.toLowerCase());
        if (at >= 0) {
          li.append(name.slice(0, at));
          const mark = document.createElement("mark");
          mark.textContent = name.slice(at, at + query.length);
          li.append(mark, name.slice(at + query.length));
        } else {
          li.textContent = name;
        }
        li.addEventListener("mousedown", (event) => {
          event.preventDefault();
          choose(name);
        });
        list.append(li);
        return li;
      });
      active = -1;
      list.hidden = items.length === 0;
      input.setAttribute("aria-expanded", items.length ? "true" : "false");
    };

    const fetchSuggestions = (query) => {
      const mine = ++seq;
      fetch(`/get_suggestions?input_text=${encodeURIComponent(query)}`)
        .then((res) => (res.ok ? res.json() : { suggestions: [] }))
        .then((data) => {
          if (mine !== seq) return;
          const q = query.toLowerCase();
          const startsWord = (name) =>
            name.toLowerCase().split(/[\s.-]+/).some((word) => word.startsWith(q));
          const ranked = (data.suggestions || []).slice().sort((a, b) => {
            const wa = startsWord(a) ? 0 : 1;
            const wb = startsWord(b) ? 0 : 1;
            return wa - wb || a.length - b.length || a.localeCompare(b);
          });
          render(ranked.slice(0, 6), query);
        })
        .catch(() => close());
    };

    input.addEventListener("input", () => {
      const query = input.value.trim();
      clearTimeout(timer);
      if (query.length < 2) {
        seq += 1;
        close();
        return;
      }
      timer = setTimeout(() => fetchSuggestions(query), 140);
    });

    input.addEventListener("keydown", (event) => {
      if (event.key === "ArrowDown" && items.length) {
        event.preventDefault();
        setActive((active + 1) % items.length);
      } else if (event.key === "ArrowUp" && items.length) {
        event.preventDefault();
        setActive((active - 1 + items.length) % items.length);
      } else if (event.key === "Enter" && active >= 0) {
        event.preventDefault();
        choose(items[active].textContent);
      } else if (event.key === "Escape") {
        close();
      }
    });

    input.addEventListener("blur", () => setTimeout(close, 80));

    document.addEventListener("keydown", (event) => {
      if (event.key !== "/" || event.metaKey || event.ctrlKey || event.altKey) return;
      const tag = (event.target && event.target.tagName) || "";
      if (tag === "INPUT" || tag === "TEXTAREA" || event.target?.isContentEditable) return;
      event.preventDefault();
      input.focus();
      input.select();
    });
  }
});
