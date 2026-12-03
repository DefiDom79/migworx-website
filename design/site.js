// site.js — shared by the three drafts: the drawing's draw-on, gentle reveals, the mobile menu.
// The page is complete without it: every block is visible and the drawing is whole when script is off.
(function () {
  var root = document.documentElement;
  window.siteReady = true; // the head script's safety net stands down
  root.classList.add("js");

  var reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  // the house drawing draws itself in once fonts and layout have settled
  function startDrawing() {
    document.querySelectorAll(".house").forEach(function (svg) { svg.classList.add("is-drawing"); });
  }
  if (document.fonts && document.fonts.ready) {
    document.fonts.ready.then(function () { requestAnimationFrame(startDrawing); });
  } else {
    window.addEventListener("load", startDrawing);
  }

  // reveal blocks as they come into view
  var blocks = document.querySelectorAll(".reveal");
  if (!reduce && "IntersectionObserver" in window) {
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (e) {
        if (e.isIntersecting) { e.target.classList.add("in"); io.unobserve(e.target); }
      });
    }, { rootMargin: "0px 0px -8% 0px", threshold: 0.08 });
    blocks.forEach(function (b) { io.observe(b); });
  } else {
    blocks.forEach(function (b) { b.classList.add("in"); });
  }

  // mobile menu
  var btn = document.querySelector(".menu-btn");
  var menu = document.getElementById("menu");
  if (btn && menu) {
    function setOpen(open) {
      btn.setAttribute("aria-expanded", String(open));
      menu.classList.toggle("is-open", open);
      root.classList.toggle("menu-open", open);
    }
    btn.addEventListener("click", function () { setOpen(btn.getAttribute("aria-expanded") !== "true"); });
    menu.addEventListener("click", function (e) { if (e.target.closest("a")) setOpen(false); });
    document.addEventListener("keydown", function (e) {
      if (e.key === "Escape" && btn.getAttribute("aria-expanded") === "true") { setOpen(false); btn.focus(); }
    });
    document.addEventListener("focusin", function (e) {  // the open menu closes when focus leaves it (3 Nov 2026)
      if (btn.getAttribute("aria-expanded") === "true" && !menu.contains(e.target) && e.target !== btn) setOpen(false);
    });
  }

  // the enquiry form (3 Nov 2026): composes an email in the visitor's own mail app; nothing is sent anywhere else
  var form = document.querySelector("[data-enquiry]");
  if (form) {
    form.addEventListener("submit", function (e) {
      e.preventDefault();
      var f = new FormData(form);
      var subject = "New project enquiry: " + (f.get("type") || "");
      var body = "Name: " + (f.get("name") || "") + "\nEmail: " + (f.get("email") || "") + "\nPhone: " + (f.get("phone") || "") +
        "\nType of project: " + (f.get("type") || "") + "\n\n" + (f.get("message") || "");
      window.location.href = "mailto:{{email}}?subject=" + encodeURIComponent(subject) + "&body=" + encodeURIComponent(body);
    });
  }
})();
