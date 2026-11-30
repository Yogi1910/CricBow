document.addEventListener("DOMContentLoaded", () => {
  const root = document.querySelector("[data-fx]");
  if (!root) return;

  const fixture = {
    a: root.dataset.a,
    b: root.dataset.b,
    v: root.dataset.venue,
    auto: root.dataset.venueAuto === "1",
  };

  const fixtureParams = (overrides = {}) => {
    const next = { ...fixture, ...overrides };
    const params = new URLSearchParams({ a: next.a, b: next.b });
    if (!next.auto) params.set("v", next.v);
    return params;
  };

  /* ---------- Fixture picker: navigate on every change ---------- */
  const pick = root.querySelector("[data-fx-pick]");
  if (pick) {
    pick.querySelectorAll(".fx-chips").forEach((row) => {
      const chip = row.querySelector("input:checked")?.closest(".fx-chip");
      if (chip && row.scrollWidth > row.clientWidth) {
        const offset = chip.getBoundingClientRect().left - row.getBoundingClientRect().left;
        row.scrollLeft += offset - (row.clientWidth - chip.offsetWidth) / 2;
      }
    });
    pick.addEventListener("change", (event) => {
      const el = event.target;
      if (el.name === "a" || el.name === "b") {
        const params = fixtureParams({ [el.name]: el.value });
        pick.classList.add("is-loading");
        window.location.assign(`${pick.action}?${params}`);
      } else if (el.matches("[data-fx-venue]")) {
        pick.classList.add("is-loading");
        window.location.assign(`${pick.action}?${fixtureParams({ v: el.value, auto: false })}`);
      }
    });
  }

  /* ---------- Discipline tabs ---------- */
  const tabs = Array.from(root.querySelectorAll("[data-fx-tab]"));
  const panels = Array.from(root.querySelectorAll("[data-fx-panel]"));
  const showTab = (name) => {
    tabs.forEach((tab) => tab.setAttribute("aria-selected", String(tab.dataset.fxTab === name)));
    panels.forEach((panel) => { panel.hidden = panel.dataset.fxPanel !== name; });
  };
  tabs.forEach((tab) => tab.addEventListener("click", () => showTab(tab.dataset.fxTab)));
  if (tabs.length) showTab("bat");

  /* ---------- Show all rows in a squad ---------- */
  root.querySelectorAll("[data-fx-more]").forEach((btn) => {
    const squad = btn.closest("[data-fx-squad]");
    const label = btn.textContent;
    btn.addEventListener("click", () => {
      const open = squad.classList.toggle("is-open");
      btn.setAttribute("aria-expanded", String(open));
      btn.textContent = open ? "Show top 8" : label;
    });
  });

  /* ---------- Matchup lab (fragment fetch, URL kept shareable) ---------- */
  root.querySelectorAll("[data-fx-lab]").forEach((form) => {
    const out = form.closest(".fx-lab").querySelector("[data-fx-out]");
    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      const data = new URLSearchParams(new FormData(form));
      data.set("kind", form.dataset.fxLab);
      out.classList.add("is-loading");
      try {
        const res = await fetch(`/fantasy/matchup?${data}`, { headers: { Accept: "text/html" } });
        if (!res.ok) throw new Error(res.status);
        out.innerHTML = await res.text();
        data.delete("kind");
        // Keep the sibling form's hidden copies in sync so either form shares the full state.
        root.querySelectorAll("[data-fx-lab]").forEach((other) => {
          if (other === form) return;
          ["bat", "bowl", "vbat", "vteam"].forEach((key) => {
            const hidden = other.querySelector(`input[type=hidden][name=${key}]`);
            if (hidden && data.has(key)) hidden.value = data.get(key);
          });
        });
        history.replaceState(null, "", `${location.pathname}?${data}#matchups`);
      } catch (err) {
        out.innerHTML = '<p class="fx-empty">Couldn\'t load that matchup. Try again.</p>';
      } finally {
        out.classList.remove("is-loading");
      }
    });
  });

  root.querySelectorAll("[data-fx-quick]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const form = root.querySelector('[data-fx-lab="duel"]');
      form.elements.bat.value = btn.dataset.bat;
      form.elements.bowl.value = btn.dataset.bowl;
      form.requestSubmit();
    });
  });

  /* ---------- My XI tray ---------- */
  const tray = root.querySelector("[data-xi]");
  if (!tray) return;

  const MAX = 11;
  const MAX_SIDE = 7;
  const key = `cricbow:xi:${fixture.a}-${fixture.b}`;
  const shortOf = { [fixture.a]: root.dataset.aShort, [fixture.b]: root.dataset.bShort };

  const load = () => {
    try {
      const saved = JSON.parse(localStorage.getItem(key) || "[]");
      return Array.isArray(saved) ? saved.filter((p) => p && p.name && shortOf[p.team]) : [];
    } catch {
      return [];
    }
  };
  let xi = load();
  const save = () => {
    try { localStorage.setItem(key, JSON.stringify(xi)); } catch { /* private mode */ }
  };

  const list = tray.querySelector("[data-xi-list]");
  const empty = tray.querySelector("[data-xi-empty]");
  const panel = tray.querySelector("[data-xi-panel]");
  const toggle = tray.querySelector("[data-xi-toggle]");
  const msg = tray.querySelector("[data-xi-msg]");
  let msgTimer = null;

  const say = (text) => {
    msg.textContent = text;
    clearTimeout(msgTimer);
    msgTimer = setTimeout(() => { msg.textContent = ""; }, 2600);
  };

  const render = () => {
    const countA = xi.filter((p) => p.team === fixture.a).length;
    tray.querySelector("[data-xi-count]").textContent = xi.length;
    tray.querySelector("[data-xi-a]").textContent = countA;
    tray.querySelector("[data-xi-b]").textContent = xi.length - countA;
    tray.classList.toggle("is-full", xi.length === MAX);
    empty.hidden = xi.length > 0;

    list.replaceChildren(...xi.map((p) => {
      const li = document.createElement("li");
      li.className = `fx-xi__item is-${p.team === fixture.a ? "a" : "b"}`;
      li.innerHTML = `
        <span class="fx-xi__name"></span>
        <span class="fx-xi__meta"></span>
        <span class="fx-xi__caps">
          <button type="button" data-cap="C" aria-pressed="${p.cap === "C"}" title="Captain">C</button>
          <button type="button" data-cap="VC" aria-pressed="${p.cap === "VC"}" title="Vice-captain">VC</button>
        </span>
        <button type="button" class="fx-xi__drop" data-drop aria-label="Remove">×</button>`;
      li.querySelector(".fx-xi__name").textContent = p.name;
      li.querySelector(".fx-xi__meta").textContent = `${shortOf[p.team]} · ${p.role === "bat" ? "bat" : "bowl"}`;
      li.dataset.name = p.name;
      return li;
    }));

    const picked = new Set(xi.map((p) => p.name));
    root.querySelectorAll("[data-xi-add]").forEach((btn) => {
      const on = picked.has(btn.dataset.name);
      btn.setAttribute("aria-pressed", String(on));
      btn.textContent = on ? "✓" : "+";
      btn.setAttribute("aria-label", `${on ? "Remove" : "Add"} ${btn.dataset.name} ${on ? "from" : "to"} My XI`);
    });
  };

  root.addEventListener("click", (event) => {
    const add = event.target.closest("[data-xi-add]");
    if (!add) return;
    const { name, team, role } = add.dataset;
    const idx = xi.findIndex((p) => p.name === name);
    if (idx >= 0) {
      xi.splice(idx, 1);
      say(`${name} removed`);
    } else if (xi.length >= MAX) {
      say("XI is full — remove someone first");
      return;
    } else if (xi.filter((p) => p.team === team).length >= MAX_SIDE) {
      say(`Max ${MAX_SIDE} from ${shortOf[team]}`);
      return;
    } else {
      xi.push({ name, team, role, cap: null });
      say(`${name} added · ${xi.length}/${MAX}`);
    }
    save();
    render();
  });

  list.addEventListener("click", (event) => {
    const item = event.target.closest(".fx-xi__item");
    if (!item) return;
    const player = xi.find((p) => p.name === item.dataset.name);
    if (!player) return;
    const cap = event.target.closest("[data-cap]");
    if (cap) {
      const role = cap.dataset.cap;
      const turningOff = player.cap === role;
      xi.forEach((p) => { if (p.cap === role) p.cap = null; });
      player.cap = turningOff ? null : role;
    } else if (event.target.closest("[data-drop]")) {
      xi = xi.filter((p) => p !== player);
    } else {
      return;
    }
    save();
    render();
  });

  toggle.addEventListener("click", () => {
    const open = panel.hidden;
    panel.hidden = !open;
    toggle.setAttribute("aria-expanded", String(open));
    tray.classList.toggle("is-open", open);
  });

  tray.querySelector("[data-xi-clear]").addEventListener("click", () => {
    xi = [];
    save();
    render();
    say("XI cleared");
  });

  tray.querySelector("[data-xi-copy]").addEventListener("click", async () => {
    if (!xi.length) {
      say("Add players first");
      return;
    }
    const lines = xi.map((p, i) => `${i + 1}. ${p.name} (${shortOf[p.team]})${p.cap ? ` [${p.cap}]` : ""}`);
    const text = [`My XI — ${root.dataset.fixtureLabel}`, ...lines, "", "Built on CricBow"].join("\n");
    try {
      await navigator.clipboard.writeText(text);
      say("Copied to clipboard");
    } catch {
      const area = document.createElement("textarea");
      area.value = text;
      document.body.append(area);
      area.select();
      document.execCommand("copy");
      area.remove();
      say("Copied");
    }
  });

  tray.hidden = false;
  render();
});
