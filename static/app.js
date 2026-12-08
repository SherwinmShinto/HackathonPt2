// TaskWare - small bits of JavaScript for the pop-up, side calendar and class filters.

document.addEventListener("click", function (event) {
  const target = event.target;

  // Bin button: ask first, and don't open the pop-up underneath it
  const binForm = target.closest("[data-stop]");
  if (binForm) {
    if (target.closest("button") && !confirm("Remove this task?")) {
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
  }
});

// Enter or Space on a focused card also opens it (keyboard users)
document.addEventListener("keydown", function (event) {
  const opener = event.target.closest && event.target.closest("[data-open]");
  if (opener && (event.key === "Enter" || event.key === " ")) {
    event.preventDefault();
    openPopup(opener.dataset.open);
  }
});

function openPopup(id) {
  const dialog = document.getElementById(id);
  if (dialog && !dialog.open) {
    dialog.showModal();
  }
}
