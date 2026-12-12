(function () {
  "use strict";

  function $(sel, ctx) { return (ctx || document).querySelector(sel); }
  function $$(sel, ctx) { return Array.prototype.slice.call((ctx || document).querySelectorAll(sel)); }

  var form = $("[data-property-form]");
  if (!form) return;
  var formId = form.id;
  function field(name) { return document.querySelector('[form="' + formId + '"][name="' + name + '"]'); }

  /* Image stage ------------------------------------------------------- */
  var stage = $("[data-stage]");
  if (stage) {
    var slides = $$("[data-slide]", stage);
    var thumbs = $$("[data-thumb]");
    var alts = $$("[data-alt]");
    var counter = $("[data-stage-counter]", stage);
    var current = 0;
    var show = function (index) {
      current = (index + slides.length) % slides.length;
      slides.forEach(function (s, i) { s.hidden = i !== current; });
      alts.forEach(function (a, i) { a.hidden = i !== current; });
      thumbs.forEach(function (t, i) {
        t.classList.toggle("is-active", i === current);
        t.setAttribute("aria-selected", i === current ? "true" : "false");
      });
      if (counter) counter.textContent = (current + 1) + " / " + slides.length;
    };
    var prev = $("[data-stage-prev]", stage);
    var next = $("[data-stage-next]", stage);
    if (prev) prev.addEventListener("click", function () { show(current - 1); });
    if (next) next.addEventListener("click", function () { show(current + 1); });
    thumbs.forEach(function (t) {
      t.addEventListener("click", function () { show(Number(t.getAttribute("data-thumb"))); });
    });
    $$("[data-thumb-jump]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        show(Number(btn.getAttribute("data-thumb-jump")));
        stage.scrollIntoView({ behavior: "smooth", block: "nearest" });
      });
    });
    stage.addEventListener("keydown", function (e) {
      if (e.key === "ArrowLeft") show(current - 1);
      if (e.key === "ArrowRight") show(current + 1);
    });
  }

  /* Category upload gate (chip picker) --------------------------------- */
  var catInput = $("[data-gallery-category]");
  var catUpload = $("[data-category-upload]");
  var catLabel = $("[data-category-label]");
  var catWhere = $("[data-category-where]");
  var catWhereText = $("[data-category-where-text]");
  var catChips = $$("[data-cat-key]");
  var uploadHint = $("[data-upload-hint]");
  var bannerLimitNote = $("[data-banner-limit-note]");
  var bannerSlotsText = $("[data-banner-slots-text]");
  var BANNER_MAX = catUpload ? Number(catUpload.getAttribute("data-banner-max") || 5) : 5;
  var BANNER_COUNT = catUpload ? Number(catUpload.getAttribute("data-banner-count") || 0) : 0;
  function bannerSlotsLeft() {
    return Math.max(0, BANNER_MAX - BANNER_COUNT);
  }
  function isBannerCategory() {
    return !!(catInput && catInput.value === "banner");
  }
  function syncCategoryUpload() {
    if (!catUpload) return;
    var value = catInput ? (catInput.value || "") : "";
    var selected = null;
    catChips.forEach(function (chip) {
      var on = chip.getAttribute("data-cat-key") === value;
      chip.classList.toggle("is-selected", on);
      chip.setAttribute("aria-pressed", on ? "true" : "false");
      if (on) selected = chip;
    });
    catUpload.hidden = !value;
    if (catLabel) catLabel.textContent = selected ? selected.getAttribute("data-cat-label") : "selected type";
    if (catWhere) {
      catWhere.hidden = !selected;
      if (catWhereText && selected) catWhereText.textContent = selected.getAttribute("data-cat-where") || "";
    }
    var banner = value === "banner";
    var slots = bannerSlotsLeft();
    if (bannerLimitNote) {
      bannerLimitNote.hidden = !banner;
      if (bannerSlotsText) bannerSlotsText.textContent = String(slots);
    }
    if (uploadHint) {
      uploadHint.textContent = banner
        ? ("JPG, PNG, WebP · max 5MB each · Banner max " + BANNER_MAX + " (" + slots + " left).")
        : "JPG, PNG, WebP · max 5MB each. If Cover is empty, the first photo becomes the cover (hero).";
    }
    if (dropInput) {
      if (banner && slots > 0) dropInput.setAttribute("data-max-files", String(slots));
      else dropInput.removeAttribute("data-max-files");
      if (banner && slots === 0) {
        dropInput.disabled = true;
        if (drop) drop.classList.add("is-disabled");
      } else {
        dropInput.disabled = false;
        if (drop) drop.classList.remove("is-disabled");
      }
    }
  }
  catChips.forEach(function (chip) {
    chip.addEventListener("click", function () {
      if (!catInput) return;
      catInput.value = chip.getAttribute("data-cat-key") || "";
      syncCategoryUpload();
      markDirty();
    });
  });

  /* Upload previews ---------------------------------------------------- */
  var drop = $("[data-drop]");
  var pending = $("[data-pending]");
  var pendingNote = $("[data-pending-note]");
  var dropInput = drop ? $("input[type=file]", drop) : null;
  var MAX = 5 * 1024 * 1024;
  var TYPES = ["image/jpeg", "image/png", "image/webp"];
  syncCategoryUpload();
  if (drop && pending && dropInput) {
    var urls = [];
    dropInput.addEventListener("change", function () {
      urls.forEach(URL.revokeObjectURL);
      urls = [];
      pending.innerHTML = "";
      var files = Array.prototype.slice.call(dropInput.files || []);
      var bannerMode = isBannerCategory();
      var limit = bannerMode ? bannerSlotsLeft() : null;
      var overBanner = bannerMode && files.length > limit;
      if (overBanner) {
        files = files.slice(0, Math.max(0, limit));
        try {
          var dt = new DataTransfer();
          files.forEach(function (f) { dt.items.add(f); });
          dropInput.files = dt.files;
        } catch (err) { /* keep original selection if DataTransfer unsupported */ }
      }
      files.forEach(function (file) {
        var li = document.createElement("li");
        var problem = TYPES.indexOf(file.type) === -1 ? "Not a JPG, PNG or WebP" : file.size > MAX ? "Larger than 5 MB" : "";
        if (!problem) {
          var url = URL.createObjectURL(file);
          urls.push(url);
          var img = document.createElement("img");
          img.src = url;
          img.alt = "";
          li.appendChild(img);
        } else {
          li.className = "is-bad";
        }
        var text = document.createElement("span");
        text.textContent = file.name + (problem ? " — " + problem : " · " + (file.size / 1048576).toFixed(1) + " MB");
        li.appendChild(text);
        pending.appendChild(li);
      });
      if (overBanner) {
        var warn = document.createElement("li");
        warn.className = "is-bad";
        warn.textContent = "Banner max " + BANNER_MAX + " — kept only the first " + limit + " image(s).";
        pending.appendChild(warn);
      }
      pending.hidden = !files.length && !overBanner;
      if (pendingNote) pendingNote.hidden = !files.length;
      markDirty();
    });
    ["dragenter", "dragover"].forEach(function (type) {
      drop.addEventListener(type, function () { drop.classList.add("is-over"); });
    });
    ["dragleave", "drop"].forEach(function (type) {
      drop.addEventListener(type, function () { drop.classList.remove("is-over"); });
    });
  }

  /* Tabs --------------------------------------------------------------- */
  var tablist = $("[data-tabs]");
  if (tablist) {
    var tabs = $$("[role=tab]", tablist);
    var panels = tabs.map(function (t) { return document.getElementById(t.getAttribute("aria-controls")); });
    var select = function (index, focus) {
      tabs.forEach(function (t, i) {
        var on = i === index;
        t.setAttribute("aria-selected", on ? "true" : "false");
        t.tabIndex = on ? 0 : -1;
        panels[i].hidden = !on;
      });
      if (focus) tabs[index].focus();
    };
    tabs.forEach(function (t, i) {
      t.addEventListener("click", function () { select(i); });
      t.addEventListener("keydown", function (e) {
        if (e.key === "ArrowRight") select((i + 1) % tabs.length, true);
        if (e.key === "ArrowLeft") select((i - 1 + tabs.length) % tabs.length, true);
      });
    });
    var firstError = panels.findIndex(function (p) { return p.querySelector(".has-error, .d-error"); });
    select(firstError > -1 ? firstError : 0);
  }

  /* Character / word counters ------------------------------------------ */
  function attachCounter(el, mode) {
    var target = Number(el.getAttribute(mode === "words" ? "data-count-words" : "data-count"));
    var label = el.getAttribute("data-count-label") || "";
    var wrap = document.createElement("div");
    wrap.className = "pe-count-wrap";
    var out = document.createElement("span");
    out.className = "pe-count";
    out.setAttribute("aria-live", "polite");
    if (label) {
      var tip = document.createElement("span");
      tip.className = "pe-count-tip";
      tip.textContent = label;
      wrap.appendChild(tip);
    }
    wrap.appendChild(out);
    el.insertAdjacentElement("afterend", wrap);
    var update = function () {
      var n;
      if (mode === "words") {
        var parts = (el.value || "").trim().split(/\s+/).filter(Boolean);
        n = parts.length;
        out.textContent = n + " word" + (n === 1 ? "" : "s");
      } else {
        n = el.value.length;
        out.textContent = n + " character" + (n === 1 ? "" : "s");
      }
      if (target) out.textContent += " · max " + target;
      out.classList.toggle("is-over", target > 0 && n > target);
      out.classList.toggle("is-good", target > 0 && n > 0 && n <= target);
    };
    el.addEventListener("input", update);
    update();
  }
  $$("[data-count]").forEach(function (el) { attachCounter(el, "chars"); });
  $$("[data-count-words]").forEach(function (el) { attachCounter(el, "words"); });

  /* SEO / Location Manager: automatic schema toggle --------------------- */
  var seoRoot = $("[data-seo-manager], [data-location-manager]");
  if (seoRoot) {
    var auto = $('input[name="schema_auto"]', seoRoot);
    var manual = $("[data-schema-manual]", seoRoot);
    var schemaSelect = manual ? $('select[name="schema_type"], input[name="schema_type"]', manual) : null;
    function syncSchemaAuto() {
      if (!auto || !manual) return;
      var on = !!auto.checked;
      manual.hidden = on;
      if (schemaSelect && on) schemaSelect.value = "";
    }
    if (auto) auto.addEventListener("change", syncSchemaAuto);
    syncSchemaAuto();
  }

  /* Price per sq.ft. --------------------------------------------------- */
  var price = field("price_from");
  var rate = field("price_per_sqft");
  var basis = field("rate_basis");
  var superArea = field("area_sqft");
  var carpet = field("carpet_area_sqft");
  var autoLabel = $("[data-auto-label]");
  function recalc() {
    if (!rate || !basis) return;
    var auto = !!basis.value;
    rate.readOnly = auto;
    rate.classList.toggle("is-auto", auto);
    if (autoLabel) autoLabel.hidden = !auto;
    if (!auto) return;
    var area = parseFloat((basis.value === "super" ? superArea : carpet).value);
    var amount = parseFloat(price.value);
    rate.value = area > 0 && amount > 0 ? (amount / area).toFixed(2).replace(/\.00$/, "") : "";
  }
  [price, basis, superArea, carpet].forEach(function (el) { if (el) el.addEventListener("input", recalc); });
  if (basis) basis.addEventListener("change", recalc);
  recalc();

  /* Map link — pin is read from the pasted iframe, not typed coordinates. */
  var mapLink = $("[data-map-link]");
  var embed = field("maps_embed_url");
  function updateMap() {
    if (!mapLink) return;
    var raw = embed ? embed.value : "";
    var match = raw.match(/!2d(-?\d+(?:\.\d+)?)!3d(-?\d+(?:\.\d+)?)/);
    if (!match) {
      try {
        match = decodeURIComponent(raw).match(/!2d(-?\d+(?:\.\d+)?)!3d(-?\d+(?:\.\d+)?)/);
      } catch (err) {
        match = null;
      }
    }
    mapLink.href = match
      ? "https://www.google.com/maps/search/?api=1&query=" + encodeURIComponent(match[2] + "," + match[1])
      : "https://www.google.com/maps";
  }
  if (embed) embed.addEventListener("input", updateMap);
  updateMap();

  /* Photo pick preview is bound globally in dashboard.js.
     Still mark the property editor dirty when a photo changes. */
  $$("[data-photo] [data-photo-input]").forEach(function (input) {
    input.addEventListener("change", function () {
      if (!input.closest("[data-media-form]")) markDirty();
    });
  });

  /* Dialog ------------------------------------------------------------- */
  $$("[data-dialog-open]").forEach(function (btn) {
    var dialog = document.getElementById(btn.getAttribute("data-dialog-open"));
    if (!dialog || !dialog.showModal) return;
    btn.addEventListener("click", function () { dialog.showModal(); });
  });
  $$("dialog").forEach(function (dialog) {
    $$("[data-dialog-close]", dialog).forEach(function (b) { b.addEventListener("click", function () { dialog.close(); }); });
    dialog.addEventListener("click", function (e) { if (e.target === dialog) dialog.close(); });
    if (dialog.hasAttribute("data-open") && dialog.showModal) dialog.showModal();
  });

  /* Floor plan: keep image if Configuration missing (no server round-trip) */
  var fpDialog = $("#fp-dialog");
  var fpForm = fpDialog ? $("form", fpDialog) : null;
  if (fpForm) {
    fpForm.addEventListener("submit", function (e) {
      var config = fpForm.querySelector('[name="fp-configuration"]');
      if (!config) return;
      var value = (config.value || "").trim();
      var fieldWrap = config.closest(".d-field");
      var err = fieldWrap ? fieldWrap.querySelector(".d-error[data-fp-client]") : null;
      if (value) {
        if (err) err.remove();
        if (fieldWrap) fieldWrap.classList.remove("has-error");
        config.removeAttribute("aria-invalid");
        return;
      }
      e.preventDefault();
      e.stopImmediatePropagation();
      if (fieldWrap) fieldWrap.classList.add("has-error");
      if (!err && fieldWrap) {
        err = document.createElement("p");
        err.className = "d-error";
        err.setAttribute("data-fp-client", "1");
        err.setAttribute("role", "alert");
        err.textContent = "This field is required.";
        fieldWrap.appendChild(err);
      }
      config.setAttribute("aria-invalid", "true");
      config.focus();
    }, true);
  }

  /* Website display toggles ------------------------------------------- */
  $$(".pe-place__toggle input[type='checkbox']").forEach(function (box) {
    var row = box.closest(".pe-place__row");
    if (!row) return;
    var sync = function () { row.classList.toggle("is-on", box.checked); };
    box.addEventListener("change", sync);
    sync();
  });

  /* Button-level confirmations ---------------------------------------- */
  $$("[data-confirm-click]").forEach(function (btn) {
    btn.addEventListener("click", function (e) {
      if (!window.confirm(btn.getAttribute("data-confirm-click"))) e.preventDefault();
    });
  });

  /* Unsaved changes ----------------------------------------------------- */
  var dirty = false;
  var note = $("[data-dirty-note]");
  function markDirty() {
    dirty = true;
    if (note) note.hidden = false;
  }
  document.addEventListener("input", function (e) {
    if (e.target.getAttribute && e.target.getAttribute("form") === formId) markDirty();
  });
  document.addEventListener("change", function (e) {
    if (e.target.getAttribute && e.target.getAttribute("form") === formId) markDirty();
  });
  form.addEventListener("submit", function () { dirty = false; });
  $$("[data-media-form]").forEach(function (other) {
    other.addEventListener("submit", function (e) {
      if (e.defaultPrevented) return;
      if (dirty && !window.confirm("You have unsaved property changes. Continue without saving them?")) e.preventDefault();
      else dirty = false;
    });
  });
  window.addEventListener("beforeunload", function (e) {
    if (dirty) { e.preventDefault(); e.returnValue = ""; }
  });
})();
