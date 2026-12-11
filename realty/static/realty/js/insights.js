(function () {
  function targetFromHash(href) {
    if (!href || href.charAt(0) !== "#") return null;
    var id = href.slice(1);
    if (!id) return null;
    // IDs may start with a digit (legacy “2 BHK…” headings). getElementById accepts those;
    // raw querySelector("#2-…") throws a DomException.
    var byId = document.getElementById(id);
    if (byId) return byId;
    if (window.CSS && typeof CSS.escape === "function") {
      return document.querySelector("#" + CSS.escape(id));
    }
    return null;
  }

  var toc = document.querySelectorAll(".ins-toc a");
  var headings = [];
  toc.forEach(function (link) {
    var target = targetFromHash(link.getAttribute("href"));
    if (target) headings.push({ link: link, target: target });
  });
  if (headings.length && "IntersectionObserver" in window) {
    var observer = new IntersectionObserver(function (entries) {
      entries.forEach(function (entry) {
        if (!entry.isIntersecting) return;
        headings.forEach(function (item) {
          item.link.classList.toggle("is-on", item.target === entry.target);
        });
      });
    }, { rootMargin: "-20% 0px -70% 0px", threshold: 0.1 });
    headings.forEach(function (item) { observer.observe(item.target); });
  }
  var dialog = document.getElementById("ins-advice");
  document.querySelectorAll("[data-open-advice]").forEach(function (button) {
    button.addEventListener("click", function () {
      if (dialog && dialog.showModal) dialog.showModal();
    });
  });
  document.querySelectorAll("dialog [data-close]").forEach(function (button) {
    button.addEventListener("click", function () {
      var node = button.closest("dialog");
      if (node) node.close();
    });
  });
})();
