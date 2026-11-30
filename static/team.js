document.addEventListener("DOMContentLoaded", () => {
  document.querySelectorAll(".team-pick").forEach((btn) => {
    if (btn.tagName === "A") return;
    btn.addEventListener("click", () => {
      const slug = btn.dataset.slug;
      const team = btn.dataset.team;
      if (slug) {
        window.location.href = `/team/${slug}`;
        return;
      }
      if (!team) return;
      // Legacy fallback — server 301s ?team_name= to /team/<slug>
      window.location.href = `/team?team_name=${encodeURIComponent(team)}`;
    });
  });
});
