(function () {
  var frame = document.querySelector("[data-builder-video]");
  if (frame) {
    var play = frame.querySelector("[data-play]");
    if (play) {
      play.addEventListener("click", function () {
        var src = frame.getAttribute("data-src");
        if (!src) return;
        var iframe = document.createElement("iframe");
        iframe.src = src + (src.indexOf("?") === -1 ? "?" : "&") + "autoplay=1";
        iframe.title = play.getAttribute("data-title") || "Builder video";
        iframe.allow = "accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture";
        iframe.allowFullscreen = true;
        frame.replaceChildren(iframe);
      });
    }
  }

  var cards = Array.prototype.slice.call(document.querySelectorAll(".bp-pcard"));
  var filterButtons = Array.prototype.slice.call(document.querySelectorAll("[data-filter]"));
  var empty = document.querySelector(".bp-filter-empty");

  function applyFilter(status) {
    var shown = 0;
    cards.forEach(function (card) {
      var city = card.getAttribute("data-city-hidden") || "";
      var statusOk = !status || status === "all" || card.getAttribute("data-status") === status;
      var cityOk = !city || card.getAttribute("data-city") === city;
      var visible = statusOk && cityOk;
      card.hidden = !visible;
      if (visible) shown += 1;
    });
    if (empty) empty.hidden = shown !== 0 || !cards.length;
    filterButtons.forEach(function (button) {
      button.setAttribute("aria-pressed", button.getAttribute("data-filter") === (status || "all") ? "true" : "false");
    });
  }

  filterButtons.forEach(function (button) {
    button.addEventListener("click", function () {
      applyFilter(button.getAttribute("data-filter"));
    });
  });

  Array.prototype.slice.call(document.querySelectorAll("[data-jump]")).forEach(function (link) {
    link.addEventListener("click", function () {
      applyFilter(link.getAttribute("data-jump"));
    });
  });

  var activeCity = "";
  var mapButtons = Array.prototype.slice.call(document.querySelectorAll(".bp-cities-tab button"));
  mapButtons.forEach(function (button) {
    button.addEventListener("click", function () {
      activeCity = button.getAttribute("data-city") || "";
      mapButtons.forEach(function (item) {
        item.setAttribute("aria-pressed", item === button ? "true" : "false");
      });
      cards.forEach(function (card) {
        card.setAttribute("data-city-hidden", activeCity);
      });
      var current = document.querySelector("[data-filter][aria-pressed='true']");
      applyFilter(current ? current.getAttribute("data-filter") : "all");
      if (window.bpMapMarkers) {
        window.bpMapMarkers.forEach(function (marker) {
          var show = !activeCity || marker.city === activeCity;
          if (show) marker.addTo(window.bpMap);
          else marker.remove();
        });
      }
    });
  });

  var canvas = document.querySelector("[data-builder-map]");
  var dataNode = document.getElementById("bp-map-data");
  if (!canvas || !dataNode || typeof L === "undefined") return;
  var places = [];
  try { places = JSON.parse(dataNode.textContent || "[]"); } catch (error) { places = []; }
  if (!places.length) return;
  var map = L.map(canvas, { scrollWheelZoom: false });
  window.bpMap = map;
  L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
    attribution: "&copy; OpenStreetMap"
  }).addTo(map);
  var bounds = [];
  function escapeHtml(value) {
    return String(value).replace(/[&<>"']/g, function (ch) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[ch];
    });
  }
  window.bpMapMarkers = places.map(function (place) {
    var marker = L.marker([place.lat, place.lon]);
    marker.city = place.city;
    marker.bindPopup('<a href="' + escapeHtml(place.url) + '">' + escapeHtml(place.name) + "</a>");
    marker.addTo(map);
    bounds.push([place.lat, place.lon]);
    return marker;
  });
  if (bounds.length === 1) map.setView(bounds[0], 13);
  else map.fitBounds(bounds, { padding: [24, 24] });
})();
