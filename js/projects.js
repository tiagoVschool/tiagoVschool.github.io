const root = document.documentElement;
const reduceMotion = matchMedia("(prefers-reduced-motion: reduce)");
const FOCUSABLE = 'a[href], button:not([disabled]), [tabindex]:not([tabindex="-1"])';

export function initProjects() {
  const dim = document.querySelector(".stage-dim");
  // The open .project, if any. Set as soon as an open or close starts (not when its view
  // transition gets round to the change), so a double click or double Escape starts one.
  let current = null;
  let inerted = [];   // what was made inert while a panel is open

  // Everything outside the panel goes inert while it's open, except the dim (a tap on it closes).
  function setPageInert(detail, on) {
    if (!on) {
      for (const el of inerted) el.inert = false;
      inerted = [];
      return;
    }
    for (let el = detail; el.parentElement && el !== document.body; el = el.parentElement) {
      for (const sibling of el.parentElement.children) {
        if (sibling === el || sibling.inert || sibling.matches(".stage-dim, script")) continue;
        sibling.inert = true;
        inerted.push(sibling);
      }
    }
  }

  // Run `change` inside a view transition where available; otherwise just run it.
  // The folder and its detail share a view-transition-name only while morphing.
  function morph(project, opening, change) {
    const folder = project.querySelector(".project__folder");
    const detail = project.querySelector(".project__detail");
    if (!document.startViewTransition || reduceMotion.matches) return change();
    const name = `project-${project.dataset.project}`;
    const swap = (from, to) => {
      from.style.viewTransitionName = "";
      to.style.viewTransitionName = name;
    };
    (opening ? folder : detail).style.viewTransitionName = name;   // the old state's element
    const t = document.startViewTransition(() => {
      change();
      opening ? swap(folder, detail) : swap(detail, folder);
    });
    t.ready.catch(() => {});   // a skipped transition rejects; the change still happens
    t.finished.catch(() => {}).finally(() => {
      folder.style.viewTransitionName = "";
      detail.style.viewTransitionName = "";
    });
  }

  function open(project) {
    // Not on the no-JS page, which main.js falls back to if another part failed to start.
    if (current || !root.classList.contains("js")) return;
    current = project;
    const folder = project.querySelector(".project__folder");
    const detail = project.querySelector(".project__detail");
    morph(project, true, () => {
      project.classList.add("is-open");
      root.classList.add("has-open-project");
      folder.setAttribute("aria-expanded", "true");
      detail.setAttribute("role", "dialog");
      detail.setAttribute("aria-modal", "true");
      detail.setAttribute("aria-labelledby", detail.querySelector("h3").id);
      setPageInert(detail, true);
      project.querySelector(".project__close").focus();
    });
  }

  function close() {
    if (!current) return;
    const project = current;
    current = null;
    const folder = project.querySelector(".project__folder");
    const detail = project.querySelector(".project__detail");
    morph(project, false, () => {
      project.classList.remove("is-open");
      root.classList.remove("has-open-project");
      folder.setAttribute("aria-expanded", "false");
      for (const a of ["role", "aria-modal", "aria-labelledby"]) detail.removeAttribute(a);
      setPageInert(detail, false);
      folder.focus();
    });
  }

  for (const project of document.querySelectorAll(".project")) {
    project.querySelector(".project__folder").addEventListener("click", () => open(project));
    project.querySelector(".project__close").addEventListener("click", close);
  }
  dim.addEventListener("click", close);

  document.addEventListener("keydown", (e) => {
    if (!current) return;
    if (e.key === "Escape") return close();
    if (e.key !== "Tab") return;
    const items = [...current.querySelectorAll(`.project__detail :is(${FOCUSABLE})`)];
    const first = items[0];
    const last = items[items.length - 1];
    const active = document.activeElement;
    if (!current.contains(active)) { e.preventDefault(); first.focus(); }
    else if (e.shiftKey && active === first) { e.preventDefault(); last.focus(); }
    else if (!e.shiftKey && active === last) { e.preventDefault(); first.focus(); }
  });
}
