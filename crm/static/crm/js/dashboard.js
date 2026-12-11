(function () {
  "use strict";

  var body = document.body;
  var csrf = (document.querySelector('meta[name="csrf-token"]') || {}).content || "";
  var mobileQuery = window.matchMedia("(max-width: 1024px)");

  function $(sel, ctx) { return (ctx || document).querySelector(sel); }
  function $$(sel, ctx) { return Array.prototype.slice.call((ctx || document).querySelectorAll(sel)); }

  /* Sidebar ------------------------------------------------------------ */
  var sidebar = $("#d-sidebar");
  var backdrop = $(".d-backdrop");
  var openBtn = $("[data-sidebar-open]");
  function syncInert() {
    if (!sidebar) return;
    var hidden = mobileQuery.matches && !body.classList.contains("nav-open");
    if (hidden) sidebar.setAttribute("inert", ""); else sidebar.removeAttribute("inert");
  }

  function openNav() {
    body.classList.add("nav-open");
    if (backdrop) backdrop.hidden = false;
    if (openBtn) openBtn.setAttribute("aria-expanded", "true");
    syncInert();
    var first = $(".d-nav__link.is-active", sidebar) || $(".d-nav__link", sidebar);
    if (first) first.focus();
  }

  function closeNav(returnFocus) {
    if (!body.classList.contains("nav-open")) return;
    body.classList.remove("nav-open");
    if (backdrop) backdrop.hidden = true;
    if (openBtn) openBtn.setAttribute("aria-expanded", "false");
    syncInert();
    if (returnFocus && openBtn) openBtn.focus();
  }

  var railBtns = $$("[data-sidebar-rail]");
  function setRail(on) {
    body.classList.toggle("d-rail", !!on);
    try { localStorage.setItem("crm-sidebar-rail", on ? "1" : "0"); } catch (e) {}
    railBtns.forEach(function (btn) {
      btn.setAttribute("aria-pressed", on ? "true" : "false");
      btn.setAttribute("aria-label", on ? "Expand sidebar" : "Collapse sidebar");
      btn.setAttribute("title", on ? "Expand sidebar" : "Collapse sidebar");
    });
  }
  try { if (localStorage.getItem("crm-sidebar-rail") === "1") setRail(true); } catch (e) {}
  railBtns.forEach(function (btn) {
    btn.addEventListener("click", function (event) {
      event.preventDefault();
      if (mobileQuery.matches) closeNav(true);
      else setRail(!body.classList.contains("d-rail"));
    });
  });

  if (openBtn) openBtn.addEventListener("click", function () {
    if (mobileQuery.matches) openNav();
    else setRail(!body.classList.contains("d-rail"));
  });
  $$("[data-sidebar-close]").forEach(function (el) { el.addEventListener("click", function () { closeNav(true); }); });
  mobileQuery.addEventListener("change", function () { closeNav(false); syncInert(); });
  syncInert();

  var groupState = {};
  try { groupState = JSON.parse(localStorage.getItem("crm-nav-groups") || "{}"); } catch (e) {}
  $$("[data-nav-group]").forEach(function (group) {
    var key = group.getAttribute("data-nav-group");
    var btn = $(".d-nav__heading", group);
    if (!btn) return;
    var hasActive = !!$(".is-active", group);
    if (groupState[key] === false && !hasActive) btn.setAttribute("aria-expanded", "false");
    btn.addEventListener("click", function () {
      var expanded = btn.getAttribute("aria-expanded") !== "false";
      btn.setAttribute("aria-expanded", expanded ? "false" : "true");
      groupState[key] = !expanded;
      try { localStorage.setItem("crm-nav-groups", JSON.stringify(groupState)); } catch (e) {}
    });
  });

  /* Popovers (profile menu, notifications) ------------------------------ */
  var openPop = null;

  function closePop(returnFocus) {
    if (!openPop) return;
    var trigger = openPop.trigger;
    openPop.panel.hidden = true;
    trigger.setAttribute("aria-expanded", "false");
    openPop = null;
    if (returnFocus) trigger.focus();
  }

  function showPop(trigger, panel, onOpen) {
    if (openPop && openPop.panel === panel) { closePop(true); return; }
    closePop(false);
    panel.hidden = false;
    trigger.setAttribute("aria-expanded", "true");
    openPop = { trigger: trigger, panel: panel };
    if (onOpen) onOpen(panel);
    var focusable = $("a, button, input", panel);
    if (focusable && !onOpen) focusable.focus();
  }

  $$("[data-pop-toggle]").forEach(function (trigger) {
    var panel = document.getElementById(trigger.getAttribute("aria-controls"));
    trigger.addEventListener("click", function () { showPop(trigger, panel); });
  });

  document.addEventListener("click", function (event) {
    if (openPop && !openPop.panel.contains(event.target) && !openPop.trigger.contains(event.target)) closePop(false);
  });

  document.addEventListener("keydown", function (event) {
    if (event.key === "Escape") {
      if (openPop) { closePop(true); return; }
      closeNav(true);
    }
    if ((event.ctrlKey || event.metaKey) && (event.key === "k" || event.key === "K")) {
      var search = $("#d-search-input");
      if (search) { event.preventDefault(); search.focus(); search.select(); }
    }
  });

  document.addEventListener("keydown", function (event) {
    if (!openPop || !["ArrowDown", "ArrowUp"].includes(event.key) || openPop.panel.getAttribute("role") !== "menu") return;
    var items = $$('[role="menuitem"]', openPop.panel);
    var index = items.indexOf(document.activeElement);
    event.preventDefault();
    var next = event.key === "ArrowDown" ? (index + 1) % items.length : (index - 1 + items.length) % items.length;
    items[next].focus();
  });

  /* Notifications ------------------------------------------------------ */
  var bell = $("[data-notif-toggle]");
  var notifPanel = $("#d-notif-panel");
  var notifBody = $("[data-notif-body]");

  function setUnread(count) {
    $$("[data-unread-count]").forEach(function (badge) {
      badge.textContent = count > 99 ? "99+" : String(count);
      badge.hidden = !count;
    });
    if (bell) bell.setAttribute("aria-label", count ? "Notifications, " + count + " unread" : "Notifications");
  }

  function loadPanel() {
    if (!bell || !notifBody) return;
    notifBody.setAttribute("aria-busy", "true");
    fetch(bell.getAttribute("data-panel-url"), { headers: { "X-Requested-With": "XMLHttpRequest" }, credentials: "same-origin" })
      .then(function (res) {
        if (res.status === 403) throw new Error("denied");
        if (!res.ok) throw new Error("failed");
        return res.json();
      })
      .then(function (data) {
        notifBody.innerHTML = data.html;
        setUnread(data.unread);
      })
      .catch(function () {
        notifBody.innerHTML = '<p class="d-notif-panel__loading">Notifications could not be loaded. <a href="' +
          ($(".d-notif-panel__foot") || {}).href + '">Open the notifications page</a>.</p>';
      })
      .finally(function () { notifBody.removeAttribute("aria-busy"); });
  }

  if (bell && notifPanel) {
    bell.addEventListener("click", function () { showPop(bell, notifPanel, loadPanel); });
  }

  document.addEventListener("submit", function (event) {
    var form = event.target.closest("[data-ajax-form]");
    if (!form || !window.fetch) return;
    event.preventDefault();
    var kind = form.getAttribute("data-ajax-form");
    var button = form.querySelector("button[type=submit]");
    if (button) button.disabled = true;
    fetch(form.action, {
      method: "POST",
      body: new FormData(form),
      headers: { "X-Requested-With": "XMLHttpRequest", "X-CSRFToken": csrf },
      credentials: "same-origin"
    })
      .then(function (res) {
        if (!res.ok) throw new Error(String(res.status));
        return res.json();
      })
      .then(function (data) {
        setUnread(data.unread);
        var item = form.closest("[data-notif]");
        if (kind === "read-all") {
          $$(".notif.is-unread").forEach(function (el) { el.classList.remove("is-unread"); });
          $$('[data-ajax-form="read"]').forEach(function (el) { el.remove(); });
          toast("success", "All notifications marked as read.");
        } else if (kind === "dismiss" && item) {
          var id = item.getAttribute("data-notif");
          $$('[data-notif="' + id + '"]').forEach(function (el) { el.remove(); });
          toast("success", "Notification dismissed.");
        } else if (kind === "read" && item) {
          var nid = item.getAttribute("data-notif");
          $$('[data-notif="' + nid + '"]').forEach(function (el) {
            el.classList.remove("is-unread");
            var readForm = el.querySelector('[data-ajax-form="read"]');
            if (readForm) readForm.remove();
          });
        }
      })
      .catch(function () {
        if (button) button.disabled = false;
        toast("error", "That action could not be completed. Please refresh and try again.");
      });
  });

  /* Toasts ------------------------------------------------------------- */
  function dismissToast(el) {
    if (!el || el.classList.contains("is-leaving")) return;
    el.classList.add("is-leaving");
    setTimeout(function () { el.remove(); }, 220);
  }

  function armToast(el) {
    var close = $("[data-toast-close]", el);
    if (close) close.addEventListener("click", function () { dismissToast(el); });
    if (el.hasAttribute("data-toast-sticky")) return;
    var timer = setTimeout(function () { dismissToast(el); }, 6000);
    el.addEventListener("mouseenter", function () { clearTimeout(timer); });
    el.addEventListener("focusin", function () { clearTimeout(timer); });
  }

  function toast(level, text) {
    var region = $('[data-toast-region="' + (level === "error" ? "assertive" : "polite") + '"]');
    if (!region) return;
    var icon = { success: "check-circle", warning: "alert", info: "info", error: "x-circle" }[level] || "info";
    var el = document.createElement("div");
    el.className = "toast toast--" + level;
    el.setAttribute("data-toast", "");
    if (level === "error") el.setAttribute("data-toast-sticky", "");
    el.innerHTML = '<span class="toast__icon"><svg class="i" width="20" height="20" aria-hidden="true"><use href="#i-' + icon + '"></use></svg></span>' +
      '<p class="toast__text"></p><button type="button" class="toast__close" data-toast-close aria-label="Dismiss message">' +
      '<svg class="i" width="16" height="16" aria-hidden="true"><use href="#i-x"></use></svg></button>';
    el.querySelector(".toast__text").textContent = text;
    region.appendChild(el);
    armToast(el);
  }
  window.crmToast = toast;
  $$("[data-toast]").forEach(armToast);

  /* Date range --------------------------------------------------------- */
  var rangeForm = $("[data-range-form]");
  if (rangeForm) {
    var select = $("[data-range-select]", rangeForm);
    var custom = $("[data-range-custom]", rangeForm);
    select.addEventListener("change", function () {
      if (select.value === "custom") {
        custom.hidden = false;
        var start = $("input[name=start]", custom);
        if (start) start.focus();
        return;
      }
      custom.hidden = true;
      $$("input", custom).forEach(function (input) { input.disabled = true; });
      rangeForm.submit();
    });
  }

  /* Confirmations ------------------------------------------------------ */
  document.addEventListener("submit", function (event) {
    var form = event.target;
    var message = form.getAttribute && form.getAttribute("data-confirm");
    if (message && !window.confirm(message)) event.preventDefault();
  }, true);

  /* Auto-submit filters ------------------------------------------------ */
  $$("[data-autosubmit]").forEach(function (el) {
    el.addEventListener("change", function () { el.form.submit(); });
  });

  /* Line chart --------------------------------------------------------- */
  var NS = "http://www.w3.org/2000/svg";
  function svgEl(name, attrs) {
    var el = document.createElementNS(NS, name);
    Object.keys(attrs || {}).forEach(function (key) { el.setAttribute(key, attrs[key]); });
    return el;
  }

  function niceMax(value) {
    if (value <= 4) return 4;
    var pow = Math.pow(10, Math.floor(Math.log10(value)));
    var steps = [1, 2, 2.5, 5, 10];
    for (var i = 0; i < steps.length; i++) {
      if (steps[i] * pow >= value) return steps[i] * pow;
    }
    return 10 * pow;
  }

  function drawLine(container) {
    var source = document.getElementById(container.getAttribute("data-line-chart"));
    if (!source) return;
    var points = JSON.parse(source.textContent);
    if (!points.length) return;
    var width = container.clientWidth || 600;
    var height = container.clientHeight || 240;
    var pad = { top: 12, right: 12, bottom: 28, left: 34 };
    var plotW = width - pad.left - pad.right;
    var plotH = height - pad.top - pad.bottom;
    var max = niceMax(Math.max.apply(null, points.map(function (p) { return p.value; })));
    var stepX = points.length > 1 ? plotW / (points.length - 1) : 0;

    function x(i) { return pad.left + (points.length > 1 ? i * stepX : plotW / 2); }
    function y(v) { return pad.top + plotH - (v / max) * plotH; }

    var svg = svgEl("svg", { viewBox: "0 0 " + width + " " + height, "aria-hidden": "true", focusable: "false" });
    var defs = svgEl("defs");
    var grad = svgEl("linearGradient", { id: "trend-fill", x1: "0", x2: "0", y1: "0", y2: "1" });
    grad.appendChild(svgEl("stop", { offset: "0%", "stop-color": "#3B82F6", "stop-opacity": ".35" }));
    grad.appendChild(svgEl("stop", { offset: "100%", "stop-color": "#3B82F6", "stop-opacity": "0.02" }));
    defs.appendChild(grad);
    svg.appendChild(defs);

    for (var g = 0; g <= 4; g++) {
      var gv = (max / 4) * g;
      var gy = y(gv);
      svg.appendChild(svgEl("line", { x1: pad.left, x2: width - pad.right, y1: gy, y2: gy, class: "grid" }));
      var label = svgEl("text", { x: pad.left - 8, y: gy + 4, "text-anchor": "end", class: "axis" });
      label.textContent = Number.isInteger(gv) ? gv : gv.toFixed(1);
      svg.appendChild(label);
    }

    var labelEvery = Math.max(1, Math.ceil(points.length / Math.max(2, Math.floor(plotW / 70))));
    points.forEach(function (p, i) {
      if (i % labelEvery !== 0 && i !== points.length - 1) return;
      if (i !== points.length - 1 && points.length - 1 - i < labelEvery / 2) return;
      var t = svgEl("text", { x: x(i), y: height - 6, "text-anchor": "middle", class: "axis" });
      t.textContent = p.label;
      svg.appendChild(t);
    });

    var d = points.map(function (p, i) { return (i ? "L" : "M") + x(i).toFixed(1) + " " + y(p.value).toFixed(1); }).join(" ");
    var area = d + " L" + x(points.length - 1).toFixed(1) + " " + (pad.top + plotH) + " L" + x(0).toFixed(1) + " " + (pad.top + plotH) + " Z";
    svg.appendChild(svgEl("path", { d: area, class: "area" }));
    svg.appendChild(svgEl("path", { d: d, class: "line" }));

    if (points.length <= 45) {
      points.forEach(function (p, i) {
        if (p.value) svg.appendChild(svgEl("circle", { cx: x(i), cy: y(p.value), r: 3.5, class: "dot" }));
      });
    }

    var tip = document.createElement("div");
    tip.className = "chart-tip";
    tip.hidden = true;
    var marker = svgEl("circle", { r: 5, class: "dot", style: "display:none" });
    svg.appendChild(marker);
    var hit = svgEl("rect", { x: pad.left, y: pad.top, width: plotW, height: plotH, class: "hit" });
    svg.appendChild(hit);

    function showAt(clientX) {
      var rect = svg.getBoundingClientRect();
      var scale = width / rect.width;
      var px = (clientX - rect.left) * scale;
      var i = points.length > 1 ? Math.round((px - pad.left) / stepX) : 0;
      i = Math.max(0, Math.min(points.length - 1, i));
      var p = points[i];
      marker.setAttribute("cx", x(i));
      marker.setAttribute("cy", y(p.value));
      marker.style.display = "";
      tip.innerHTML = "";
      var strong = document.createElement("strong");
      strong.textContent = p.value + (p.value === 1 ? " lead" : " leads");
      tip.appendChild(strong);
      tip.appendChild(document.createTextNode(" · " + p.label));
      tip.style.left = (x(i) / scale) + "px";
      tip.style.top = (y(p.value) / scale) + "px";
      tip.hidden = false;
    }

    hit.addEventListener("pointermove", function (e) { showAt(e.clientX); });
    hit.addEventListener("pointerdown", function (e) { showAt(e.clientX); });
    hit.addEventListener("pointerleave", function () { tip.hidden = true; marker.style.display = "none"; });

    container.innerHTML = "";
    container.appendChild(svg);
    container.appendChild(tip);
  }

  /* Kanban drag-and-drop ----------------------------------------------- */
  var board = $("[data-kanban-move]");
  if (board) {
    var dragging = null;
    $$(".pipe-card[draggable]", board).forEach(function (card) {
      card.addEventListener("dragstart", function (event) {
        dragging = card;
        card.classList.add("is-dragging");
        event.dataTransfer.setData("text/plain", card.getAttribute("data-lead-id"));
        event.dataTransfer.effectAllowed = "move";
      });
      card.addEventListener("dragend", function () {
        card.classList.remove("is-dragging");
        dragging = null;
        $$(".pipe-col", board).forEach(function (col) { col.classList.remove("is-drop"); });
      });
    });
    $$(".pipe-col", board).forEach(function (col) {
      col.addEventListener("dragover", function (event) {
        event.preventDefault();
        col.classList.add("is-drop");
      });
      col.addEventListener("dragleave", function () { col.classList.remove("is-drop"); });
      col.addEventListener("drop", function (event) {
        event.preventDefault();
        col.classList.remove("is-drop");
        if (!dragging) return;
        var stage = col.getAttribute("data-drop-stage");
        var id = dragging.getAttribute("data-lead-id");
        var previous = dragging.parentNode;
        if (dragging.getAttribute("data-stage") === stage) return;
        if (stage === "won" && !window.confirm("Mark this lead as converted?")) return;
        col.appendChild(dragging);
        var body = new URLSearchParams();
        body.set("stage", stage);
        fetch("/dashboard/leads/" + id + "/stage/", {
          method: "POST",
          headers: {
            "Content-Type": "application/x-www-form-urlencoded",
            "X-CSRFToken": csrf,
            "X-Requested-With": "XMLHttpRequest",
          },
          body: body.toString(),
        }).then(function (res) { return res.json().then(function (data) { return { ok: res.ok && data.ok, data: data }; }); })
          .then(function (result) {
            if (!result.ok) {
              previous.appendChild(dragging);
              window.alert((result.data && result.data.error) || "The stage was not updated.");
              return;
            }
            dragging.setAttribute("data-stage", result.data.stage);
          })
          .catch(function () {
            previous.appendChild(dragging);
            window.alert("The stage was not updated.");
          });
      });
    });
  }

  function drawBars(container) {
    var node = document.getElementById(container.getAttribute("data-bar-chart"));
    if (!node) return;
    var items = [];
    try { items = JSON.parse(node.textContent); } catch (e) { return; }
    var max = 1;
    items.forEach(function (item) { if (item.value > max) max = item.value; });
    container.innerHTML = "";
    items.forEach(function (item) {
      var row = document.createElement("div");
      row.className = "bar-row";
      var label = document.createElement("span");
      label.className = "bar-row__label";
      label.textContent = item.label || "Unknown";
      var track = document.createElement("div");
      track.className = "bar-row__track";
      var fill = document.createElement("i");
      fill.style.width = Math.max(4, Math.round((item.value / max) * 100)) + "%";
      fill.style.background = item.color || "#2563EB";
      track.appendChild(fill);
      var val = document.createElement("span");
      val.className = "bar-row__val";
      val.textContent = String(item.value);
      row.appendChild(label);
      row.appendChild(track);
      row.appendChild(val);
      container.appendChild(row);
    });
  }
  $$("[data-bar-chart]").forEach(drawBars);

  var charts = $$("[data-line-chart]");
  charts.forEach(drawLine);
  if (charts.length && "ResizeObserver" in window) {
    var resizeTimer;
    var observer = new ResizeObserver(function () {
      clearTimeout(resizeTimer);
      resizeTimer = setTimeout(function () { charts.forEach(drawLine); }, 120);
    });
    charts.forEach(function (c) { observer.observe(c); });
  }

  /* Photo upload widgets (logo, OG, heroes, floor plans, etc.) ---------- */
  var PHOTO_TYPES = ["image/jpeg", "image/png", "image/webp", "image/gif"];
  var PHOTO_MAX = 5 * 1024 * 1024;
  $$("[data-photo]").forEach(function (wrap) {
    if (wrap.getAttribute("data-photo-bound") === "1") return;
    wrap.setAttribute("data-photo-bound", "1");
    var input = $("[data-photo-input]", wrap);
    var preview = $("[data-photo-preview]", wrap);
    var status = $("[data-photo-status]", wrap);
    var btn = $("[data-photo-btn]", wrap);
    var clearBox = wrap.querySelector('input[type="checkbox"][name$="-clear"]');
    var removeLabel = wrap.querySelector(".d-photo__remove");
    if (!input) return;
    var lastUrl = "";
    var accept = (input.getAttribute("accept") || "").toLowerCase();
    var webpOnly = accept.indexOf("image/webp") !== -1 && accept.indexOf("jpeg") === -1 && accept.indexOf("png") === -1;
    function setEmpty() {
      if (preview) {
        preview.hidden = true;
        preview.removeAttribute("src");
      }
      if (status) {
        status.textContent = clearBox && clearBox.checked
          ? "Marked for removal — click Save to clear this photo."
          : "No photo yet. Click Upload photo to add one.";
        status.classList.remove("is-ready");
      }
      if (btn) btn.textContent = "Upload photo";
    }
    function markCleared(on) {
      if (!clearBox) return;
      clearBox.checked = !!on;
      if (on) {
        if (input) input.value = "";
        setEmpty();
        wrap.classList.add("is-cleared");
      } else {
        wrap.classList.remove("is-cleared");
        if (status && !(preview && preview.getAttribute("src"))) {
          status.textContent = "No photo yet. Click Upload photo to add one.";
        }
      }
    }
    if (btn && btn.tagName === "BUTTON") {
      btn.addEventListener("click", function (e) {
        e.preventDefault();
        e.stopPropagation();
        input.click();
      });
    }
    if (clearBox) {
      clearBox.addEventListener("change", function () {
        markCleared(clearBox.checked);
      });
    }
    if (removeLabel && clearBox) {
      removeLabel.addEventListener("click", function () {
        // Let the checkbox toggle, then sync preview on next tick.
        setTimeout(function () {
          markCleared(clearBox.checked);
        }, 0);
      });
    }
    input.addEventListener("change", function () {
      if (lastUrl) URL.revokeObjectURL(lastUrl);
      lastUrl = "";
      var file = input.files && input.files[0];
      if (!file) {
        setEmpty();
        return;
      }
      if (clearBox) {
        clearBox.checked = false;
        wrap.classList.remove("is-cleared");
      }
      var isWebp = file.type === "image/webp" || /\.webp$/i.test(file.name || "");
      var okType = webpOnly
        ? isWebp
        : (PHOTO_TYPES.indexOf(file.type) !== -1 || /^image\//.test(file.type));
      var okSize = file.size <= PHOTO_MAX;
      if (!okType || !okSize) {
        if (preview) preview.hidden = true;
        if (status) {
          status.textContent = !okType
            ? (webpOnly ? "Banner must be a WebP image." : "Use JPG, PNG or WebP.")
            : "Image must be 5 MB or smaller.";
          status.classList.remove("is-ready");
        }
        if (btn) btn.textContent = "Upload photo";
        input.value = "";
        return;
      }
      lastUrl = URL.createObjectURL(file);
      if (preview) {
        preview.src = lastUrl;
        preview.hidden = false;
      }
      if (status) {
        status.textContent = "Ready: " + file.name + " (" + (file.size / 1048576).toFixed(1) + " MB)";
        status.classList.add("is-ready");
      }
      if (btn) btn.textContent = "Change photo";
    });
  });
})();