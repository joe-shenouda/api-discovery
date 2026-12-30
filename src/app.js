
function esc(s){if(!s)return"";var d=document.createElement("div");d.textContent=s;return d.innerHTML}

function filter(){
  var q = (document.getElementById("search").value || "").toLowerCase().trim();
  var activeCat = document.querySelector("#catGrid .cat-card.active");
  var cat = activeCat ? (activeCat.dataset.cat || "").trim() : "";
  var sort = document.getElementById("sort").value;
  var items = DATA;
  if(q) items = items.filter(function(a){return a.name.toLowerCase().indexOf(q) !== -1 || a.desc.toLowerCase().indexOf(q) !== -1 || a.key.toLowerCase().indexOf(q) !== -1});
  if(cat) items = items.filter(function(a){return (a.category || "").trim() === cat});
  if(sort === "name") items.sort(function(a,b){return a.name.localeCompare(b.name)});
  else if(sort === "name-desc") items.sort(function(a,b){return b.name.localeCompare(a.name)});
  return items;
}

function render(){
  var grid = document.getElementById("grid");
  if(!grid) return;
  var items = filter();
  document.getElementById("count").textContent = items.length.toLocaleString("en-US") + " API" + (items.length !== 1 ? "s" : "");
  if(!items.length){grid.innerHTML = "<div class=\"empty\">No APIs match your criteria.</div>"; return;}
  grid.innerHTML = items.map(function(a){
    var idx = DATA.indexOf(a);
    return "<div class=\"api-card\" data-idx=\"" + idx + "\" tabindex=\"0\" role=\"button\" aria-label=\"Show details for " + esc(a.name).replace(/\"/g, '&quot;') + "\"><div class=\"api-card-icon\">◆</div><div class=\"api-card-title\">" + esc(a.name) + "<span class=\"ver\">v" + esc(a.version) + "</span></div>" + (a.desc ? "<div class=\"api-card-desc\">" + esc(a.desc) + "</div>" : "") + "<div class=\"api-card-meta\"><span class=\"tag\">" + esc(a.category) + "</span>" + (a.swaggerUrl ? "<span class=\"tag\">OpenAPI</span>" : "") + (a.email ? "<span class=\"tag\">Contact</span>" : "") + "</div><a class=\"api-card-link\" href=\"" + (a.swaggerUrl || "#") + "\" target=\"_blank\" rel=\"noopener noreferrer\">View specification →</a></div>";
  }).join("");
  Array.from(grid.querySelectorAll(".api-card")).forEach(function(el){
    el.addEventListener("click", function(ev){ if(ev.target.closest("a")) return; openModal(parseInt(el.dataset.idx)); });
    el.addEventListener("keydown", function(ev){ if(ev.target !== el) return; if(ev.key === "Enter" || ev.key === " "){ ev.preventDefault(); openModal(parseInt(el.dataset.idx)); } });
  });
}

function openModal(idx){
  var a = DATA[idx];
  if(!a) return;
  var o = document.getElementById("modal");
  document.getElementById("modalContent").innerHTML =
    "<h2 id=\"modalTitle\">" + esc(a.name) + "</h2>" +
    "<div class=\"field\"><strong>Version</strong><span>" + esc(a.version) + "</span></div>" +
    "<div class=\"field\"><strong>Category</strong><span>" + esc(a.category) + "</span></div>" +
    (a.email ? "<div class=\"field\"><strong>Contact</strong><span>" + esc(a.email) + "</span></div>" : "") +
    (a.url ? "<div class=\"field\"><strong>Website</strong><span><a href=\"" + esc(a.url) + "\" target=\"_blank\" rel=\"noopener noreferrer\">" + esc(a.url) + "</a></span></div>" : "") +
    (a.swaggerUrl ? "<div class=\"field\"><strong>Spec</strong><span><a href=\"" + esc(a.swaggerUrl) + "\" target=\"_blank\" rel=\"noopener noreferrer\">" + esc(a.swaggerUrl).substring(0,80) + "…</a></span></div>" : "") +
    (a.updated ? "<div class=\"field\"><strong>Updated</strong><span>" + esc(a.updated).substring(0,10) + "</span></div>" : "") +
    (a.desc ? "<h3>Description</h3><p>" + esc(a.desc) + "</p>" : "");
  lastFocused = document.activeElement;
  o.classList.add("open");
  o.setAttribute("aria-hidden", "false");
  document.body.style.overflow = "hidden";
  document.getElementById("modalClose").focus();
}

var lastFocused = null;
function closeModal(){
  var o = document.getElementById("modal");
  if(!o.classList.contains("open")) return;
  o.classList.remove("open");
  o.setAttribute("aria-hidden", "true");
  document.body.style.overflow = "";
  if(lastFocused && lastFocused.focus) lastFocused.focus();
}

document.getElementById("search").addEventListener("input", function(){ document.getElementById("search2").value = this.value; render(); });
document.getElementById("search2").addEventListener("input", function(){ document.getElementById("search").value = this.value; render(); });
document.getElementById("sort").addEventListener("change", render);

var catGrid = document.getElementById("catGrid");
if(catGrid){
  catGrid.addEventListener("click", function(e){
    var card = e.target.closest(".cat-card");
    if(!card) return;
    catGrid.querySelectorAll(".cat-card").forEach(function(c){ c.classList.remove("active"); });
    card.classList.add("active");
    render();
  });
}

document.getElementById("modalClose").addEventListener("click", closeModal);
document.getElementById("modal").addEventListener("click", function(e){ if(e.target === e.currentTarget) closeModal(); });
document.addEventListener("keydown", function(e){
  var o = document.getElementById("modal");
  if(!o.classList.contains("open")) return;
  if(e.key === "Escape"){ closeModal(); return; }
  if(e.key === "Tab"){
    var f = o.querySelectorAll('a[href], button:not([disabled]), input, select, textarea, [tabindex]:not([tabindex="-1"])');
    if(!f.length) return;
    var first = f[0], last = f[f.length - 1];
    if(e.shiftKey && document.activeElement === first){ e.preventDefault(); last.focus(); }
    else if(!e.shiftKey && document.activeElement === last){ e.preventDefault(); first.focus(); }
  }
});

render();
