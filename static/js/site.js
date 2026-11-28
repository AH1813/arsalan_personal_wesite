/* ARSALAN — site behaviour (theme, navigation, reveals, form states). */
(function () {
  "use strict";

  var root = document.documentElement;
  var THEME_KEY = "arsalan-theme";

  /* Tells the inline fallback in base.html that the main script is alive, so
     it does not force-reveal everything before the observer runs. */
  root.setAttribute("data-js-ready", "true");

  /* ------------------------------------------------------------- theme -- */
  function readTheme() {
    var stored = null;
    try {
      stored = window.localStorage.getItem(THEME_KEY);
    } catch (error) {
      stored = null;
    }
    if (stored === "light" || stored === "dark") {
      return stored;
    }
    return window.matchMedia && window.matchMedia("(prefers-color-scheme: light)").matches
      ? "light"
      : "dark";
  }

  function applyTheme(theme, persist) {
    root.setAttribute("data-theme", theme);
    root.style.colorScheme = theme;
    if (persist) {
      try {
        window.localStorage.setItem(THEME_KEY, theme);
      } catch (error) {
        /* storage disabled — theme still applies for this page view */
      }
    }
    var meta = document.getElementById("theme-color-meta");
    if (meta) {
      meta.setAttribute("content", theme === "light" ? "#f7f4ed" : "#0a0a0b");
    }
    document.querySelectorAll("[data-theme-toggle]").forEach(function (button) {
      var isLight = theme === "light";
      button.setAttribute("aria-pressed", String(isLight));
      /* The accessible name (“Colour theme”) stays stable; the next action is
         exposed as a tooltip so screen readers get a predictable control. */
      var label = button.getAttribute(isLight ? "data-label-dark" : "data-label-light");
      if (label) {
        button.setAttribute("title", label);
      }
    });
  }

  applyTheme(readTheme(), false);

  document.querySelectorAll("[data-theme-toggle]").forEach(function (button) {
    button.addEventListener("click", function () {
      var next = root.getAttribute("data-theme") === "light" ? "dark" : "light";
      applyTheme(next, true);
    });
  });

  /* -------------------------------------------------------- mobile menu -- */
  var menuToggle = document.querySelector("[data-menu-toggle]");
  var nav = document.getElementById("primary-nav");

  function closeMenu() {
    document.body.classList.remove("nav-open");
    if (menuToggle) {
      menuToggle.setAttribute("aria-expanded", "false");
    }
  }

  if (menuToggle && nav) {
    menuToggle.addEventListener("click", function () {
      var isOpen = document.body.classList.toggle("nav-open");
      menuToggle.setAttribute("aria-expanded", String(isOpen));
    });

    nav.querySelectorAll("a").forEach(function (link) {
      link.addEventListener("click", closeMenu);
    });

    document.addEventListener("keydown", function (event) {
      if (event.key === "Escape" && document.body.classList.contains("nav-open")) {
        closeMenu();
        menuToggle.focus();
      }
    });

    window.addEventListener("resize", function () {
      if (window.innerWidth > 960) {
        closeMenu();
      }
    });
  }

  /* ------------------------------------------------- header + progress -- */
  var header = document.querySelector("[data-header]");
  var progress = document.querySelector("[data-scroll-progress]");
  var toTop = document.querySelector("[data-to-top]");

  function onScroll() {
    var scrolled = window.scrollY || window.pageYOffset;
    if (header) {
      header.classList.toggle("is-scrolled", scrolled > 8);
    }
    if (progress) {
      var height = document.documentElement.scrollHeight - window.innerHeight;
      var ratio = height > 0 ? Math.min(1, scrolled / height) : 0;
      progress.style.width = (ratio * 100).toFixed(2) + "%";
    }
    if (toTop) {
      toTop.hidden = scrolled < 500;
    }
  }

  if (header || progress || toTop) {
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
  }

  if (toTop) {
    toTop.addEventListener("click", function () {
      window.scrollTo({ top: 0, behavior: "smooth" });
    });
  }

  /* ------------------------------------------------------------ reveals -- */
  var revealItems = document.querySelectorAll(".reveal");
  if (revealItems.length) {
    if ("IntersectionObserver" in window) {
      var observer = new IntersectionObserver(
        function (entries) {
          entries.forEach(function (entry) {
            if (entry.isIntersecting) {
              entry.target.classList.add("is-visible");
              observer.unobserve(entry.target);
            }
          });
        },
        { rootMargin: "0px 0px -8% 0px", threshold: 0.08 }
      );
      revealItems.forEach(function (item, index) {
        item.style.transitionDelay = Math.min(index % 4, 3) * 70 + "ms";
        observer.observe(item);
      });
    } else {
      revealItems.forEach(function (item) {
        item.classList.add("is-visible");
      });
    }
  }

  /* ------------------------------------------------------------- toasts -- */
  document.querySelectorAll("[data-toast]").forEach(function (toast) {
    function dismiss() {
      toast.classList.add("is-hiding");
      window.setTimeout(function () {
        toast.remove();
      }, 380);
    }

    var close = toast.querySelector("[data-toast-close]");
    if (close) {
      close.addEventListener("click", dismiss);
    }
    window.setTimeout(dismiss, 8000);
  });

  /* -------------------------------------------------------- contact form -- */
  var form = document.querySelector("[data-contact-form]");
  if (form) {
    form.addEventListener("submit", function () {
      var submit = form.querySelector("[data-submit]");
      if (!submit) {
        return;
      }
      submit.classList.add("is-loading");
      submit.setAttribute("aria-busy", "true");
      var label = submit.querySelector(".btn-label");
      if (label) {
        label.textContent = label.getAttribute("data-loading-label") || label.textContent;
      }
    });
  }

  /* ----------------------------------------------------------- copy link -- */
  document.querySelectorAll("[data-copy-url]").forEach(function (button) {
    button.addEventListener("click", function () {
      var url = button.getAttribute("data-copy-url");
      var label = button.querySelector("span");
      if (!url || !label) {
        return;
      }
      var original = label.textContent;

      function done(text) {
        label.textContent = text;
        window.setTimeout(function () {
          label.textContent = original;
        }, 2200);
      }

      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(url).then(
          function () {
            done(button.getAttribute("data-copied-label") || "Copied");
          },
          function () {
            window.prompt(
              button.getAttribute("data-copy-prompt") || "Copy this link:",
              url
            );
          }
        );
      } else {
        window.prompt(
          button.getAttribute("data-copy-prompt") || "Copy this link:",
          url
        );
      }
    });
  });
})();
