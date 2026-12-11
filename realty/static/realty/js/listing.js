(function () {
  /* Custom dropdowns: the native select stays in the form (hidden) and keeps the submitted value */
  let openDropdown = null;

  function enhanceSelect(select) {
    const wrap = document.createElement("div");
    wrap.className = "lp-dd";
    const button = document.createElement("button");
    button.type = "button";
    button.className = "lp-dd__btn";
    button.setAttribute("aria-haspopup", "listbox");
    button.setAttribute("aria-expanded", "false");
    const label = document.createElement("span");
    label.className = "lp-dd__label";
    button.append(label);
    button.insertAdjacentHTML("beforeend", '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="m6 9 6 6 6-6"/></svg>');

    const menu = document.createElement("ul");
    menu.className = "lp-dd__menu";
    menu.setAttribute("role", "listbox");
    menu.tabIndex = -1;
    menu.hidden = true;
    const menuId = "lp-dd-" + (select.name || "x") + "-" + Math.random().toString(36).slice(2, 7);
    menu.id = menuId;
    button.setAttribute("aria-controls", menuId);
    const fieldLabel = select.closest("label") ? select.closest("label").querySelector("span") : null;
    const labelFor = select.id ? document.querySelector('label[for="' + select.id + '"]') : null;
    const name = (fieldLabel || labelFor || {}).textContent || select.name;
    menu.setAttribute("aria-label", name.trim());

    const options = Array.from(select.options).map((opt, index) => {
      const li = document.createElement("li");
      li.setAttribute("role", "option");
      li.id = menuId + "-" + index;
      li.dataset.index = String(index);
      li.textContent = opt.textContent;
      menu.append(li);
      return li;
    });
    let active = select.selectedIndex;

    const sync = () => {
      label.textContent = select.options[select.selectedIndex].textContent;
      button.classList.toggle("is-placeholder", select.value === "");
      options.forEach((li, i) => li.setAttribute("aria-selected", String(i === select.selectedIndex)));
    };
    const setActive = (index) => {
      active = Math.max(0, Math.min(options.length - 1, index));
      options.forEach((li, i) => li.classList.toggle("is-active", i === active));
      menu.setAttribute("aria-activedescendant", options[active].id);
      options[active].scrollIntoView({ block: "nearest" });
    };
    const close = (focusButton) => {
      if (menu.hidden) return;
      menu.hidden = true;
      wrap.classList.remove("is-open");
      button.setAttribute("aria-expanded", "false");
      if (openDropdown === close) openDropdown = null;
      if (focusButton) button.focus();
    };
    const open = () => {
      if (openDropdown && openDropdown !== close) openDropdown(false);
      menu.hidden = false;
      wrap.classList.add("is-open");
      button.setAttribute("aria-expanded", "true");
      openDropdown = close;
      setActive(select.selectedIndex);
      menu.focus({ preventScroll: true });
    };
    const choose = (index) => {
      const changed = select.selectedIndex !== index;
      select.selectedIndex = index;
      sync();
      close(true);
      if (changed) select.dispatchEvent(new Event("change", { bubbles: true }));
    };

    button.addEventListener("click", (event) => {
      event.preventDefault();
      if (menu.hidden) open();
      else close(true);
    });
    button.addEventListener("keydown", (event) => {
      if (["ArrowDown", "ArrowUp", "Enter", " "].includes(event.key)) {
        event.preventDefault();
        open();
      }
    });
    menu.addEventListener("keydown", (event) => {
      if (event.key === "ArrowDown") { event.preventDefault(); setActive(active + 1); }
      else if (event.key === "ArrowUp") { event.preventDefault(); setActive(active - 1); }
      else if (event.key === "Home") { event.preventDefault(); setActive(0); }
      else if (event.key === "End") { event.preventDefault(); setActive(options.length - 1); }
      else if (event.key === "Enter" || event.key === " ") { event.preventDefault(); choose(active); }
      else if (event.key === "Escape") { event.preventDefault(); close(true); }
      else if (event.key === "Tab") close(false);
    });
    menu.addEventListener("mousemove", (event) => {
      const li = event.target.closest("li");
      if (li && Number(li.dataset.index) !== active) setActive(Number(li.dataset.index));
    });
    menu.addEventListener("click", (event) => {
      event.preventDefault();
      const li = event.target.closest("li");
      if (li) choose(Number(li.dataset.index));
    });
    menu.addEventListener("focusout", (event) => {
      if (!wrap.contains(event.relatedTarget)) close(false);
    });

    select.parentNode.insertBefore(wrap, select);
    wrap.append(button, menu, select);
    select.hidden = true;
    select.tabIndex = -1;
    sync();
  }

  document.querySelectorAll(".lp-search select, .lp-sort select").forEach(enhanceSelect);
  document.addEventListener("click", (event) => {
    if (openDropdown && !event.target.closest(".lp-dd")) openDropdown(false);
  });

  /* Sort dropdown submits on change */
  document.querySelectorAll("form[data-autosubmit] select").forEach((select) => {
    select.addEventListener("change", () => select.form.submit());
  });

  /* Mobile filter drawer */
  const drawer = document.querySelector("[data-drawer]");
  const backdrop = document.querySelector(".lp-drawer-backdrop");
  const openers = document.querySelectorAll("[data-drawer-open]");
  const drawerQuery = window.matchMedia("(max-width: 1023px)");
  let lastFocus = null;

  function setDrawer(open) {
    if (!drawer) return;
    drawer.classList.toggle("is-open", open);
    if (backdrop) backdrop.hidden = !open;
    openers.forEach((button) => button.setAttribute("aria-expanded", String(open)));
    document.body.style.overflow = open ? "hidden" : "";
    if (open) {
      lastFocus = document.activeElement;
      drawer.setAttribute("role", "dialog");
      drawer.setAttribute("aria-modal", "true");
      const first = drawer.querySelector("summary, input, button");
      if (first) first.focus({ preventScroll: true });
    } else {
      drawer.removeAttribute("role");
      drawer.removeAttribute("aria-modal");
      if (lastFocus) lastFocus.focus({ preventScroll: true });
    }
  }

  if (drawer) {
    openers.forEach((button) => button.addEventListener("click", () => setDrawer(true)));
    document.querySelectorAll("[data-drawer-close]").forEach((el) => el.addEventListener("click", () => setDrawer(false)));
    document.addEventListener("keydown", (event) => {
      if (event.key === "Escape" && drawer.classList.contains("is-open")) setDrawer(false);
      if (event.key === "Tab" && drawer.classList.contains("is-open")) {
        const focusables = Array.from(drawer.querySelectorAll("summary, a[href], button, input, select")).filter(
          (el) => !el.disabled && el.offsetParent !== null
        );
        if (!focusables.length) return;
        const first = focusables[0];
        const last = focusables[focusables.length - 1];
        if (event.shiftKey && document.activeElement === first) { event.preventDefault(); last.focus(); }
        else if (!event.shiftKey && document.activeElement === last) { event.preventDefault(); first.focus(); }
      }
    });
    drawerQuery.addEventListener("change", (event) => {
      if (!event.matches && drawer.classList.contains("is-open")) setDrawer(false);
    });
  }

  /* Budget: dual range slider kept in sync with the min/max text fields */
  const range = document.querySelector("[data-range]");
  if (range) {
    const steps = [
      0, 1000000, 2500000, 4000000, 5000000, 6000000, 7500000, 9000000, 10000000, 12500000, 15000000,
      17500000, 20000000, 25000000, 30000000, 40000000, 50000000, 75000000, 100000000,
    ];
    const last = steps.length - 1;
    const track = range.querySelector("[data-range-track]");
    const minRange = range.querySelector("[data-range-min]");
    const maxRange = range.querySelector("[data-range-max]");
    const minField = range.querySelector("[data-range-min-field]");
    const maxField = range.querySelector("[data-range-max-field]");

    const short = (value) => {
      if (value >= 10000000) return "₹" + +(value / 10000000).toFixed(2) + " Cr";
      if (value >= 100000) return "₹" + +(value / 100000).toFixed(2) + " L";
      return "₹" + value.toLocaleString("en-IN");
    };
    const parse = (raw) => {
      const match = String(raw || "").replace(/,/g, "").match(/^\s*(?:₹|rs\.?|inr)?\s*([0-9]+(?:\.[0-9]+)?)\s*(cr|crore|crores|l|lac|lakh|lakhs|k)?\s*$/i);
      if (!match) return null;
      let number = parseFloat(match[1]);
      const unit = (match[2] || "").toLowerCase();
      if (unit.startsWith("c")) number *= 10000000;
      else if (unit.startsWith("l")) number *= 100000;
      else if (unit === "k") number *= 1000;
      else if (number < 10000) number *= 100000;
      return number > 0 ? Math.round(number) : null;
    };
    const nearest = (value) => {
      let best = 0;
      steps.forEach((step, index) => {
        if (Math.abs(step - value) < Math.abs(steps[best] - value)) best = index;
      });
      return best;
    };
    const paint = () => {
      track.style.setProperty("--a", String(Number(minRange.value) / last));
      track.style.setProperty("--b", String(Number(maxRange.value) / last));
      minRange.setAttribute("aria-valuetext", Number(minRange.value) === 0 ? "No minimum" : short(steps[minRange.value]));
      maxRange.setAttribute("aria-valuetext", Number(maxRange.value) === last ? "No maximum" : short(steps[maxRange.value]));
    };
    const fromFields = () => {
      const lo = parse(minField.value);
      const hi = parse(maxField.value);
      minRange.value = String(lo ? nearest(lo) : 0);
      maxRange.value = String(hi ? nearest(hi) : last);
      paint();
    };
    const fromRange = (changed) => {
      let a = Number(minRange.value);
      let b = Number(maxRange.value);
      if (a > b) {
        if (changed === minRange) { a = b; minRange.value = String(a); }
        else { b = a; maxRange.value = String(b); }
      }
      minField.value = a === 0 ? "" : short(steps[a]);
      maxField.value = b === last ? "" : short(steps[b]);
      minRange.style.zIndex = a >= last - 1 ? "2" : "";
      paint();
    };

    minRange.max = String(last);
    maxRange.max = String(last);
    track.hidden = false;
    fromFields();
    minRange.addEventListener("input", () => fromRange(minRange));
    maxRange.addEventListener("input", () => fromRange(maxRange));
    minField.addEventListener("change", fromFields);
    maxField.addEventListener("change", fromFields);
  }

  /* Filter form: drop empty inputs so shared URLs stay short */
  const filterForm = document.querySelector("[data-filter-form]");
  if (filterForm) {
    filterForm.addEventListener("submit", () => {
      filterForm.querySelectorAll("input[type=text], input[type=number]").forEach((input) => {
        if (!input.value.trim()) input.disabled = true;
      });
    });
  }
  document.querySelectorAll(".lp-search").forEach((form) => {
    form.addEventListener("submit", () => {
      form.querySelectorAll("input[name], select[name]").forEach((field) => {
        if (field.type !== "hidden" && !field.value.trim()) field.disabled = true;
      });
    });
  });

  window.addEventListener("pageshow", () => {
    document.querySelectorAll(".lp-search [name]:disabled, [data-filter-form] [name]:disabled").forEach((field) => {
      field.disabled = false;
    });
  });

  /* Enquiry dialog */
  const dialog = document.querySelector("[data-enquiry-dialog]");
  if (!dialog || typeof dialog.showModal !== "function") return;
  const form = dialog.querySelector("[data-enquiry-form]");
  const fields = dialog.querySelector("[data-enquiry-fields]");
  const done = dialog.querySelector("[data-enquiry-done]");
  const doneText = dialog.querySelector("[data-enquiry-done-text]");
  const title = dialog.querySelector("[data-enquiry-title]");
  const eyebrow = dialog.querySelector("[data-enquiry-eyebrow]");
  const projectInput = dialog.querySelector("[data-enquiry-project]");
  const intentInput = dialog.querySelector("[data-enquiry-intent]");
  const sourceInput = dialog.querySelector("[data-enquiry-source]");
  const submit = dialog.querySelector("[data-enquiry-submit]");
  const message = form.querySelector("textarea[name=message]");
  let opener = null;

  const clearErrors = () => {
    dialog.querySelectorAll("[data-error-for]").forEach((el) => { el.hidden = true; el.textContent = ""; });
    form.querySelectorAll("[aria-invalid]").forEach((el) => el.removeAttribute("aria-invalid"));
  };
  const showErrors = (errors) => {
    let firstField = null;
    Object.keys(errors).forEach((name) => {
      const slot = dialog.querySelector('[data-error-for="' + name + '"]') || dialog.querySelector('[data-error-for="__all__"]');
      slot.textContent = errors[name].join(" ");
      slot.hidden = false;
      const field = form.querySelector('[name="' + name + '"]:not([type=hidden])');
      if (field) {
        field.setAttribute("aria-invalid", "true");
        if (slot.id) field.setAttribute("aria-describedby", slot.id);
        if (!firstField) firstField = field;
      }
    });
    if (firstField) firstField.focus();
  };

  dialog.querySelectorAll("[data-error-for]").forEach((el, index) => { el.id = "lp-enq-err-" + index; });

  document.addEventListener("click", (event) => {
    const trigger = event.target.closest("[data-enquire]");
    if (!trigger) return;
    event.preventDefault();
    opener = trigger;
    const projectId = trigger.dataset.project || "";
    const intent = trigger.dataset.intent || "inquiry";
    projectInput.value = projectId;
    projectInput.disabled = !projectId;
    intentInput.value = intent;
    if (projectId) {
      eyebrow.textContent = "Property enquiry";
      title.textContent = trigger.dataset.projectName || "Enquire now";
      sourceInput.value = "Listing enquiry";
      message.placeholder = "Ask about pricing, availability or a site visit";
    } else {
      eyebrow.textContent = "Talk to an expert";
      title.textContent = "Get personalised recommendations";
      sourceInput.value = "Listing expert callback";
      message.placeholder = "Budget, preferred sectors, BHK or anything else";
    }
    clearErrors();
    fields.hidden = false;
    done.hidden = true;
    dialog.showModal();
    const nameField = form.querySelector("input[name=name]");
    if (nameField) nameField.focus();
  });

  dialog.querySelectorAll("[data-dialog-close]").forEach((button) => button.addEventListener("click", () => dialog.close()));
  dialog.addEventListener("click", (event) => {
    if (event.target === dialog) dialog.close();
  });
  dialog.addEventListener("close", () => {
    if (opener) opener.focus({ preventScroll: true });
  });

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    clearErrors();
    const consent = form.querySelector("input[name=consent]");
    if (consent && !consent.checked) {
      showErrors({ consent: ["Please agree to be contacted so we can respond."] });
      return;
    }
    submit.disabled = true;
    const label = submit.textContent;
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
        form.querySelectorAll("input:not([type=hidden]), textarea").forEach((field) => {
          if (field.type === "checkbox") field.checked = false;
          else field.value = "";
        });
        doneText.textContent = data.message || "Thank you — our team will contact you soon.";
        fields.hidden = true;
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
      submit.textContent = label;
    }
  });
})();
