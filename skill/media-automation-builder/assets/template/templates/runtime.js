// Fit text, report layout faults, and (for video) show the page exactly as it is at a given second.
const texts = root => [...root.querySelectorAll("[data-text]")].filter(e => e.textContent.trim());
const shown = e => { const r = e.getBoundingClientRect(); return r.width > 0 && r.height > 0; };

function overflow(page) {
  const box = page.getBoundingClientRect(), s = getComputedStyle(page), out = [];
  const area = { l: box.left + parseFloat(s.paddingLeft), r: box.right - parseFloat(s.paddingRight),
                 t: box.top + parseFloat(s.paddingTop), b: box.bottom - parseFloat(s.paddingBottom) };
  for (const e of texts(page)) {
    if (!shown(e)) continue;
    const range = document.createRange(); range.selectNodeContents(e);
    // Sideways the ink counts; vertically the line box, because a font's own box is taller than its letters.
    const r = range.getBoundingClientRect(), v = e.getBoundingClientRect(), slack = Math.min(0.12 * parseFloat(getComputedStyle(e).fontSize), Math.min(innerWidth, innerHeight) / 100);
    if (r.left < area.l - slack || r.right > area.r + slack || v.top < area.t - 2 || v.bottom > area.b + 2)
      out.push(`text does not fit: "${e.textContent.trim().slice(0, 60)}"`);
  }
  for (const e of page.querySelectorAll(".sub")) if (lines(e) > 6) out.push(`too much text for one picture: "${e.textContent.trim().slice(0, 60)}"`);
  const air = 1.5 * Math.min(innerWidth, innerHeight) / 100;   // parts may not touch either
  const blocks = [...page.querySelectorAll("[data-block]")].filter(shown);
  blocks.forEach((a, i) => blocks.slice(i + 1).forEach(b => {
    if (a.contains(b) || b.contains(a)) return;
    const p = a.getBoundingClientRect(), q = b.getBoundingClientRect();
    if (Math.min(p.right, q.right) - Math.max(p.left, q.left) > 2 && Math.min(p.bottom, q.bottom) - Math.max(p.top, q.top) > -air)
      out.push(`parts overlap or touch: ${a.dataset.block} and ${b.dataset.block}`);
  }));
  return out;
}

const lines = e => { const s = getComputedStyle(e);
  return Math.round((e.clientHeight - parseFloat(s.paddingTop) - parseFloat(s.paddingBottom)) / parseFloat(s.lineHeight)); };
function fit(page) {
  for (const s of page.querySelectorAll(".stat")) {   // a wide number shrinks alone, not together with the text
    const b = s.querySelector("b"), room = s.clientWidth * (s.classList.contains("strip") ? 0.5 : 1);
    const range = document.createRange(); range.selectNodeContents(b);
    s.style.setProperty("--n", Math.min(1, room / range.getBoundingClientRect().width).toFixed(3));
  }
  const big = page.querySelector("h1, h2"), most = +(page.dataset.lines || 4);
  let k = +(page.dataset.max || 1.3);
  for (;; k -= k > 1.4 ? 0.06 : 0.03) {
    page.style.setProperty("--k", k.toFixed(3));
    const tall = big && +big.dataset.tall ? big.clientHeight > +big.dataset.tall * innerHeight : false;
    if ((!overflow(page).length && !tall && (!big || lines(big) <= most)) || k <= 0.5) break;
  }
}

// ----- video -----
let animations = [];
const FA = "۰۱۲۳۴۵۶۷۸۹", toLatin = s => s.replace(/[۰-۹]/g, d => FA.indexOf(d)).replace(/٫/g, ".").replace(/٬/g, ",");
function counted(full, p) {
  if (p >= 1) return full;
  const persian = /[۰-۹]/.test(full), latin = toLatin(full), m = latin.match(/\d[\d,]*(\.\d+)?/);
  if (!m) return full;
  const digits = (m[1] || ".").length - 1, value = parseFloat(m[0].replace(/,/g, "")) * p;
  let n = value.toFixed(digits);
  if (m[0].includes(",")) n = n.replace(/\B(?=(\d{3})+(?!\d))/g, ",");
  let s = latin.slice(0, m.index) + n + latin.slice(m.index + m[0].length);
  if (persian) s = s.replace(/\d/g, d => FA[d]).replace(/,/g, "٬").replace(/(?<=[۰-۹])\.(?=[۰-۹])/g, "٫");
  return s;
}
const ease = x => 1 - Math.pow(1 - Math.min(1, Math.max(0, x)), 3);

window.setup = async () => {
  await document.fonts.ready;
  await Promise.all([...document.images].map(i => i.decode().catch(() => {})));
  // Measure the finished layout, not the first moment of an entrance.
  document.documentElement.classList.add("measuring");
  // Cropping would lose too much of this picture: show it whole instead.
  for (const m of document.querySelectorAll(".media.cover:not(.forced)")) {
    const r = m.clientWidth / m.clientHeight / parseFloat(getComputedStyle(m).getPropertyValue("--ratio"));
    if (Math.min(r, 1 / r) < 0.55) { m.classList.replace("cover", "contain"); m.classList.add("whole"); };
  }
  document.querySelectorAll(".page").forEach(fit);
  const faults = [...document.querySelectorAll(".page")].flatMap(overflow);
  if (window.extra) faults.push(...window.extra());
  const box = document.querySelector("#caption");
  if (box) for (const c of window.CAPTIONS) {
    box.textContent = c[2];
    if (lines(box) > 2) faults.push(`caption is longer than two lines: "${c[2].slice(0, 60)}"`);
  }
  document.documentElement.classList.remove("measuring");
  for (const i of document.images) if (!i.naturalWidth) faults.push(`picture could not be shown: ${decodeURI(i.src).split("/").pop()}`);
  for (const f of ["400 20px Vazirmatn", "800 20px Vazirmatn", '600 20px "JetBrains Mono"'])
    if (!(await document.fonts.load(f)).length) faults.push(`font not loaded: ${f}`);
  animations = document.getAnimations(); animations.forEach(a => a.pause());
  return [...new Set(faults)];
};

window.seek = async t => {
  const now = window.moment ? [window.moment(t)] : [];
  for (const s of document.querySelectorAll(".scene")) {
    const on = t >= +s.dataset.start && t < +s.dataset.end + +s.dataset.fade;
    s.style.visibility = on ? "visible" : "hidden"; now.push(on ? 1 : 0);
  }
  for (const a of animations) { a.currentTime = t * 1000; now.push(a.effect.getComputedTiming().progress); }
  for (const b of document.querySelectorAll("[data-count]")) {
    const s = counted(b.dataset.count, ease((t - +b.dataset.from) / 1.1));
    if (b.textContent !== s) b.textContent = s;
    now.push(s);
  }
  const box = document.querySelector("#caption");
  if (box) {
    const c = window.CAPTIONS.find(c => t >= c[0] && t < c[1]);
    box.textContent = c ? c[2] : ""; box.style.visibility = c ? "visible" : "hidden"; now.push(c ? c[0] : "");
  }
  for (const i of document.querySelectorAll("[data-frames]")) {
    const n = Math.min(+i.dataset.frames, Math.max(1, Math.floor((t - +i.dataset.from) * +i.dataset.fps + 1e-6) + 1));
    const src = `${i.dataset.folder}/${String(n).padStart(6, "0")}.jpg`;
    if (i.getAttribute("src") !== src) { i.src = src; await i.decode(); }
    now.push(n);
  }
  return now.join();
};
