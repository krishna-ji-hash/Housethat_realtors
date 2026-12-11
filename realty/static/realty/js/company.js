(function () {
  var form = document.querySelector("[data-contact-form]");
  if (form) {
    form.addEventListener("submit", function () {
      var btn = form.querySelector("button[type=submit]");
      if (btn && form.checkValidity()) {
        btn.disabled = true;
        btn.textContent = "Sending…";
      }
    });
  }
  var links = document.querySelectorAll(".co-toc a");
  if (!links.length) return;
  var ids = [];
  links.forEach(function (a) {
    var id = a.getAttribute("href").slice(1);
    if (id) ids.push(id);
  });
  function mark() {
    var current = ids[0];
    ids.forEach(function (id) {
      var el = document.getElementById(id);
      if (el && el.getBoundingClientRect().top < 140) current = id;
    });
    links.forEach(function (a) {
      a.classList.toggle("is-on", a.getAttribute("href") === "#" + current);
    });
  }
  document.addEventListener("scroll", mark, { passive: true });
  mark();
})();
