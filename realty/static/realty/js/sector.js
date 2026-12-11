(function () {
  var frame = document.querySelector("[data-sector-video]");
  if (!frame) return;
  var button = frame.querySelector("[data-play]");
  if (!button) return;
  button.addEventListener("click", function () {
    var src = frame.getAttribute("data-src");
    if (!src) return;
    var iframe = document.createElement("iframe");
    iframe.src = src + (src.indexOf("?") === -1 ? "?" : "&") + "autoplay=1";
    iframe.title = button.getAttribute("data-title") || "Sector overview";
    iframe.allow = "accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture";
    iframe.allowFullscreen = true;
    frame.replaceChildren(iframe);
  });
})();
