/* Interactive featured Plotly charts on player pages */
(function () {
  function onReady(fn) {
    if (document.readyState === "loading") {
      document.addEventListener("DOMContentLoaded", fn);
    } else {
      fn();
    }
  }

  onReady(function () {
    const page = document.querySelector(".player-page");
    if (!page) return;
    const playerName = page.dataset.playerName;
    if (!playerName) return;

    const interactive = document.querySelectorAll('.player-chart[data-interactive="1"]');
    if (!interactive.length) return;

    const markEmpty = (figure) => {
      figure.classList.remove("is-loading");
      figure.classList.add("is-empty");
      const mount = figure.querySelector("[data-plotly-mount]");
      if (mount) {
        mount.textContent = "Chart not built yet";
        mount.removeAttribute("data-plotly-mount");
        mount.classList.add("player-chart__skeleton");
      }
    };

    const loadPlotly = (() => {
      let pending = null;
      return () => {
        if (window.Plotly) return Promise.resolve(window.Plotly);
        if (pending) return pending;
        pending = new Promise((resolve, reject) => {
          const s = document.createElement("script");
          s.src = "https://cdn.plot.ly/plotly-2.35.2.min.js";
          s.async = true;
          s.onload = () => resolve(window.Plotly);
          s.onerror = () => reject(new Error("plotly_load_failed"));
          document.head.appendChild(s);
        });
        return pending;
      };
    })();

    interactive.forEach((figure) => {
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
          if (data.insight) {
            const insight = figure.querySelector(".player-chart__insight");
            if (insight) insight.textContent = data.insight;
          }
          return Plotly.newPlot(mount, data.figure.data, data.figure.layout, {
            displayModeBar: false,
            responsive: true,
          }).then(() => {
            figure.classList.remove("is-loading");
            figure.dataset.chartReady = "1";
            requestAnimationFrame(() => {
              try {
                Plotly.Plots.resize(mount);
              } catch (_) {
                /* ignore */
              }
            });
          });
        })
        .catch(() => markEmpty(figure));
    });
  });
})();
