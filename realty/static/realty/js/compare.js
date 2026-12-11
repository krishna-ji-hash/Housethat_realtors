(function () {
  var picker = document.querySelector(".cmp-picker");
  var input = document.getElementById("cmp-q");
  var hidden = document.getElementById("cmp-add");
  var list = document.getElementById("cmp-suggest");
  var active = -1;
  var results = [];

  function closeList() {
    if (!list) return;
    list.hidden = true;
    list.innerHTML = "";
    if (input) input.setAttribute("aria-expanded", "false");
    active = -1;
  }

  function choose(item) {
    if (!hidden || !input) return;
    hidden.value = item.slug;
    input.value = item.name;
    closeList();
  }

  function render(items) {
    results = items;
    active = -1;
    if (!list) return;
    list.innerHTML = "";
    if (!items.length) {
      closeList();
      return;
    }
    items.forEach(function (item, index) {
      var li = document.createElement("li");
      var button = document.createElement("button");
      button.type = "button";
      button.setAttribute("role", "option");
      button.innerHTML = "<strong></strong><span></span>";
      button.querySelector("strong").textContent = item.name;
      var rera = (item.rera || "").trim();
      button.querySelector("span").textContent = item.place + (rera ? " · RERA " + rera : "");
      button.addEventListener("click", function () { choose(item); });
      li.appendChild(button);
      list.appendChild(li);
      button.dataset.index = String(index);
    });
    list.hidden = false;
    input.setAttribute("aria-expanded", "true");
  }

  if (picker && input && list) {
    var timer = 0;
    input.addEventListener("input", function () {
      hidden.value = "";
      window.clearTimeout(timer);
      var query = input.value.trim();
      if (query.length < 1) {
        closeList();
        return;
      }
      timer = window.setTimeout(function () {
        fetch(picker.getAttribute("data-search-url") + "?q=" + encodeURIComponent(query), { headers: { "X-Requested-With": "XMLHttpRequest" } })
          .then(function (response) { return response.json(); })
          .then(function (data) { render(data.results || []); })
          .catch(function () { closeList(); });
      }, 180);
    });
    input.addEventListener("keydown", function (event) {
      var options = list.querySelectorAll("button");
      if (event.key === "ArrowDown" || event.key === "ArrowUp") {
        if (!options.length) return;
        event.preventDefault();
        active = event.key === "ArrowDown" ? Math.min(options.length - 1, active + 1) : Math.max(0, active - 1);
        options.forEach(function (option, index) { option.classList.toggle("is-active", index === active); });
      } else if (event.key === "Enter" && active >= 0 && results[active]) {
        event.preventDefault();
        choose(results[active]);
      } else if (event.key === "Escape") {
        closeList();
      }
    });
    picker.addEventListener("submit", function (event) {
      if (!hidden.value && results.length === 1) hidden.value = results[0].slug;
      if (!hidden.value) {
        event.preventDefault();
        input.focus();
      }
    });
    document.addEventListener("click", function (event) {
      if (!picker.contains(event.target)) closeList();
    });
  }

  var advice = document.getElementById("cmp-advice-dialog");
  var intentField = advice ? advice.querySelector("[data-intent-field]") : null;
  var visitRow = advice ? advice.querySelector("[data-visit-row]") : null;
  var visitDate = document.getElementById("cmp-date");

  function openAdvice(intent) {
    if (!advice || typeof advice.showModal !== "function") return;
    if (intentField) intentField.value = intent === "site_visit" ? "site_visit" : "callback";
    if (visitRow) visitRow.hidden = intent !== "site_visit";
    if (visitDate) visitDate.required = intent === "site_visit";
    var title = document.getElementById("cmp-advice-title");
    if (title) title.textContent = intent === "site_visit" ? "Schedule a Site Visit" : "Get Expert Advice";
    advice.showModal();
  }

  document.querySelectorAll("[data-open-advice]").forEach(function (button) {
    button.addEventListener("click", function () {
      openAdvice(button.getAttribute("data-intent") || "callback");
    });
  });

  var plansDialog = document.getElementById("cmp-plans");
  var plansBody = document.getElementById("cmp-plans-body");
  var plansTitle = document.getElementById("cmp-plans-title");
  var plansNode = document.getElementById("cmp-plans-data");
  var plans = {};
  if (plansNode) {
    try { plans = JSON.parse(plansNode.textContent || "{}"); } catch (error) { plans = {}; }
  }

  function samplePlan() {
    return '<svg viewBox="0 0 320 180" aria-hidden="true"><rect x="8" y="8" width="304" height="164" rx="8"/><path d="M8 96h150v76M158 28h90v70M248 28h64M40 8v48M40 56h70"/></svg>';
  }

  document.querySelectorAll("[data-plans]").forEach(function (button) {
    button.addEventListener("click", function () {
      if (!plansDialog || !plansBody) return;
      var slug = button.getAttribute("data-plans");
      var items = plans[slug] || [];
      var heading = button.getAttribute("data-name") || "";
      if (plansTitle) plansTitle.textContent = heading ? heading + " floor plans" : "Floor plans";
      if (!items.length) {
        plansBody.innerHTML = '<p>Floor plans have not been uploaded for this project.</p>';
      } else {
        plansBody.innerHTML = '<div class="cmp-gallery"></div>';
        var gallery = plansBody.querySelector(".cmp-gallery");
        items.forEach(function (item) {
          var figure = document.createElement("figure");
          if (item.image) {
            var img = document.createElement("img");
            img.src = item.image;
            img.alt = item.title || "Floor plan";
            figure.appendChild(img);
          } else {
            figure.insertAdjacentHTML("beforeend", samplePlan());
          }
          var caption = document.createElement("figcaption");
          caption.textContent = item.sample
            ? "Sample layout for this preview. It is not a developer drawing."
            : (item.title || "Floor plan");
          figure.appendChild(caption);
          gallery.appendChild(figure);
        });
      }
      plansDialog.showModal();
    });
  });

  document.querySelectorAll("dialog [data-close]").forEach(function (button) {
    button.addEventListener("click", function () {
      var dialog = button.closest("dialog");
      if (dialog) dialog.close();
    });
  });

  var frame = document.querySelector("[data-design-map]");
  var boxes = [
    "77.40,28.36,77.58,28.48",
    "77.43,28.39,77.54,28.46",
    "77.455,28.40,77.515,28.445"
  ];
  var zoom = 1;
  document.querySelectorAll("[data-zoom]").forEach(function (button) {
    button.addEventListener("click", function () {
      if (!frame) return;
      zoom = Math.max(0, Math.min(boxes.length - 1, zoom + Number(button.getAttribute("data-zoom"))));
      var parts = boxes[zoom].split(",");
      frame.src = "https://www.openstreetmap.org/export/embed.html?bbox=" + encodeURIComponent(parts[0]) + "%2C" + encodeURIComponent(parts[1]) + "%2C" + encodeURIComponent(parts[2]) + "%2C" + encodeURIComponent(parts[3]) + "&layer=mapnik";
    });
  });

  document.querySelectorAll("[data-map-tab]").forEach(function (tab) {
    tab.addEventListener("click", function () {
      var slug = tab.getAttribute("data-map-tab") || "";
      document.querySelectorAll("[data-map-tab]").forEach(function (item) {
        item.setAttribute("aria-selected", item === tab ? "true" : "false");
      });
      document.querySelectorAll("[data-pin]").forEach(function (pin) {
        pin.hidden = Boolean(slug) && pin.getAttribute("data-pin") !== slug;
      });
      if (window.cmpMarkers && window.cmpMap) {
        var bounds = [];
        window.cmpMarkers.forEach(function (marker) {
          var show = !slug || marker.slug === slug;
          if (show) {
            marker.addTo(window.cmpMap);
            bounds.push(marker.getLatLng());
          } else {
            marker.remove();
          }
        });
        if (bounds.length === 1) window.cmpMap.setView(bounds[0], 14);
        else if (bounds.length) window.cmpMap.fitBounds(bounds, { padding: [24, 24] });
      }
    });
  });

  var navLinks = Array.prototype.slice.call(document.querySelectorAll(".cmp-nav a"));
  if ("IntersectionObserver" in window && navLinks.length) {
    var observer = new IntersectionObserver(function (entries) {
      entries.forEach(function (entry) {
        if (!entry.isIntersecting) return;
        var id = entry.target.id;
        navLinks.forEach(function (link) {
          link.classList.toggle("is-current", link.getAttribute("href") === "#" + id);
        });
      });
    }, { rootMargin: "-40% 0px -50% 0px", threshold: 0.2 });
    navLinks.forEach(function (link) {
      var href = link.getAttribute("href") || "";
      var id = href.charAt(0) === "#" ? href.slice(1) : "";
      var target = id ? document.getElementById(id) : null;
      if (!target && id && window.CSS && typeof CSS.escape === "function") {
        target = document.querySelector("#" + CSS.escape(id));
      }
      if (target) observer.observe(target);
    });
  }

  var canvas = document.querySelector("[data-compare-map]");
  var mapNode = document.getElementById("cmp-map-data");
  if (!canvas || !mapNode || typeof L === "undefined") return;
  var places = [];
  try { places = JSON.parse(mapNode.textContent || "[]"); } catch (error) { places = []; }
  if (!places.length) return;
  var map = L.map(canvas, { scrollWheelZoom: false });
  window.cmpMap = map;
  L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", { attribution: "&copy; OpenStreetMap" }).addTo(map);
  function escapeHtml(value) {
    return String(value).replace(/[&<>"']/g, function (ch) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[ch];
    });
  }
  var bounds = [];
  window.cmpMarkers = places.map(function (place) {
    var marker = L.marker([place.lat, place.lon]);
    marker.slug = place.slug;
    marker.bindPopup('<a href="' + escapeHtml(place.url) + '">' + escapeHtml(place.name) + "</a>");
    marker.addTo(map);
    bounds.push([place.lat, place.lon]);
    return marker;
  });
  if (bounds.length === 1) map.setView(bounds[0], 13);
  else map.fitBounds(bounds, { padding: [24, 24] });
  window.setTimeout(function () { map.invalidateSize(); }, 200);
})();
