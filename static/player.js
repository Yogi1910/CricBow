document.addEventListener("DOMContentLoaded", () => {
  const input = document.getElementById("playerSearch");
  const suggestions = document.getElementById("suggestions");

  if (input && suggestions) {
    const renderSuggestions = (items) => {
      suggestions.innerHTML = "";
      items.forEach((name) => {
        const el = document.createElement("div");
        el.className = "suggestion";
        el.textContent = name;
        el.addEventListener("click", () => {
          input.value = name;
          suggestions.innerHTML = "";
          input.form.submit();
        });
        suggestions.appendChild(el);
      });
    };

    input.addEventListener("input", () => {
      const q = input.value.trim();
      if (q.length < 2) {
        suggestions.innerHTML = "";
        return;
      }
      fetch(`/get_suggestions?input_text=${encodeURIComponent(q)}`)
        .then((r) => r.json())
        .then((data) => renderSuggestions(data.suggestions || []))
        .catch(() => {});
    });
  }

  const page = document.querySelector(".player-page");
  if (!page) return;
  const playerName = page.dataset.playerName;
  if (!playerName) return;

  const markEmpty = (figure) => {
    figure.classList.remove("is-loading");
    figure.classList.add("is-empty");
    const mount = figure.querySelector("[data-plotly-mount]");
    if (mount) {
      mount.textContent = "Chart not built yet";
      mount.removeAttribute("data-plotly-mount");
      mount.classList.add("player-chart__skeleton");
      return;
    }
    const sk = figure.querySelector(".player-chart__skeleton");
    if (sk) sk.textContent = "Chart not built yet";
  };

  const loadPlotly = (() => {
    let pendingPlotly = null;
    return () => {
      if (window.Plotly) return Promise.resolve(window.Plotly);
      if (pendingPlotly) return pendingPlotly;
      pendingPlotly = new Promise((resolve, reject) => {
        const s = document.createElement("script");
        s.src = "https://cdn.plot.ly/plotly-2.35.2.min.js";
        s.async = true;
        s.onload = () => resolve(window.Plotly);
        s.onerror = () => reject(new Error("plotly_load_failed"));
        document.head.appendChild(s);
      });
      return pendingPlotly;
    };
  })();

  const mountInteractive = (figure) => {
    const key = figure.dataset.chartKey;
    const mount = figure.querySelector("[data-plotly-mount]");
    if (!mount || !key) {
      markEmpty(figure);
      return;
    }

    Promise.all([
      loadPlotly(),
      fetch(
        `/player/chart-data?name=${encodeURIComponent(playerName)}&key=${encodeURIComponent(key)}`
      ).then((r) => r.json()),
    ])
      .then(([Plotly, data]) => {
        if (!data.ok || !data.figure) {
          markEmpty(figure);
          return;
        }
        const config = {
          displayModeBar: false,
          responsive: true,
          staticPlot: false,
        };
        return Plotly.newPlot(mount, data.figure.data, data.figure.layout, config).then(() => {
          figure.classList.remove("is-loading");
          figure.dataset.chartReady = "1";
        });
      })
      .catch(() => markEmpty(figure));
  };

  document
    .querySelectorAll('.player-chart[data-interactive="1"]')
    .forEach(mountInteractive);

  const pending = Array.from(
    document.querySelectorAll('.player-chart[data-chart-ready="0"]:not([data-interactive])')
  );
  if (!pending.length) return;

  const MAX_PARALLEL = 2;
  let active = 0;
  const queue = [];

  const pump = () => {
    while (active < MAX_PARALLEL && queue.length) {
      const figure = queue.shift();
      active += 1;
      const key = figure.dataset.chartKey;
      fetch(`/player/chart?name=${encodeURIComponent(playerName)}&key=${encodeURIComponent(key)}`)
        .then((r) => r.json())
        .then((data) => {
          if (!data.ok || !data.ready || !data.url) {
            markEmpty(figure);
            return;
          }
          const img = document.createElement("img");
          img.src = data.url;
          const title = figure.querySelector(".player-chart__title");
          img.alt = title?.textContent || "Chart";
          img.loading = "lazy";
          const skeleton = figure.querySelector(".player-chart__skeleton");
          if (skeleton) skeleton.replaceWith(img);
          else figure.prepend(img);
          figure.classList.remove("is-loading");
          figure.dataset.chartReady = "1";
        })
        .catch(() => markEmpty(figure))
        .finally(() => {
          active -= 1;
          pump();
        });
    }
  };

  const enqueue = (figure) => {
    if (figure.dataset.chartLoading === "1") return;
    figure.dataset.chartLoading = "1";
    queue.push(figure);
    pump();
  };

  if (!("IntersectionObserver" in window)) {
    pending.forEach(enqueue);
    return;
  }

  const observer = new IntersectionObserver(
    (entries) => {
      entries.forEach((entry) => {
        if (!entry.isIntersecting) return;
        observer.unobserve(entry.target);
        enqueue(entry.target);
      });
    },
    { rootMargin: "160px 0px", threshold: 0.05 }
  );

  pending.forEach((el) => observer.observe(el));
});
