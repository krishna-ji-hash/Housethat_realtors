(function () {
  "use strict";

  function closest(el, sel) {
    while (el && el.nodeType === 1) {
      if (el.matches(sel)) return el;
      el = el.parentElement;
    }
    return null;
  }

  function updateAddState(root) {
    var total = root.querySelector('[name$="-TOTAL_FORMS"]');
    var maxInput = root.querySelector('[name$="-MAX_NUM_FORMS"]');
    var addBtn = root.querySelector("[data-formset-add]");
    if (!total || !addBtn) return;
    var count = parseInt(total.value, 10) || 0;
    var maxAttr = root.getAttribute("data-formset-max");
    var max = maxAttr ? parseInt(maxAttr, 10) : (maxInput && maxInput.value !== "" ? parseInt(maxInput.value, 10) : Infinity);
    if (!isFinite(max)) max = Infinity;
    var atMax = count >= max;
    addBtn.disabled = atMax;
    addBtn.hidden = atMax;
    var note = root.querySelector("[data-formset-max-note]");
    if (note) note.hidden = !atMax;
  }

  function addRow(root) {
    var body = root.querySelector("[data-formset-body]");
    var tpl = root.querySelector("[data-formset-empty]");
    var total = root.querySelector('[name$="-TOTAL_FORMS"]');
    if (!body || !tpl || !total) return;
    var maxAttr = root.getAttribute("data-formset-max");
    var maxInput = root.querySelector('[name$="-MAX_NUM_FORMS"]');
    var max = maxAttr ? parseInt(maxAttr, 10) : (maxInput && maxInput.value !== "" ? parseInt(maxInput.value, 10) : Infinity);
    var index = parseInt(total.value, 10) || 0;
    if (isFinite(max) && index >= max) {
      updateAddState(root);
      return;
    }
    var html = tpl.innerHTML.replace(/__prefix__/g, String(index));
    var wrap = document.createElement("div");
    wrap.innerHTML = html.trim();
    var row = wrap.firstElementChild;
    if (!row) return;
    body.appendChild(row);
    total.value = String(index + 1);
    updateAddState(root);
    var focus = row.querySelector("input:not([type=hidden]), textarea, select");
    if (focus) focus.focus();
  }

  function bindRedirectPreview(root) {
    var input = root.querySelector('input[type="url"], input[name$="redirect_url"]');
    var target = root.querySelector("[data-redirect-target]");
    var flow = root.querySelector("[data-redirect-flow]");
    var empty = root.querySelector("[data-redirect-empty]");
    if (!input || !target) return;
    function sync() {
      var value = (input.value || "").trim();
      var ok = /^https:\/\//i.test(value);
      target.textContent = ok ? value : "—";
      if (ok) {
        target.setAttribute("href", value);
        target.removeAttribute("aria-disabled");
      } else {
        target.setAttribute("href", "#");
        target.setAttribute("aria-disabled", "true");
      }
      if (flow) flow.hidden = !ok;
      if (empty) empty.hidden = ok;
    }
    input.addEventListener("input", sync);
    input.addEventListener("change", sync);
    sync();
  }

  document.querySelectorAll("[data-formset]").forEach(function (root) {
    updateAddState(root);
  });

  document.querySelectorAll("[data-redirect-box]").forEach(bindRedirectPreview);

  document.addEventListener("click", function (e) {
    var btn = closest(e.target, "[data-formset-add]");
    if (!btn || btn.disabled) return;
    var root = closest(btn, "[data-formset]");
    if (root) addRow(root);
  });
})();
