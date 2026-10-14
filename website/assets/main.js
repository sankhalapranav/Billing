(function () {
  "use strict";
  var WA_NUMBER = "917058437413";
  var body = document.body;
  body.classList.remove("no-js");

  function waUrl(text) {
    return "https://wa.me/" + WA_NUMBER + (text ? "?text=" + encodeURIComponent(text) : "");
  }

  // Prefilled WhatsApp messages
  document.querySelectorAll("[data-wa]").forEach(function (a) {
    a.href = waUrl(a.getAttribute("data-wa"));
  });

  // Photo slots: show the real photo only if the file exists, otherwise keep the drawing
  document.querySelectorAll("img[data-photo]").forEach(function (img) {
    var holder = img.parentElement;
    img.addEventListener("load", function () {
      img.hidden = false;
      holder.querySelectorAll(".ph, .ph-label, .illus").forEach(function (el) { el.style.display = "none"; });
    });
    img.addEventListener("error", function () { img.remove(); });
    img.src = img.getAttribute("data-photo");
  });

  // Mobile / tablet navigation
  var toggle = document.getElementById("menuToggle");
  var nav = document.getElementById("mainNav");
  function setMenu(open) {
    body.classList.toggle("menu-open", open);
    toggle.setAttribute("aria-expanded", open ? "true" : "false");
    toggle.setAttribute("aria-label", open ? "Close menu" : "Open menu");
  }
  toggle.addEventListener("click", function () { setMenu(!body.classList.contains("menu-open")); });
  nav.querySelectorAll("a").forEach(function (a) { a.addEventListener("click", function () { setMenu(false); }); });
  document.addEventListener("keydown", function (e) { if (e.key === "Escape") setMenu(false); });
  window.addEventListener("resize", function () { if (window.innerWidth > 1240) setMenu(false); });

  // Header shadow on scroll
  var header = document.getElementById("siteHeader");
  function onScroll() { header.classList.toggle("scrolled", window.scrollY > 8); }
  window.addEventListener("scroll", onScroll, { passive: true });
  onScroll();

  // Product filters (products page). Category can come from the link, e.g. products.html#machines
  var chips = document.querySelectorAll(".chip[data-filter]");
  var cards = document.querySelectorAll(".product-card[data-cat]");
  function applyFilter(cat) {
    var valid = false;
    chips.forEach(function (c) { if (c.getAttribute("data-filter") === cat) valid = true; });
    if (!valid) cat = "all";
    chips.forEach(function (c) { c.setAttribute("aria-pressed", c.getAttribute("data-filter") === cat ? "true" : "false"); });
    cards.forEach(function (card) {
      var show = cat === "all" || card.getAttribute("data-cat") === cat;
      card.hidden = !show;
      if (show) card.classList.add("in");
    });
  }
  if (chips.length) {
    chips.forEach(function (c) {
      c.addEventListener("click", function () {
        var cat = c.getAttribute("data-filter");
        applyFilter(cat);
        if (history.replaceState) history.replaceState(null, "", cat === "all" ? location.pathname : "#" + cat);
      });
    });
    applyFilter(location.hash.replace("#", ""));
    window.addEventListener("hashchange", function () { applyFilter(location.hash.replace("#", "")); });
  }

  // Drip bundle request -> WhatsApp
  var bundleForm = document.getElementById("bundleForm");
  if (bundleForm) {
    bundleForm.addEventListener("submit", function (e) {
      e.preventDefault();
      var f = bundleForm;
      var v = function (x) { return x.value.trim() || "___"; };
      var msg = [
        "नमस्कार पुष्कर इरिगेशन, मला ठिबक संच (Drip Bundle) हवा आहे.",
        "शेती क्षेत्र / Farm area: " + (f.area.value.trim() ? f.area.value.trim() + " एकर / acres" : "___"),
        "पीक / Crop: " + v(f.crop),
        "ठिबक अंतर / Drip spacing: " + v(f.spacing)
      ].join("\n");
      window.open(waUrl(msg), "_blank", "noopener");
    });
  }

  // Contact enquiry -> WhatsApp
  var enquiryForm = document.getElementById("enquiryForm");
  if (enquiryForm) {
    var params = new URLSearchParams(location.search);
    var pre = params.get("product");
    if (pre) {
      Array.prototype.forEach.call(enquiryForm.product.options, function (o) { if (o.value === pre) o.selected = true; });
    }
    enquiryForm.addEventListener("submit", function (e) {
      e.preventDefault();
      var f = enquiryForm;
      if (!f.name.value.trim()) { f.name.focus(); f.reportValidity(); return; }
      var lines = [
        "नमस्कार पुष्कर इरिगेशन, (website enquiry)",
        "नाव / Name: " + f.name.value.trim()
      ];
      if (f.village.value.trim()) lines.push("गाव / Village: " + f.village.value.trim());
      lines.push("उत्पादन / Product: " + f.product.value);
      if (f.message.value.trim()) lines.push("संदेश / Message: " + f.message.value.trim());
      window.open(waUrl(lines.join("\n")), "_blank", "noopener");
    });
  }

  // Reveal on scroll
  var items = document.querySelectorAll(".reveal");
  if ("IntersectionObserver" in window) {
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (en) {
        if (en.isIntersecting) { en.target.classList.add("in"); io.unobserve(en.target); }
      });
    }, { threshold: 0.08, rootMargin: "0px 0px -30px 0px" });
    items.forEach(function (el) { io.observe(el); });
  } else {
    items.forEach(function (el) { el.classList.add("in"); });
  }

  var year = document.getElementById("year");
  if (year) year.textContent = String(new Date().getFullYear());
})();
