const menuToggle = document.querySelector(".menu-toggle");
const sidebar = document.querySelector(".sidebar");
const sidebarOverlay = document.querySelector(".sidebar-overlay");
const dateElement = document.querySelector("#today-date");

if (dateElement) {
    dateElement.textContent = new Intl.DateTimeFormat(undefined, {
        weekday: "short",
        month: "short",
        day: "numeric",
        year: "numeric",
    }).format(new Date());
}

function setNavigationOpen(isOpen) {
    if (!menuToggle || !sidebar || !sidebarOverlay) {
        return;
    }

    menuToggle.setAttribute("aria-expanded", String(isOpen));
    menuToggle.setAttribute("aria-label", isOpen ? "Close navigation" : "Open navigation");
    sidebar.classList.toggle("is-open", isOpen);
    sidebarOverlay.classList.toggle("is-visible", isOpen);
    sidebarOverlay.tabIndex = isOpen ? 0 : -1;
}

menuToggle?.addEventListener("click", () => {
    setNavigationOpen(menuToggle.getAttribute("aria-expanded") !== "true");
});

sidebarOverlay?.addEventListener("click", () => setNavigationOpen(false));

document.addEventListener("keydown", (event) => {
    if (event.key === "Escape") {
        setNavigationOpen(false);
    }
});
