/* Interactive 5-photo onsen gallery strips, nearby spot pills, and accessible lightbox. */
(function () {
  "use strict";

  const lbState = { photos: [], index: 0, title: "", triggerEl: null, bound: false };

  function makeNode(tag, attrs, children) {
    const node = document.createElement(tag);
    if (attrs) {
      for (const [k, v] of Object.entries(attrs)) {
        if (v === null || v === undefined) continue;
        if (k === "className") node.setAttribute("class", String(v));
        else if (k === "textContent") node.textContent = String(v);
        else node.setAttribute(k, String(v));
      }
    }
    if (children !== undefined && children !== null) {
      for (const c of (Array.isArray(children) ? children : [children])) {
        if (c !== null && c !== undefined) {
          node.appendChild(typeof c === "string" || typeof c === "number" ? document.createTextNode(String(c)) : c);
        }
      }
    }
    return node;
  }

  function normalizePhotos(item, fallbackTitle) {
    if (!item) return [];
    const out = [];
    const seen = new Set();
    const rawList = Array.isArray(item.photos) ? item.photos : [];
    rawList.forEach((entry) => {
      const url = typeof entry === "string" ? entry.trim() : String((entry && entry.url) || "").trim();
      const cap = typeof entry === "string" ? fallbackTitle : String((entry && entry.caption_zh) || fallbackTitle).trim();
      if ((url.startsWith("https://") || url.startsWith("http://")) && !seen.has(url)) {
        seen.add(url);
        out.push({ url, caption: cap || fallbackTitle });
      }
    });
    if (!out.length) {
      const single = String(item.photo_url || "").trim();
      if (single.startsWith("https://") || single.startsWith("http://")) {
        out.push({ url: single, caption: fallbackTitle });
      }
    }
    return out;
  }

  function renderLightboxView() {
    const img = document.getElementById("lightbox-img");
    const cap = document.getElementById("lightbox-caption");
    const cnt = document.getElementById("lightbox-counter");
    const titleEl = document.getElementById("lightbox-title");
    const prevBtn = document.getElementById("lightbox-prev");
    const nextBtn = document.getElementById("lightbox-next");
    if (!img || !lbState.photos.length) return;
    const item = lbState.photos[lbState.index] || lbState.photos[0];
    if (titleEl) titleEl.textContent = lbState.title || "實景相片";
    img.src = item.url;
    img.alt = item.caption || lbState.title || "日本酒店實景相片";
    if (cap) cap.textContent = item.caption || "";
    if (cnt) cnt.textContent = `${lbState.index + 1} / ${lbState.photos.length}`;
    const single = lbState.photos.length <= 1;
    if (prevBtn) prevBtn.disabled = single;
    if (nextBtn) nextBtn.disabled = single;
  }

  function stepLightbox(delta) {
    if (lbState.photos.length <= 1) return;
    const len = lbState.photos.length;
    lbState.index = (lbState.index + delta + len) % len;
    renderLightboxView();
  }

  function closeLightbox() {
    const dlg = document.getElementById("photo-lightbox");
    if (dlg && dlg.open) dlg.close();
  }

  function restoreLightboxFocus() {
    const trg = lbState.triggerEl;
    lbState.triggerEl = null;
    if (trg && typeof trg.focus === "function" && document.contains(trg)) {
      trg.focus();
    }
  }

  function bindLightboxEvents() {
    if (lbState.bound) return;
    const dlg = document.getElementById("photo-lightbox");
    if (!dlg) return;
    lbState.bound = true;
    const prevBtn = document.getElementById("lightbox-prev");
    const nextBtn = document.getElementById("lightbox-next");
    const closeBtn = document.getElementById("lightbox-close");
    if (prevBtn) prevBtn.addEventListener("click", () => stepLightbox(-1));
    if (nextBtn) nextBtn.addEventListener("click", () => stepLightbox(1));
    if (closeBtn) closeBtn.addEventListener("click", closeLightbox);
    dlg.addEventListener("click", (e) => { if (e.target === dlg) closeLightbox(); });
    dlg.addEventListener("keydown", (e) => {
      if (e.key === "ArrowLeft") { e.preventDefault(); stepLightbox(-1); }
      else if (e.key === "ArrowRight") { e.preventDefault(); stepLightbox(1); }
      else if (e.key === "Escape") { e.preventDefault(); closeLightbox(); }
    });
    dlg.addEventListener("close", restoreLightboxFocus);
  }

  function openLightbox(photos, startIdx, title, triggerEl) {
    const dlg = document.getElementById("photo-lightbox");
    if (!dlg || !photos || !photos.length) return;
    bindLightboxEvents();
    lbState.photos = photos;
    lbState.index = Math.max(0, Math.min(Number(startIdx || 0), photos.length - 1));
    lbState.title = title || "實景相片";
    lbState.triggerEl = triggerEl || document.activeElement;
    renderLightboxView();
    if (!dlg.open) dlg.showModal();
  }

  function buildThumbStrip(photos, onPick) {
    const btns = [];
    const strip = makeNode("div", { className: "thumb-strip", role: "group", "aria-label": "切換實景相片" });
    photos.forEach((ph, idx) => {
      const btn = makeNode("button", {
        type: "button",
        className: `thumb-btn${idx === 0 ? " is-active" : ""}`,
        "aria-label": `第 ${idx + 1} 張：${ph.caption}`,
        "aria-pressed": idx === 0 ? "true" : "false",
      }, [
        makeNode("img", { src: ph.url, alt: "", width: 120, height: 75, loading: "lazy" }),
      ]);
      btn.addEventListener("click", () => {
        btns.forEach((b, bIdx) => {
          const active = bIdx === idx;
          b.classList.toggle("is-active", active);
          b.setAttribute("aria-pressed", active ? "true" : "false");
        });
        onPick(idx);
      });
      btns.push(btn);
      strip.appendChild(btn);
    });
    return strip;
  }

  function buildStayPhotoNode(opts) {
    const cfg = opts || {};
    const title = String(cfg.title || (cfg.item && (cfg.item.hotel_name || cfg.item.label_zh || cfg.item.title_zh)) || "實景相片");
    const photos = normalizePhotos(cfg.item, title);
    if (!photos.length) return null;

    let activeIdx = 0;
    const isMulti = photos.length >= 2 && cfg.showStrip !== false;
    const isOnsen = cfg.item && cfg.item.stay_type !== "city" && cfg.item.kind !== "city";
    const badgeTxt = photos.length >= 5 && isOnsen ? "📷 5張溫泉實景" : "📷 實景相";
    const mainImg = makeNode("img", {
      src: photos[0].url,
      alt: photos[0].caption,
      width: 640,
      height: 400,
      loading: cfg.eager ? "eager" : "lazy",
      className: "stay-photo-img",
    });
    const mainBtn = makeNode("button", {
      type: "button",
      className: "photo-main-btn",
      "aria-label": `放大查看 ${title} 實景相片`,
    }, [mainImg]);
    mainBtn.addEventListener("click", () => openLightbox(photos, activeIdx, title, mainBtn));

    const wrap = makeNode("div", { className: "stay-photo-wrap" }, [
      mainBtn,
      makeNode("span", { className: "photo-badge", textContent: badgeTxt }),
    ]);
    const box = makeNode("figure", { className: "stay-photo-box" }, [wrap]);
    if (!isMulti) return box;

    const capEl = makeNode("span", { className: "photo-caption", textContent: photos[0].caption });
    const zoomLabel = photos.length >= 5 ? "放大睇晒 5 張相" : `放大睇晒 ${photos.length} 張相`;
    const zoomBtn = makeNode("button", { type: "button", className: "photo-zoom-btn", textContent: zoomLabel });
    zoomBtn.addEventListener("click", () => openLightbox(photos, activeIdx, title, zoomBtn));
    box.appendChild(makeNode("div", { className: "photo-meta-row" }, [capEl, zoomBtn]));
    box.appendChild(buildThumbStrip(photos, (idx) => {
      activeIdx = idx;
      mainImg.src = photos[idx].url;
      mainImg.alt = photos[idx].caption;
      capEl.textContent = photos[idx].caption;
    }));
    return box;
  }

  const normSpot = (s) => String(s || "").normalize("NFKC").replace(/[\s\u3000・·.,()（）/／\-‐‑–!！?？:：]+/g, "").toLowerCase();

  function getSpotMedia(name) {
    const map = window.DEALS_DATA && window.DEALS_DATA.spot_media;
    return (map && name && map[normSpot(name)]) || null;
  }

  function isDirectSpotUrl(rawUrl) {
    const u = String(rawUrl || "").trim();
    return (u.startsWith("https://") || u.startsWith("http://")) && u.includes("/kankou/spt_");
  }

  function makeBriefRow(cls, label, text) {
    return makeNode("li", { className: "spot-brief-row" }, [
      makeNode("span", { className: `spot-brief-k${cls ? ` ${cls}` : ""}`, textContent: label }),
      makeNode("span", { className: "spot-brief-v", textContent: text }),
    ]);
  }

  function buildSpotReviewBox(media, compact) {
    if (!media || (!media.play_zh && !media.family_zh && !media.summary_zh)) return null;
    const rateTxt = media.rating > 0 ? `★ ${Number(media.rating).toFixed(1)}` : "";
    const cntTxt = media.review_count > 0 ? `(${Number(media.review_count).toLocaleString("en-US")}則)` : "";
    const headMeta = [rateTxt, cntTxt].filter(Boolean).join(" ") || media.reviewer_meta || "";
    const srcUrl = String(media.source_url || "").trim();
    const hasLink = isDirectSpotUrl(srcUrl);
    const rows = [];
    if (media.play_zh) rows.push(makeBriefRow("", "🎡 有咩玩", media.play_zh));
    if (media.family_zh) rows.push(makeBriefRow("", "🗣️ 日本家庭", media.family_zh));
    if (media.why_go_zh) rows.push(makeBriefRow("is-pro", "✅ 點解去", media.why_go_zh));
    if (media.skip_if_zh) rows.push(makeBriefRow("is-con", "⚠️ 未必去", media.skip_if_zh));
    if (!rows.length && media.summary_zh) rows.push(makeBriefRow("", "🎡 重點簡介", media.summary_zh));
    const foot = (media.reviewer_meta || hasLink) ? makeNode("div", { className: "pz-review-foot" }, [
      media.reviewer_meta ? makeNode("span", { className: "pz-review-meta", textContent: media.reviewer_meta }) : null,
      hasLink ? makeNode("a", { href: srcUrl, target: "_blank", rel: "noopener noreferrer", className: "pz-review-link", textContent: "查看評價來源 ↗" }) : null,
    ].filter(Boolean)) : null;
    return makeNode("div", { className: `pz-jp-review${compact ? " is-compact" : ""}` }, [
      makeNode("div", { className: "pz-review-head" }, [
        makeNode("strong", { textContent: "👨‍👩‍👧‍👦 景點玩法 ＆ 日本家庭評價綜合" }),
        headMeta ? makeNode("span", { className: "pz-review-score", textContent: headMeta }) : null,
      ].filter(Boolean)),
      makeNode("ul", { className: "spot-brief-list" }, rows),
      foot,
    ].filter(Boolean));
  }

  function buildRichSpotCard(sp, item, hasPick) {
    const name = String((sp && sp.name_zh) || "").trim();
    const url = String((sp && sp.maps_url) || "").trim();
    if (!name || !url) return null;
    const media = getSpotMedia(name);
    const photos = normalizePhotos(media || sp, name);
    let thumbBtn = null;
    if (photos.length) {
      thumbBtn = makeNode("button", { type: "button", className: "spot-thumb-btn js-only", "aria-label": `放大查看 ${name} 實景相片` }, [
        makeNode("img", { src: photos[0].url, alt: name, width: 56, height: 42, loading: "lazy", className: "spot-thumb-img" }),
      ]);
      thumbBtn.addEventListener("click", () => openLightbox(photos, 0, name, thumbBtn));
    }
    const rateTxt = media && media.rating > 0 ? ` ★ ${Number(media.rating).toFixed(1)}` : "";
    const metaTxt = [sp.tag_zh, sp.access_zh].filter(Boolean).join(" · ");
    const srcUrl = String((media && media.source_url) || "").trim();
    const actRow = makeNode("div", { className: "spot-rich-actions" }, [
      isDirectSpotUrl(srcUrl)
        ? makeNode("a", { href: srcUrl, target: "_blank", rel: "noopener noreferrer", className: "spot-act-link", textContent: "評價來源 ↗" })
        : null,
      makeNode("a", { href: url, target: "_blank", rel: "noopener noreferrer", className: "spot-act-link", textContent: "地圖 ↗" }),
    ].filter(Boolean));
    if (hasPick) {
      const pick = makeNode("button", { type: "button", className: "spot-pick-btn js-only", textContent: "🧩 搵附近酒店", "aria-label": `揀選 ${name} 入拼圖搵附近酒店` });
      pick.addEventListener("click", () => window.PuzzleSpotsUI.addWishlistSpotByData(sp, item));
      actRow.appendChild(pick);
    }
    const briefRows = [];
    if (media && media.play_zh) briefRows.push(makeBriefRow("", "🎡 有咩玩", media.play_zh));
    if (media && media.family_zh) briefRows.push(makeBriefRow("", "🗣️ 日本家庭", media.family_zh));
    if (media && (media.why_go_zh || media.skip_if_zh)) {
      const goSkip = [media.why_go_zh ? `✅ ${media.why_go_zh}` : "", media.skip_if_zh ? `⚠️ ${media.skip_if_zh}` : ""].filter(Boolean).join(" ｜ ");
      briefRows.push(makeBriefRow("is-pro", "⚖️ 去唔去", goSkip));
    } else if (media && media.summary_zh) {
      briefRows.push(makeBriefRow("", "🎡 重點簡介", media.summary_zh));
    }
    const body = makeNode("div", { className: "spot-rich-body" }, [
      makeNode("div", { className: "spot-rich-head" }, [
        makeNode("strong", { className: "spot-rich-name", textContent: `${name}${rateTxt}` }),
        metaTxt ? makeNode("span", { className: "spot-rich-meta", textContent: metaTxt }) : null,
      ].filter(Boolean)),
      briefRows.length ? makeNode("ul", { className: "spot-brief-list is-inline" }, briefRows) : null,
      actRow,
    ].filter(Boolean));
    return makeNode("div", { className: "spot-rich-card" }, [thumbBtn, body].filter(Boolean));
  }

  function buildNearbySpotsNode(item) {
    const spots = item && Array.isArray(item.nearby_spots) ? item.nearby_spots : [];
    if (!spots.length) return null;
    const hasPick = Boolean(window.PuzzleSpotsUI && window.PuzzleSpotsUI.addWishlistSpotByData);
    const listEl = makeNode("div", { className: "spots-list" });
    spots.slice(0, 4).forEach((sp) => {
      const card = buildRichSpotCard(sp, item, hasPick);
      if (card) listEl.appendChild(card);
    });
    if (!listEl.childNodes.length) return null;
    return makeNode("div", { className: "spots-block" }, [
      makeNode("div", { className: "spots-heading", textContent: "📍 附近必去景點（玩法特色・日本家庭實評・去／唔去分析）" }),
      listEl,
    ]);
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", bindLightboxEvents);
  else bindLightboxEvents();

  window.GallerySpotsUI = { normalizePhotos, normSpot, getSpotMedia, buildSpotReviewBox, buildStayPhotoNode, buildNearbySpotsNode, openLightbox };
})();
