(function () {
  const root = document.querySelector(".pd");
  if (!root) return;
  const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const scrollBehavior = reduceMotion ? "auto" : "smooth";

  /* Main gallery: swipeable scroll-snap track with arrows and counter */
  const track = root.querySelector("[data-gallery-track]");
  const slides = track ? Array.from(track.querySelectorAll("[data-photo]")) : [];
  const counter = root.querySelector("[data-gallery-count]");
  let current = 0;

  const goTo = (index) => {
    if (!track || !slides.length) return;
    current = (index + slides.length) % slides.length;
    track.scrollTo({ left: current * track.clientWidth, behavior: scrollBehavior });
  };
  if (track && slides.length) {
    let ticking = false;
    track.addEventListener("scroll", () => {
      if (ticking) return;
      ticking = true;
      requestAnimationFrame(() => {
        current = Math.round(track.scrollLeft / Math.max(1, track.clientWidth));
        if (counter) counter.textContent = String(current + 1);
        ticking = false;
      });
    }, { passive: true });
    const prev = root.querySelector("[data-gallery-prev]");
    const next = root.querySelector("[data-gallery-next]");
    if (prev) prev.addEventListener("click", () => goTo(current - 1));
    if (next) next.addEventListener("click", () => goTo(current + 1));
    track.addEventListener("keydown", (event) => {
      if (event.key === "ArrowRight") { event.preventDefault(); goTo(current + 1); }
      if (event.key === "ArrowLeft") { event.preventDefault(); goTo(current - 1); }
    });
    window.addEventListener("resize", () => track.scrollTo({ left: current * track.clientWidth }));
  }

  /* Fullscreen lightbox for gallery photos and floor plans */
  const lightbox = root.querySelector("[data-lightbox]");
  const catalog = root.querySelector("[data-lightbox-catalog]");
  const catalogPhotos = catalog
    ? Array.from(catalog.querySelectorAll("[data-full]")).map((node) => ({
        src: node.getAttribute("data-full"),
        caption: node.getAttribute("data-caption") || "",
      }))
    : [];
  const slidePhotos = slides.map((slide) => ({ src: slide.dataset.full, caption: slide.dataset.caption || "" }));
  const photos = catalogPhotos.length ? catalogPhotos : slidePhotos;
  let items = photos;
  let shown = 0;
  let lastOpener = null;

  const paint = () => {
    const img = lightbox.querySelector("[data-lightbox-img]");
    const item = items[shown];
    img.src = item.src;
    img.alt = item.caption;
    lightbox.querySelector("[data-lightbox-cap]").textContent = item.caption;
    lightbox.querySelector("[data-lightbox-count]").textContent = items.length > 1 ? (shown + 1) + " / " + items.length : "";
    lightbox.classList.toggle("is-single", items.length < 2);
  };
  const step = (delta) => {
    if (items.length < 2) return;
    shown = (shown + delta + items.length) % items.length;
    paint();
  };
  const openLightbox = (list, index, opener) => {
    if (!lightbox || !list.length || typeof lightbox.showModal !== "function") return;
    items = list;
    shown = Math.max(0, Math.min(list.length - 1, index));
    lastOpener = opener;
    paint();
    lightbox.showModal();
    document.body.style.overflow = "hidden";
  };

  if (lightbox) {
    root.addEventListener("click", (event) => {
      const opener = event.target.closest("[data-lightbox-open]");
      if (opener) {
        event.preventDefault();
        openLightbox(photos, Number(opener.dataset.lightboxOpen) || 0, opener);
        return;
      }
      const plan = event.target.closest("[data-plan-view]");
      if (plan) {
        event.preventDefault();
        openLightbox([{ src: plan.dataset.planView, caption: plan.dataset.caption || "" }], 0, plan);
      }
    });
    lightbox.querySelector("[data-lightbox-prev]").addEventListener("click", () => step(-1));
    lightbox.querySelector("[data-lightbox-next]").addEventListener("click", () => step(1));
    lightbox.querySelector("[data-lightbox-close]").addEventListener("click", () => lightbox.close());
    lightbox.addEventListener("keydown", (event) => {
      if (event.key === "ArrowRight") step(1);
      if (event.key === "ArrowLeft") step(-1);
    });
    lightbox.addEventListener("click", (event) => {
      if (event.target === lightbox || event.target.classList.contains("pd-lightbox__fig")) lightbox.close();
    });
    let touchX = null;
    lightbox.addEventListener("touchstart", (event) => { touchX = event.touches[0].clientX; }, { passive: true });
    lightbox.addEventListener("touchend", (event) => {
      if (touchX === null) return;
      const dx = event.changedTouches[0].clientX - touchX;
      if (Math.abs(dx) > 45) step(dx < 0 ? 1 : -1);
      touchX = null;
    });
    lightbox.addEventListener("close", () => {
      document.body.style.overflow = "";
      if (lastOpener) lastOpener.focus({ preventScroll: true });
    });
  }

  /* Walkthrough video: iframe loads only when opened */
  const video = root.querySelector("[data-video]");
  if (video && typeof video.showModal === "function") {
    const frame = video.querySelector("[data-video-frame]");
    let videoOpener = null;
    root.querySelectorAll("[data-video-open]").forEach((button) => {
      button.addEventListener("click", () => {
        videoOpener = button;
        frame.src = video.dataset.src;
        video.showModal();
        document.body.style.overflow = "hidden";
      });
    });
    video.querySelector("[data-video-close]").addEventListener("click", () => video.close());
    video.addEventListener("click", (event) => { if (event.target === video) video.close(); });
    video.addEventListener("close", () => {
      frame.src = "about:blank";
      document.body.style.overflow = "";
      if (videoOpener) videoOpener.focus({ preventScroll: true });
    });
  }

  /* Sticky section navigation: highlight the section in view */
  const nav = root.querySelector("[data-section-nav]");
  if (nav) {
    const links = Array.from(nav.querySelectorAll("a[href^='#']"));
    const sections = links.map((link) => document.getElementById(link.hash.slice(1))).filter(Boolean);
    const setActive = (id) => {
      links.forEach((link) => {
        const on = link.hash === "#" + id;
        link.classList.toggle("is-active", on);
        if (on) {
          link.setAttribute("aria-current", "true");
          const list = link.closest("ul");
          const left = link.offsetLeft - (list.clientWidth - link.offsetWidth) / 2;
          list.scrollTo({ left, behavior: scrollBehavior });
        } else {
          link.removeAttribute("aria-current");
        }
      });
    };
    let lockUntil = 0;
    const onScroll = () => {
      nav.classList.toggle("is-stuck", nav.getBoundingClientRect().top <= parseFloat(getComputedStyle(root).getPropertyValue("--pd-header")) + 1);
      if (Date.now() < lockUntil) return;
      const line = nav.getBoundingClientRect().bottom + 40;
      let active = sections[0];
      sections.forEach((section) => {
        if (section.getBoundingClientRect().top <= line) active = section;
      });
      if (active) setActive(active.id);
    };
    let pending = false;
    window.addEventListener("scroll", () => {
      if (pending) return;
      pending = true;
      requestAnimationFrame(() => { onScroll(); pending = false; });
    }, { passive: true });
    links.forEach((link) => {
      link.addEventListener("click", (event) => {
        const target = document.getElementById(link.hash.slice(1));
        if (!target) return;
        event.preventDefault();
        const offset = nav.getBoundingClientRect().height + parseFloat(getComputedStyle(root).getPropertyValue("--pd-header")) + 8;
        window.scrollTo({ top: target.getBoundingClientRect().top + window.scrollY - offset, behavior: scrollBehavior });
        setActive(target.id);
        lockUntil = Date.now() + 700;
        history.replaceState(null, "", link.hash);
      });
    });
    onScroll();
  }

  /* Gallery strip: pause slow marquee while user is dragging / touching */
  const galleryScroll = root.querySelector("[data-gallery-marquee]");
  if (galleryScroll) {
    const pause = () => galleryScroll.classList.add("is-paused");
    const resume = () => galleryScroll.classList.remove("is-paused");
    galleryScroll.addEventListener("pointerdown", pause);
    galleryScroll.addEventListener("pointerup", resume);
    galleryScroll.addEventListener("pointerleave", resume);
  }

  /* Floor plan configuration tabs */
  const planTabs = Array.from(root.querySelectorAll("[data-plan-tab]"));
  const planPanels = Array.from(root.querySelectorAll("[data-plan-panel]"));
  const selectPlan = (index, focus) => {
    planTabs.forEach((tab, i) => {
      tab.setAttribute("aria-selected", String(i === index));
      tab.tabIndex = i === index ? 0 : -1;
    });
    planPanels.forEach((panel, i) => { panel.hidden = i !== index; });
    if (focus) planTabs[index].focus();
  };
  planTabs.forEach((tab, index) => {
    tab.addEventListener("click", () => selectPlan(index, false));
    tab.addEventListener("keydown", (event) => {
      if (event.key === "ArrowRight") { event.preventDefault(); selectPlan((index + 1) % planTabs.length, true); }
      if (event.key === "ArrowLeft") { event.preventDefault(); selectPlan((index - 1 + planTabs.length) % planTabs.length, true); }
    });
  });

  /* Horizontal scrollers: floor plans and similar properties */
  const scrollByCard = (scroller, direction) => {
    const card = scroller.firstElementChild;
    if (!card) return;
    const gap = parseFloat(getComputedStyle(scroller).columnGap) || 16;
    const atEnd = scroller.scrollLeft + scroller.clientWidth >= scroller.scrollWidth - 4;
    if (direction > 0 && atEnd) scroller.scrollTo({ left: 0, behavior: scrollBehavior });
    else scroller.scrollBy({ left: direction * (card.getBoundingClientRect().width + gap), behavior: scrollBehavior });
  };
  root.querySelectorAll("[data-scroll-next]").forEach((button) => {
    button.addEventListener("click", () => scrollByCard(button.parentElement.querySelector("[data-scroller]"), 1));
  });
  const similar = root.querySelector("[data-similar-track]");
  if (similar) {
    const prev = root.querySelector("[data-similar-prev]");
    const next = root.querySelector("[data-similar-next]");
    if (prev) prev.addEventListener("click", () => scrollByCard(similar, -1));
    if (next) next.addEventListener("click", () => scrollByCard(similar, 1));
  }

  /* Amenities: show all */
  const amenityToggle = root.querySelector("[data-amenities-toggle]");
  if (amenityToggle) {
    const list = document.getElementById(amenityToggle.getAttribute("aria-controls"));
    const label = amenityToggle.firstChild.textContent;
    amenityToggle.addEventListener("click", () => {
      const open = list.classList.toggle("is-expanded");
      amenityToggle.setAttribute("aria-expanded", String(open));
      amenityToggle.firstChild.textContent = open ? "Show Fewer " : label;
    });
  }

  /* Share */
  const share = root.querySelector("[data-share]");
  if (share) {
    share.addEventListener("click", async () => {
      const data = { title: root.dataset.projectName, url: location.origin + location.pathname };
      if (navigator.share) {
        try { await navigator.share(data); } catch (error) { /* user dismissed */ }
        return;
      }
      try {
        await navigator.clipboard.writeText(data.url);
        share.setAttribute("aria-label", "Link copied");
        share.classList.add("is-copied");
        setTimeout(() => { share.setAttribute("aria-label", "Share this property"); share.classList.remove("is-copied"); }, 2000);
      } catch (error) {
        window.prompt("Copy this link", data.url);
      }
    });
  }

  /* Lead forms (side panel + dialog): AJAX submit with inline errors; plain POST still works without JS */
  const wireLeadForm = (form) => {
    const submit = form.querySelector("[data-submit]");
    const fields = form.querySelector("[data-fields]");
    const done = form.querySelector("[data-done]");
    const doneText = form.querySelector("[data-done-text]");
    form.querySelectorAll("[data-error-for]").forEach((el, i) => { el.id = form.id ? form.id + "-err-" + i : "pd-err-" + Math.random().toString(36).slice(2, 8); });

    const clearErrors = () => {
      form.querySelectorAll("[data-error-for]").forEach((el) => { el.hidden = true; el.textContent = ""; });
      form.querySelectorAll("[aria-invalid]").forEach((el) => { el.removeAttribute("aria-invalid"); el.removeAttribute("aria-describedby"); });
    };
    const showErrors = (errors) => {
      let first = null;
      Object.keys(errors).forEach((name) => {
        const slot = form.querySelector('[data-error-for="' + name + '"]') || form.querySelector('[data-error-for="__all__"]');
        if (!slot) return;
        slot.textContent = errors[name].join(" ");
        slot.hidden = false;
        const field = form.querySelector('[name="' + name + '"]:not([type=hidden])');
        if (field) {
          field.setAttribute("aria-invalid", "true");
          field.setAttribute("aria-describedby", slot.id);
          if (!first) first = field;
        }
      });
      if (first) first.focus();
    };
    form.pdReset = () => {
      clearErrors();
      if (fields) fields.hidden = false;
      if (done) done.hidden = true;
    };

    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      clearErrors();
      const errors = {};
      const name = form.querySelector("[name=name]");
      const phone = form.querySelector("[name=phone]");
      const consent = form.querySelector("[name=consent]");
      if (name && !name.value.trim()) errors.name = ["Please enter your name."];
      const digits = phone ? phone.value.replace(/[\s\-()]/g, "").replace(/^\+91/, "") : "";
      if (phone && !/^[6-9]\d{9}$/.test(digits)) errors.phone = ["Enter a valid 10-digit Indian mobile number."];
      if (consent && !consent.checked) errors.consent = ["Please agree to be contacted so we can respond."];
      if (Object.keys(errors).length) { showErrors(errors); return; }

      submit.disabled = true;
      const label = submit.innerHTML;
      submit.textContent = "Sending…";
      try {
        const response = await fetch(form.action, {
          method: "POST",
          headers: { "X-Requested-With": "XMLHttpRequest" },
          body: new FormData(form),
          credentials: "same-origin",
        });
        const data = await response.json().catch(() => ({}));
        if (response.ok && data.ok) {
          form.querySelectorAll("input:not([type=hidden]), textarea, select").forEach((field) => {
            if (field.type === "checkbox") field.checked = false;
            else if (field.tagName === "SELECT") field.selectedIndex = 0;
            else field.value = "";
          });
          doneText.textContent = data.message || "Thank you — our team will contact you soon.";
          if (fields) fields.hidden = true;
          done.hidden = false;
          done.focus();
        } else if (data.errors) {
          showErrors(data.errors);
        } else {
          showErrors({ __all__: ["Something went wrong. Please try again or call us."] });
        }
      } catch (error) {
        showErrors({ __all__: ["Network problem — please check your connection and try again."] });
      } finally {
        submit.disabled = false;
        submit.innerHTML = label;
      }
    });
  };
  root.querySelectorAll("[data-lead-form]").forEach(wireLeadForm);

  const sideForm = root.querySelector(".pd-lead-form");
  if (sideForm) {
    const doneBox = sideForm.querySelector("[data-done]");
    doneBox.addEventListener("click", () => {
      doneBox.hidden = true;
    });
  }

  /* Enquiry dialog opened by any [data-enquire] trigger */
  const dialog = root.querySelector("[data-enquiry-dialog]");
  if (dialog && typeof dialog.showModal === "function") {
    const form = dialog.querySelector("[data-dialog-form]");
    const title = dialog.querySelector("[data-dialog-title]");
    const eyebrow = dialog.querySelector("[data-dialog-eyebrow]");
    const project = dialog.querySelector("[data-field-project]");
    const interest = dialog.querySelector("[data-field-interest]");
    const source = dialog.querySelector("[data-field-source]");
    const intent = dialog.querySelector("[data-field-intent]");
    const message = dialog.querySelector("[data-field-message]");
    let opener = null;

    root.addEventListener("click", (event) => {
      const trigger = event.target.closest("[data-enquire]");
      if (!trigger) return;
      event.preventDefault();
      opener = trigger;
      const expert = trigger.hasAttribute("data-expert");
      project.disabled = expert;
      interest.value = trigger.dataset.interest || "";
      intent.value = trigger.dataset.intent || "inquiry";
      source.value = expert ? "Project detail expert callback" : "Project detail enquiry";
      eyebrow.textContent = expert ? "Talk to an expert" : root.dataset.projectName;
      title.textContent = trigger.dataset.title || (expert ? "Get personalised recommendations" : "Enquire now");
      message.placeholder = expert ? "Budget, preferred sectors, BHK or anything else" : "Ask about pricing, availability or a site visit";
      form.pdReset();
      dialog.showModal();
      const nameField = form.querySelector("[name=name]");
      if (nameField) nameField.focus();
    });
    dialog.querySelectorAll("[data-dialog-close]").forEach((button) => button.addEventListener("click", () => dialog.close()));
    dialog.addEventListener("click", (event) => { if (event.target === dialog) dialog.close(); });
    dialog.addEventListener("close", () => { if (opener) opener.focus({ preventScroll: true }); });
  }

  /* Mobile "Get Price Details" scrolls to the side form and focuses it */
  root.querySelectorAll(".pd-mobile-bar a[href='#enquire']:not([data-enquire])").forEach((link) => {
    link.addEventListener("click", (event) => {
      const target = document.getElementById("enquire");
      if (!target) return;
      event.preventDefault();
      window.scrollTo({ top: target.getBoundingClientRect().top + window.scrollY - 90, behavior: scrollBehavior });
      const field = target.querySelector("input[name=name]");
      if (field) setTimeout(() => field.focus({ preventScroll: true }), reduceMotion ? 0 : 450);
    });
  });
})();
