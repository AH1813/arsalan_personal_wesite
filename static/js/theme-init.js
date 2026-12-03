/* ARSALAN — theme bootstrap.
 *
 * Loaded synchronously in <head>, before the first paint, so a stored theme
 * never flashes. Kept in its own file instead of an inline <script> so the
 * site can be served with a strict Content-Security-Policy.
 */
(function () {
  "use strict";

  var root = document.documentElement;
  var theme = "dark";

  try {
    var stored = window.localStorage.getItem("arsalan-theme");
    if (stored === "light" || stored === "dark") {
      theme = stored;
    } else if (
      window.matchMedia &&
      window.matchMedia("(prefers-color-scheme: light)").matches
    ) {
      theme = "light";
    }
  } catch (error) {
    /* storage can be blocked; the default theme still applies */
  }

  root.setAttribute("data-theme", theme);
  root.style.colorScheme = theme;
  root.classList.add("js");

  /* Safety net: if site.js never loads, reveal the content anyway. */
  window.setTimeout(function () {
    if (root.getAttribute("data-js-ready")) {
      return;
    }
    var items = document.querySelectorAll(".reveal");
    for (var i = 0; i < items.length; i++) {
      items[i].classList.add("is-visible");
    }
  }, 1500);
})();
