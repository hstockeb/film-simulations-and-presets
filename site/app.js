// One viewer, two sections. Each page says which half it shows and where the
// site root is: <body data-kind="sims|presets" data-root="../">
const REPO = "https://github.com/hstockeb/film-simulations-and-presets";
const KIND = document.body.dataset.kind;
const ROOT = document.body.dataset.root || "";
const SECTION = {
  sims: { zip: "Film-Simulations", start: /Portra 400/,
          blurb: "Emulations of real film stocks and of camera makers' built-in looks." },
  presets: { zip: "Presets", start: /Storm Sky/,
             blurb: "Looks of their own — not modelled on any film or camera." },
}[KIND];
const ZIP = name => `${REPO}/releases/latest/download/${name}.zip`;
const zipName = family => family.replace(/\s+/g, "-");
const reduceMotion = matchMedia("(prefers-reduced-motion: reduce)");

const el = id => document.getElementById(id);
const compare = el("compare"), after = el("after");
let looks = [], current = -1, pos = 50, frames = [], frame = "lake";
// the image of look L on the chosen sample photo (falls back to the first)
const pick = (L, k) => ((L.frames || {})[frame] || L)[k];

function setPos(pct) {
  pos = Math.max(0, Math.min(100, pct));
  const n = Math.round(pos);
  compare.style.setProperty("--pos", pos + "%");
  compare.setAttribute("aria-valuenow", n);
  compare.setAttribute("aria-valuetext", `${n}% original, ${100 - n}% look`);
}

function show(i, push) {
  if (i < 0 || i >= looks.length || i === current) return;
  current = i;
  const L = looks[i];
  after.src = ROOT + pick(L, "image");
  after.alt = L.name;
  el("tag-look").textContent = L.name;
  el("cap-name").textContent = L.name;
  el("cap-family").textContent = `${L.family} · ${L.kindName}`;
  const dl = el("dl-one");
  dl.href = ROOT + L.preset;
  dl.setAttribute("download", decodeURIComponent(L.preset.split("/").pop()));
  dl.setAttribute("aria-label", `Download the ${L.name} preset (.xmp)`);
  document.querySelectorAll(".look").forEach(b =>
    b.setAttribute("aria-current", Number(b.dataset.i) === i ? "true" : "false"));
  // warm the cache for the neighbours so stepping through is instant
  [i - 1, i + 1].forEach(j => { if (looks[j]) new Image().src = ROOT + pick(looks[j], "image"); });
  if (push) history.replaceState(null, "", "#" + L.slug);
}

function setFrame(id) {
  const F = frames.find(f => f.id === id);
  if (!F || id === frame) return;
  frame = id;
  el("before").src = ROOT + F.original;
  document.querySelectorAll("#frames button").forEach(b =>
    b.setAttribute("aria-pressed", b.dataset.frame === id ? "true" : "false"));
  document.querySelectorAll(".look").forEach(b => {
    b.querySelector("img").src = ROOT + pick(looks[Number(b.dataset.i)], "thumb");
  });
  const i = current; current = -1; show(i, false);
}

function slugify(s) { return s.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, ""); }

function make(tag, cls, text) {
  const n = document.createElement(tag);
  if (cls) n.className = cls;
  if (text != null) n.textContent = text;
  return n;
}

function build(data) {
  const mine = data.families.filter(f => f.kind === KIND);
  const total = mine.reduce((a, f) => a + f.looks.length, 0);
  el("summary").textContent = `${total} looks for Lightroom · ${SECTION.blurb}`;
  el("dl-all").href = ZIP(SECTION.zip);
  el("dl-all").textContent = `Download all ${total} (.zip)`;
  el("before").src = ROOT + data.original;
  frames = data.frames || [];
  const fbox = el("frames");
  if (fbox && frames.length > 1) {
    for (const F of frames) {
      const b = make("button", "btn small", F.name);
      b.type = "button";
      b.dataset.frame = F.id;
      b.setAttribute("aria-pressed", F.id === frame ? "true" : "false");
      b.addEventListener("click", () => setFrame(F.id));
      fbox.appendChild(b);
    }
  }
  const kindName = Object.fromEntries(data.kinds.map(k => [k.id, k.name]));
  const list = el("list");
  for (const k of data.kinds.filter(k => k.id === KIND)) {
    const fams = data.families.filter(f => f.kind === k.id);
    if (!fams.length) continue;
    const sec = make("section", "kind");
    const n = fams.reduce((a, f) => a + f.looks.length, 0);
    sec.appendChild(make("h3", "edge", `${k.name} · ${n}`));
    for (const f of fams) {
      const div = make("div", "family");
      const h4 = make("h4");
      h4.appendChild(make("span", null, f.name));
      const zip = make("a", null, `${f.looks.length} · zip ↓`);
      zip.href = ZIP(zipName(f.name));
      zip.setAttribute("aria-label", `Download all ${f.looks.length} ${f.name} looks (.zip)`);
      h4.appendChild(zip);
      div.appendChild(h4);
      const grid = make("div", "grid");
      for (const L of f.looks) {
        const i = looks.length;
        looks.push({ ...L, family: f.name, kindName: kindName[f.kind], slug: slugify(f.slug + " " + L.name) });
        const b = make("button", "look");
        b.type = "button";
        b.dataset.i = i;
        b.title = L.name;
        const img = make("img");
        Object.assign(img, { loading: "lazy", decoding: "async", width: 600, height: 400, alt: "" });
        img.src = ROOT + pick(L, "thumb");
        b.append(img, make("span", null, L.name));
        b.addEventListener("click", () => {
          show(i, true);
          if (matchMedia("(max-width: 980px)").matches)
            scrollTo({ top: 0, behavior: reduceMotion.matches ? "auto" : "smooth" });
        });
        grid.appendChild(b);
      }
      div.appendChild(grid);
      sec.appendChild(div);
    }
    list.appendChild(sec);
  }
  const start = fromHash();
  show(start >= 0 ? start : Math.max(0, looks.findIndex(L => SECTION.start.test(L.name))), false);
}

function fromHash() {
  const slug = decodeURIComponent(location.hash.slice(1));
  return slug ? looks.findIndex(L => L.slug === slug) : -1;
}
addEventListener("hashchange", () => { const i = fromHash(); if (i >= 0) show(i, false); });

// dragging
function fromEvent(e) {
  const r = compare.getBoundingClientRect();
  if (r.width) setPos((e.clientX - r.left) / r.width * 100);
}
let dragging = false;
const stop = () => { dragging = false; };
compare.addEventListener("pointerdown", e => {
  if (e.button !== 0) return;
  dragging = true;
  compare.setPointerCapture(e.pointerId);
  fromEvent(e);
});
compare.addEventListener("pointermove", e => { if (dragging) fromEvent(e); });
["pointerup", "pointercancel", "lostpointercapture"].forEach(t => compare.addEventListener(t, stop));

// Keys: ←/→ (Home/End, PageUp/PageDown) move the divider, ↑/↓ step through
// the looks. Only when focus is on the page itself, the slider or a look —
// links, buttons elsewhere and browser shortcuts (Alt+←) keep their keys.
document.addEventListener("keydown", e => {
  if (e.altKey || e.ctrlKey || e.metaKey || e.defaultPrevented) return;
  const t = e.target;
  const onLook = t.classList && t.classList.contains("look");
  if (!(t === document.body || t === compare || onLook || t.id === "main")) return;
  const step = e.shiftKey ? 1 : 5;
  const move = { ArrowLeft: -step, ArrowRight: step, PageDown: -25, PageUp: 25 }[e.key];
  if (move !== undefined && (t === compare || e.key.startsWith("Arrow"))) setPos(pos + move);
  else if (e.key === "Home" && t === compare) setPos(0);
  else if (e.key === "End" && t === compare) setPos(100);
  else if (e.key === "ArrowDown" || e.key === "ArrowUp") {
    // from the focused thumbnail if there is one, else from the look on show
    const from = onLook ? Number(t.dataset.i) : current;
    const next = from + (e.key === "ArrowDown" ? 1 : -1);
    show(next, true);
    const b = current === next && document.querySelector(`.look[data-i="${next}"]`);
    if (b) {
      if (onLook) b.focus();
      b.scrollIntoView({ block: "nearest", behavior: reduceMotion.matches ? "auto" : "smooth" });
    }
  }
  else return;
  e.preventDefault();
});

setPos(50);
fetch(ROOT + "looks.json")
  .then(r => { if (!r.ok) throw new Error(r.status); return r.json(); })
  .then(build)
  .catch(() => { el("list").textContent = "Could not load the list of looks."; });
