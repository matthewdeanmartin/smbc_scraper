"use strict";

const $ = (id) => document.getElementById(id);
const fmt = (n) => n.toLocaleString("en-US");
const rate = (n, total) => (100 * n / total).toFixed(1) + "%";
const points = (v) => (v > 0 ? "+" : "") + v.toFixed(1);
function el(tag, cls, ...kids) {
  const node = document.createElement(tag);
  node.className = cls;
  node.append(...kids);
  return node;
}
function toggle(name, choose) {
  const button = el("button", "", name);
  button.type = "button";
  button.onclick = choose;
  return button;
}
function highlight(box, selected) {
  for (const button of box.querySelectorAll("button")) {
    button.setAttribute("aria-pressed", button === selected);
  }
}
function link(comics, i, label = comics.title[i]) {
  const a = el("a", "", label);
  a.href = comics.url[i];
  a.title = comics.title[i] + " · " + comics.date[i];
  return a;
}

function timing(rows, comics) {
  const options = {
    blank: ["Wordless", "no transcribed lettering of any kind"],
    question: ["Questions", "at least one question mark"],
    exclamation: ["Exclamations", "at least one exclamation mark"],
    caption: ["Captions", "at least one caption"],
    sign: ["Signs", "writing on a sign, screen or other object"],
  };
  let current = rows.find((r) => r.size === 7) || rows[0];
  let position = current.size - 2;
  function draw(key, button) {
    highlight($("metrics"), button);
    $("definition").textContent = "Share of panels at each position with " + options[key][1] + ".";
    const max = Math.max(...rows.flatMap((r) => r[key].counts.map((n) => n / r.of)));
    $("grid").replaceChildren();
    for (const row of rows) {
      const line = el("div", "panel-row", el("span", "", String(row.size)));
      const stats = row[key];
      stats.counts.forEach((n, i) => {
        const share = rate(n, row.of);
        const cell = toggle(Math.round(n / row.of * 100) + "%", () => {
          current = row;
          position = i;
          highlight($("grid"), cell);
          const [lo, hi] = stats.range;
          $("position").replaceChildren(
            el("h3", "", "Panel " + (i + 1) + " of " + row.size),
            el("strong", "big", share),
            el("p", "", fmt(n) + " of " + fmt(row.of) + " comics"),
            el("p", "", "With panels shuffled, expect " + stats.expected.toFixed(1) + "% here. The middle 95% of shuffles ran from " + lo.toFixed(1) + "% to " + hi.toFixed(1) + "%."),
            el("div", "examples", ...stats.examples[i].map((id) => link(comics, id)))
          );
        });
        cell.setAttribute("aria-label", "Panel " + (i + 1) + " of " + row.size + ", " + options[key][0] + ", " + share);
        cell.style.setProperty("--level", Math.round(10 + 90 * n / row.of / (max || 1)) + "%");
        if (i === 0) cell.style.gridColumn = 10 - row.size;
        line.append(cell);
      });
      $("grid").append(line);
    }
    $("grid").children[rows.indexOf(current)].querySelectorAll("button")[position].click();
  }
  for (const [key, [name]] of Object.entries(options)) {
    const button = toggle(name, () => draw(key, button));
    $("metrics").append(button);
  }
  $("metrics").firstChild.click();
}

function dialogue(rows) {
  const god = rows.find((r) => r.name === "God");
  const child = rows.find((r) => r.name === "Child");
  $("cast-lede").append("In ", fmt(god.of), " two-speaker comics featuring God, he opens the conversation ",
    el("b", "", fmt(god.first) + " times"), " and closes it ", el("b", "", fmt(god.last) + " times"),
    ". The speaker labeled “Child” has the opposite habit, opening " + child.first + " of " + child.of + " conversations and closing just " + child.last + ".");
  const mark = (n, total, label) => {
    const dot = el("i", "k dot " + label);
    dot.style.left = rate(n, total);
    return dot;
  };
  const chart = $("cast-rows");
  for (const r of rows) {
    const track = el("div", "track", mark(r.first, r.of, "s1"), mark(r.last, r.of, "s2"));
    track.setAttribute("aria-hidden", "true");
    track.style.setProperty("--start", rate(Math.min(r.first, r.last), r.of));
    track.style.setProperty("--end", rate(Math.max(r.first, r.last), r.of));
    const row = el("div", "speaker", el("span", "", r.name), track,
      el("span", "first", rate(r.first, r.of)), el("span", "last", rate(r.last, r.of)));
    row.setAttribute("aria-label", r.name + ", first " + rate(r.first, r.of) + ", last " + rate(r.last, r.of));
    chart.append(row);
    $("cast-table").append(el("tr", "", ...[r.name, fmt(r.of), fmt(r.first), fmt(r.last), fmt(r.both),
      points(r.gap), points(r.low) + " to " + points(r.high)].map((v) => el("td", "", v))));
  }
  chart.prepend(el("div", "speaker headings", el("span", "", "Speaker"), el("div", "scale", "0%", el("span", "", "100%")), el("span", "", "First"), el("span", "", "Last")));
  const more = $("more");
  function expand(open) {
    Array.from(chart.children).slice(1).forEach((node, i) => {
      node.hidden = !open && i >= 5 && i < rows.length - 5;
    });
    more.setAttribute("aria-expanded", open);
    more.textContent = open ? "Show top and bottom five" : "Show all " + rows.length + " speakers";
  }
  more.onclick = () => expand(more.getAttribute("aria-expanded") !== "true");
  expand(false);
}

function clues(data, comics) {
  const select = $("clue-year");
  select.add(new Option("All years", ""));
  for (const r of data.years) select.add(new Option(r.year, r.year));
  function show() {
    const r = data.years.find((d) => d.year === +select.value) || data;
    const {hover, bonus, of} = r;
    const score = (name, n, color) => {
      const bar = el("div", "fill " + color);
      bar.style.width = rate(n, of);
      return el("div", "result", el("div", "score-label", el("b", "", name), " " + fmt(n) + " of " + fmt(of)),
        el("div", "meter", bar), el("strong", "", rate(n, of)));
    };
    $("scores").replaceChildren(score("Hover text", hover, "blue"), score("Bonus panel", bonus, "orange"),
      score("Random guess", r.year ? 1 : data.years.length, "gray"));
    const leader = r.gap > 0 ? "Hover text" : "The bonus panel";
    const lead = r.gap === 0 ? "The two clues tie." :
      leader + " leads by " + Math.abs(r.gap).toFixed(1) + " percentage points.";
    $("clue-result").textContent = lead + " The paired 95% interval for hover minus bonus runs from " +
      points(r.low) + " to " + points(r.high) + " points.";
    const results = [
      ["both", "Both matched", r.both],
      ["hover", "Only hover", hover - r.both],
      ["bonus", "Only bonus", bonus - r.both],
      ["neither", "Neither matched", of - hover - bonus + r.both],
    ];
    $("outcomes").replaceChildren(...results.map(([id, label, n]) =>
      el("div", "", el("h3", "", label), el("strong", "", fmt(n)),
        el("div", "examples", ...r.examples[id].map((i) => link(comics, i))))));
  }
  select.onchange = show;
  show();
}

function titles(data, comics) {
  const {families, named, matches, pairs, expected} = data;
  $("title-lede").append("Of " + fmt(named) + " comics with non-date titles, " + fmt(families.flat().length) +
    " share a title with another strip. Same-title pairs land in the same map topic ",
    el("b", "", rate(matches, pairs)), " of the time (" + fmt(matches) + " of " + fmt(pairs) +
    " pairs). Random pairs from the same years would match about " + expected.toFixed(1) + "% of the time.");
  const select = $("family"), favorites = $("favorites");
  const name = (i) => comics.title[families[i][0]];
  const indices = families.map((_, i) => i).sort((a, b) => name(a).localeCompare(name(b), "en"));
  for (const i of indices) select.add(new Option(name(i) + " (" + families[i].length + ")", i));
  function show(i) {
    select.value = i;
    highlight(favorites, favorites.children[i]);
    const ids = families[i];
    const list = el("ol", "dates");
    let previous;
    for (const id of ids) {
      const date = comics.date[id];
      const days = (Date.parse(date) - Date.parse(previous)) / 86400000;
      const gap = !previous ? "First use" : days === 0 ? "Same day" : fmt(days) + (days === 1 ? " day later" : " days later");
      list.append(el("li", "", link(comics, id, date), el("span", "", comics.topics[comics.topic[id]]), el("small", "", gap)));
      previous = date;
    }
    $("timeline").replaceChildren(el("h3", "", "“" + name(i) + "” · " + ids.length + " comics"), list);
  }
  families.slice(0, 5).forEach((_, i) => favorites.append(toggle(name(i), () => show(i))));
  select.onchange = () => show(+select.value);
  show(0);
}

async function load(file) {
  const response = await fetch("tables/" + file + ".json");
  if (!response.ok) throw new Error(file + " " + response.status);
  return response.json();
}
Promise.all([load("inside"), load("comics")]).then(([data, comics]) => {
  $("through").textContent = comics.date.at(-1);
  timing(data.panels, comics);
  dialogue(data.speakers);
  clues(data.extras, comics);
  titles(data.titles, comics);
}).catch((error) => {
  console.error(error);
  $("failed").hidden = false;
});
