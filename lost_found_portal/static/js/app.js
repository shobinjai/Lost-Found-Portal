(function () {
  "use strict";

  // 1. Mobile Navigation Toggle
  const navToggle = document.getElementById("nav-toggle");
  const navTabs = document.getElementById("nav-tabs");
  if (navToggle && navTabs) {
    navToggle.addEventListener("click", () => {
      navTabs.classList.toggle("open");
    });
  }

  // 2. Dismissible Flash Alerts
  document.querySelectorAll(".flash-close").forEach((btn) => {
    btn.addEventListener("click", () => {
      const flash = btn.closest(".flash");
      if (flash) flash.remove();
    });
  });

  // 3. Password Visibility Toggle
  document.querySelectorAll(".pw-toggle").forEach((btn) => {
    btn.addEventListener("click", () => {
      const input = btn.previousElementSibling;
      if (!input) return;
      const show = input.type === "password";
      input.type = show ? "text" : "password";
      btn.setAttribute("aria-label", show ? "Hide password" : "Show password");
    });
  });

  // 4. Image Lightbox Modal
  const lightbox = document.getElementById("image-lightbox");
  const lightboxImg = document.getElementById("lightbox-img");
  const lightboxTitle = document.getElementById("lightbox-title");
  const lightboxClose = document.getElementById("lightbox-close");

  function openLightbox(src, title) {
    if (!lightbox || !lightboxImg) return;
    lightboxImg.src = src;
    if (lightboxTitle) lightboxTitle.textContent = title || "Item photo";
    lightbox.classList.add("open");
    document.body.style.overflow = "hidden";
  }

  function closeLightbox() {
    if (!lightbox) return;
    lightbox.classList.remove("open");
    document.body.style.overflow = "";
    if (lightboxImg) lightboxImg.src = "";
  }

  document.addEventListener("click", (e) => {
    const trigger = e.target.closest("[data-lightbox-src]");
    if (trigger) {
      e.preventDefault();
      openLightbox(trigger.dataset.lightboxSrc, trigger.dataset.lightboxTitle);
    }
  });

  if (lightboxClose) lightboxClose.addEventListener("click", closeLightbox);
  if (lightbox) {
    lightbox.addEventListener("click", (e) => {
      if (e.target === lightbox) closeLightbox();
    });
  }
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") closeLightbox();
  });

  // 5. Category Visual Pills (Report Form)
  const catGrid = document.getElementById("cat-grid");
  const catInput = document.getElementById("category-input");
  if (catGrid && catInput) {
    catGrid.querySelectorAll(".cat-pill").forEach((pill) => {
      pill.addEventListener("click", () => {
        catGrid.querySelectorAll(".cat-pill").forEach((p) => p.classList.remove("selected"));
        pill.classList.add("selected");
        catInput.value = pill.dataset.value;
      });
    });
  }

  // 6. Photo Studio (File Upload + Live WebRTC Camera)
  const studio = document.getElementById("photo-studio");
  if (studio) {
    const tabs = studio.querySelectorAll(".studio-tab");
    const panels = studio.querySelectorAll(".studio-panel");
    const fileInput = document.getElementById("item-image-input");
    const dropzone = document.getElementById("photo-dropzone");
    const capturedInput = document.getElementById("captured-image-data");
    const previewBox = document.getElementById("photo-preview-box");
    const previewThumb = document.getElementById("photo-preview-thumb");
    const previewName = document.getElementById("photo-preview-name");
    const previewSub = document.getElementById("photo-preview-sub");
    const clearBtn = document.getElementById("photo-clear-btn");

    const video = document.getElementById("camera-video");
    const canvas = document.getElementById("camera-canvas");
    const placeholder = document.getElementById("camera-placeholder");
    const liveBadge = document.getElementById("camera-live-badge");
    const startCamBtn = document.getElementById("start-camera-btn");
    const captureBtn = document.getElementById("capture-photo-btn");
    const switchCamBtn = document.getElementById("switch-camera-btn");
    const stopCamBtn = document.getElementById("stop-camera-btn");
    const camStatus = document.getElementById("camera-status-msg");

    let stream = null;
    let facingMode = "environment";

    function stopStream() {
      if (stream) {
        stream.getTracks().forEach((t) => t.stop());
        stream = null;
      }
      if (video) {
        video.srcObject = null;
        video.classList.remove("active");
      }
      if (liveBadge) liveBadge.classList.remove("active");
      if (placeholder) placeholder.style.display = "block";
      if (captureBtn) captureBtn.style.display = "none";
      if (switchCamBtn) switchCamBtn.style.display = "none";
      if (stopCamBtn) stopCamBtn.style.display = "none";
    }

    async function startCamera() {
      if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
        if (camStatus) camStatus.textContent = "Live camera is not supported in this browser. Please upload a photo instead.";
        return;
      }
      stopStream();
      if (camStatus) camStatus.textContent = "Starting live camera...";
      try {
        stream = await navigator.mediaDevices.getUserMedia({
          video: { facingMode: { ideal: facingMode }, width: { ideal: 1280 }, height: { ideal: 720 } },
          audio: false,
        });
        video.srcObject = stream;
        await video.play();
        video.classList.add("active");
        if (liveBadge) liveBadge.classList.add("active");
        if (placeholder) placeholder.style.display = "none";
        if (captureBtn) captureBtn.style.display = "inline-flex";
        if (switchCamBtn) switchCamBtn.style.display = "inline-flex";
        if (stopCamBtn) stopCamBtn.style.display = "inline-flex";
        if (camStatus) camStatus.textContent = "";
      } catch (err) {
        if (camStatus) {
          camStatus.textContent = "Could not access camera. Please allow permission or use Upload Photo.";
        }
      }
    }

    function showPreview(src, name, subtitle) {
      if (!previewBox) return;
      previewThumb.src = src;
      previewName.textContent = name;
      previewSub.textContent = subtitle;
      previewBox.classList.add("active");
    }

    function clearPhoto() {
      if (fileInput) fileInput.value = "";
      if (capturedInput) capturedInput.value = "";
      if (previewBox) previewBox.classList.remove("active");
      if (previewThumb) previewThumb.src = "";
    }

    tabs.forEach((tab) => {
      tab.addEventListener("click", () => {
        const target = tab.dataset.studioTab;
        tabs.forEach((t) => t.classList.toggle("active", t === tab));
        panels.forEach((p) => p.classList.toggle("active", p.dataset.studioPanel === target));
        if (target !== "camera") stopStream();
      });
    });

    if (dropzone && fileInput) {
      dropzone.addEventListener("click", () => fileInput.click());
      dropzone.addEventListener("dragover", (e) => {
        e.preventDefault();
        dropzone.classList.add("dragover");
      });
      dropzone.addEventListener("dragleave", () => dropzone.classList.remove("dragover"));
      dropzone.addEventListener("drop", (e) => {
        e.preventDefault();
        dropzone.classList.remove("dragover");
        if (e.dataTransfer.files && e.dataTransfer.files[0]) {
          fileInput.files = e.dataTransfer.files;
          handleFileSelected(e.dataTransfer.files[0]);
        }
      });
      fileInput.addEventListener("change", () => {
        if (fileInput.files && fileInput.files[0]) {
          handleFileSelected(fileInput.files[0]);
        }
      });
    }

    function handleFileSelected(file) {
      if (!file.type.startsWith("image/")) {
        alert("Please choose an image file (JPG, PNG, WEBP, GIF).");
        clearPhoto();
        return;
      }
      if (capturedInput) capturedInput.value = "";
      const reader = new FileReader();
      reader.onload = (ev) => {
        const kb = Math.max(1, Math.round(file.size / 1024));
        showPreview(ev.target.result, file.name, `Uploaded photo (${kb} KB)`);
      };
      reader.readAsDataURL(file);
    }

    if (startCamBtn) startCamBtn.addEventListener("click", startCamera);
    if (switchCamBtn) {
      switchCamBtn.addEventListener("click", () => {
        facingMode = facingMode === "environment" ? "user" : "environment";
        startCamera();
      });
    }
    if (stopCamBtn) stopCamBtn.addEventListener("click", stopStream);

    if (captureBtn && video && canvas) {
      captureBtn.addEventListener("click", () => {
        const w = video.videoWidth || 960;
        const h = video.videoHeight || 720;
        canvas.width = w;
        canvas.height = h;
        const ctx = canvas.getContext("2d");
        ctx.drawImage(video, 0, 0, w, h);
        const dataUrl = canvas.toDataURL("image/jpeg", 0.88);
        if (fileInput) fileInput.value = "";
        if (capturedInput) capturedInput.value = dataUrl;
        showPreview(dataUrl, "live-camera-capture.jpg", `Live photo captured (${w}×${h})`);
        stopStream();
      });
    }

    if (clearBtn) clearBtn.addEventListener("click", clearPhoto);
    window.addEventListener("beforeunload", stopStream);
  }

  // 7. Direct Description Tags (Colour, Brand/Model, Contents, Material, Condition, Marks/Stickers)
  const descField = document.getElementById("item-description");
  document.querySelectorAll("[data-desc-tag]").forEach((chip) => {
    chip.addEventListener("click", () => {
      if (!descField) return;
      const tag = chip.dataset.descTag;
      const cur = descField.value.trim();
      descField.value = cur ? `${cur}${cur.endsWith(",") || cur.endsWith(".") ? " " : ", "}${tag}: ` : `${tag}: `;
      chip.classList.add("used");
      descField.focus();
      descField.setSelectionRange(descField.value.length, descField.value.length);
    });
  });

  // 8. Client-side Filter & Search (My Tickets & Admin)
  const filterBar = document.querySelector("[data-filter-bar]");
  if (filterBar) {
    const chips = filterBar.querySelectorAll(".filter-chip");
    const searchInput = filterBar.querySelector("[data-filter-search]");
    const items = document.querySelectorAll("[data-filter-item]");
    const emptyFilter = document.getElementById("filter-empty-state");
    let activeFilter = "all";

    function applyFilter() {
      const q = (searchInput ? searchInput.value : "").trim().toLowerCase();
      let visible = 0;
      items.forEach((el) => {
        const kind = (el.dataset.kind || "").toLowerCase();
        const status = (el.dataset.status || "").toLowerCase();
        const text = (el.dataset.searchText || el.textContent || "").toLowerCase();
        const matchesChip =
          activeFilter === "all" || kind === activeFilter || status === activeFilter;
        const matchesQuery = !q || text.includes(q);
        const show = matchesChip && matchesQuery;
        el.style.display = show ? "" : "none";
        if (show) visible++;
      });
      if (emptyFilter) emptyFilter.style.display = visible === 0 && items.length > 0 ? "block" : "none";
    }

    chips.forEach((chip) => {
      chip.addEventListener("click", () => {
        chips.forEach((c) => c.classList.remove("active"));
        chip.classList.add("active");
        activeFilter = chip.dataset.filterValue || "all";
        applyFilter();
      });
    });

    if (searchInput) {
      searchInput.addEventListener("input", applyFilter);
    }
  }

  // 9. Live Dashboard Feed Polling
  const liveFeedGrid = document.getElementById("live-feed-grid");
  const liveUpdatedEl = document.getElementById("live-updated-at");
  const liveRefreshBtn = document.getElementById("live-refresh-btn");

  const CATEGORY_EMOJI = {
    "Electronics": "📱",
    "Bags & Wallets": "🎒",
    "ID & Documents": "🪪",
    "Keys": "🔑",
    "Jewelry": "💍",
    "Apparels": "🧥",
    "Books": "📚",
    "Other": "📦",
  };

  function renderLiveFeed(data) {
    if (!data) return;
    if (data.stats) {
      const map = {
        "stat-lost": data.stats.lost,
        "stat-found": data.stats.found,
        "stat-matched": data.stats.matched,
        "stat-returned": data.stats.returned,
      };
      Object.entries(map).forEach(([id, val]) => {
        const el = document.getElementById(id);
        if (el && typeof val === "number") el.textContent = val;
      });
    }
    if (liveUpdatedEl && data.updated_at) {
      liveUpdatedEl.textContent = `Updated ${data.updated_at}`;
    }
    if (!liveFeedGrid || !Array.isArray(data.feed)) return;

    if (data.feed.length === 0) {
      liveFeedGrid.innerHTML = `
        <div class="empty-state" style="grid-column:1/-1;">
          <div class="empty-icon">📡</div>
          <h3>Waiting for live activity</h3>
          <p>New community lost alerts and successful returns will stream here automatically.</p>
        </div>`;
      return;
    }

    liveFeedGrid.innerHTML = "";
    data.feed.forEach((item) => {
      const isReturned = item.status === "Returned";
      const emoji = CATEGORY_EMOJI[item.category] || "📦";
      const card = document.createElement("div");
      card.className = "ticket-card";

      const media = document.createElement("div");
      media.className = "ticket-media compact";
      if (item.image_url) {
        const img = document.createElement("img");
        img.className = "ticket-photo";
        img.src = item.image_url;
        img.alt = item.item_name;
        img.dataset.lightboxSrc = item.image_url;
        img.dataset.lightboxTitle = item.item_name;
        media.appendChild(img);
        const hint = document.createElement("span");
        hint.className = "ticket-zoom-hint";
        hint.textContent = "Click to zoom";
        media.appendChild(hint);
      } else {
        const art = document.createElement("div");
        art.className = "ticket-art " + (isReturned ? "found" : "lost");
        const em = document.createElement("div");
        em.className = "ticket-art-emoji";
        em.textContent = emoji;
        const lbl = document.createElement("div");
        lbl.className = "ticket-art-label";
        lbl.textContent = item.category;
        art.appendChild(em);
        art.appendChild(lbl);
        media.appendChild(art);
      }

      const topBadges = document.createElement("div");
      topBadges.className = "ticket-top-badges";
      const kindPill = document.createElement("span");
      kindPill.className = "kind-pill " + (isReturned ? "found" : "lost");
      kindPill.textContent = item.ticket_code;
      const statusPill = document.createElement("span");
      statusPill.className = "status-pill " + (isReturned ? "status-returned" : "status-open");
      statusPill.textContent = isReturned ? "Returned" : "Active Alert";
      topBadges.appendChild(kindPill);
      topBadges.appendChild(statusPill);
      media.appendChild(topBadges);

      const body = document.createElement("div");
      body.className = "ticket-body";
      const title = document.createElement("h3");
      title.className = "ticket-title";
      title.textContent = item.item_name;

      const foot = document.createElement("div");
      foot.className = "ticket-foot";
      const loc = document.createElement("span");
      loc.className = "meta-item";
      loc.textContent = `📍 ${item.location}`;
      const dt = document.createElement("span");
      dt.className = "meta-item";
      dt.textContent = `📅 ${item.date}`;
      const tag = document.createElement("span");
      tag.className = "tag";
      tag.textContent = item.category;
      foot.appendChild(loc);
      foot.appendChild(dt);
      foot.appendChild(tag);

      body.appendChild(title);
      body.appendChild(foot);
      card.appendChild(media);
      card.appendChild(body);
      liveFeedGrid.appendChild(card);
    });
  }

  async function refreshLiveFeed() {
    if (!liveFeedGrid) return;
    try {
      const res = await fetch("/api/live-feed");
      if (res.ok) renderLiveFeed(await res.json());
    } catch (e) {
      console.error("Live feed poll failed", e);
    }
  }

  if (liveFeedGrid) {
    if (liveRefreshBtn) liveRefreshBtn.addEventListener("click", refreshLiveFeed);
    setInterval(refreshLiveFeed, 12000);
  }

  // 10. Match Notification Bell + Live Polling
  const notifWrap = document.getElementById("notif-wrap");
  const notifBtn = document.getElementById("notif-bell-btn");
  const notifDropdown = document.getElementById("notif-dropdown");
  const notifBadge = document.getElementById("notif-badge");
  const notifHeadCount = document.getElementById("notif-head-count");
  const notifList = document.getElementById("notif-list");
  const toastStack = document.getElementById("live-toast-stack");

  if (notifBtn && notifDropdown) {
    notifBtn.addEventListener("click", (e) => {
      e.stopPropagation();
      const open = notifDropdown.classList.toggle("open");
      notifBtn.setAttribute("aria-expanded", open ? "true" : "false");
    });
    document.addEventListener("click", (e) => {
      if (notifWrap && !notifWrap.contains(e.target)) {
        notifDropdown.classList.remove("open");
        notifBtn.setAttribute("aria-expanded", "false");
      }
    });
  }

  function showLiveToast(item) {
    if (!toastStack) return;
    const toast = document.createElement("div");
    toast.className = "live-toast";
    toast.innerHTML = `
      <div class="live-toast-icon">🔔</div>
      <div class="live-toast-body">
        <div class="live-toast-title"></div>
        <div class="live-toast-sub"></div>
        <a class="btn btn-accent btn-sm" style="margin-top:.45rem;">View Now</a>
      </div>
      <button type="button" class="flash-close" aria-label="Dismiss">&times;</button>`;
    toast.querySelector(".live-toast-title").textContent = item.title;
    toast.querySelector(".live-toast-sub").textContent = item.subtitle;
    toast.querySelector("a").href = item.url;
    toast.querySelector(".flash-close").addEventListener("click", () => toast.remove());
    toastStack.appendChild(toast);
    setTimeout(() => { if (toast.parentNode) toast.remove(); }, 9000);
  }

  function renderNotifications(data) {
    if (!data || !notifList) return;
    const count = data.count || 0;
    if (notifBadge) {
      notifBadge.textContent = count;
      notifBadge.classList.toggle("show", count > 0);
    }
    if (notifHeadCount) notifHeadCount.textContent = count;

    notifList.innerHTML = "";
    if (!data.items || !data.items.length) {
      const empty = document.createElement("div");
      empty.className = "notif-empty";
      empty.textContent = "No match alerts yet. When a found item matches your keywords, you’ll see it here.";
      notifList.appendChild(empty);
      return;
    }

    let seenIds = [];
    try {
      seenIds = JSON.parse(sessionStorage.getItem("lf_seen_notifs") || "[]");
    } catch (_) {
      seenIds = [];
    }
    const newIds = [];

    data.items.forEach((n) => {
      const row = document.createElement("a");
      row.className = "notif-item";
      row.href = n.url;
      if (n.image_url) {
        const img = document.createElement("img");
        img.className = "notif-thumb";
        img.src = n.image_url;
        img.alt = "";
        row.appendChild(img);
      } else {
        const ic = document.createElement("span");
        ic.className = "notif-thumb";
        ic.textContent = n.kind === "chat_active" ? "💬" : "✨";
        row.appendChild(ic);
      }
      const body = document.createElement("div");
      body.className = "notif-body";
      const t = document.createElement("div");
      t.className = "notif-title";
      t.textContent = n.title;
      const s = document.createElement("div");
      s.className = "notif-sub";
      s.textContent = n.subtitle;
      body.appendChild(t);
      body.appendChild(s);
      row.appendChild(body);
      notifList.appendChild(row);

      if (n.id && !seenIds.includes(n.id)) {
        newIds.push(n.id);
        showLiveToast(n);
      }
    });

    if (newIds.length) {
      try {
        sessionStorage.setItem("lf_seen_notifs", JSON.stringify([...seenIds, ...newIds].slice(-40)));
      } catch (_) {}
    }
  }

  async function pollNotifications() {
    if (document.body.dataset.userType !== "user") return;
    try {
      const res = await fetch("/api/notifications");
      if (res.ok) renderNotifications(await res.json());
    } catch (e) {
      console.error("Notification poll failed", e);
    }
  }

  if (document.body.dataset.userType === "user" && notifList) {
    pollNotifications();
    setInterval(pollNotifications, 10000);
  }

  // 12. Contact Admin Modal
  const contactModal = document.getElementById("contact-admin-modal");
  const openContactBtn = document.getElementById("open-contact-admin");
  const closeContactBtn = document.getElementById("close-contact-admin");
  const cancelContactBtn = document.getElementById("cancel-contact-admin");

  function closeContactModal() {
    if (!contactModal) return;
    contactModal.classList.remove("open");
    document.body.style.overflow = "";
  }

  if (openContactBtn && contactModal) {
    openContactBtn.addEventListener("click", () => {
      contactModal.classList.add("open");
      document.body.style.overflow = "hidden";
    });
  }
  if (closeContactBtn) closeContactBtn.addEventListener("click", closeContactModal);
  if (cancelContactBtn) cancelContactBtn.addEventListener("click", closeContactModal);
  if (contactModal) {
    contactModal.addEventListener("click", (e) => {
      if (e.target === contactModal) closeContactModal();
    });
  }
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") closeContactModal();
  });
})();
