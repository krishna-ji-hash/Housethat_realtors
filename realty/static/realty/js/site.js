(function () {
  const header = document.querySelector(".header");
  if (header) {
    const onScroll = () => header.classList.toggle("is-scrolled", window.scrollY > 8);
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
  }

  const motionOk = !window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  function capturePointer(el, event) {
    try {
      el.setPointerCapture(event.pointerId);
    } catch (error) {
      /* pointer capture is optional */
    }
  }

  const revealObserver = motionOk
    ? new IntersectionObserver(
        (entries) => {
          entries.forEach((entry) => {
            if (!entry.isIntersecting) return;
            entry.target.classList.add("is-in");
            revealObserver.unobserve(entry.target);
          });
        },
        { threshold: 0.14, rootMargin: "0px 0px -48px 0px" }
      )
    : null;

  function watchReveals(root) {
    root.querySelectorAll(".reveal:not(.is-in)").forEach((el) => {
      if (!revealObserver) {
        el.classList.add("is-in");
        return;
      }
      if (!el.style.getPropertyValue("--delay")) {
        const parent = el.parentElement;
        if (parent && (parent.classList.contains("cards") || parent.classList.contains("trust-grid"))) {
          const index = Array.prototype.indexOf.call(parent.children, el);
          el.style.setProperty("--delay", String(index % 4));
        }
      }
      revealObserver.observe(el);
    });
  }
  watchReveals(document);

  const menu = document.querySelector("[data-menu]");
  const nav = document.querySelector("#navigation");
  const dropItems = Array.from(document.querySelectorAll("[data-nav-drop]"));
  const hoverMenu = () => window.matchMedia("(hover: hover) and (pointer: fine)").matches;
  const setDrop = (item, open) => {
    const btn = item.querySelector(".nav-drop-toggle");
    const panel = item.querySelector(".nav-drop");
    item.classList.toggle("is-open", open);
    if (btn) btn.setAttribute("aria-expanded", String(open));
    if (panel) panel.hidden = !open;
  };
  const closeDrops = (except) => {
    dropItems.forEach((item) => {
      if (item !== except) setDrop(item, false);
    });
  };
  if (menu && nav) {
    menu.addEventListener("click", () => {
      const open = nav.classList.toggle("open");
      menu.setAttribute("aria-expanded", String(open));
      if (!open) closeDrops();
    });
  }
  dropItems.forEach((item) => {
    const btn = item.querySelector(".nav-drop-toggle");
    const panel = item.querySelector(".nav-drop");
    if (!btn || !panel) return;
    let leaveTimer = 0;
    btn.addEventListener("click", (event) => {
      event.preventDefault();
      const isOpen = item.classList.contains("is-open");
      if (hoverMenu() && isOpen) return;
      closeDrops(isOpen ? null : item);
      setDrop(item, !isOpen);
    });
    btn.addEventListener("keydown", (event) => {
      if (event.key !== "ArrowDown") return;
      event.preventDefault();
      closeDrops(item);
      setDrop(item, true);
      const first = panel.querySelector("a");
      if (first) first.focus();
    });
    item.addEventListener("mouseenter", () => {
      if (!hoverMenu()) return;
      window.clearTimeout(leaveTimer);
      closeDrops(item);
      setDrop(item, true);
    });
    item.addEventListener("mouseleave", () => {
      if (!hoverMenu()) return;
      leaveTimer = window.setTimeout(() => setDrop(item, false), 180);
    });
  });
  document.addEventListener("click", (event) => {
    if (!event.target.closest("[data-nav-drop]")) closeDrops();
  });
  document.addEventListener("keydown", (event) => {
    if (event.key !== "Escape") return;
    const openItem = dropItems.find((item) => item.classList.contains("is-open"));
    if (openItem) {
      setDrop(openItem, false);
      const btn = openItem.querySelector(".nav-drop-toggle");
      if (btn) btn.focus();
      return;
    }
    if (nav && menu && nav.classList.contains("open")) {
      nav.classList.remove("open");
      menu.setAttribute("aria-expanded", "false");
    }
  });

  const visitDialog = document.getElementById("visit-dialog");
  if (visitDialog) {
    const visitForm = visitDialog.querySelector("form");
    const visitStatus = visitDialog.querySelector("[data-visit-status]");
    const openVisit = (event) => {
      event.preventDefault();
      closeDrops();
      if (nav && menu) {
        nav.classList.remove("open");
        menu.setAttribute("aria-expanded", "false");
      }
      if (typeof visitDialog.showModal === "function") visitDialog.showModal();
      const first = visitDialog.querySelector("input, select, textarea");
      if (first) first.focus();
    };
    document.querySelectorAll("[data-visit-open]").forEach((el) => el.addEventListener("click", openVisit));
    visitDialog.querySelectorAll("[data-visit-close]").forEach((el) => {
      el.addEventListener("click", () => visitDialog.close());
    });
    visitDialog.addEventListener("click", (event) => {
      if (event.target === visitDialog) visitDialog.close();
    });
    if (visitForm) {
      visitForm.addEventListener("submit", async (event) => {
        event.preventDefault();
        if (visitStatus) {
          visitStatus.hidden = true;
          visitStatus.classList.remove("is-error");
        }
        try {
          const response = await fetch(visitForm.action, {
            method: "POST",
            headers: { "X-Requested-With": "XMLHttpRequest" },
            body: new FormData(visitForm),
          });
          const data = await response.json();
          if (data.ok) {
            visitForm.reset();
            if (visitStatus) {
              visitStatus.textContent = data.message || "Your site visit request has been received.";
              visitStatus.hidden = false;
            }
            return;
          }
          const firstError = data.errors && Object.values(data.errors).flat()[0];
          if (visitStatus) {
            visitStatus.textContent = firstError || "Please check the form and try again.";
            visitStatus.classList.add("is-error");
            visitStatus.hidden = false;
          }
        } catch (error) {
          visitForm.submit();
        }
      });
    }
  }

  const searchToggle = document.querySelector("[data-search-toggle]");
  const searchPanel = document.querySelector("#header-search");
  if (searchToggle && searchPanel) {
    searchToggle.addEventListener("click", () => {
      const willOpen = searchPanel.hasAttribute("hidden");
      searchPanel.toggleAttribute("hidden", !willOpen);
      searchToggle.setAttribute("aria-expanded", String(willOpen));
      if (willOpen) {
        const input = searchPanel.querySelector("input");
        if (input) input.focus();
      }
    });
  }

  document.querySelectorAll(".form-tabs").forEach((tablist) => {
    const buttons = tablist.querySelectorAll("button[data-tab]");
    const root = tablist.parentElement;
    buttons.forEach((button) => {
      button.addEventListener("click", () => {
        buttons.forEach((item) => item.classList.remove("is-active"));
        button.classList.add("is-active");
        root.querySelectorAll("[data-panel]").forEach((panel) => {
          panel.hidden = panel.getAttribute("data-panel") !== button.dataset.tab;
        });
      });
    });
  });

  function money(value) {
    return new Intl.NumberFormat("en-IN", {
      style: "currency",
      currency: "INR",
      maximumFractionDigits: 0,
    }).format(value);
  }

  function inrShort(value) {
    if (value >= 10000000) return "₹" + +(value / 10000000).toFixed(2) + " Cr";
    if (value >= 100000) return "₹" + +(value / 100000).toFixed(2) + " L";
    return money(value);
  }

  const emiFields = ["emi-principal", "emi-rate", "emi-years"].map((id) => document.getElementById(id));
  const emiOutput = document.getElementById("emi-result");
  if (emiFields.every(Boolean) && emiOutput) {
    const calculateEmi = () => {
      const principal = Number(emiFields[0].value);
      const monthlyRate = Number(emiFields[1].value) / 1200;
      const months = Number(emiFields[2].value) * 12;
      if (!(principal > 0 && months > 0 && monthlyRate >= 0)) {
        emiOutput.textContent = "Enter valid loan details";
        return;
      }
      const payment =
        monthlyRate === 0
          ? principal / months
          : (principal * monthlyRate * Math.pow(1 + monthlyRate, months)) /
            (Math.pow(1 + monthlyRate, months) - 1);
      emiOutput.textContent = "Est. EMI: " + money(payment) + " / month";
    };
    emiFields.forEach((field) => field.addEventListener("input", calculateEmi));
    calculateEmi();
  }

  const roiFields = ["roi-principal", "roi-rate", "roi-years"].map((id) => document.getElementById(id));
  const roiOutput = document.getElementById("roi-result");
  if (roiFields.every(Boolean) && roiOutput) {
    const calculateRoi = () => {
      const principal = Number(roiFields[0].value);
      const rate = Number(roiFields[1].value) / 100;
      const years = Number(roiFields[2].value);
      if (!(principal > 0 && years > 0 && rate >= 0)) {
        roiOutput.textContent = "Enter valid snapshot details";
        return;
      }
      const future = principal * Math.pow(1 + rate, years);
      roiOutput.textContent =
        "Illustrated value: " + money(future) + " · not a return guarantee";
    };
    roiFields.forEach((field) => field.addEventListener("input", calculateRoi));
    calculateRoi();
  }

  function updateBadge(selector, count) {
    const badge = document.querySelector(selector);
    if (!badge) return;
    badge.textContent = String(count);
    badge.hidden = false;
    badge.classList.remove("is-empty");
  }

  document.addEventListener("submit", async (event) => {
    const form = event.target.closest(".js-ajax-toggle");
    if (!form) return;
    event.preventDefault();
    const button = form.querySelector("button");
    try {
      const response = await fetch(form.action, {
        method: "POST",
        headers: { "X-Requested-With": "XMLHttpRequest" },
        body: new FormData(form),
      });
      if (!response.ok) return;
      const data = await response.json();
      if (button) button.classList.toggle("is-on", Boolean(data.added));
      if (form.dataset.kind === "favorite") updateBadge("[data-fav-count]", data.count);
      if (form.dataset.kind === "compare") updateBadge("[data-compare-count]", data.count);
    } catch (error) {
      form.submit();
    }
  });

  /* 41 · Classic parallax scrolling — layers move at different speeds */
  const parallaxLayers = Array.from(document.querySelectorAll("[data-parallax]"));
  if (parallaxLayers.length && motionOk) {
    let ticking = false;
    const update = () => {
      const vh = window.innerHeight;
      parallaxLayers.forEach((layer) => {
        const scope = layer.closest("[data-parallax-scope]") || layer.parentElement;
        const rect = scope.getBoundingClientRect();
        if (rect.bottom < -50 || rect.top > vh + 50) return;
        const speed = Number(layer.dataset.parallax) || 0;
        const fromTop = scope.hasAttribute("data-parallax-origin");
        const travel = fromTop ? -rect.top : vh / 2 - (rect.top + rect.height / 2);
        layer.style.setProperty("--py", (travel * speed).toFixed(1) + "px");
        if (layer.hasAttribute("data-parallax-fade")) {
          const fade = Math.max(0, Math.min(1, 1 - travel / (rect.height * 0.75)));
          layer.style.setProperty("--pfade", fade.toFixed(3));
        }
      });
      ticking = false;
    };
    const request = () => {
      if (!ticking) {
        ticking = true;
        window.requestAnimationFrame(update);
      }
    };
    update();
    window.addEventListener("scroll", request, { passive: true });
    window.addEventListener("resize", request);
  }

  /* 43 · Lazy-load fade-in images */
  function markLoaded(img) {
    img.classList.add("is-loaded");
  }
  function watchLazyImages(root) {
    root.querySelectorAll('img[loading="lazy"]:not(.is-loaded)').forEach((img) => {
      if (img.complete && img.naturalWidth) {
        markLoaded(img);
      } else {
        img.addEventListener("load", () => markLoaded(img), { once: true });
        img.addEventListener("error", () => markLoaded(img), { once: true });
      }
    });
  }
  const lazyBgObserver =
    "IntersectionObserver" in window
      ? new IntersectionObserver(
          (entries) => {
            entries.forEach((entry) => {
              if (!entry.isIntersecting) return;
              lazyBgObserver.unobserve(entry.target);
              loadBackground(entry.target);
            });
          },
          { rootMargin: "200px 0px" }
        )
      : null;
  function loadBackground(el) {
    const match = getComputedStyle(el).backgroundImage.match(/url\(["']?(.*?)["']?\)\s*$/);
    if (!match) {
      el.classList.add("is-loaded");
      return;
    }
    const probe = new Image();
    const done = () => el.classList.add("is-loaded");
    probe.onload = done;
    probe.onerror = done;
    probe.src = match[1];
  }
  function watchLazyBackgrounds(root) {
    root.querySelectorAll(".lazy-bg:not(.is-loaded)").forEach((el) => {
      if (lazyBgObserver) lazyBgObserver.observe(el);
      else el.classList.add("is-loaded");
    });
  }
  watchLazyImages(document);
  watchLazyBackgrounds(document);

  /* 42 · Catalog “More” loader (4 cards at a time → append next page into carousel) */
  const catalogFeed = document.querySelector("[data-catalog-feed]");
  if (catalogFeed) {
    const track = catalogFeed.querySelector("[data-carousel-track]");
    const moreBtn = catalogFeed.querySelector("[data-catalog-more]");
    const allLink = catalogFeed.querySelector("[data-catalog-all]");
    const status = catalogFeed.querySelector("[data-catalog-status]");
    let nextPage = Number(catalogFeed.getAttribute("data-next-page") || 0) || null;
    let loading = false;

    const showAllLink = () => {
      if (moreBtn) moreBtn.hidden = true;
      if (allLink) allLink.hidden = false;
      if (status) status.hidden = true;
    };

    const loadMore = async () => {
      if (loading || !nextPage || !track) return;
      loading = true;
      if (status) {
        status.hidden = false;
        status.textContent = "Loading more projects…";
      }
      if (moreBtn) moreBtn.disabled = true;
      try {
        const response = await fetch(catalogFeed.dataset.feedUrl + "?page=" + nextPage, {
          headers: { "X-Requested-With": "XMLHttpRequest" },
        });
        if (!response.ok) throw new Error("Catalog feed failed");
        const data = await response.json();
        const holder = document.createElement("template");
        holder.innerHTML = (data.html || "").trim();
        Array.from(holder.content.children).forEach((card, index) => {
          card.classList.remove("reveal");
          card.classList.add("carousel-slide", "feed-item-in");
          card.style.setProperty("--delay", String(index));
          track.appendChild(card);
        });
        watchLazyImages(track);
        watchLazyBackgrounds(track);
        catalogFeed.dispatchEvent(new CustomEvent("carousel:refresh"));
        nextPage = data.has_next ? data.next_page : null;
        catalogFeed.setAttribute("data-next-page", nextPage || "");
        if (!nextPage) {
          showAllLink();
          if (status) {
            status.hidden = false;
            status.textContent = data.capped
              ? "That’s a good start — open the full Catalog for every project with filters."
              : "You’ve seen every published project in this Catalog strip.";
          }
        } else if (status) {
          status.hidden = true;
        }
      } catch (error) {
        if (status) {
          status.hidden = false;
          status.textContent = "Couldn’t load more — try again.";
        }
      } finally {
        loading = false;
        if (moreBtn) moreBtn.disabled = false;
      }
    };

    if (moreBtn) moreBtn.addEventListener("click", loadMore);
    if (!nextPage) showAllLink();
  }

  /* 45 · Swipe gesture carousel (+ optional autoplay via data-carousel-autoplay ms) */
  document.querySelectorAll("[data-carousel]").forEach((carousel) => {
    const track = carousel.querySelector("[data-carousel-track]");
    if (!track) return;
    const slides = () => Array.from(track.children);
    if (!slides().length) return;
    const prev = carousel.querySelector("[data-carousel-prev]");
    const next = carousel.querySelector("[data-carousel-next]");
    const dotsWrap = carousel.querySelector("[data-carousel-dots]");
    const controls = carousel.querySelector(".carousel-controls");
    const autoplayMs = Number(carousel.getAttribute("data-carousel-autoplay") || 0);
    let dots = [];
    let autoplayTimer = null;
    let paused = false;

    const step = () => {
      const items = slides();
      return (items[1] ? items[1].offsetLeft - items[0].offsetLeft : track.clientWidth) || track.clientWidth;
    };
    const perView = () => Math.max(1, Math.round(track.clientWidth / Math.max(1, step())));
    const pages = () => Math.max(1, slides().length - perView() + 1);
    const current = () => Math.round(track.scrollLeft / Math.max(1, step()));
    const goTo = (index) => {
      const target = Math.max(0, Math.min(pages() - 1, index));
      track.scrollTo({ left: target * step(), behavior: motionOk ? "smooth" : "auto" });
    };
    const goNextLoop = () => {
      const index = current();
      goTo(index >= pages() - 1 ? 0 : index + 1);
    };

    const stopAutoplay = () => {
      if (autoplayTimer) {
        clearInterval(autoplayTimer);
        autoplayTimer = null;
      }
    };
    const startAutoplay = () => {
      stopAutoplay();
      if (!motionOk || paused || autoplayMs < 1200 || pages() < 2) return;
      autoplayTimer = setInterval(goNextLoop, autoplayMs);
    };
    const pauseAutoplay = () => {
      paused = true;
      stopAutoplay();
    };
    const resumeAutoplay = () => {
      paused = false;
      startAutoplay();
    };

    const buildDots = () => {
      dots = [];
      if (dotsWrap) {
        dotsWrap.innerHTML = "";
        for (let i = 0; i < pages(); i += 1) {
          const dot = document.createElement("button");
          dot.type = "button";
          dot.setAttribute("aria-label", "Go to slide " + (i + 1));
          dot.addEventListener("click", () => {
            goTo(i);
            if (autoplayMs) {
              pauseAutoplay();
              setTimeout(resumeAutoplay, autoplayMs);
            }
          });
          dotsWrap.appendChild(dot);
          dots.push(dot);
        }
      }
      if (controls) controls.hidden = pages() < 2;
      sync();
      startAutoplay();
    };
    const sync = () => {
      const index = current();
      dots.forEach((dot, i) => dot.classList.toggle("is-active", i === index));
      if (prev) prev.disabled = autoplayMs ? false : index <= 0;
      if (next) next.disabled = autoplayMs ? false : index >= pages() - 1;
    };

    if (prev) prev.addEventListener("click", () => {
      const index = current();
      goTo(autoplayMs && index <= 0 ? pages() - 1 : index - 1);
      if (autoplayMs) {
        pauseAutoplay();
        setTimeout(resumeAutoplay, autoplayMs);
      }
    });
    if (next) next.addEventListener("click", () => {
      goNextLoop();
      if (autoplayMs) {
        pauseAutoplay();
        setTimeout(resumeAutoplay, autoplayMs);
      }
    });
    track.addEventListener("scroll", () => window.requestAnimationFrame(sync), { passive: true });
    track.addEventListener("keydown", (event) => {
      if (event.key === "ArrowRight") { event.preventDefault(); goNextLoop(); }
      if (event.key === "ArrowLeft") {
        event.preventDefault();
        const index = current();
        goTo(autoplayMs && index <= 0 ? pages() - 1 : index - 1);
      }
    });

    let drag = null;
    track.addEventListener("pointerdown", (event) => {
      if (event.pointerType !== "mouse" || event.button !== 0) return;
      // Don't steal pointer capture from card links — otherwise Explore URLs never open.
      if (event.target.closest("a, button, input, label, textarea, select")) return;
      pauseAutoplay();
      drag = { x: event.clientX, left: track.scrollLeft, start: current(), moved: false };
      capturePointer(track, event);
    });
    track.addEventListener("pointermove", (event) => {
      if (!drag) return;
      const dx = event.clientX - drag.x;
      if (!drag.moved && Math.abs(dx) > 8) {
        drag.moved = true;
        track.classList.add("is-dragging");
      }
      if (drag.moved) track.scrollLeft = drag.left - dx;
    });
    const endDrag = (event) => {
      if (!drag) return;
      const dx = event.clientX - drag.x;
      const start = drag.start;
      const moved = drag.moved;
      drag = null;
      track.classList.remove("is-dragging");
      if (!moved) {
        resumeAutoplay();
        return;
      }
      track.dataset.justDragged = "1";
      setTimeout(() => { delete track.dataset.justDragged; }, 40);
      if (dx < -50) goTo(start + 1);
      else if (dx > 50) goTo(start - 1);
      else goTo(start);
      setTimeout(resumeAutoplay, autoplayMs || 0);
    };
    track.addEventListener("pointerup", endDrag);
    track.addEventListener("pointercancel", endDrag);
    track.addEventListener("click", (event) => {
      if (!track.dataset.justDragged) return;
      // Block only accidental navigations after a real swipe, not plain card taps.
      event.preventDefault();
      event.stopPropagation();
    }, true);

    if (autoplayMs) {
      carousel.addEventListener("mouseenter", pauseAutoplay);
      carousel.addEventListener("mouseleave", resumeAutoplay);
      carousel.addEventListener("focusin", pauseAutoplay);
      carousel.addEventListener("focusout", (event) => {
        if (!carousel.contains(event.relatedTarget)) resumeAutoplay();
      });
      document.addEventListener("visibilitychange", () => {
        if (document.hidden) pauseAutoplay();
        else resumeAutoplay();
      });
    }

    buildDots();
    carousel.addEventListener("carousel:refresh", buildDots);
    let resizeTimer;
    window.addEventListener("resize", () => {
      clearTimeout(resizeTimer);
      resizeTimer = setTimeout(buildDots, 150);
    });
  });

  /* 46–48 · Brief tools: swipe + rank + budget share one filter state */
  const briefState = {
    priorities: [],
    budgetLabel: "",
    budgetMin: null,
    budgetMax: null,
    budgetActive: false, // only filter swipe after the user moves the budget slider
    shortlist: [],
  };
  const POSSESSION_RANK = { ready: 0, construction: 1, new: 2, pre: 3 };

  const swipe = document.querySelector("[data-swipe]");
  const rankList = document.querySelector("[data-rank]");
  const budget = document.querySelector("[data-budget]");
  let swipeApi = null;

  if (swipe) {
    const stack = swipe.querySelector("[data-swipe-stack]");
    const done = swipe.querySelector("[data-swipe-done]");
    const summary = swipe.querySelector("[data-swipe-summary]");
    const links = swipe.querySelector("[data-swipe-links]");
    const progress = swipe.querySelector("[data-swipe-progress]");
    const live = swipe.querySelector("[data-swipe-live]");
    const sync = swipe.querySelector("[data-brief-sync]");
    const actButtons = swipe.querySelectorAll("[data-swipe-act]");
    const csrf = swipe.querySelector("input[name=csrfmiddlewaretoken]");
    const mode = swipe.dataset.mode;
    const allCards = Array.from(swipe.querySelectorAll("[data-swipe-card]"));
    let deck = allCards.slice();
    let position = 0;
    let liked = [];

    const cardPrice = (card) => {
      const raw = Number(card.dataset.price || "");
      return Number.isFinite(raw) ? raw : null;
    };

    const inBudget = (card) => {
      if (mode !== "projects" || !briefState.budgetActive) return true;
      const price = cardPrice(card);
      if (price == null) return true;
      if (briefState.budgetMin != null && price < briefState.budgetMin) return false;
      if (briefState.budgetMax != null && price > briefState.budgetMax) return false;
      return true;
    };

    const sortKey = (card, priority) => {
      switch (priority) {
        case "Budget":
          return cardPrice(card) == null ? Number.POSITIVE_INFINITY : cardPrice(card);
        case "Location and commute":
          return ((card.dataset.city || "") + " " + (card.dataset.location || "")).toLowerCase();
        case "Possession timeline":
          return POSSESSION_RANK[card.dataset.status] ?? 99;
        case "Builder track record":
          return (card.dataset.builder || "").toLowerCase();
        case "Investment potential":
          return (card.dataset.featured === "1" ? 0 : 1) * 1e15 - (cardPrice(card) || 0);
        case "Amenities and lifestyle":
          return (card.dataset.location || "").toLowerCase();
        default:
          return card.dataset.label || "";
      }
    };

    const compareCards = (a, b) => {
      const priorities = briefState.priorities.length
        ? briefState.priorities
        : ["Budget", "Location and commute", "Possession timeline"];
      for (let i = 0; i < priorities.length; i += 1) {
        const left = sortKey(a, priorities[i]);
        const right = sortKey(b, priorities[i]);
        if (left < right) return -1;
        if (left > right) return 1;
      }
      return (a.dataset.label || "").localeCompare(b.dataset.label || "");
    };

    const updateSync = () => {
      if (!sync) return;
      if (mode !== "projects") {
        sync.textContent = briefState.priorities[0]
          ? "Rank ready · top priority: " + briefState.priorities[0]
          : "";
        return;
      }
      const top = briefState.priorities[0] || "catalog order";
      const bits = [
        allCards.length + " catalog project" + (allCards.length === 1 ? "" : "s"),
        "showing " + deck.length,
        "sorted by " + top,
      ];
      if (briefState.budgetActive && briefState.budgetLabel) bits.push("budget " + briefState.budgetLabel);
      if (liked.length) bits.push(liked.length + " shortlisted");
      sync.textContent = bits.join(" · ");
    };

    const layout = () => {
      allCards.forEach((card) => {
        const index = deck.indexOf(card);
        if (index < 0) {
          card.hidden = true;
          card.dataset.depth = "filtered";
          card.classList.remove("is-gone", "is-dragging");
          card.style.transform = "";
          card.style.opacity = "";
          return;
        }
        card.hidden = false;
        const depth = index - position;
        if (depth < 0) {
          card.dataset.depth = "gone";
          return;
        }
        card.dataset.depth = depth > 2 ? "hidden" : String(depth);
        card.style.setProperty("--i", String(Math.min(depth, 2)));
      });
      progress.textContent = position < deck.length ? position + 1 + " / " + deck.length : "";
      actButtons.forEach((button) => { button.disabled = position >= deck.length; });
      updateSync();
      if (deck.length && position >= deck.length) showDone();
      else if (!deck.length) {
        done.hidden = false;
        summary.textContent = "No projects match this budget. Widen the range or change your ranks.";
        links.innerHTML = "";
        const a = document.createElement("a");
        a.href = swipe.dataset.listingUrl;
        a.textContent = "Open full listing ↗";
        links.appendChild(a);
      } else {
        done.hidden = true;
      }
    };

    const showDone = () => {
      links.innerHTML = "";
      if (mode === "projects") {
        summary.textContent = liked.length
          ? "You saved " + liked.length + " project" + (liked.length === 1 ? "" : "s") + " to favorites."
          : "No projects saved this round.";
        if (liked.length) {
          const a = document.createElement("a");
          a.href = swipe.dataset.favoritesUrl;
          a.textContent = "View favorites ↗";
          links.appendChild(a);
        }
        const listing = document.createElement("a");
        const params = new URLSearchParams();
        if (briefState.budgetMin != null) params.set("min_price", String(briefState.budgetMin));
        if (briefState.budgetMax != null) params.set("max_price", String(briefState.budgetMax));
        listing.href = swipe.dataset.listingUrl + (params.toString() ? "?" + params.toString() : "");
        listing.textContent = "Browse listing with this budget ↗";
        links.appendChild(listing);
      } else {
        summary.textContent = liked.length ? "Browse the types you liked:" : "Nothing caught your eye — try the full listing.";
        const targets = liked.length ? liked : [{ value: "", label: "All properties" }];
        targets.forEach((item) => {
          const a = document.createElement("a");
          const params = new URLSearchParams();
          if (item.value) params.set("property_type", item.value);
          if (briefState.budgetMin != null) params.set("min_price", String(briefState.budgetMin));
          if (briefState.budgetMax != null) params.set("max_price", String(briefState.budgetMax));
          a.href = swipe.dataset.listingUrl + (params.toString() ? "?" + params.toString() : "");
          a.textContent = item.label + " ↗";
          links.appendChild(a);
        });
      }
      done.hidden = false;
    };

    const saveFavorite = async (card) => {
      if (card.dataset.saved || !card.dataset.saveUrl || !csrf) return;
      const body = new FormData();
      body.append("csrfmiddlewaretoken", csrf.value);
      try {
        const response = await fetch(card.dataset.saveUrl, {
          method: "POST",
          headers: { "X-Requested-With": "XMLHttpRequest" },
          body,
        });
        if (!response.ok) return;
        const data = await response.json();
        card.dataset.saved = data.added ? "1" : "";
        updateBadge("[data-fav-count]", data.count);
      } catch (error) {
        /* keep the swipe flow even if the network fails */
      }
    };

    const rebuildDeck = (resetPosition, options) => {
      const opts = options || {};
      deck = allCards.filter(inBudget).sort(compareCards);
      // Keep already-shortlisted cards out of the active deck when reshuffling.
      if (opts.keepShortlist && briefState.shortlist.length) {
        const taken = new Set(briefState.shortlist.map((item) => item.id || item.label));
        deck = deck.filter((card) => !taken.has(card.dataset.id || card.dataset.label));
      }
      deck.forEach((card) => stack.insertBefore(card, done));
      if (resetPosition) {
        position = 0;
        if (!opts.keepShortlist) {
          liked = [];
          briefState.shortlist = [];
        } else {
          liked = briefState.shortlist.slice();
        }
        done.hidden = true;
        allCards.forEach((card) => {
          const kept = opts.keepShortlist && briefState.shortlist.some(
            (item) => (item.id && item.id === card.dataset.id) || item.label === card.dataset.label
          );
          card.classList.remove("is-dragging");
          if (kept) {
            card.classList.add("is-gone");
            card.style.opacity = "0";
          } else {
            card.classList.remove("is-gone");
            card.style.opacity = "";
          }
          card.style.transition = "none";
          card.style.transform = "";
          card.style.setProperty("--like", "0");
          card.style.setProperty("--nope", "0");
        });
        void stack.offsetWidth;
        allCards.forEach((card) => { card.style.transition = ""; });
      } else if (position > deck.length) {
        position = deck.length;
      }
      layout();
    };

    const commit = (direction) => {
      const card = deck[position];
      if (!card) return;
      const width = stack.clientWidth;
      const sign = direction === "right" ? 1 : -1;
      card.classList.remove("is-dragging");
      card.classList.add("is-gone");
      card.style.transition = "transform 0.45s cubic-bezier(0.22, 1, 0.36, 1), opacity 0.45s ease";
      card.style.transform = "translate3d(" + sign * width * 1.4 + "px, -30px, 0) rotate(" + sign * 24 + "deg)";
      card.style.opacity = "0";
      card.style.setProperty(direction === "right" ? "--like" : "--nope", "1");
      if (direction === "right") {
        const entry = {
          value: card.dataset.value || "",
          label: card.dataset.label,
          id: card.dataset.id || "",
        };
        liked.push(entry);
        briefState.shortlist = liked.slice();
        if (mode === "projects") saveFavorite(card);
      }
      live.textContent = (direction === "right" ? (mode === "projects" ? "Saved " : "Liked ") : "Skipped ") + card.dataset.label;
      position += 1;
      layout();
    };

    const bindDrag = () => {
      let state = null;
      stack.addEventListener("pointerdown", (event) => {
        const card = event.target.closest("[data-swipe-card]");
        if (!card || card !== deck[position]) return;
        state = { card, x: event.clientX, y: event.clientY, t: performance.now(), dx: 0, dy: 0, active: false };
        capturePointer(card, event);
      });
      stack.addEventListener("pointermove", (event) => {
        if (!state) return;
        state.dx = event.clientX - state.x;
        state.dy = event.clientY - state.y;
        if (!state.active) {
          if (Math.abs(state.dx) < 6) return;
          if (Math.abs(state.dy) > Math.abs(state.dx)) { state = null; return; }
          state.active = true;
          state.card.classList.add("is-dragging");
        }
        const rotate = state.dx * 0.07;
        state.card.style.transform = "translate3d(" + state.dx + "px," + state.dy * 0.35 + "px,0) rotate(" + rotate + "deg)";
        const strength = Math.min(1, Math.abs(state.dx) / 110);
        state.card.style.setProperty("--like", state.dx > 0 ? strength.toFixed(2) : "0");
        state.card.style.setProperty("--nope", state.dx < 0 ? strength.toFixed(2) : "0");
      });
      const release = () => {
        if (!state) return;
        const { card, dx, t, active } = state;
        state = null;
        if (!active) return;
        const velocity = Math.abs(dx) / Math.max(1, performance.now() - t);
        if (Math.abs(dx) > 110 || (Math.abs(dx) > 40 && velocity > 0.6)) {
          commit(dx > 0 ? "right" : "left");
        } else {
          card.classList.remove("is-dragging");
          card.style.transform = "";
          card.style.setProperty("--like", "0");
          card.style.setProperty("--nope", "0");
        }
      };
      stack.addEventListener("pointerup", release);
      stack.addEventListener("pointercancel", release);
    };

    actButtons.forEach((button) => button.addEventListener("click", () => commit(button.dataset.swipeAct)));
    swipe.addEventListener("keydown", (event) => {
      if (event.target.closest("a")) return;
      if (event.key === "ArrowRight") commit("right");
      if (event.key === "ArrowLeft") commit("left");
    });
    swipe.querySelector("[data-swipe-reset]").addEventListener("click", () => rebuildDeck(true));

    bindDrag();
    swipeApi = { rebuildDeck, updateSync };
    rebuildDeck(true);
  }

  if (rankList) {
    const live = document.querySelector("[data-rank-live]");
    const storeKey = "ht-priorities";
    const items = () => Array.from(rankList.querySelectorAll("[data-rank-item]"));

    try {
      const saved = JSON.parse(window.localStorage.getItem(storeKey) || "[]");
      if (Array.isArray(saved) && saved.length) {
        saved.forEach((value) => {
          const match = items().find((item) => item.dataset.value === value);
          if (match) rankList.appendChild(match);
        });
      }
    } catch (error) {
      /* ignore corrupt storage */
    }

    const refresh = () => {
      const all = items();
      all.forEach((item, index) => {
        item.querySelector(".rank-num").textContent = String(index + 1);
        item.querySelector("[data-rank-up]").disabled = index === 0;
        item.querySelector("[data-rank-down]").disabled = index === all.length - 1;
      });
      briefState.priorities = all.map((item) => item.dataset.value);
      try {
        window.localStorage.setItem(storeKey, JSON.stringify(briefState.priorities));
      } catch (error) {
        /* storage may be unavailable */
      }
      if (swipeApi) swipeApi.rebuildDeck(true, { keepShortlist: true });
    };

    const flip = (mutate, skip) => {
      const before = new Map(items().map((item) => [item, item.offsetTop]));
      mutate();
      if (!motionOk) return;
      items().forEach((item) => {
        if (item === skip) return;
        const delta = before.get(item) - item.offsetTop;
        if (delta) {
          item.animate([{ transform: "translateY(" + delta + "px)" }, { transform: "translateY(0)" }], {
            duration: 260,
            easing: "cubic-bezier(0.22, 1, 0.36, 1)",
          });
        }
      });
    };

    const move = (item, offset) => {
      const all = items();
      const index = all.indexOf(item);
      const target = index + offset;
      if (target < 0 || target >= all.length) return;
      flip(() => {
        if (offset < 0) rankList.insertBefore(item, all[target]);
        else rankList.insertBefore(item, all[target].nextSibling);
      });
      refresh();
      live.textContent = item.dataset.value + " moved to position " + (target + 1);
    };

    rankList.addEventListener("click", (event) => {
      const button = event.target.closest("[data-rank-up], [data-rank-down]");
      if (!button) return;
      const item = button.closest("[data-rank-item]");
      move(item, button.hasAttribute("data-rank-up") ? -1 : 1);
      button.focus();
    });

    let drag = null;
    rankList.addEventListener("pointerdown", (event) => {
      const item = event.target.closest("[data-rank-item]");
      if (!item || event.target.closest("button")) return;
      if (event.pointerType !== "mouse" && !event.target.closest(".rank-grip")) return;
      if (event.pointerType === "mouse" && event.button !== 0) return;
      event.preventDefault();
      const rect = item.getBoundingClientRect();
      drag = { item, grab: event.clientY - rect.top };
      item.classList.add("is-dragging");
      capturePointer(item, event);
    });
    rankList.addEventListener("pointermove", (event) => {
      if (!drag) return;
      const { item, grab } = drag;
      const listTop = rankList.getBoundingClientRect().top;
      const maxTop = rankList.offsetHeight - item.offsetHeight;
      const desired = Math.max(-8, Math.min(maxTop + 8, event.clientY - grab - listTop));
      const center = desired + item.offsetHeight / 2;
      const others = items().filter((other) => other !== item);
      let targetIndex = others.findIndex((other) => center <= other.offsetTop + other.offsetHeight / 2);
      if (targetIndex === -1) targetIndex = others.length;
      const currentIndex = items().indexOf(item);
      if (targetIndex !== currentIndex) {
        flip(() => {
          const reference = others[targetIndex] || null;
          rankList.insertBefore(item, reference);
        }, item);
      }
      item.style.transform = "translateY(" + (desired - item.offsetTop) + "px)";
    });
    const drop = () => {
      if (!drag) return;
      const { item } = drag;
      drag = null;
      const offset = item.style.transform;
      item.style.transform = "";
      item.classList.remove("is-dragging");
      if (motionOk && offset) {
        item.animate([{ transform: offset }, { transform: "translateY(0)" }], {
          duration: 240,
          easing: "cubic-bezier(0.22, 1, 0.36, 1)",
        });
      }
      refresh();
      live.textContent = item.dataset.value + " placed at position " + (items().indexOf(item) + 1);
    };
    rankList.addEventListener("pointerup", drop);
    rankList.addEventListener("pointercancel", drop);

    refresh();

    const send = document.querySelector("[data-rank-send]");
    if (send) {
      send.addEventListener("click", () => {
        const panel = document.querySelector('#visit-form [data-panel="callback"]');
        const tab = document.querySelector('#visit-form [data-tab="callback"]');
        const message = panel && panel.querySelector('textarea[name="message"]');
        if (!message) return;
        if (tab) tab.click();
        const lines = ["My priorities: " + briefState.priorities.map((p, i) => i + 1 + ". " + p).join(", ")];
        if (briefState.budgetLabel) lines.push("Budget: " + briefState.budgetLabel);
        if (briefState.shortlist.length) {
          lines.push("Shortlist: " + briefState.shortlist.map((item) => item.label).join(", "));
        }
        const existing = message.value
          .replace(/^My priorities:.*$/m, "")
          .replace(/^Budget:.*$/m, "")
          .replace(/^Shortlist:.*$/m, "")
          .trim();
        message.value = lines.join("\n") + (existing ? "\n" + existing : "");
        document.getElementById("visit-form").scrollIntoView({ behavior: motionOk ? "smooth" : "auto", block: "center" });
        message.classList.remove("is-flash");
        void message.offsetWidth;
        message.classList.add("is-flash");
        const nameField = panel.querySelector('input[name="name"]');
        setTimeout(() => (nameField || message).focus({ preventScroll: true }), motionOk ? 600 : 0);
      });
    }
  }

  if (budget) {
    const steps = [
      1000000, 2000000, 3000000, 4000000, 5000000, 6000000, 7500000, 9000000, 10000000, 12500000,
      15000000, 17500000, 20000000, 25000000, 30000000, 35000000, 40000000, 50000000, 60000000,
      75000000, 100000000,
    ];
    const last = steps.length - 1;
    const slider = budget.querySelector("[data-budget-slider]");
    const minInput = budget.querySelector("[data-budget-min]");
    const maxInput = budget.querySelector("[data-budget-max]");
    const minOut = budget.querySelector("[data-budget-min-out]");
    const maxOut = budget.querySelector("[data-budget-max-out]");
    const minField = budget.querySelector("[data-budget-min-field]");
    const maxField = budget.querySelector("[data-budget-max-field]");
    const bubbles = {
      min: budget.querySelector('[data-bubble="min"]'),
      max: budget.querySelector('[data-bubble="max"]'),
    };
    minInput.max = String(last);
    maxInput.max = String(last);

    const shown = { min: steps[Number(minInput.value)], max: steps[Number(maxInput.value)] };
    const labelFor = (value, isMax) => (isMax && value >= steps[last] ? inrShort(value) + "+" : inrShort(value));

    const tween = (key, output, target, isMax) => {
      if (!motionOk) {
        shown[key] = target;
        output.textContent = labelFor(target, isMax);
        return;
      }
      const from = shown[key];
      const start = performance.now();
      const duration = 260;
      output.classList.add("is-ticking");
      const frame = (now) => {
        const t = Math.min(1, (now - start) / duration);
        const eased = 1 - Math.pow(1 - t, 3);
        const value = from + (target - from) * eased;
        shown[key] = value;
        const rounded = value >= 10000000 ? Math.round(value / 100000) * 100000 : Math.round(value / 10000) * 10000;
        output.textContent = labelFor(t === 1 ? target : rounded, isMax);
        if (t < 1) window.requestAnimationFrame(frame);
        else output.classList.remove("is-ticking");
      };
      window.requestAnimationFrame(frame);
    };

    const render = (changed, fromUser) => {
      let a = Number(minInput.value);
      let b = Number(maxInput.value);
      if (a >= b) {
        if (changed === minInput) { a = b - 1; minInput.value = String(a); }
        else { b = a + 1; maxInput.value = String(b); }
      }
      slider.style.setProperty("--a", String(a / last));
      slider.style.setProperty("--b", String(b / last));
      bubbles.min.style.setProperty("--pos", String(a / last));
      bubbles.max.style.setProperty("--pos", String(b / last));
      bubbles.min.textContent = labelFor(steps[a], false);
      bubbles.max.textContent = labelFor(steps[b], true);
      tween("min", minOut, steps[a], false);
      tween("max", maxOut, steps[b], true);
      minField.value = a === 0 ? "" : String(steps[a]);
      maxField.value = b === last ? "" : String(steps[b]);
      minField.disabled = !minField.value;
      maxField.disabled = !maxField.value;
      minInput.setAttribute("aria-valuetext", labelFor(steps[a], false));
      maxInput.setAttribute("aria-valuetext", labelFor(steps[b], true));
      briefState.budgetMin = a === 0 ? null : steps[a];
      briefState.budgetMax = b === last ? null : steps[b];
      briefState.budgetLabel = labelFor(steps[a], false) + " – " + labelFor(steps[b], true);
      minInput.style.zIndex = a > last - 2 ? "3" : "";
      // Keep all Catalog-checked projects in swipe until the user moves the budget.
      if (fromUser) {
        briefState.budgetActive = true;
        if (swipeApi) swipeApi.rebuildDeck(true, { keepShortlist: true });
      } else if (swipeApi) {
        swipeApi.updateSync();
      }
    };

    [minInput, maxInput].forEach((input) => {
      const key = input === minInput ? "min" : "max";
      input.addEventListener("input", () => render(input, true));
      const on = () => { bubbles[key].classList.add("is-on"); slider.classList.add("is-active"); };
      const off = () => { bubbles[key].classList.remove("is-on"); slider.classList.remove("is-active"); };
      input.addEventListener("pointerdown", on);
      input.addEventListener("pointerup", off);
      input.addEventListener("focus", on);
      input.addEventListener("blur", off);
    });
    render(null, false);
  }
})();
