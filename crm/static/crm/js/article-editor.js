(function () {
  var form = document.querySelector("[data-editor-form]");
  var area = document.getElementById("id_body");
  var title = document.getElementById("id_title");
  var slug = document.getElementById("id_slug");
  var dirty = false;
  var saving = false;
  var editorReady = false;

  var SLUG_MAX = 180;
  var EXCERPT_WORD_MAX = 100;

  function makeSlug(value) {
    return String(value || "")
      .toLowerCase()
      .trim()
      .replace(/[^a-z0-9]+/g, "-")
      .replace(/^-+|-+$/g, "")
      .slice(0, SLUG_MAX);
  }

  function wordCount(value) {
    var parts = String(value || "").trim().split(/\s+/).filter(Boolean);
    return parts.length;
  }

  function trimToWords(value, maxWords) {
    var parts = String(value || "").trim().split(/\s+/).filter(Boolean);
    if (parts.length <= maxWords) return parts.join(" ");
    return parts.slice(0, maxWords).join(" ");
  }

  var slugLocked = Boolean(form && form.getAttribute("data-article-id"));
  var excerpt = document.getElementById("id_excerpt");

  function syncSlug() {
    if (!slug || slugLocked) return;
    slug.value = makeSlug(title ? title.value : "");
    updateSeo();
  }

  function ensureExcerptCounter() {
    if (!excerpt) return null;
    var wrap = excerpt.closest(".field, .d-field, .ae-field, label") || excerpt.parentElement;
    var counter = wrap ? wrap.querySelector("[data-excerpt-count]") : null;
    if (!counter) {
      counter = document.createElement("p");
      counter.className = "d-help";
      counter.setAttribute("data-excerpt-count", "1");
      if (excerpt.nextSibling) excerpt.parentNode.insertBefore(counter, excerpt.nextSibling);
      else excerpt.parentNode.appendChild(counter);
    }
    return counter;
  }

  function syncExcerpt() {
    if (!excerpt) return;
    var max = parseInt(excerpt.getAttribute("data-word-max") || EXCERPT_WORD_MAX, 10) || EXCERPT_WORD_MAX;
    var count = wordCount(excerpt.value);
    if (count > max) {
      excerpt.value = trimToWords(excerpt.value, max);
      count = max;
    }
    var counter = ensureExcerptCounter();
    if (counter) {
      counter.textContent = count + " / " + max + " words";
      counter.style.color = count >= max ? "#b42318" : "";
    }
    updateSeo();
  }

  document.querySelectorAll("[data-slug-from]").forEach(function (button) {
    button.addEventListener("click", function () {
      if (!slug) return;
      slug.value = makeSlug((document.getElementById(button.getAttribute("data-slug-from")) || {}).value);
      slugLocked = false;
      updateSeo();
    });
  });

  if (title) title.addEventListener("input", syncSlug);
  if (slug) {
    slug.addEventListener("input", function () {
      slugLocked = Boolean(slug.value.trim());
    });
  }
  if (title && slug && !slug.value.trim()) syncSlug();
  if (excerpt) {
    excerpt.addEventListener("input", syncExcerpt);
    excerpt.addEventListener("blur", syncExcerpt);
    syncExcerpt();
  }

  if (form) {
    form.addEventListener("submit", function () {
      if (window.tinymce) tinymce.triggerSave();
      dirty = false;
      if (slug && !slug.value.trim()) {
        slugLocked = false;
        syncSlug();
      }
    });
  }

  document.querySelectorAll("[data-revision]").forEach(function (button) {
    button.addEventListener("click", function () {
      var field = document.querySelector("[data-revision-id]");
      if (field) field.value = button.getAttribute("data-revision");
    });
  });

  if (area) {
    document.querySelectorAll("[data-wrap]").forEach(function (button) {
      button.addEventListener("click", function () {
        var tag = button.getAttribute("data-wrap");
        var start = area.selectionStart;
        var end = area.selectionEnd;
        var selected = area.value.slice(start, end) || "text";
        var html = tag === "ul"
          ? "<ul>\n<li>" + selected + "</li>\n</ul>"
          : "<" + tag + ">" + selected + "</" + tag + ">";
        area.setRangeText(html, start, end, "end");
        area.focus();
        dirty = true;
      });
    });
  }

  var csrf = document.querySelector("[name=csrfmiddlewaretoken]");
  function csrfToken() { return csrf ? csrf.value : ""; }

  function setStatus(text) {
    var node = document.querySelector("[data-save-status]");
    if (node) node.textContent = text;
  }

  function currentBody() {
    if (window.tinymce && tinymce.get("id_body")) return tinymce.get("id_body").getContent();
    return area ? area.value : "";
  }

  function initTiny() {
    if (!window.tinymce || !area) {
      var toolbar = document.querySelector("[data-editor-toolbar]");
      if (toolbar) toolbar.hidden = false;
      return;
    }
    tinymce.init({
      selector: "#id_body",
      license_key: "gpl",
      menubar: false,
      branding: false,
      min_height: 420,
      plugins: "lists link image table autolink wordcount media visualblocks",
      toolbar: "undo redo | blocks | bold italic underline strikethrough | bullist numlist blockquote hr | link image | htremoveimage | table | alignleft aligncenter alignright | removeformat",
      image_caption: true,
      image_title: true,
      object_resizing: true,
      block_formats: "Paragraph=p; Heading 2=h2; Heading 3=h3; Heading 4=h4",
      formats: {
        underline: { inline: "u", exact: true },
        strikethrough: { inline: "s", exact: true }
      },
      convert_urls: false,
      relative_urls: false,
      paste_data_images: false,
      automatic_uploads: true,
      images_reuse_filename: false,
      images_upload_handler: function (blobInfo) {
        var data = new FormData();
        data.append("file", blobInfo.blob(), blobInfo.filename());
        return fetch(form.getAttribute("data-media-url"), {
          method: "POST",
          headers: { "X-CSRFToken": csrfToken(), "X-Requested-With": "XMLHttpRequest" },
          body: data
        }).then(function (response) { return response.json(); }).then(function (json) {
          if (!json.location) throw new Error(json.error || "Upload failed");
          return json.location;
        });
      },
      valid_elements: "p,br,h2[id],h3[id],h4[id],strong/b,em/i,u,s,strike,ul,ol,li,blockquote,a[href|target|rel|title],img[src|alt|width|height|class|title],figure[class],figcaption,hr,table[class],thead,tbody,tfoot,tr,th[colspan|rowspan],td[colspan|rowspan],caption,aside[class],div[class],pre,code,iframe[src|title|width|height|allow|allowfullscreen|loading|referrerpolicy]",
      content_style: "body{font-family:DM Sans,system-ui,sans-serif;font-size:16px;line-height:1.75;color:#14263B;max-width:860px;} h2{font-size:26px;color:#0B1F33;} h3{font-size:20px;} h4{font-size:17px;} img,table{max-width:100%;height:auto;} figure{margin:18px 0;} figcaption{font-size:13px;color:#5B6B7F;text-align:center;} blockquote{border-left:3px solid #D6B36A;margin:16px 0;padding:4px 0 4px 14px;color:#5B6B7F;} table{border-collapse:collapse;width:100%;} th,td{border:1px solid #E5EAF0;padding:8px;}",
      setup: function (editor) {
        function selectedImage() {
          var node = editor.selection.getNode();
          if (node && node.nodeName === "IMG") return node;
          return editor.dom.getParent(node, "img");
        }
        function removeSelectedImage() {
          var img = selectedImage();
          if (!img) return;
          var figure = editor.dom.getParent(img, "figure");
          editor.dom.remove(figure || img);
          editor.nodeChanged();
          editor.fire("change");
        }
        editor.ui.registry.addButton("htremoveimage", {
          tooltip: "Remove image",
          text: "Remove",
          icon: "remove",
          onAction: removeSelectedImage
        });
        editor.ui.registry.addContextToolbar("htimage", {
          predicate: function (node) {
            return node.nodeName === "IMG" || (node.nodeName === "FIGURE" && node.querySelector("img"));
          },
          items: "alignleft aligncenter alignright | image | htremoveimage",
          position: "node",
          scope: "node"
        });
        editor.on("change keyup undo redo", function () {
          dirty = true;
          scheduleAutosave();
          updateSeo();
        });
      },
      init_instance_callback: function () { editorReady = true; }
    });
  }

  var autosaveTimer;
  function scheduleAutosave() {
    clearTimeout(autosaveTimer);
    autosaveTimer = setTimeout(runAutosave, 2500);
  }

  function runAutosave() {
    if (!form || saving || !dirty) return;
    if (title && !title.value.trim()) {
      setStatus("Add a title to enable autosave.");
      return;
    }
    saving = true;
    setStatus("Saving…");
    if (window.tinymce) tinymce.triggerSave();
    var payload = {
      title: title ? title.value : "",
      slug: slug ? slug.value : "",
      excerpt: excerpt ? excerpt.value : "",
      body: currentBody(),
      category: document.getElementById("id_category") ? document.getElementById("id_category").value : "",
      insight_category: document.getElementById("id_insight_category") ? document.getElementById("id_insight_category").value : "",
      format: document.getElementById("id_format") ? document.getElementById("id_format").value : "article",
      language: document.getElementById("id_language") ? document.getElementById("id_language").value : "en",
      updated_at: form.getAttribute("data-updated-at") || ""
    };
    fetch(form.getAttribute("data-autosave-url"), {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-CSRFToken": csrfToken(),
        "X-Requested-With": "XMLHttpRequest"
      },
      body: JSON.stringify(payload)
    }).then(function (response) {
      return response.json().then(function (json) { return { ok: response.ok, status: response.status, json: json }; });
    }).then(function (result) {
      saving = false;
      if (result.status === 409) {
        setStatus(result.json.error || "Someone else saved this article.");
        return;
      }
      if (!result.json.ok) {
        setStatus(result.json.error || "Autosave failed. Your latest typing is still in this tab.");
        return;
      }
      dirty = false;
      form.setAttribute("data-updated-at", result.json.updated_at || "");
      if (result.json.id && !form.getAttribute("data-article-id")) {
        form.setAttribute("data-article-id", String(result.json.id));
        form.setAttribute("data-autosave-url", "/dashboard/content/articles/" + result.json.id + "/autosave/");
        if (result.json.edit_url) history.replaceState({}, "", result.json.edit_url);
      }
      setStatus("Saved " + (result.json.saved_at || "") + " · still a draft until you publish.");
    }).catch(function () {
      saving = false;
      setStatus("Autosave failed. Your latest typing is still in this tab.");
    });
  }

  ["input", "change"].forEach(function (name) {
    if (!form) return;
    form.addEventListener(name, function () {
      dirty = true;
      scheduleAutosave();
      updateSeo();
    });
  });

  window.addEventListener("beforeunload", function (event) {
    if (!dirty) return;
    event.preventDefault();
    event.returnValue = "";
  });

  function updateSeo() {
    var metaTitle = document.getElementById("id_seo_title");
    var metaDesc = document.getElementById("id_seo_description");
    var ogTitleField = document.getElementById("id_og_title");
    var ogDescField = document.getElementById("id_og_description");
    var focusKeyword = document.getElementById("id_focus_keyword");
    var shownTitle = (metaTitle && metaTitle.value.trim()) || (title && title.value) || "Article title";
    var shownDesc = (metaDesc && metaDesc.value.trim()) || (excerpt && excerpt.value) || "";
    var shareTitle = (ogTitleField && ogTitleField.value.trim()) || shownTitle;
    var shareDesc = (ogDescField && ogDescField.value.trim()) || shownDesc;
    var titleNode = document.querySelector("[data-seo-title]");
    var descNode = document.querySelector("[data-seo-desc]");
    var ogTitle = document.querySelector("[data-seo-og-title]");
    var ogDesc = document.querySelector("[data-seo-og-desc]");
    var urlNode = document.querySelector("[data-seo-url]");
    if (titleNode) titleNode.textContent = shownTitle.slice(0, 70);
    if (descNode) descNode.textContent = shownDesc.slice(0, 160);
    if (ogTitle) ogTitle.textContent = shareTitle;
    if (ogDesc) ogDesc.textContent = shareDesc.slice(0, 180);
    if (urlNode) urlNode.textContent = "housethat.in/insights/" + ((slug && slug.value) || "…");
    var checks = [];
    if (shownTitle.length < 20 || shownTitle.length > 70) checks.push("Meta title works best around 20–70 characters (guidance only).");
    if (shownDesc.length < 70 || shownDesc.length > 170) checks.push("Meta description works best around 150–160 characters (guidance only).");
    if (!(focusKeyword && focusKeyword.value.trim())) checks.push("Add a focus keyword for this article.");
    var hasArticleImage = document.querySelector("#id_image") && (
      (document.querySelector('#id_image[data-photo-input]') && document.querySelector('#id_image').files && document.querySelector('#id_image').files.length) ||
      document.querySelector('[name="image"]') && document.querySelector('.ae-img-slots .d-photo .d-img-preview:not([hidden])')
    );
    var articlePreview = document.querySelectorAll(".ae-img-slots .d-photo");
    var hasVisiblePhoto = false;
    articlePreview.forEach(function (wrap) {
      var preview = wrap.querySelector("[data-photo-preview]");
      var clearBox = wrap.querySelector('input[type="checkbox"][name$="-clear"]');
      if (preview && !preview.hidden && preview.getAttribute("src") && !(clearBox && clearBox.checked)) {
        hasVisiblePhoto = true;
      }
    });
    if (!hasVisiblePhoto && !hasArticleImage) {
      checks.push("Add a Banner (WebP) or Article image before publishing.");
    }
    if (currentBody().indexOf("<h2") === -1) checks.push("Add at least one H2 so the article has a clear structure.");
    var list = document.querySelector("[data-seo-check]");
    if (list) {
      list.innerHTML = "";
      checks.forEach(function (item) {
        var li = document.createElement("li");
        li.textContent = item;
        list.appendChild(li);
      });
    }
  }

  var previewDialog = document.querySelector("[data-preview-dialog]");
  var previewFrame = document.querySelector("[data-preview-frame]");
  document.querySelector("[data-live-preview]") && document.querySelector("[data-live-preview]").addEventListener("click", function () {
    if (window.tinymce) tinymce.triggerSave();
    var data = new FormData();
    data.append("csrfmiddlewaretoken", csrfToken());
    data.append("title", title ? title.value : "");
    data.append("excerpt", excerpt ? excerpt.value : "");
    data.append("body", currentBody());
    data.append("author_name", document.getElementById("id_author_name") ? document.getElementById("id_author_name").value : "");
    data.append("author_role", document.getElementById("id_author_role") ? document.getElementById("id_author_role").value : "");
    data.append("category", document.getElementById("id_category") ? document.getElementById("id_category").value : "");
    data.append("published_at", document.getElementById("id_published_at") ? document.getElementById("id_published_at").value : "");
    var previewImg = document.querySelector("[data-upload-preview]");
    if (previewImg && previewImg.src && !previewImg.hidden) data.append("image_url", previewImg.src);
    fetch(form.getAttribute("data-preview-url"), {
      method: "POST",
      headers: { "X-CSRFToken": csrfToken(), "X-Requested-With": "XMLHttpRequest" },
      body: data
    }).then(function (response) { return response.text(); }).then(function (html) {
      if (previewFrame) previewFrame.srcdoc = html;
      if (previewDialog && previewDialog.showModal) previewDialog.showModal();
    });
  });
  document.querySelector("[data-preview-close]") && document.querySelector("[data-preview-close]").addEventListener("click", function () {
    if (previewDialog) previewDialog.close();
  });
  document.querySelectorAll("[data-preview-width]").forEach(function (button) {
    button.addEventListener("click", function () {
      if (!previewFrame) return;
      previewFrame.classList.toggle("is-mobile", button.getAttribute("data-preview-width") === "mobile");
      previewFrame.classList.toggle("is-desktop", button.getAttribute("data-preview-width") === "desktop");
    });
  });

  initTiny();
  updateSeo();
})();
