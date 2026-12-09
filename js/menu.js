export function initMenu() {
  const nav = document.getElementById("nav");
  const toggle = document.getElementById("menu-toggle");
  const menu = document.getElementById("menu");
  if (!nav || !toggle || !menu) return;

  const isOpen = () => toggle.getAttribute("aria-expanded") === "true";
  const setOpen = (open) => {
    toggle.setAttribute("aria-expanded", String(open));
    nav.classList.toggle("is-open", open);
  };

  toggle.addEventListener("click", () => setOpen(!isOpen()));
  menu.addEventListener("click", (e) => {
    if (e.target.closest("a")) setOpen(false);
  });
  // A tap anywhere outside the pill closes it, including the tap that opens a project.
  document.addEventListener("click", (e) => {
    if (isOpen() && !nav.contains(e.target)) setOpen(false);
  });
  document.addEventListener("keydown", (e) => {
    // With a project open, Escape belongs to the project (js/projects.js).
    if (e.key !== "Escape" || !isOpen() || document.documentElement.classList.contains("has-open-project")) return;
    setOpen(false);
    toggle.focus();
  });
}
