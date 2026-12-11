(function () {
  var hero = document.getElementById("pj-hero-img");
  var thumbs = document.querySelectorAll(".pj-thumbs [data-src]");
  var index = 0;
  function show(next) {
    if (!hero || !thumbs.length) return;
    index = (next + thumbs.length) % thumbs.length;
    var button = thumbs[index];
    hero.src = button.getAttribute("data-src");
    hero.alt = button.getAttribute("data-alt") || "";
    thumbs.forEach(function (item, i) { item.setAttribute("aria-selected", i === index ? "true" : "false"); });
  }
  thumbs.forEach(function (button, i) {
    button.addEventListener("click", function () { show(i); });
  });
  document.querySelectorAll("[data-hero-next]").forEach(function (button) {
    button.addEventListener("click", function () { show(index + 1); });
  });
  document.querySelectorAll("[data-hero-prev]").forEach(function (button) {
    button.addEventListener("click", function () { show(index - 1); });
  });

  document.querySelectorAll("[data-plan]").forEach(function (tab) {
    tab.addEventListener("click", function () {
      var id = tab.getAttribute("data-plan");
      document.querySelectorAll("[data-plan]").forEach(function (item) {
        item.setAttribute("aria-selected", item === tab ? "true" : "false");
      });
      document.querySelectorAll("[data-plan-panel]").forEach(function (panel) {
        panel.hidden = panel.getAttribute("data-plan-panel") !== id;
      });
    });
  });

  var form = document.getElementById("pj-enquiry");
  var schedule = document.querySelector("[data-schedule]");
  if (schedule && form) {
    schedule.addEventListener("click", function () {
      var fields = form.querySelectorAll(".pj-visit");
      var alreadyOpen = fields.length && !fields[0].hidden;
      fields.forEach(function (field) { field.hidden = false; });
      var card = document.getElementById("enquiry");
      if (card) card.scrollIntoView({ behavior: "smooth", block: "center" });
      if (alreadyOpen) {
        var confirmButton = form.querySelector("button.pj-visit");
        if (confirmButton) confirmButton.click();
      }
    });
  }

  var tabLinks = document.querySelectorAll(".pj-tabs a");
  if ("IntersectionObserver" in window && tabLinks.length) {
    var spy = new IntersectionObserver(function (entries) {
      entries.forEach(function (entry) {
        if (!entry.isIntersecting) return;
        tabLinks.forEach(function (link) {
          link.classList.toggle("is-active", link.getAttribute("href") === "#" + entry.target.id);
        });
      });
    }, { rootMargin: "-45% 0px -45% 0px" });
    tabLinks.forEach(function (link) {
      var href = link.getAttribute("href") || "";
      var id = href.charAt(0) === "#" ? href.slice(1) : "";
      var section = id ? document.getElementById(id) : null;
      if (!section && id && window.CSS && typeof CSS.escape === "function") {
        section = document.querySelector("#" + CSS.escape(id));
      }
      if (section) spy.observe(section);
    });
  }

  document.querySelectorAll("[data-pick]").forEach(function (link) {
    link.addEventListener("click", function () {
      var field = document.querySelector("[data-interest]");
      var value = link.getAttribute("data-pick");
      if (field && value) field.value = value;
    });
  });
})();
