/* Pushkar Irrigation — product catalogue (search, filters, details, prices).
   Product data comes from assets/catalogue-data.js (window.PUSHKAR_CATALOGUE). */
(function () {
  "use strict";
  var DATA = window.PUSHKAR_CATALOGUE || { products: [] };
  var WA_NUMBER = "917058437413";
  var products = (DATA.products || []).filter(function (p) { return !p.hidden; });

  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }
  function inr(n) { return "₹" + Math.round(n).toLocaleString("en-IN"); }
  function waUrl(text) { return "https://wa.me/" + WA_NUMBER + "?text=" + encodeURIComponent(text); }
  function modelText(p) { return p.model ? p.model : "(please suggest a suitable model)"; }

  function enquiryMsg(p) {
    return "Hello Pushkar Irrigation, I am interested in " + p.name + (p.brand && p.brand !== "Multiple brands" ? " (" + p.brand + ")" : "") +
      ", Model " + modelText(p) + ". Please share the latest selling price, availability, specifications, and delivery details.";
  }
  function quoteMsg(p) {
    return "Hello Pushkar Irrigation, please send a quotation for " + p.name + (p.brand && p.brand !== "Multiple brands" ? " (" + p.brand + ")" : "") +
      ", Model " + modelText(p) + ".\nQuantity: ___\nVillage: ___\nName: ___";
  }

  // Public price status: only "confirmed" shows an amount. Anything else is "Price on Request".
  function priceState(p) {
    var pr = p.price || {};
    return pr.status === "confirmed" && pr.amount > 0 ? "confirmed" : "request";
  }
  function priceHtml(p) {
    var pr = p.price || {};
    var mrpOk = pr.mrp > 0 && pr.mrpVerified;
    if (priceState(p) === "confirmed") {
      var tax = pr.taxMode === "excl" ? " + GST" : " (incl. GST)";
      if (mrpOk && pr.taxMode !== "excl" && pr.mrp > pr.amount) {
        return '<div class="price"><span class="price-mrp">MRP ' + inr(pr.mrp) + '</span> <span class="price-sep">|</span> <span class="price-our">Our Price ' + inr(pr.amount) + "</span>" +
          '<small>' + tax.replace(/[()]/g, "") + (pr.checked ? " · Price checked " + esc(pr.checked) : "") + "</small></div>";
      }
      return '<div class="price"><span class="price-our">' + inr(pr.amount) + '</span> <span class="price-badge">Confirmed Selling Price</span>' +
        '<small>' + tax.replace(/[()]/g, "") + (pr.checked ? " · Price checked " + esc(pr.checked) : "") + "</small></div>";
    }
    var mrp = mrpOk ? '<span class="price-mrp-only">Manufacturer MRP ' + inr(pr.mrp) + "</span>" : "";
    return '<div class="price price-request">' + mrp + '<span class="price-req">Price on Request</span></div>';
  }

  function placeholderIcon(p) {
    var map = { "Irrigation": "p-drip", "Pipes, pumps & motors": "p-pump", "Farm machines": "p-weeder", "Crop care": "p-spray" };
    return p.icon || map[p.category] || "p-access";
  }
  function mediaHtml(p, big) {
    var img = p.image ? '<img class="photo" data-photo="' + esc(p.image) + '" alt="' + esc(p.imageAlt || p.name) + '" loading="lazy" decoding="async" hidden>' : "";
    return '<div class="media' + (big ? " detail-media" : "") + '"><svg class="ph" aria-hidden="true"><use href="#' + placeholderIcon(p) + '"/></svg>' +
      '<span class="ph-label">Photo coming soon</span>' + img + "</div>";
  }
  function loadPhotos(root) {
    root.querySelectorAll("img[data-photo]").forEach(function (img) {
      var holder = img.parentElement;
      img.addEventListener("load", function () {
        img.hidden = false;
        holder.querySelectorAll(".ph, .ph-label").forEach(function (el) { el.style.display = "none"; });
      });
      img.addEventListener("error", function () { img.remove(); });
      img.src = img.getAttribute("data-photo");
    });
  }

  function cardHtml(p) {
    var sub = [p.brand, p.model ? "Model " + p.model : ""].filter(Boolean).map(esc).join(" · ");
    return '<article class="product-card cat-card" data-id="' + esc(p.id) + '">' +
      '<button class="media-btn" type="button" data-open="' + esc(p.id) + '" aria-label="View details of ' + esc(p.name) + '">' + mediaHtml(p) + "</button>" +
      '<div class="product-body">' +
      '<span class="brand-line">' + sub + "</span>" +
      '<h3><button class="title-btn" type="button" data-open="' + esc(p.id) + '">' + esc(p.name) + (p.nameMr ? '<span class="mr-name" lang="mr">' + esc(p.nameMr) + "</span>" : "") + "</button></h3>" +
      (p.description ? "<p>" + esc(p.description) + "</p>" : "") +
      priceHtml(p) +
      '<div class="card-actions">' +
      '<a class="btn btn-wa btn-sm" href="' + waUrl(enquiryMsg(p)) + '" target="_blank" rel="noopener"><svg aria-hidden="true"><use href="#i-wa"/></svg>' + (priceState(p) === "confirmed" ? "Enquire on WhatsApp" : "Get Latest Price") + "</a>" +
      '<button class="link-more" type="button" data-open="' + esc(p.id) + '">View details <svg aria-hidden="true"><use href="#i-arrow"/></svg></button>' +
      "</div></div></article>";
  }

  function detailHtml(p) {
    var specs = (p.specs || []).filter(function (s) { return s && s[0]; });
    var specTable = specs.length
      ? '<table class="spec-table"><tbody>' + specs.map(function (s) { return "<tr><th scope=\"row\">" + esc(s[0]) + "</th><td>" + esc(s[1]) + "</td></tr>"; }).join("") + "</tbody></table>"
      : '<p class="muted-note">Specifications: please ask us on WhatsApp. We only list specifications confirmed from the manufacturer.</p>';
    var variants = (p.variants || []).length ? '<div class="variants">' + p.variants.map(function (v) { return "<span>" + esc(v) + "</span>"; }).join("") + "</div>" : "";
    var stock = p.stock === "in" ? '<span class="stock in">In stock</span>' : p.stock === "out" ? '<span class="stock out">Currently unavailable</span>' : "";
    var src = p.sourceUrl
      ? '<a href="' + esc(p.sourceUrl) + '" target="_blank" rel="noopener">Official product page ↗</a>'
      : (p.sourceType === "dealer" ? "Product information from Pushkar Irrigation" : "");
    var meta = [src, p.lastChecked ? "Last checked " + esc(p.lastChecked) : ""].filter(Boolean).join(" · ");
    return '<div class="dlg-grid">' +
      "<div>" + mediaHtml(p, true) + "</div>" +
      '<div class="detail-info">' +
      '<span class="brand-line">' + esc(p.brand || "") + (p.category ? " · " + esc(p.category) : "") + "</span>" +
      '<h2 id="dlgTitle">' + esc(p.name) + (p.nameMr ? '<span class="mr-name" lang="mr">' + esc(p.nameMr) + "</span>" : "") + "</h2>" +
      (p.model ? '<p class="model-line">Model: <strong>' + esc(p.model) + "</strong></p>" : "") +
      (p.description ? '<p class="lead">' + esc(p.description) + "</p>" : "") +
      variants + stock +
      priceHtml(p) +
      '<div class="detail-actions">' +
      '<a class="btn btn-wa" href="' + waUrl(enquiryMsg(p)) + '" target="_blank" rel="noopener"><svg aria-hidden="true"><use href="#i-wa"/></svg>' + (priceState(p) === "confirmed" ? "Enquire on WhatsApp" : "Get Latest Price") + "</a>" +
      '<a class="btn btn-outline" href="' + waUrl(quoteMsg(p)) + '" target="_blank" rel="noopener">Request a Quotation</a>' +
      (p.page ? '<a class="btn btn-outline" href="' + esc(p.page) + '">Full product page</a>' : "") +
      "</div>" +
      "<h3 class=\"spec-head\">Specifications</h3>" + specTable +
      (p.warranty ? '<p class="muted-note">Warranty (as published by the manufacturer): ' + esc(p.warranty) + "</p>" : "") +
      (meta ? '<p class="source-line">' + meta + "</p>" : "") +
      "</div></div>";
  }

  // ---------- Detail dialog ----------
  var dlg = document.getElementById("productDialog");
  var dlgBody = document.getElementById("dialogBody");
  function openProduct(id, push) {
    var p = products.filter(function (x) { return x.id === id; })[0];
    if (!p || !dlg) return;
    dlgBody.innerHTML = detailHtml(p);
    loadPhotos(dlgBody);
    if (typeof dlg.showModal === "function") { if (!dlg.open) dlg.showModal(); } else { dlg.setAttribute("open", ""); }
    if (push !== false && history.replaceState) history.replaceState(null, "", "#p=" + encodeURIComponent(id));
  }
  function closeDialog() {
    if (!dlg) return;
    if (typeof dlg.close === "function" && dlg.open) dlg.close(); else dlg.removeAttribute("open");
  }
  if (dlg) {
    dlg.addEventListener("close", function () {
      if (/^#p=/.test(location.hash) && history.replaceState) history.replaceState(null, "", location.pathname + location.search);
    });
    dlg.addEventListener("click", function (e) { if (e.target === dlg) closeDialog(); });
    document.getElementById("dialogClose").addEventListener("click", closeDialog);
  }
  document.addEventListener("click", function (e) {
    var t = e.target.closest ? e.target.closest("[data-open]") : null;
    if (t) { e.preventDefault(); openProduct(t.getAttribute("data-open")); }
  });

  // ---------- Catalogue page ----------
  var grid = document.getElementById("catalogueGrid");
  if (grid) {
    var q = document.getElementById("fSearch"), fb = document.getElementById("fBrand"), fc = document.getElementById("fCategory"),
        fp = document.getElementById("fPrice"), fs = document.getElementById("fSpec"), count = document.getElementById("resultCount"),
        empty = document.getElementById("emptyState"), reset = document.getElementById("fReset");

    function uniq(arr) { return arr.filter(function (v, i) { return v && arr.indexOf(v) === i; }).sort(); }
    function fill(sel, values) {
      values.forEach(function (v) { var o = document.createElement("option"); o.value = v; o.textContent = v; sel.appendChild(o); });
    }
    var brandOrder = DATA.brands ? DATA.brands.map(function (b) { return b.name; }) : [];
    fill(fb, uniq(brandOrder.concat(products.map(function (p) { return p.brand; }))));
    fill(fc, uniq(products.map(function (p) { return p.category; })));
    var specPairs = [];
    products.forEach(function (p) {
      (p.specs || []).forEach(function (s) { if (s[0] && s[1]) specPairs.push(s[0] + ": " + s[1]); });
      (p.variants || []).forEach(function (v) { specPairs.push("Variant: " + v); });
    });
    specPairs = uniq(specPairs);
    if (specPairs.length) fill(fs, specPairs); else fs.closest("label").hidden = true;

    var params = new URLSearchParams(location.search);
    if (params.get("brand")) fb.value = params.get("brand");
    if (params.get("category")) fc.value = params.get("category");
    if (params.get("q")) q.value = params.get("q");

    function matches(p) {
      var text = [p.name, p.nameMr, p.model, p.brand, p.category, p.description].join(" ").toLowerCase();
      var terms = q.value.trim().toLowerCase().split(/\s+/).filter(Boolean);
      if (terms.some(function (t) { return text.indexOf(t) === -1; })) return false;
      if (fb.value && p.brand !== fb.value) return false;
      if (fc.value && p.category !== fc.value) return false;
      if (fp.value && priceState(p) !== fp.value) return false;
      if (fs.value) {
        var pairs = (p.specs || []).map(function (s) { return s[0] + ": " + s[1]; }).concat((p.variants || []).map(function (v) { return "Variant: " + v; }));
        if (pairs.indexOf(fs.value) === -1) return false;
      }
      return true;
    }
    function render() {
      var list = products.filter(matches);
      grid.innerHTML = list.map(cardHtml).join("");
      loadPhotos(grid);
      count.textContent = list.length + (list.length === 1 ? " product" : " products");
      var brandHasNone = fb.value && !products.some(function (p) { return p.brand === fb.value; });
      empty.hidden = list.length > 0;
      if (!list.length) {
        empty.querySelector("[data-empty-text]").textContent = brandHasNone
          ? "The official " + fb.value + " catalogue has not been added to this website yet. Ask us on WhatsApp for " + fb.value + " products, models and prices."
          : "No products match your search. Try fewer words or clear the filters.";
        empty.querySelector("a").href = waUrl("Hello Pushkar Irrigation, I am looking for " + (fb.value || "a product") + (q.value.trim() ? ": " + q.value.trim() : "") + ". Please share available models, latest selling price and availability.");
      }
    }
    [q, fb, fc, fp, fs].forEach(function (el) { el.addEventListener("input", render); el.addEventListener("change", render); });
    reset.addEventListener("click", function () { q.value = ""; fb.value = ""; fc.value = ""; fp.value = ""; fs.value = ""; render(); q.focus(); });
    render();
  }

  // ---------- Brand sections (brands page) ----------
  document.querySelectorAll("[data-brand-products]").forEach(function (box) {
    var name = box.getAttribute("data-brand-products");
    var list = products.filter(function (p) { return p.brand === name; });
    if (list.length) {
      box.innerHTML = '<div class="product-grid">' + list.map(cardHtml).join("") + "</div>";
      loadPhotos(box);
    }
  });

  function fromHash() {
    var m = /^#p=(.+)$/.exec(location.hash);
    if (m) openProduct(decodeURIComponent(m[1]), false);
  }
  window.addEventListener("hashchange", fromHash);
  fromHash();
})();
