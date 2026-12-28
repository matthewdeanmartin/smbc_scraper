"use strict";
const $ = (s) => document.querySelector(s);
const NS = "http://www.w3.org/2000/svg";
const BLIND = "https://matthewdeanmartin.github.io/smbc_for_the_blind/comics/";
const css = (name) => getComputedStyle(document.documentElement).getPropertyValue(name).trim();
const fmt = (n) => n.toLocaleString("en-US");
const pct = (n) => (n < 10 ? n.toFixed(1) : Math.round(n)) + "%";

function el(tag, attrs = {}, ...kids) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) k in node && k !== "list" ? (node[k] = v) : node.setAttribute(k, v);
  node.append(...kids);
  return node;
}
function svg(tag, attrs, parent, text) {
  const node = document.createElementNS(NS, tag);
  for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, v);
  if (text !== undefined) node.textContent = text;
  parent?.append(node);
  return node;
}
/* Redraw at the real width, and when light or dark mode changes. */
const dark = matchMedia("(prefers-color-scheme: dark)");
function responsive(node, draw) {
  let last = 0;
  new ResizeObserver(() => {
    const width = Math.floor(node.clientWidth);
    if (width && width !== last) draw((last = width));
  }).observe(node);
  dark.addEventListener("change", () => last && draw(last));
}
const tip = $("#tip");
function showTip(x, y, title, rows) {
  tip.replaceChildren(el("div", {}, title));
  for (const [value, label, key] of rows) {
    const line = el("div");
    if (key) line.append(el("i", { className: `k line ${key}` }));
    line.append(el("b", {}, value), " " + label);
    tip.append(line);
  }
  tip.hidden = false;
  const box = tip.getBoundingClientRect();
  tip.style.left = Math.max(8, Math.min(x + 14, innerWidth - box.width - 8)) + "px";
  tip.style.top = (y + box.height + 22 > innerHeight ? y - box.height - 12 : y + 14) + "px";
}
const hideTip = () => (tip.hidden = true);
addEventListener("scroll", hideTip, { passive: true });

function tableView(node, head, rows) {
  node.parentElement.querySelector("details")?.remove();
  const body = el("tbody");
  for (const row of rows) body.append(el("tr", {}, ...row.map((c) => el("td", {}, String(c)))));
  const table = el("table", {}, el("thead", {}, el("tr", {}, ...head.map((h) => el("th", { scope: "col" }, h)))), body);
  node.after(el("details", {}, el("summary", {}, "Show as a table"), el("div", { className: "scroll", tabIndex: 0 }, table)));
}

function niceStep(max) {
  const raw = max / 4, unit = 10 ** Math.floor(Math.log10(raw));
  return [1, 2, 2.5, 5, 10].map((m) => m * unit).find((s) => s >= raw);
}
/* series: [{name, values, tips?}]. Colors follow the position in the list. */
function lineChart(node, label, years, series, format, named = true) {
  const max = Math.max(...series.flatMap((s) => s.values), 0.1);
  const step = niceStep(max), top = Math.ceil(max / step) * step;
  const draw = (width) => {
    const height = 270, left = 40, bottom = 26, head = 12;
    const right = named && series.length > 1 ? 104 : 44;
    const root = svg("svg", { viewBox: `0 0 ${width} ${height}`, height, role: "img", tabindex: 0, "aria-label": `${label}. Line chart, ${years[0]} to ${years.at(-1)}. Use the arrow keys to read each year, or open the table.` });
    const x = (i) => left + (i * (width - left - right)) / (years.length - 1);
    const y = (v) => height - bottom - (v / top) * (height - bottom - head);
    for (let v = 0; v <= top + step / 2; v += step) {
      svg("line", { x1: left, x2: width - right, y1: y(v), y2: y(v), stroke: v ? "var(--grid)" : "var(--axis)" }, root);
      svg("text", { x: left - 8, y: y(v) + 4, "text-anchor": "end" }, root, format(+v.toFixed(2), true));
    }
    const every = width < 480 ? 10 : 5;
    years.forEach((year, i) => {
      if (year % every === 0) svg("text", { x: x(i), y: height - 7, "text-anchor": "middle" }, root, year);
    });
    const cross = svg("line", { y1: head, y2: height - bottom, stroke: "var(--ink2)", visibility: "hidden" }, root);
    const ends = [];
    series.forEach((s, n) => {
      const color = `var(--s${n + 1})`;
      svg("path", { d: s.values.map((v, i) => `${i ? "L" : "M"}${x(i).toFixed(1)} ${y(v).toFixed(1)}`).join(""), fill: "none", stroke: color, "stroke-width": 2, "stroke-linejoin": "round", "stroke-linecap": "round" }, root);
      const end = y(s.values.at(-1));
      svg("circle", { cx: x(years.length - 1), cy: end, r: 4, fill: color, stroke: "var(--surface)", "stroke-width": 2 }, root);
      ends.push(end);
    });
    const apart = ends.every((a, i) => ends.every((b, j) => i === j || Math.abs(a - b) > 16));
    series.forEach((s, n) => {
      const text = series.length > 1 ? (named && apart ? s.name : "") : format(s.values.at(-1));
      if (text) svg("text", { x: x(years.length - 1) + 9, y: ends[n] + 4, class: "strong" }, root, text);
    });
    let at = years.length - 1;
    const point = (i, cx, cy) => {
      at = Math.max(0, Math.min(years.length - 1, i));
      cross.setAttribute("x1", x(at)); cross.setAttribute("x2", x(at));
      cross.setAttribute("visibility", "visible");
      const box = root.getBoundingClientRect();
      showTip(cx ?? box.left + x(at), cy ?? box.top + 40, years[at], series.map((s, n) => [format(s.values[at]), s.tips ? `${s.name} ${s.tips[at]}` : s.name, `s${n + 1}`]));
    };
    const clear = () => { hideTip(); cross.setAttribute("visibility", "hidden"); };
    const move = (e) => point(Math.round(((e.clientX - root.getBoundingClientRect().left - left) / (width - left - right)) * (years.length - 1)), e.clientX, e.clientY);
    root.addEventListener("pointermove", move);
    root.addEventListener("pointerdown", move);
    root.addEventListener("pointerleave", clear);
    root.addEventListener("blur", clear);
    root.addEventListener("keydown", (e) => {
      const by = { ArrowLeft: -1, ArrowRight: 1 }[e.key];
      if (by) { e.preventDefault(); point(at + by); }
    });
    node.replaceChildren(root);
  };
  tableView(node, ["Year", ...series.map((s) => s.name)], years.map((year, i) => [year, ...series.map((s) => format(s.values[i]) + (s.tips ? ` ${s.tips[i]}` : ""))]));
  return draw;
}

function dumbbells(node, themes, periods) {
  const rows = Object.entries(themes).sort((a, b) => b[1].late.pct - b[1].early.pct - (a[1].late.pct - a[1].early.pct));
  const max = Math.ceil(Math.max(...rows.flatMap(([, t]) => [t.early.pct, t.late.pct])) / 2) * 2;
  responsive(node, (width) => {
    const gap = 30, left = Math.min(168, Math.max(150, width * 0.42)), right = 16, height = rows.length * gap + 26;
    const root = svg("svg", { viewBox: `0 0 ${width} ${height}`, height, role: "img", "aria-label": `Change in topics between ${periods[0]} and ${periods[1]}. Open the table for values.` });
    const x = (v) => left + (v / max) * (width - left - right);
    for (let v = 0; v <= max; v += width < 480 ? 4 : 2) {
      svg("line", { x1: x(v), x2: x(v), y1: 0, y2: height - 24, stroke: v ? "var(--grid)" : "var(--axis)" }, root);
      svg("text", { x: x(v), y: height - 7, "text-anchor": "middle" }, root, v + "%");
    }
    rows.forEach(([name, t], i) => {
      const y = i * gap + gap / 2;
      const g = svg("g", {}, root);
      svg("rect", { x: 0, y: y - gap / 2, width, height: gap, fill: "transparent" }, g);
      svg("text", { x: left - 12, y: y + 4, "text-anchor": "end", class: "strong" }, g, name);
      svg("line", { x1: x(t.early.pct), x2: x(t.late.pct), y1: y, y2: y, stroke: "var(--quiet)", "stroke-width": 2 }, g);
      svg("circle", { cx: x(t.early.pct), cy: y, r: 6, fill: "var(--quiet)", stroke: "var(--surface)", "stroke-width": 2 }, g);
      svg("circle", { cx: x(t.late.pct), cy: y, r: 6, fill: "var(--s1)", stroke: "var(--surface)", "stroke-width": 2 }, g);
      const show = (e) => showTip(e.clientX, e.clientY, name, [[pct(t.early.pct), `in ${periods[0]}`], [pct(t.late.pct), `in ${periods[1]}`]]);
      g.addEventListener("pointermove", show); g.addEventListener("pointerdown", show); g.addEventListener("pointerleave", hideTip);
    });
    node.replaceChildren(root);
  });
  const range = (s) => `${pct(s.pct)} (${s.low.toFixed(1)}–${s.high.toFixed(1)})`;
  tableView(node, ["Topic", `${periods[0]} (95% range)`, `${periods[1]} (95% range)`, "Comics, all years"], rows.map(([n, t]) => [n, range(t.early), range(t.late), fmt(t.total)]));
}

function bars(node, label, data) {
  const rows = [...data].sort((a, b) => b[1] - a[1]), max = rows[0][1];
  responsive(node, (width) => {
    const gap = 28, left = 82, root = svg("svg", { viewBox: `0 0 ${width} ${rows.length * gap}`, height: rows.length * gap, role: "img", "aria-label": `${label}: ${rows.map((r) => r.join(" ")).join(", ")}` });
    rows.forEach(([name, value], i) => {
      const w = Math.max(5, (value / max) * (width - left - 44)), y = i * gap + 6;
      svg("text", { x: left - 10, y: y + 12, "text-anchor": "end", class: "strong" }, root, name);
      svg("path", { d: `M${left} ${y}h${w - 4}q4 0 4 4v8q0 4 -4 4h${4 - w}z`, fill: "var(--s1)" }, root);
      svg("text", { x: left + w + 7, y: y + 12 }, root, value);
    });
    node.replaceChildren(root);
  });
}

function canvas(node, width, height) {
  const c = el("canvas"), scale = devicePixelRatio || 1;
  c.width = width * scale; c.height = height * scale; c.style.height = height + "px";
  const g = c.getContext("2d");
  g.scale(scale, scale);
  node.replaceChildren(c);
  return [c, g];
}

function calendar(node, days, first, last) {
  const from = +first.slice(0, 4), to = +last.slice(0, 4), DAY = 864e5;
  const months = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split(" ");
  const key = (year, d) => new Date(Date.UTC(year, 0, 1) + d * DAY).toISOString().slice(0, 10);
  const long = (iso) => new Date(iso).toLocaleDateString("en-US", { dateStyle: "long", timeZone: "UTC" });
  responsive(node, (width) => {
    const left = 40, row = 14, head = 20, height = head + (to - from + 1) * row;
    const [c, g] = canvas(node, width, height), w = (width - left) / 366;
    c.setAttribute("role", "img");
    c.setAttribute("aria-label", `Calendar of every day with a comic from ${from} to ${to}. Nearly every day since 2006 is filled.`);
    g.font = "12px system-ui, sans-serif";
    g.fillStyle = css("--ink2");
    months.forEach((m, i) => { if (width > 560 || i % 3 === 0) g.fillText(m, left + ((i * 366) / 12) * w, 12); });
    const [one, many] = [css("--s1"), css("--s2")];
    for (let year = from; year <= to; year++) {
      const y = head + (year - from) * row;
      g.fillStyle = css("--ink2");
      g.fillText(year, 0, y + 10);
      for (let d = 0; d < 366; d++) {
        const n = days[key(year, d)];
        if (!n || (d === 365 && key(year, d).slice(0, 4) != year)) continue;
        g.fillStyle = n > 1 ? many : one;
        g.fillRect(left + d * w, y, Math.max(w * (w > 2 ? 0.72 : 1), n > 1 ? 1.6 : 0.8), row - 3);
      }
    }
    const show = (e) => {
      const box = c.getBoundingClientRect(), d = Math.floor((e.clientX - box.left - left) / w), year = from + Math.floor((e.clientY - box.top - head) / row);
      if (d < 0 || d > 365 || year < from || year > to) return hideTip();
      const iso = key(year, d);
      if (iso < first || iso > last || iso.slice(0, 4) != year) return hideTip();
      const n = days[iso] || 0;
      showTip(e.clientX, e.clientY, long(iso), [[n || "No", n === 1 ? "comic" : "comics"]]);
    };
    c.addEventListener("pointermove", show); c.addEventListener("pointerdown", show); c.addEventListener("pointerleave", hideTip);
  });
  let run = 0, best = 0, end = 0;
  for (let t = Date.parse(first); t <= Date.parse(last); t += DAY) {
    run = days[new Date(t).toISOString().slice(0, 10)] ? run + 1 : 0;
    if (run > best) [best, end] = [run, t];
  }
  const iso = (t) => new Date(t).toISOString().slice(0, 10);
  $("#streak").textContent = `${fmt(best)} days, from ${long(iso(end - (best - 1) * DAY))} to ${long(iso(end))}`;
  const totals = {};
  for (const [day, n] of Object.entries(days)) { const t = (totals[day.slice(0, 4)] ??= [0, 0]); t[0]++; t[1] += n; }
  tableView(node, ["Year", "Days with a comic", "Comics"], Object.entries(totals).map(([y, t]) => [y, ...t]));
}

const get = async (file) => {
  const answer = await fetch("tables/" + file);
  if (!answer.ok) throw new Error(`${file}: ${answer.status}`);
  return answer.json();
};
/* Load big files only when their section is close. */
const near = (node, run) => new IntersectionObserver((seen, watch) => {
  if (seen.some((s) => s.isIntersecting)) { watch.disconnect(); run().catch(failed); }
}, { rootMargin: "700px" }).observe(node);
function failed(error) { console.error(error); $("#failed").hidden = false; }

async function story() {
  const s = await get("summary.json");
  for (const node of document.querySelectorAll("[data-n]")) {
    const value = node.dataset.n.split(".").reduce((o, k) => o[k], s);
    const year = /^(early|late)\./.test(node.dataset.n);
    node.textContent = typeof value !== "number" || year ? value : node.dataset.n.endsWith("pct") ? value.toFixed(1) : fmt(value);
  }
  calendar($("#calendar"), s.days, s.first, s.built_from);
  const recent = s.yearly.filter((y) => y.year >= s.first_year), years = recent.map((y) => y.year);
  const theme = (name) => ({ name, values: s.themes[name].years.map((y) => y.pct), tips: s.themes[name].years.map((y) => `(${y.n} of ${y.of})`) });
  const axis = (v, tick) => (tick ? v + "%" : pct(v));
  const line = (id, label, series, format) => responsive($(id), lineChart($(id), label, years, series, format));
  line("#god-ai", "Share of comics mentioning God, and robots or AI", [theme("Robots and AI"), theme("God")], axis);
  line("#panels", "Average panels per comic", [{ name: "panels", values: recent.map((y) => y.panels) }], (v, t) => (t ? v : v.toFixed(1)));
  line("#wordcount", "Average words per comic", [{ name: "words", values: recent.map((y) => y.words) }], (v) => Math.round(v));
  dumbbells($("#themes"), s.themes, [s.early.join("–"), s.late.join("–")]);
  bars($("#roles"), "Comics by character", Object.entries(s.roles).map(([n, r]) => [n, r.total]));
  bars($("#names"), "Comics by first name", Object.entries(s.names));
  $("#records").append(...s.records.map((r) => el("li", {}, el("span", {}, r.label), el("strong", {}, fmt(r.value)), el("span", {}, r.unit), el("a", { href: r.url }, r.title), ` (${r.year})`)));
  $("#eras").append(...s.distinctive.map((e) => el("div", {}, el("h3", {}, `${e.from}–${e.to}`), el("ol", {}, ...e.words.map((w) => el("li", { title: `${w.n} of the ${w.of} comics using “${w.word}” are from this period` }, w.word))))));
}

async function explorer() {
  const data = await get("words.json"), start = data.years.indexOf(2005), years = data.years.slice(start);
  const node = $("#word-chart");
  let draw = () => {};
  responsive(node, (w) => draw(w));
  const show = (text) => {
    const asked = [...new Set(text.toLowerCase().replaceAll("’", "'").split(",").map((w) => w.trim().replace(/\s+/g, " ")).filter(Boolean))];
    const words = asked.slice(0, 3), known = words.filter((w) => Object.hasOwn(data.words, w)), rare = words.filter((w) => !known.includes(w));
    const said = known.map((w) => `“${w}” is in ${fmt(data.words[w].reduce((a, b) => a + b))} comics.`);
    if (rare.length) said.push(`Too rare to chart: ${rare.map((w) => `“${w}”`).join(", ")}.`);
    if (asked.length > 3) said.push("Only the first three are shown.");
    $("#word-status").textContent = said.join(" ") || "Type a word to begin.";
    $("#word-legend").replaceChildren(...known.map((w, i) => el("span", {}, el("i", { className: `k line s${i + 1}` }), w)));
    if (!known.length) { draw = () => {}; node.replaceChildren(); node.parentElement.querySelector("details")?.remove(); return; }
    const series = known.map((name) => {
      const n = data.words[name].slice(start), of = data.comics.slice(start);
      return { name, values: n.map((v, i) => (100 * v) / of[i]), tips: n.map((v, i) => `(${v} of ${of[i]})`) };
    });
    draw = lineChart(node, "Share of comics using " + known.join(", "), years, series, (v, t) => (t ? v + "%" : pct(v)), false);
    if (node.clientWidth) draw(node.clientWidth);
  };
  const input = $("#word-input");
  $("#word-form").addEventListener("submit", (e) => { e.preventDefault(); show(input.value); });
  for (const chip of document.querySelectorAll("[data-words]")) chip.addEventListener("click", () => show((input.value = chip.dataset.words)));
  show(input.value);
}

async function comicMap() {
  const d = await get("comics.json"), node = $("#map-plot"), select = $("#topic");
  const counts = d.topics.map((_, i) => d.topic.filter((t) => t === i).length);
  select.append(el("option", { value: -1 }, "All topics"), ...d.topics.map((t, i) => el("option", { value: i }, `${t} (${fmt(counts[i])})`)));
  select.value = d.topics.indexOf("Robots and AI");
  let picked = 0, spot = () => [0, 0], paint = () => {}, hover = -1;
  const when = (i) => new Date(d.date[i]).toLocaleDateString("en-US", { dateStyle: "medium", timeZone: "UTC" });
  const name = (i) => (/^\d{4}-\d\d-\d\d$/.test(d.title[i]) ? when(i) : d.title[i]);
  const choice = (i) => el("li", {}, el("button", { type: "button", onclick: () => pick(i) }, name(i), " ", el("small", {}, name(i) === when(i) ? d.topics[d.topic[i]] : d.date[i].slice(0, 4))));
  function pick(i) {
    picked = i;
    $("#picked").replaceChildren(
      el("h3", {}, name(i)), el("p", {}, `${name(i) === when(i) ? "" : when(i) + ". "}${d.topics[d.topic[i]]}`),
      el("p", {}, el("a", { href: d.url[i] }, "See the comic")), el("p", {}, el("a", { href: BLIND + encodeURIComponent(d.slug[i]) + ".html" }, "Read it as text")),
      el("h3", { style: "font-size:1rem;margin-top:18px" }, "Closest relatives"), el("ul", { className: "rel" }, ...d.nearest[i].map(choice)));
    $("#found").hidden = true;
    paint();
  }
  responsive(node, (width) => {
    const height = Math.round(Math.min(width * 0.8, 620)), pad = 14;
    const [c, g] = canvas(node, width, height);
    c.setAttribute("role", "img");
    c.setAttribute("aria-label", "Map of all comics by similarity. Use the search box or the random button to pick a comic without the map.");
    spot = (i) => [pad + d.x[i] * (width - 2 * pad), pad + d.y[i] * (height - 2 * pad)];
    paint = () => {
      const topic = +select.value, [quiet, blue, ink, surface] = ["--quiet", "--s1", "--ink", "--surface"].map(css);
      g.clearRect(0, 0, width, height);
      const dots = (test, color, r, alpha) => {
        g.fillStyle = color; g.globalAlpha = alpha;
        for (let i = 0; i < d.x.length; i++) if (test(i)) { const [x, y] = spot(i); g.beginPath(); g.arc(x, y, r, 0, 7); g.fill(); }
        g.globalAlpha = 1;
      };
      if (topic < 0) dots(() => true, blue, 1.8, 0.55);
      else { dots((i) => d.topic[i] !== topic, quiet, 1.5, 0.5); dots((i) => d.topic[i] === topic, blue, 2.6, 0.9); }
      const ring = (i, r, fill) => { const [x, y] = spot(i); g.beginPath(); g.arc(x, y, r, 0, 7); g.fillStyle = fill; g.fill(); g.lineWidth = 2; g.strokeStyle = surface; g.stroke(); };
      const [px, py] = spot(picked);
      g.strokeStyle = ink; g.lineWidth = 1;
      for (const n of d.nearest[picked]) { const [x, y] = spot(n); g.beginPath(); g.moveTo(px, py); g.lineTo(x, y); g.stroke(); }
      for (const n of d.nearest[picked]) ring(n, 4.5, ink);
      ring(picked, 7, css("--s2"));
      if (hover >= 0) ring(hover, 5.5, ink);
    };
    const nearest = (e) => {
      const box = c.getBoundingClientRect(), mx = e.clientX - box.left, my = e.clientY - box.top, topic = +select.value;
      let best = -1, far = 24 ** 2;
      for (let i = 0; i < d.x.length; i++) {
        const [x, y] = spot(i), gap = ((x - mx) ** 2 + (y - my) ** 2) * (topic >= 0 && d.topic[i] !== topic ? 3 : 1);
        if (gap < far) [best, far] = [i, gap];
      }
      return best;
    };
    c.addEventListener("pointermove", (e) => {
      const i = nearest(e);
      if (i !== hover) { hover = i; paint(); }
      i < 0 ? hideTip() : showTip(e.clientX, e.clientY, name(i), [["", `${d.date[i].slice(0, 4)}. ${d.topics[d.topic[i]]}`]]);
    });
    c.addEventListener("pointerleave", () => { hover = -1; hideTip(); paint(); });
    c.addEventListener("click", (e) => { const i = nearest(e); if (i >= 0) pick(i); });
    paint();
  });
  select.addEventListener("change", () => paint());
  $("#random").addEventListener("click", () => pick(Math.floor(Math.random() * d.slug.length)));
  const find = $("#find"), found = $("#found");
  find.addEventListener("input", () => {
    const q = find.value.trim().toLowerCase(), hits = [];
    for (let i = d.slug.length - 1; q.length > 1 && i >= 0 && hits.length < 30; i--) if (d.title[i].toLowerCase().includes(q) || d.date[i].startsWith(q)) hits.push(i);
    found.replaceChildren(...(hits.length ? hits.map(choice) : [el("li", {}, "No match")]));
    found.hidden = q.length < 2;
  });
  addEventListener("keydown", (e) => { if (e.key === "Escape") found.hidden = true; });
  document.addEventListener("click", (e) => { if (!e.target.closest(".finder")) found.hidden = true; });
  pick(d.topic.lastIndexOf(+select.value));
}

story().catch(failed);
near($("#explorer"), explorer);
near($("#map"), comicMap);
