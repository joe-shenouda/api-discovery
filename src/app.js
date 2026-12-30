/* API Discovery app: directory, parsed spec insights, curated collections and category guides. */
var INSIGHT_ENTRIES = (typeof INSIGHTS !== "undefined" && INSIGHTS && INSIGHTS.entries) ? INSIGHTS.entries : {};
var GUIDE_DATA = (typeof GUIDES !== "undefined" && GUIDES) ? GUIDES : {collections: [], categories: [], criteria: {}, snapshot: ""};
var activeCollection = null;
var lastFocused = null;

function esc(s) {
  return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) {
    return {"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c];
  });
}

function fmtNum(n) {
  var value = Number(n);
  if (!isFinite(value)) return "0";
  return value.toLocaleString("en-US");
}

function insightFor(a) {
  return a && INSIGHT_ENTRIES[a.key] ? INSIGHT_ENTRIES[a.key] : null;
}

function opsOf(a) {
  var ins = insightFor(a);
  return ins && ins.ok && typeof ins.o === "number" ? ins.o : null;
}

function populateAuthFilter() {
  var select = document.getElementById("authFilter");
  if (!select) return;
  var counts = {};
  var noneCount = 0;
  Object.keys(INSIGHT_ENTRIES).forEach(function (key) {
    var ins = INSIGHT_ENTRIES[key];
    if (!ins || !ins.ok) return;
    var auth = ins.auth || [];
    if (!auth.length) noneCount += 1;
    auth.forEach(function (scheme) { counts[scheme] = (counts[scheme] || 0) + 1; });
  });
  var names = Object.keys(counts).sort(function (a, b) { return counts[b] - counts[a] || a.localeCompare(b); });
  var html = '<option value="">Any auth</option>';
  names.forEach(function (name) {
    html += '<option value="' + esc(name) + '">' + esc(name) + ' (' + fmtNum(counts[name]) + ')</option>';
  });
  if (noneCount) html += '<option value="__none__">None declared (' + fmtNum(noneCount) + ')</option>';
  select.innerHTML = html;
}

function filter() {
  var q = (document.getElementById("search").value || "").toLowerCase().trim();
  var activeCat = document.querySelector("#catGrid .cat-card.active");
  var cat = activeCat ? (activeCat.dataset.cat || "").trim() : "";
  var sort = document.getElementById("sort").value;
  var authSelect = document.getElementById("authFilter");
  var auth = authSelect ? authSelect.value : "";
  var insightToggle = document.getElementById("insightOnly");
  var insightOnly = !!(insightToggle && insightToggle.checked);
  var items = DATA.slice();
  if (q) {
    items = items.filter(function (a) {
      var ins = insightFor(a);
      var extra = "";
      if (ins && ins.ok) {
        extra = " " + (ins.sv || "") + " " + (ins.srv || "") + " " + (ins.lic || "") + " " +
          (ins.tags || []).join(" ") + " " + (ins.auth || []).join(" ");
      }
      var hay = (a.name + " " + (a.desc || "") + " " + a.key + " " + (a.category || "") + extra).toLowerCase();
      return hay.indexOf(q) !== -1;
    });
  }
  if (cat) items = items.filter(function (a) { return (a.category || "").trim() === cat; });
  if (auth) {
    items = items.filter(function (a) {
      var ins = insightFor(a);
      if (!ins || !ins.ok) return false;
      var list = ins.auth || [];
      return auth === "__none__" ? list.length === 0 : list.indexOf(auth) !== -1;
    });
  }
  if (insightOnly) items = items.filter(function (a) { var ins = insightFor(a); return !!(ins && ins.ok); });
  if (activeCollection) {
    var allowed = activeCollection.apiKeys || [];
    items = items.filter(function (a) { return allowed.indexOf(a.key) !== -1; });
  }
  if (sort === "name") {
    items.sort(function (a, b) { return a.name.localeCompare(b.name); });
  } else if (sort === "name-desc") {
    items.sort(function (a, b) { return b.name.localeCompare(a.name); });
  } else if (sort === "ops-desc") {
    items.sort(function (a, b) {
      var x = opsOf(a), y = opsOf(b);
      if (x == null && y == null) return a.name.localeCompare(b.name);
      if (x == null) return 1;
      if (y == null) return -1;
      return y - x || a.name.localeCompare(b.name);
    });
  } else if (sort === "ops-asc") {
    items.sort(function (a, b) {
      var x = opsOf(a), y = opsOf(b);
      if (x == null && y == null) return a.name.localeCompare(b.name);
      if (x == null) return 1;
      if (y == null) return -1;
      return x - y || a.name.localeCompare(b.name);
    });
  }
  return items;
}

function updateCollectionBanner() {
  var banner = document.getElementById("collectionBanner");
  if (!banner) return;
  if (!activeCollection) {
    banner.hidden = true;
    banner.innerHTML = "";
    return;
  }
  banner.hidden = false;
  banner.innerHTML = '<span><strong>Collection: ' + esc(activeCollection.title) + '</strong> (' +
    fmtNum(activeCollection.count) + ' APIs). Rule: ' + esc(activeCollection.criteria) + '</span>' +
    '<button type="button" id="clearCollectionBtn">Clear collection</button>';
  var clear = document.getElementById("clearCollectionBtn");
  if (clear) clear.addEventListener("click", function () { activeCollection = null; renderEditorial(); render(); });
}

function render() {
  var grid = document.getElementById("grid");
  if (!grid) return;
  var items = filter();
  document.getElementById("count").textContent = fmtNum(items.length) + " API" + (items.length !== 1 ? "s" : "");
  updateCollectionBanner();
  if (!items.length) {
    grid.innerHTML = '<div class="empty">No APIs match your criteria. Clear a filter or clear the active collection to see more results.</div>';
    return;
  }
  grid.innerHTML = items.map(function (a) {
    var idx = DATA.indexOf(a);
    var ins = insightFor(a);
    var insOk = !!(ins && ins.ok);
    return '<div class="api-card" data-idx="' + idx + '" tabindex="0" role="button" aria-label="Show details for ' + esc(a.name) + '">' +
      '<div class="api-card-icon">◆</div>' +
      '<div class="api-card-title">' + esc(a.name) + '<span class="ver">v' + esc(a.version) + '</span></div>' +
      (a.desc ? '<div class="api-card-desc">' + esc(a.desc) + '</div>' : "") +
      '<div class="api-card-meta"><span class="tag">' + esc(a.category) + '</span>' +
      (insOk ? '<span class="tag" title="Documented operations in the parsed specification snapshot">' + fmtNum(ins.o) + ' operations</span>' : "") +
      (insOk && ins.auth && ins.auth.length ? '<span class="tag" title="Declared authentication schemes">' + esc(ins.auth.slice(0, 2).join(", ")) + '</span>' : "") +
      (a.swaggerUrl ? '<span class="tag">OpenAPI</span>' : "") +
      (a.email ? '<span class="tag">Contact</span>' : "") +
      '</div>' +
      '<a class="api-card-link" href="' + esc(a.swaggerUrl || "#") + '" target="_blank" rel="noopener noreferrer">View specification →</a></div>';
  }).join("");
  Array.prototype.forEach.call(grid.querySelectorAll(".api-card"), function (el) {
    el.addEventListener("click", function (ev) { if (ev.target.closest("a")) return; openModal(parseInt(el.dataset.idx, 10)); });
    el.addEventListener("keydown", function (ev) {
      if (ev.target !== el) return;
      if (ev.key === "Enter" || ev.key === " ") { ev.preventDefault(); openModal(parseInt(el.dataset.idx, 10)); }
    });
  });
}

function categoryGuideFor(category) {
  var list = GUIDE_DATA.categories || [];
  for (var i = 0; i < list.length; i++) if (list[i].category === category) return list[i];
  return null;
}

function openModal(idx) {
  var a = DATA[idx];
  if (!a) return;
  var o = document.getElementById("modal");
  var ins = insightFor(a);
  var insightHtml = "";
  if (ins && ins.ok) {
    insightHtml = '<h3>Specification summary</h3>' +
      '<div class="field"><strong>Spec version</strong><span>' + esc(ins.sv || "Not stated") + '</span></div>' +
      '<div class="field"><strong>Operations</strong><span>' + fmtNum(ins.o) + ' across ' + fmtNum(ins.e) + ' documented paths</span></div>' +
      '<div class="field"><strong>Authentication</strong><span>' + esc((ins.auth && ins.auth.length) ? ins.auth.join(", ") : "None declared") + '</span></div>' +
      (ins.srv ? '<div class="field"><strong>Server</strong><span>' + esc(ins.srv) + '</span></div>' : "") +
      '<div class="field"><strong>Licence</strong><span>' + esc(ins.lic || "Not stated") + '</span></div>' +
      ((ins.tags && ins.tags.length) ? '<div class="field"><strong>Tags</strong><span>' + ins.tags.map(function (t) { return '<span class="insight-pill">' + esc(t) + '</span>'; }).join("") + '</span></div>' : "") +
      '<div class="field"><strong>Spec size</strong><span>' + fmtNum(ins.b) + ' bytes, SHA-256 <code>' + esc(ins.sha || "") + '</code></span></div>';
  } else if (ins) {
    insightHtml = '<h3>Specification summary</h3><p class="insight-note">The pinned specification snapshot records this spec as unavailable: <strong>' + esc(ins.err || "unknown") + '</strong>. No fields are inferred when a specification cannot be parsed within the snapshot bounds.</p>';
  } else {
    insightHtml = '<h3>Specification summary</h3><p class="insight-note">No specification insight record exists for this API in the pinned snapshot.</p>';
  }
  var guide = categoryGuideFor(a.category);
  var guideHtml = guide ? '<h3>Category guide: ' + esc(guide.category) + '</h3><p class="insight-note">' + esc(guide.guide) + '</p>' : "";
  var meta = (typeof INSIGHTS !== "undefined" && INSIGHTS && INSIGHTS.meta) ? INSIGHTS.meta : {};
  o.querySelector("#modalContent").innerHTML =
    '<h2 id="modalTitle">' + esc(a.name) + '</h2>' +
    '<div class="field"><strong>Version</strong><span>' + esc(a.version) + '</span></div>' +
    '<div class="field"><strong>Category</strong><span>' + esc(a.category) + '</span></div>' +
    (a.email ? '<div class="field"><strong>Contact</strong><span>' + esc(a.email) + '</span></div>' : "") +
    (a.url ? '<div class="field"><strong>Website</strong><span><a href="' + esc(a.url) + '" target="_blank" rel="noopener noreferrer">' + esc(a.url) + '</a></span></div>' : "") +
    (a.swaggerUrl ? '<div class="field"><strong>Spec</strong><span><a href="' + esc(a.swaggerUrl) + '" target="_blank" rel="noopener noreferrer">' + esc(a.swaggerUrl).substring(0, 96) + '…</a></span></div>' : "") +
    (a.updated ? '<div class="field"><strong>Updated</strong><span>' + esc(a.updated).substring(0, 10) + '</span></div>' : "") +
    (a.desc ? '<h3>Description</h3><p>' + esc(a.desc) + '</p>' : "") +
    insightHtml + guideHtml +
    '<p class="insight-note" style="margin-top:1rem">Directory snapshot dated ' + esc(meta.snapshot || GUIDE_DATA.snapshot || "") +
    '; parsed specs ' + fmtNum(meta.okCount || 0) + ' of ' + fmtNum(meta.specCount || 0) +
    ' with ' + fmtNum(meta.failedCount || 0) + ' explicit failure record(s). Raw specifications are not committed to this repository.</p>';
  lastFocused = document.activeElement;
  o.classList.add("open");
  o.setAttribute("aria-hidden", "false");
  document.body.style.overflow = "hidden";
  var close = document.getElementById("modalClose");
  if (close) close.focus();
}

function closeModal() {
  var o = document.getElementById("modal");
  if (!o.classList.contains("open")) return;
  o.classList.remove("open");
  o.setAttribute("aria-hidden", "true");
  document.body.style.overflow = "";
  if (lastFocused && lastFocused.focus) lastFocused.focus();
}

function setCategory(category) {
  var catGrid = document.getElementById("catGrid");
  if (!catGrid) return;
  var cards = catGrid.querySelectorAll(".cat-card");
  var found = null;
  Array.prototype.forEach.call(cards, function (card) {
    var match = (card.dataset.cat || "").trim() === category;
    card.classList.toggle("active", match);
    if (match) found = card;
  });
  if (found) found.click();
}

function renderEditorial() {
  var colList = document.getElementById("collectionList");
  var guideList = document.getElementById("categoryGuides");
  if (!colList || !guideList) return;
  var criteria = GUIDE_DATA.criteria || {};
  var meta = (typeof INSIGHTS !== "undefined" && INSIGHTS && INSIGHTS.meta) ? INSIGHTS.meta : {};
  var colNote = document.getElementById("collectionsNote");
  if (colNote) colNote.textContent = (criteria.collections || "") + " Snapshot: " + (GUIDE_DATA.snapshot || meta.snapshot || "") + ". Parsed specs: " + fmtNum(meta.okCount || 0) + " of " + fmtNum(meta.specCount || 0) + " (" + fmtNum(meta.failedCount || 0) + " explicit failure record).";
  var guideNote = document.getElementById("guidesNote");
  if (guideNote) guideNote.textContent = criteria.categoryGuides || "";
  colList.innerHTML = (GUIDE_DATA.collections || []).map(function (col) {
    var active = activeCollection && activeCollection.id === col.id;
    return '<article class="collection-card' + (active ? " active" : "") + '" data-collection-card="' + esc(col.id) + '">' +
      '<h3>' + esc(col.title) + '</h3>' +
      '<p>' + esc(col.description) + '</p>' +
      '<div class="collection-rule"><strong>Rule:</strong> ' + esc(col.criteria) + '</div>' +
      '<div class="collection-actions"><span class="collection-count">' + fmtNum(col.count) + ' APIs</span>' +
      '<button type="button" data-collection="' + esc(col.id) + '">' + (active ? "Clear collection" : "Show collection") + '</button></div></article>';
  }).join("");
  guideList.innerHTML = (GUIDE_DATA.categories || []).map(function (row) {
    var auth = (row.topAuth || []).slice(0, 3).map(function (x) { return esc(x.type) + " (" + fmtNum(x.count) + ")"; }).join(", ") || "None declared";
    var stats = '<span>Top auth: ' + auth + '</span><span>Median ' + fmtNum(row.medianOperations) + ' operations</span><span>Max ' + fmtNum(row.maxOperations) + '</span>' +
      '<span>Described ' + row.describedSharePct + '%</span>' +
      ((row.collectionIds || []).length ? '<span>Collections: ' + esc(row.collectionIds.join(", ")) + '</span>' : "");
    var examples = (row.examples || []).map(function (ex) {
      return '<button type="button" class="guide-example" data-example-key="' + esc(ex.key) + '"><strong>' + esc(ex.name) + '</strong><span>' + fmtNum(ex.operations) + ' ops · ' + (ex.auth && ex.auth.length ? esc(ex.auth.join(", ")) : "no auth declared") + '</span></button>';
    }).join("");
    return '<details class="guide-card" data-guide-category="' + esc(row.category) + '"><summary><span>' + esc(row.category) + '</span><small>' + fmtNum(row.apiCount) + ' APIs · ' + fmtNum(row.insightsOk) + ' parsed</small></summary>' +
      '<div class="guide-body"><p>' + esc(row.guide) + '</p><div class="guide-stats">' + stats + '</div>' +
      '<div class="guide-examples">' + examples + '</div>' +
      '<button type="button" class="guide-browse" data-browse-cat="' + esc(row.category) + '">Browse ' + esc(row.category) + ' APIs</button></div></details>';
  }).join("");
}

document.getElementById("search").addEventListener("input", function () { document.getElementById("search2").value = this.value; render(); });
document.getElementById("search2").addEventListener("input", function () { document.getElementById("search").value = this.value; render(); });
document.getElementById("sort").addEventListener("change", render);
var authFilterEl = document.getElementById("authFilter");
if (authFilterEl) authFilterEl.addEventListener("change", render);
var insightOnlyEl = document.getElementById("insightOnly");
if (insightOnlyEl) insightOnlyEl.addEventListener("change", render);

var catGrid = document.getElementById("catGrid");
if (catGrid) {
  catGrid.addEventListener("click", function (e) {
    var card = e.target.closest(".cat-card");
    if (!card) return;
    Array.prototype.forEach.call(catGrid.querySelectorAll(".cat-card"), function (c) { c.classList.remove("active"); });
    card.classList.add("active");
    render();
  });
}

var collectionList = document.getElementById("collectionList");
if (collectionList) {
  collectionList.addEventListener("click", function (e) {
    var btn = e.target.closest("[data-collection]");
    if (!btn) return;
    var id = btn.dataset.collection;
    var found = (GUIDE_DATA.collections || []).filter(function (c) { return c.id === id; })[0];
    if (!found) return;
    activeCollection = (activeCollection && activeCollection.id === id) ? null : found;
    if (activeCollection) {
      document.getElementById("search").value = "";
      document.getElementById("search2").value = "";
      var searchWrap = document.getElementById("search");
      if (searchWrap) searchWrap.dispatchEvent(new Event("input"));
      var af = document.getElementById("authFilter");
      if (af) af.value = "";
      var io = document.getElementById("insightOnly");
      if (io) io.checked = false;
      if (catGrid) {
        Array.prototype.forEach.call(catGrid.querySelectorAll(".cat-card"), function (c) { c.classList.remove("active"); });
        var all = catGrid.querySelector(".cat-card-all");
        if (all) all.classList.add("active");
      }
      var target = document.getElementById("catGrid");
      if (target) target.scrollIntoView({behavior: "smooth", block: "start"});
    }
    renderEditorial();
    render();
  });
}

var categoryGuides = document.getElementById("categoryGuides");
if (categoryGuides) {
  categoryGuides.addEventListener("click", function (e) {
    var exBtn = e.target.closest("[data-example-key]");
    if (exBtn) {
      var key = exBtn.dataset.exampleKey;
      for (var i = 0; i < DATA.length; i++) if (DATA[i].key === key) { openModal(i); break; }
      return;
    }
    var browse = e.target.closest("[data-browse-cat]");
    if (browse) {
      activeCollection = null;
      renderEditorial();
      render();
      setCategory(browse.dataset.browseCat);
      var grid = document.getElementById("grid");
      if (grid) grid.scrollIntoView({behavior: "smooth", block: "start"});
    }
  });
}

document.getElementById("modalClose").addEventListener("click", closeModal);
document.getElementById("modal").addEventListener("click", function (e) { if (e.target === e.currentTarget) closeModal(); });
document.addEventListener("keydown", function (e) {
  var o = document.getElementById("modal");
  if (!o.classList.contains("open")) return;
  if (e.key === "Escape") { closeModal(); return; }
  if (e.key === "Tab") {
    var f = o.querySelectorAll('a[href], button:not([disabled]), input, select, textarea, [tabindex]:not([tabindex="-1"])');
    if (!f.length) return;
    var first = f[0], last = f[f.length - 1];
    if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); }
    else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
  }
});

populateAuthFilter();
renderEditorial();
render();
