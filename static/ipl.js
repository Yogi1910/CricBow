document.addEventListener("DOMContentLoaded", () => {
  document.querySelectorAll(".ipl-more--lazy").forEach((details) => {
    details.addEventListener("toggle", async () => {
      if (!details.open || details.dataset.iplTableLoaded === "true") return;

      const status = details.querySelector("[data-ipl-table-status]");
      const content = details.querySelector("[data-ipl-table-content]");
      details.dataset.iplTableLoaded = "loading";
      details.setAttribute("aria-busy", "true");
      status.textContent = "Loading table...";

      try {
        const response = await fetch(details.dataset.iplTableUrl);
        if (!response.ok) throw new Error("table_load_failed");
        content.innerHTML = await response.text();
        details.dataset.iplTableLoaded = "true";
        status.remove();
      } catch {
        details.dataset.iplTableLoaded = "false";
        status.textContent = "Could not load. Close and reopen to try again.";
      } finally {
        details.removeAttribute("aria-busy");
      }
    });
  });
});