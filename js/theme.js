const KEY = "theme";

function apply(button, theme) {
  document.documentElement.dataset.theme = theme;
  button.setAttribute("aria-label", `Switch to ${theme === "dark" ? "light" : "dark"} theme`);
}

export function initTheme() {
  const button = document.getElementById("theme-toggle");
  if (!button) return;
  apply(button, document.documentElement.dataset.theme === "light" ? "light" : "dark");
  button.addEventListener("click", () => {
    const next = document.documentElement.dataset.theme === "light" ? "dark" : "light";
    apply(button, next);
    try {
      localStorage.setItem(KEY, next);
    } catch (e) {
      /* storage blocked: the theme still changes for this visit */
    }
  });
}
