import { initTheme } from "./theme.js";
import { initMenu } from "./menu.js";
import { initProjects } from "./projects.js";
import { initReveal } from "./reveal.js";
import { initContact } from "./contact.js";
import { initSkyline } from "./skyline.js";
import { initEdgeBlur } from "./edge-blur.js";

// If any part throws while starting, the page falls back to its no-JS form (every JS-only
// rule is scoped to .js). index.html's inline script does the same if this file never runs.
let ok = true;
for (const init of [initTheme, initMenu, initProjects, initReveal, initContact, initSkyline, initEdgeBlur]) {
  try {
    init();
  } catch (error) {
    console.error(error);
    document.documentElement.classList.remove("js");
    document.documentElement.classList.add("no-js");
    ok = false;
    break;
  }
}
if (ok) window.siteReady = true;
