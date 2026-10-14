/* Pushkar Irrigation — dealer product & price manager.
   Runs entirely in this browser. Purchase costs and margins are saved in this browser
   (localStorage) and in the CSV files you export. They are NEVER written into the
   public catalogue file (catalogue-data.js) that the website shows to customers. */
(function () {
  "use strict";
  var STORE_KEY = "pushkar-dealer-v1";
  var PUBLIC = window.PUSHKAR_CATALOGUE || { products: [], brands: [] };

  var FIELDS = ["id", "brand", "category", "name", "name_mr", "model", "description", "specs", "variants", "image", "image_alt", "source_url",
    "source_type", "last_checked", "warranty", "page", "mrp", "mrp_verified", "mrp_checked", "purchase_cost", "cost_includes_gst", "gst_rate",
    "additional_costs", "method", "pct", "tax_mode", "publish_status", "price_verified", "stock", "hidden", "notes"];
  var CALC_COLS = ["landed_cost_ex_gst", "selling_price_ex_gst", "gst_amount", "selling_price_incl_gst", "customer_price_shown", "customer_savings_vs_mrp", "effective_price_status"];

  // ---------- helpers ----------
  function $(id) { return document.getElementById(id); }
  function num(v) { if (v === "" || v == null) return NaN; return parseFloat(String(v).replace(/[₹,\s]/g, "")); }
  function inr(n) { return isFinite(n) ? "₹" + (Math.round(n * 100) / 100).toLocaleString("en-IN", { minimumFractionDigits: 0, maximumFractionDigits: 2 }) : "—"; }
  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); }
  function today() { var d = new Date(); return d.getFullYear() + "-" + String(d.getMonth() + 1).padStart(2, "0") + "-" + String(d.getDate()).padStart(2, "0"); }
  function yes(v) { return v === true || v === "true" || v === "yes" || v === "Yes" || v === "1" || v === 1; }
  function slug(s) { return String(s).toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "") || "product"; }
  function toast(msg) { var t = $("toast"); t.textContent = msg; t.hidden = false; clearTimeout(toast._t); toast._t = setTimeout(function () { t.hidden = true; }, 3200); }

  function specsToText(specs) { return (specs || []).map(function (s) { return s[0] + ": " + s[1]; }).join("\n"); }
  function textToSpecs(t) {
    return String(t || "").split(/\n|;\s*/).map(function (l) { var i = l.indexOf(":"); return i > 0 ? [l.slice(0, i).trim(), l.slice(i + 1).trim()] : null; })
      .filter(function (s) { return s && s[0] && s[1]; });
  }

  function fromPublic(p) {
    var pr = p.price || {};
    return {
      id: p.id, brand: p.brand || "", category: p.category || "", name: p.name || "", name_mr: p.nameMr || "", model: p.model || "",
      description: p.description || "", specs: specsToText(p.specs), variants: (p.variants || []).join(" | "), image: p.image || "",
      image_alt: p.imageAlt || "", source_url: p.sourceUrl || "", source_type: p.sourceType || "", last_checked: p.lastChecked || "",
      warranty: p.warranty || "", page: p.page || "", mrp: pr.mrp || "", mrp_verified: !!pr.mrpVerified, mrp_checked: pr.mrpChecked || "",
      purchase_cost: "", cost_includes_gst: false, gst_rate: "", additional_costs: "", method: "", pct: "", tax_mode: pr.taxMode || "incl",
      publish_status: "needs_input", price_verified: "", stock: p.stock || "unknown", hidden: !!p.hidden, notes: ""
    };
  }

  // ---------- state ----------
  var state = null;
  function load() {
    try { var raw = localStorage.getItem(STORE_KEY); if (raw) state = JSON.parse(raw); } catch (e) { state = null; }
    if (!state || !state.products) {
      state = { products: (PUBLIC.products || []).map(fromPublic), categoryDefaults: {}, savedAt: "" };
    }
  }
  function save() {
    state.savedAt = new Date().toISOString();
    try { localStorage.setItem(STORE_KEY, JSON.stringify(state)); $("saveState").textContent = "Saved in this browser " + new Date().toLocaleTimeString(); }
    catch (e) { $("saveState").textContent = "Could not save in this browser. Export a CSV to keep your changes."; }
  }

  // ---------- pricing ----------
  // Markup: price = cost × (1 + markup%).  Gross margin: price = cost ÷ (1 − margin%).
  // GST: if the purchase cost includes GST, GST is removed first so it is never counted twice.
  function catDefault(p) { return state.categoryDefaults[p.category] || {}; }
  function calc(p) {
    var d = catDefault(p);
    var method = p.method || d.method || "";
    var pct = p.pct !== "" && p.pct != null ? num(p.pct) : num(d.pct);
    var cost = num(p.purchase_cost), gst = num(p.gst_rate), extra = num(p.additional_costs);
    var out = { method: method, pct: pct, usesDefault: !p.method && !!d.method };
    if (!(cost > 0)) { out.reason = "Enter purchase cost"; return out; }
    if (!(gst >= 0)) { out.reason = "Enter GST rate (0 if not applicable)"; return out; }
    if (!method || !(pct >= 0)) { out.reason = "Choose markup or gross margin and enter %"; return out; }
    if (method === "margin" && pct >= 100) { out.reason = "Gross margin must be below 100%"; return out; }
    var g = gst / 100, r = pct / 100;
    out.base = yes(p.cost_includes_gst) ? cost / (1 + g) : cost;
    out.landed = out.base + (extra > 0 ? extra : 0);
    out.ex = method === "markup" ? out.landed * (1 + r) : out.landed / (1 - r);
    out.incl = out.ex * (1 + g);
    out.gstAmt = out.incl - out.ex;
    out.shown = Math.round(p.tax_mode === "excl" ? out.ex : out.incl);
    var mrp = num(p.mrp);
    out.savings = yes(p.mrp_verified) && mrp > 0 && p.tax_mode !== "excl" && Math.round(out.incl) < mrp ? mrp - Math.round(out.incl) : 0;
    out.ok = true;
    return out;
  }
  function effectiveStatus(p) {
    if (p.publish_status === "confirmed") return calc(p).ok ? "confirmed" : "needs_input";
    return p.publish_status === "enquiry" ? "enquiry" : "needs_input";
  }
  var STATUS_LABEL = { confirmed: "Confirmed", needs_input: "Needs Dealer Input", enquiry: "Enquiry for Price" };

  // ---------- quick calculator ----------
  function quick() {
    var p = { purchase_cost: $("qCost").value, cost_includes_gst: $("qIncl").checked, gst_rate: $("qGst").value, additional_costs: $("qExtra").value,
      method: $("qMethod").value, pct: $("qPct").value, tax_mode: $("qTax").value, mrp: $("qMrp").value, mrp_verified: $("qMrp").value !== "", category: "" };
    var c = calc(p), box = $("qOut");
    if (!c.ok) { box.innerHTML = '<p class="calc-wait">' + esc(c.reason) + "</p>"; return; }
    var formula = c.method === "markup"
      ? inr(c.landed) + " × (1 + " + c.pct + "%) = " + inr(c.ex)
      : inr(c.landed) + " ÷ (1 − " + c.pct + "%) = " + inr(c.ex);
    var realMargin = (c.ex - c.landed) / c.ex * 100, realMarkup = (c.ex - c.landed) / c.landed * 100;
    box.innerHTML =
      '<dl class="calc-dl">' +
      "<dt>Cost before GST</dt><dd>" + inr(c.base) + "</dd>" +
      "<dt>+ Additional costs</dt><dd>" + inr(c.landed - c.base) + "</dd>" +
      "<dt>Landed cost (ex-GST)</dt><dd>" + inr(c.landed) + "</dd>" +
      "<dt>" + (c.method === "markup" ? "Markup" : "Gross margin") + "</dt><dd>" + formula + "</dd>" +
      "<dt>GST " + esc($("qGst").value) + "%</dt><dd>" + inr(c.gstAmt) + "</dd>" +
      "<dt>Selling price incl. GST</dt><dd><strong>" + inr(c.incl) + "</strong></dd>" +
      '<dt>Customer sees</dt><dd><strong>' + inr(c.shown) + (p.tax_mode === "excl" ? " + GST" : " (incl. GST)") + "</strong></dd>" +
      (c.savings ? "<dt>Saving vs MRP</dt><dd>" + inr(c.savings) + "</dd>" : "") +
      "</dl>" +
      '<p class="calc-note">Equivalent: markup ' + realMarkup.toFixed(1) + "% = gross margin " + realMargin.toFixed(1) + "% on the ex-GST price.</p>";
  }

  // ---------- product table ----------
  function rowHtml(p, i) {
    var c = calc(p), st = effectiveStatus(p);
    return "<tr" + (yes(p.hidden) ? ' class="is-hidden"' : "") + ">" +
      '<td><strong>' + esc(p.name) + "</strong><small>" + esc([p.brand, p.model].filter(Boolean).join(" · ")) + "</small></td>" +
      "<td>" + esc(p.category) + "</td>" +
      "<td>" + (num(p.purchase_cost) > 0 ? inr(num(p.purchase_cost)) + (yes(p.cost_includes_gst) ? " <small>incl. GST</small>" : " <small>ex-GST</small>") : '<span class="tag-warn">—</span>') + "</td>" +
      "<td>" + (c.ok ? inr(c.shown) + "<small>" + (p.tax_mode === "excl" ? "+ GST" : "incl. GST") + "</small>" : '<small>' + esc(c.reason) + "</small>") + "</td>" +
      '<td><span class="st st-' + st + '">' + STATUS_LABEL[st] + "</span>" + (yes(p.hidden) ? '<small>Hidden</small>' : "") + "</td>" +
      '<td><button class="btn btn-outline btn-sm" type="button" data-edit="' + i + '">Edit</button></td></tr>';
  }
  function renderTable() {
    var q = $("tSearch").value.trim().toLowerCase(), fst = $("tStatus").value;
    var rows = state.products.map(function (p, i) { return { p: p, i: i }; }).filter(function (o) {
      var t = [o.p.name, o.p.name_mr, o.p.model, o.p.brand, o.p.category].join(" ").toLowerCase();
      if (q && t.indexOf(q) === -1) return false;
      if (fst === "hidden") return yes(o.p.hidden);
      if (fst && effectiveStatus(o.p) !== fst) return false;
      return true;
    });
    $("tBody").innerHTML = rows.map(function (o) { return rowHtml(o.p, o.i); }).join("") || '<tr><td colspan="6">No products match.</td></tr>';
    var counts = { confirmed: 0, needs_input: 0, enquiry: 0 };
    state.products.forEach(function (p) { if (!yes(p.hidden)) counts[effectiveStatus(p)]++; });
    $("tSummary").textContent = state.products.length + " products · " + counts.confirmed + " confirmed · " + counts.needs_input + " need dealer input · " + counts.enquiry + " price on request";
  }

  // ---------- category defaults ----------
  function categories() {
    var cats = [];
    state.products.forEach(function (p) { if (p.category && cats.indexOf(p.category) === -1) cats.push(p.category); });
    return cats.sort();
  }
  function renderDefaults() {
    $("catDefaults").innerHTML = categories().map(function (c) {
      var d = state.categoryDefaults[c] || {};
      return '<div class="def-row"><span>' + esc(c) + "</span>" +
        '<select data-cat="' + esc(c) + '" data-k="method" aria-label="Pricing method for ' + esc(c) + '">' +
        '<option value="">Not set</option><option value="markup"' + (d.method === "markup" ? " selected" : "") + '>Markup %</option><option value="margin"' + (d.method === "margin" ? " selected" : "") + ">Gross margin %</option></select>" +
        '<input data-cat="' + esc(c) + '" data-k="pct" type="number" min="0" step="0.1" inputmode="decimal" placeholder="%" value="' + esc(d.pct == null ? "" : d.pct) + '" aria-label="Percentage for ' + esc(c) + '"></div>';
    }).join("");
  }
  $("catDefaults").addEventListener("change", function (e) {
    var c = e.target.getAttribute("data-cat"); if (!c) return;
    state.categoryDefaults[c] = state.categoryDefaults[c] || {};
    state.categoryDefaults[c][e.target.getAttribute("data-k")] = e.target.value;
    save(); renderTable();
  });

  // ---------- editor ----------
  var dlg = $("editDialog"), form = $("editForm"), editing = -1;
  function openEditor(i) {
    editing = i;
    var p = i >= 0 ? state.products[i] : fromPublic({ id: "", category: "", price: {} });
    FIELDS.forEach(function (f) {
      var el = form.elements[f]; if (!el) return;
      if (el.type === "checkbox") el.checked = yes(p[f]); else el.value = p[f] == null ? "" : p[f];
    });
    $("editTitle").textContent = i >= 0 ? "Edit: " + p.name : "Add a product";
    $("deleteBtn").hidden = i < 0;
    editorCalc();
    if (typeof dlg.showModal === "function") dlg.showModal(); else dlg.setAttribute("open", "");
  }
  function readForm() {
    var p = {};
    FIELDS.forEach(function (f) { var el = form.elements[f]; if (el) p[f] = el.type === "checkbox" ? el.checked : el.value.trim(); });
    return p;
  }
  function editorCalc() {
    var p = readForm(), c = calc(p), st = effectiveStatus(p);
    var d = state.categoryDefaults[p.category];
    $("eCalc").innerHTML = (c.ok
      ? "Landed cost " + inr(c.landed) + " → selling " + inr(c.ex) + " ex-GST → <strong>" + inr(c.incl) + " incl. GST</strong>. Customer sees <strong>" + inr(c.shown) + (p.tax_mode === "excl" ? " + GST" : " incl. GST") + "</strong>" + (c.savings ? " · saves " + inr(c.savings) + " vs MRP" : "") + (c.usesDefault ? " <small>(category default " + d.method + " " + d.pct + "%)</small>" : "")
      : esc(c.reason)) + '<br>Price status on website: <strong>' + STATUS_LABEL[st] + "</strong>" + (st !== "confirmed" ? " (customers see “Price on Request”)" : "");
  }
  form.addEventListener("input", editorCalc);
  form.addEventListener("change", editorCalc);
  form.addEventListener("submit", function (e) {
    e.preventDefault();
    var p = readForm();
    if (!p.name) { form.elements.name.focus(); return; }
    if (!p.id) p.id = slug(p.brand + "-" + p.name + "-" + p.model);
    var clash = state.products.some(function (x, i) { return x.id === p.id && i !== editing; });
    if (clash) p.id = p.id + "-" + Date.now().toString(36);
    if (p.publish_status === "confirmed" && !p.price_verified) p.price_verified = today();
    if (editing >= 0) state.products[editing] = p; else state.products.push(p);
    save(); renderTable(); renderDefaults();
    dlg.close ? dlg.close() : dlg.removeAttribute("open");
    toast("Saved " + p.name);
  });
  $("cancelBtn").addEventListener("click", function () { dlg.close ? dlg.close() : dlg.removeAttribute("open"); });
  $("deleteBtn").addEventListener("click", function () {
    if (editing < 0) return;
    if (!confirm("Delete this product record permanently? To keep the record but remove it from the website, tick “Hide from website” instead.")) return;
    state.products.splice(editing, 1); save(); renderTable(); renderDefaults();
    dlg.close ? dlg.close() : dlg.removeAttribute("open");
  });
  $("todayBtn").addEventListener("click", function () { form.elements.price_verified.value = today(); editorCalc(); });
  $("tBody").addEventListener("click", function (e) { var b = e.target.closest("[data-edit]"); if (b) openEditor(+b.getAttribute("data-edit")); });
  $("addBtn").addEventListener("click", function () { openEditor(-1); });
  $("tSearch").addEventListener("input", renderTable);
  $("tStatus").addEventListener("change", renderTable);

  // ---------- CSV ----------
  function csvCell(v) { v = v == null ? "" : String(v); return /[",\n\r]/.test(v) ? '"' + v.replace(/"/g, '""') + '"' : v; }
  function download(name, text, type) {
    var blob = new Blob([text], { type: type });
    var a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = name;
    document.body.appendChild(a); a.click(); setTimeout(function () { URL.revokeObjectURL(a.href); a.remove(); }, 500);
  }
  function exportCsv() {
    var lines = [FIELDS.concat(CALC_COLS).join(",")];
    state.products.forEach(function (p) {
      var c = calc(p);
      var row = FIELDS.map(function (f) { return f === "specs" ? String(p.specs || "").replace(/\n/g, "; ") : p[f]; });
      row = row.concat(c.ok ? [c.landed.toFixed(2), c.ex.toFixed(2), c.gstAmt.toFixed(2), c.incl.toFixed(2), c.shown, c.savings ? c.savings.toFixed(2) : ""] : ["", "", "", "", "", ""]);
      row.push(STATUS_LABEL[effectiveStatus(p)]);
      lines.push(row.map(csvCell).join(","));
    });
    download("pushkar-products-pricing-" + today() + ".csv", "﻿" + lines.join("\r\n"), "text/csv;charset=utf-8");
    toast("CSV downloaded. It contains purchase costs. Keep it private.");
  }
  function parseCsv(text) {
    var rows = [], row = [], cell = "", q = false;
    text = text.replace(/^﻿/, "");
    for (var i = 0; i < text.length; i++) {
      var ch = text[i];
      if (q) {
        if (ch === '"') { if (text[i + 1] === '"') { cell += '"'; i++; } else q = false; } else cell += ch;
      } else if (ch === '"') q = true;
      else if (ch === ",") { row.push(cell); cell = ""; }
      else if (ch === "\n" || ch === "\r") { if (ch === "\r" && text[i + 1] === "\n") i++; row.push(cell); rows.push(row); row = []; cell = ""; }
      else cell += ch;
    }
    if (cell !== "" || row.length) { row.push(cell); rows.push(row); }
    return rows.filter(function (r) { return r.some(function (c) { return c.trim() !== ""; }); });
  }
  function importCsv(file) {
    var reader = new FileReader();
    reader.onload = function () {
      var rows = parseCsv(String(reader.result));
      if (rows.length < 2) { toast("The CSV has no product rows."); return; }
      var head = rows[0].map(function (h) { return h.trim(); });
      if (head.indexOf("name") === -1) { toast("This CSV doesn't look like a Pushkar product export (no 'name' column)."); return; }
      var list = rows.slice(1).map(function (r) {
        var p = {}; FIELDS.forEach(function (f) { var k = head.indexOf(f); p[f] = k >= 0 ? (r[k] || "").trim() : ""; });
        p.specs = String(p.specs).replace(/;\s*/g, "\n");
        ["mrp_verified", "cost_includes_gst", "hidden"].forEach(function (f) { p[f] = yes(p[f]); });
        if (!p.id) p.id = slug(p.brand + "-" + p.name + "-" + p.model);
        if (!p.tax_mode) p.tax_mode = "incl";
        if (!p.publish_status) p.publish_status = "needs_input";
        if (!p.stock) p.stock = "unknown";
        return p;
      }).filter(function (p) { return p.name; });
      if (!confirm("Replace the " + state.products.length + " products in this browser with " + list.length + " products from the CSV?")) return;
      state.products = list; save(); renderTable(); renderDefaults(); toast("Imported " + list.length + " products.");
    };
    reader.readAsText(file, "utf-8");
  }

  // ---------- publish (public catalogue file, no costs) ----------
  function publish() {
    var out = state.products.filter(function (p) { return !yes(p.hidden); }).map(function (p) {
      var st = effectiveStatus(p), c = calc(p);
      var o = { id: p.id, brand: p.brand, category: p.category, name: p.name };
      if (p.name_mr) o.nameMr = p.name_mr;
      if (p.model) o.model = p.model;
      if (p.description) o.description = p.description;
      var specs = textToSpecs(p.specs); if (specs.length) o.specs = specs;
      var vars = String(p.variants || "").split("|").map(function (v) { return v.trim(); }).filter(Boolean); if (vars.length) o.variants = vars;
      if (p.image) o.image = p.image;
      if (p.image_alt) o.imageAlt = p.image_alt;
      if (p.source_url) o.sourceUrl = p.source_url;
      if (p.source_type) o.sourceType = p.source_type;
      if (p.last_checked) o.lastChecked = p.last_checked;
      if (p.warranty) o.warranty = p.warranty;
      if (p.page) o.page = p.page;
      if (p.stock === "in" || p.stock === "out") o.stock = p.stock;
      var price = { status: st === "confirmed" ? "confirmed" : "request", taxMode: p.tax_mode === "excl" ? "excl" : "incl" };
      if (st === "confirmed") { price.amount = c.shown; price.checked = p.price_verified || today(); }
      if (yes(p.mrp_verified) && num(p.mrp) > 0) { price.mrp = num(p.mrp); price.mrpVerified = true; if (p.mrp_checked) price.mrpChecked = p.mrp_checked; }
      o.price = price;
      return o;
    });
    var data = { generated: today(), brands: PUBLIC.brands || [], products: out };
    var js = "/* Pushkar Irrigation public catalogue. Generated by dealer.html on " + today() + ".\n   Contains no purchase costs or margins. Replace assets/catalogue-data.js with this file. */\nwindow.PUSHKAR_CATALOGUE = " + JSON.stringify(data, null, 2) + ";\n";
    download("catalogue-data.js", js, "text/javascript;charset=utf-8");
    toast("catalogue-data.js downloaded. Copy it into the website's assets folder and upload.");
  }

  $("exportBtn").addEventListener("click", exportCsv);
  $("publishBtn").addEventListener("click", publish);
  $("importInput").addEventListener("change", function (e) { if (e.target.files[0]) importCsv(e.target.files[0]); e.target.value = ""; });
  $("resetBtn").addEventListener("click", function () {
    if (!confirm("Discard all products, costs and margins saved in this browser and reload the published catalogue? Export a CSV first if you want to keep them.")) return;
    try { localStorage.removeItem(STORE_KEY); } catch (e) {}
    state = null; load(); renderTable(); renderDefaults(); toast("Reloaded the published catalogue.");
  });
  ["qCost", "qIncl", "qGst", "qExtra", "qMethod", "qPct", "qTax", "qMrp"].forEach(function (id) { $(id).addEventListener("input", quick); $(id).addEventListener("change", quick); });

  load();
  renderDefaults();
  renderTable();
  quick();
  $("saveState").textContent = state.savedAt ? "Last saved in this browser: " + new Date(state.savedAt).toLocaleString() : "Not saved yet. Changes are saved in this browser automatically.";
})();
