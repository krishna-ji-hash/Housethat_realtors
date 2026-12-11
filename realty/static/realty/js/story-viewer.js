(function () {
  var root = document.querySelector("[data-story]");
  if (!root) return;
  var slides = Array.prototype.slice.call(root.querySelectorAll("[data-slide]"));
  var bars = Array.prototype.slice.call(root.querySelectorAll(".story-viewer__bars i"));
  var prevBtns = Array.prototype.slice.call(root.querySelectorAll("[data-story-prev]"));
  var nextBtns = Array.prototype.slice.call(root.querySelectorAll("[data-story-next]"));
  var index = 0;
  var timer = 0;

  function syncNav() {
    var atStart = index <= 0;
    var atEnd = index >= slides.length - 1;
    prevBtns.forEach(function (btn) {
      btn.disabled = atStart;
      btn.classList.toggle("is-disabled", atStart);
    });
    nextBtns.forEach(function (btn) {
      btn.disabled = atEnd;
      btn.classList.toggle("is-disabled", atEnd);
    });
  }

  function show(next) {
    index = Math.max(0, Math.min(slides.length - 1, next));
    slides.forEach(function (slide, i) {
      slide.classList.toggle("is-on", i === index);
      var video = slide.querySelector("video");
      if (video) {
        if (i === index) video.play().catch(function () {});
        else video.pause();
      }
    });
    bars.forEach(function (bar, i) { bar.classList.toggle("is-on", i <= index); });
    syncNav();
    window.clearTimeout(timer);
    if (index < slides.length - 1) {
      timer = window.setTimeout(function () { show(index + 1); }, 5000);
    }
  }

  prevBtns.forEach(function (btn) {
    btn.addEventListener("click", function (event) {
      event.stopPropagation();
      show(index - 1);
    });
  });
  nextBtns.forEach(function (btn) {
    btn.addEventListener("click", function (event) {
      event.stopPropagation();
      show(index + 1);
    });
  });
  document.addEventListener("keydown", function (event) {
    if (event.key === "ArrowRight" || event.key === " ") { event.preventDefault(); show(index + 1); }
    if (event.key === "ArrowLeft") show(index - 1);
    if (event.key === "Escape") window.location.href = "/web-stories/";
  });

  var shareBtn = root.querySelector("[data-story-share]");
  if (shareBtn) {
    shareBtn.addEventListener("click", function (event) {
      event.preventDefault();
      event.stopPropagation();
      var title = root.getAttribute("data-share-title") || document.title;
      var url = root.getAttribute("data-share-url") || window.location.href;
      var done = function () {
        shareBtn.classList.add("is-copied");
        shareBtn.setAttribute("aria-label", "Link copied");
        window.setTimeout(function () {
          shareBtn.classList.remove("is-copied");
          shareBtn.setAttribute("aria-label", "Share story");
        }, 1600);
      };
      if (navigator.share) {
        navigator.share({ title: title, text: title, url: url }).catch(function () {});
        return;
      }
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(url).then(done).catch(function () {
          window.prompt("Copy story link:", url);
        });
        return;
      }
      window.prompt("Copy story link:", url);
    });
  }

  show(0);
})();
