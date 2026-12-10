// TaskWare - small bits of JavaScript for the pop-up, side calendar,
// class filters, homepage filters and theme settings.

document.addEventListener("click", function (event) {
  const target = event.target;

  // Buttons inside a card (bin, undo): don't open the pop-up underneath.
  // Only the bin asks first.
  const stopForm = target.closest("[data-stop]");
  if (stopForm) {
    if (stopForm.classList.contains("bin-form") && target.closest("button") &&
        !confirm("Remove this task?")) {
      event.preventDefault();
    }
    return;
  }

  // Close the pop-up with the X
  const closeBtn = target.closest("[data-close]");
  if (closeBtn) {
    closeBtn.closest("dialog").close();
    return;
  }

  // Clicking the dimmed background closes the pop-up
  if (target.tagName === "DIALOG") {
    target.close();
    return;
  }

  // Clicking a card opens its pop-up
  const opener = target.closest("[data-open]");
  if (opener) {
    openPopup(opener.dataset.open);
    return;
  }

  // Side calendar tab slides in and out
  const sideToggle = target.closest("[data-side-toggle]");
  if (sideToggle) {
    const side = document.getElementById("side-cal");
    const isOpen = side.classList.toggle("open");
    side.querySelector(".side-tab").setAttribute("aria-expanded", isOpen);
    return;
  }

  // Class buttons on the calendar show or hide that class's tasks
  const filter = target.closest("[data-filter]");
  if (filter) {
    const isOn = filter.classList.toggle("active");
    filter.setAttribute("aria-pressed", isOn);
    document.querySelectorAll('[data-class="' + CSS.escape(filter.dataset.filter) + '"]').forEach(function (el) {
      if (el.closest("dialog")) return;
      el.classList.toggle("hidden-by-filter", !isOn);
    });
    return;
  }

  // ---------- Theme menu (profile circle) ----------
  const themePanel = document.getElementById("theme-panel");
  const themeToggle = target.closest("[data-theme-toggle]");
  if (themeToggle) {
    themePanel.hidden = !themePanel.hidden;
    themeToggle.setAttribute("aria-expanded", !themePanel.hidden);
    return;
  }
  const modeBtn = target.closest("[data-mode]");
  if (modeBtn && modeBtn.closest(".theme-panel")) {
    saveTheme({ mode: modeBtn.dataset.mode });
    return;
  }
  const accentBtn = target.closest("[data-accent]");
  if (accentBtn && accentBtn.closest(".theme-panel")) {
    saveTheme({ accent: accentBtn.dataset.accent });
    return;
  }
  if (target.closest("[data-theme-reset]")) {
    saveTheme(null);
    return;
  }
  // Click anywhere else closes the theme menu
  if (themePanel && !themePanel.hidden && !target.closest(".theme-menu")) {
    themePanel.hidden = true;
    document.querySelector("[data-theme-toggle]").setAttribute("aria-expanded", "false");
  }
});

// Enter or Space on a focused card also opens it (keyboard users)
document.addEventListener("keydown", function (event) {
  const opener = event.target.closest && event.target.closest("[data-open]");
  if (opener && (event.key === "Enter" || event.key === " ")) {
    event.preventDefault();
    openPopup(opener.dataset.open);
  }
  if (event.key === "Escape") {
    const panel = document.getElementById("theme-panel");
    if (panel) panel.hidden = true;
  }
});

function openPopup(id) {
  const dialog = document.getElementById(id);
  if (dialog && !dialog.open) {
    dialog.showModal();
  }
}


// ---------- Homepage filters (type, urgency, difficulty, due date) ----------
// Runs in the browser, so the backend doesn't need to change.

function dueBucket(due) {
  if (!due) return "none";
  const today = new Date();
  today.setHours(0, 0, 0, 0);
  const parts = due.split("-");
  const dueDate = new Date(parts[0], parts[1] - 1, parts[2]);
  const days = Math.round((dueDate - today) / 86400000);
  if (days < 0) return "overdue";
  if (days === 0) return "today";
  if (days <= 7) return "week";
  return "later";
}

function applyFilters() {
  const form = document.getElementById("filters");
  if (!form) return;

  const chosen = {};
  form.querySelectorAll("[data-filter-key]").forEach(function (select) {
    if (select.value) chosen[select.dataset.filterKey] = select.value;
  });
  const anyChosen = Object.keys(chosen).length > 0;

  let shown = 0;
  document.querySelectorAll("[data-filter-grid] .card").forEach(function (card) {
    let match = true;
    if (chosen.type && card.dataset.type !== chosen.type) match = false;
    if (chosen.urgency && card.dataset.urgency !== chosen.urgency) match = false;
    if (chosen.difficulty && card.dataset.difficulty !== chosen.difficulty) match = false;
    if (chosen.due) {
      let bucket = dueBucket(card.dataset.due);
      // A finished task with a past due date isn't overdue
      if (bucket === "overdue" && card.classList.contains("card-done")) bucket = "past";
      // "Next 7 days" also includes today
      const ok = chosen.due === "week" ? (bucket === "week" || bucket === "today") : bucket === chosen.due;
      if (!ok) match = false;
    }
    card.hidden = !match;
    if (match) shown++;
  });

  document.getElementById("filter-clear").hidden = !anyChosen;
  document.getElementById("filter-empty").hidden = !(anyChosen && shown === 0);
}

document.addEventListener("change", function (event) {
  if (event.target.closest("#filters")) applyFilters();
});

document.addEventListener("click", function (event) {
  if (event.target.id === "filter-clear") {
    document.querySelectorAll("#filters select").forEach(function (s) { s.value = ""; });
    applyFilters();
  }
});


// ---------- Theme (light/dark and accent colour), remembered in this browser ----------

function loadTheme() {
  try {
    return JSON.parse(localStorage.getItem("taskware-theme") || "{}");
  } catch (e) {
    return {};
  }
}

function saveTheme(change) {
  const theme = change === null ? {} : Object.assign(loadTheme(), change);
  try {
    localStorage.setItem("taskware-theme", JSON.stringify(theme));
  } catch (e) {
    // Storage blocked: the theme still changes for this page
  }
  showTheme(theme);
}

function showTheme(theme) {
  const root = document.documentElement;
  if (theme.mode === "dark") root.dataset.mode = "dark"; else delete root.dataset.mode;
  if (theme.accent && theme.accent !== "purple") root.dataset.accent = theme.accent; else delete root.dataset.accent;

  document.querySelectorAll(".theme-panel [data-mode]").forEach(function (b) {
    b.setAttribute("aria-pressed", b.dataset.mode === (theme.mode || "light"));
  });
  document.querySelectorAll(".theme-panel [data-accent]").forEach(function (b) {
    b.setAttribute("aria-pressed", b.dataset.accent === (theme.accent || "purple"));
  });
}

showTheme(loadTheme());
