"use strict";
const $ = (s) => document.getElementById(s);
const D = 86400000;
const date = (s, opt = { month: "short", day: "numeric" }) =>
  new Date(s + "T12:00Z").toLocaleDateString("en-US", {
    ...opt,
    timeZone: "UTC",
  });
const iso = (ms) => new Date(ms).toISOString().slice(0, 10);
const today = (zone) =>
  new Intl.DateTimeFormat("sv-SE", {
    timeZone: zone,
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  }).format(new Date());
const plus = (s, n) => iso(Date.parse(s) + n * D);
const monday = (s) => plus(s, -(new Date(s).getUTCDay() + 6) % 7);
const fold = (x) =>
  x
    .normalize("NFKD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLowerCase();
const add = (parent, tag, text = "", cls = "") => {
  const el = document.createElement(tag);
  el.className = cls;
  el.textContent = text;
  parent.append(el);
  return el;
};
const ics = (ids) =>
  "/saved.ics?" + new URLSearchParams(ids.map((id) => ["id", id]));
const overlap = (a, b) =>
  a.id !== b.id && a.startUTC < b.endUTC && b.startUTC < a.endUTC;
const compact = matchMedia("(max-width:1020px)");
let items = [],
  saved = new Set(),
  view = false,
  chosen,
  week = "",
  storageWarning = "";
const savedKey = "haktwo.local.v1";
const planKey = "haktwo.schedule.v1";
let priority = "";
function readPlan() {
  try {
    const data = JSON.parse(localStorage.getItem(planKey) || "{}");
    priority = saved.has(data?.pin) ? data.pin : "";
    const value = String(data?.hours);
    $("gap").value = Array.from($("gap").options).some((o) => o.value === value)
      ? value
      : "0";
  } catch {
    priority = "";
    $("gap").value = "0";
    storageWarning = "Plan preferences are available for this tab only.";
  }
}
function savePlan() {
  try {
    localStorage.setItem(
      planKey,
      JSON.stringify({ pin: priority, hours: $("gap").value }),
    );
  } catch {
    storageWarning = "Plan preferences are available for this tab only.";
  }
}
const encount = (n) => n + (n === 1 ? " event" : " events");
function readSaved() {
  try {
    const v = JSON.parse(localStorage.getItem(savedKey) || "[]");
    if (!Array.isArray(v)) throw Error();
    saved = new Set(items.filter((e) => v.includes(e.id)).map((e) => e.id));
  } catch {
    storageWarning = "Bookmarks are available for this tab only.";
  }
}
function toggle(id) {
  if (saved.has(id)) {
    saved.delete(id);
    if (priority === id) {
      priority = "";
      savePlan();
    }
  } else saved.add(id);
  try {
    localStorage.setItem(savedKey, JSON.stringify([...saved]));
  } catch {
    storageWarning = "Bookmarks are available for this tab only.";
  }
  render();
  const next = $(
    compact.matches && $("mobile").open ? "sheet" : "list",
  ).querySelector('button[data-id="' + id + '"]');
  if (next) next.focus({ preventScroll: true });
  else $("saved").focus({ preventScroll: true });
}
function star(parent, e) {
  const btn = add(parent, "button", "", "save");
  btn.dataset.id = e.id;
  btn.setAttribute(
    "aria-label",
    (saved.has(e.id) ? "Remove " : "Save ") + e.title,
  );
  btn.setAttribute("aria-pressed", saved.has(e.id));
  btn.innerHTML =
    '<svg aria-hidden="true" viewBox="0 0 24 24"><path d="M5 3h14v18l-7-5-7 5z" fill="' +
    (saved.has(e.id) ? "currentColor" : "none") +
    '" stroke="currentColor" stroke-linejoin="round" stroke-width="1.7"/></svg>';
  btn.onclick = () => toggle(e.id);
}
// A tiny procedurally drawn travel print. All geometry snaps to a 240-pixel grid.
const prints = new Map();
function skyline(parent, e) {
  const canvas = add(parent, "canvas", "", "print");
  canvas.width = 240;
  canvas.height = 101;
  canvas.setAttribute("aria-hidden", "true");
  const key = JSON.stringify([e.id, e.city]);
  if (prints.has(key)) {
    canvas.getContext("2d").drawImage(prints.get(key), 0, 0);
    return;
  }
  let seed = [...e.id].reduce(
    (n, c) => (Math.imul(31, n) + c.charCodeAt()) >>> 0,
    0,
  );
  const rand = (limit) => {
    seed = (Math.imul(1664525, seed) + 1013904223) >>> 0;
    return Math.floor((seed / 4294967296) * limit);
  };
  const ctx = canvas.getContext("2d");
  const [sky, haze, far, mid, ink, light, sun] = [
    [
      "#d2e4ed",
      "#f6edd3",
      "#a8b8d0",
      "#5277aa",
      "#142d53",
      "#ffd99f",
      "#f44921",
    ],
    [
      "#ecd3bd",
      "#ffde92",
      "#d89071",
      "#b55030",
      "#441e38",
      "#f8e6bb",
      "#ef3b12",
    ],
    [
      "#deddf7",
      "#ffdfde",
      "#b7afd8",
      "#7269a6",
      "#272449",
      "#fddd91",
      "#ff573e",
    ],
    [
      "#c4e5e4",
      "#ffefc2",
      "#92b9b2",
      "#438893",
      "#0a3645",
      "#ffe698",
      "#ff733e",
    ],
  ][
    e.city === "Toronto"
      ? 0
      : e.city === "Hamilton"
        ? 1
        : e.city === "Montréal"
          ? 2
          : 3
  ];
  function rect(x, y, w, h, c) {
    ctx.fillStyle = c;
    ctx.fillRect(x, y, w, h);
  }
  rect(0, 0, 240, 101, sky);
  for (let y = 30; y < 78; y++)
    for (let x = 0; x < 240; x++) if (rand(45) < y - 27) rect(x, y, 1, 1, haze);
  let sx = 64 + rand(36);
  for (let y = -17; y <= 17; y++) {
    const r = Math.round(Math.sqrt(289 - y * y));
    rect(sx - r, 39 + y, 2 * r + 1, 1, sun);
  }
  for (let i = 0; i < 14; i++) {
    let x = rand(220),
      y = 13 + rand(32);
    rect(x, y, 8 + rand(30), 1, "#fff8e0");
    rect(x + 4, y - 1, rand(9), 1, "#fff8e0");
  }
  for (let i = 0; i < 5; i++) {
    let x = 103 + rand(28),
      y = 15 + rand(15);
    rect(x, y, 1, 1, ink);
    rect(x - 1, y - 1, 1, 1, ink);
    rect(x + 1, y - 1, 1, 1, ink);
  }
  for (const [color, height] of [
    [far, 31],
    [mid, 24],
    [ink, 14],
  ]) {
    for (let x = -1; x < 240; ) {
      let w = 4 + rand(11),
        y = 76 - rand(height) - 5;
      rect(x, y, w, 81 - y, color);
      rect(x + 1, y - 2, rand(w - 1), 2, color);
      if (rand(3) === 1) rect(x + 2, y - 6, 1, 6, color);
      if (color !== far)
        for (let i = x + 2; i < x + w - 1; i += 3)
          for (let j = y + 2; j < 77; j += 3)
            if (rand(4) === 1) rect(i, j, 1, 1, light);
      x += w + rand(3);
    }
    if (color === mid && e.city === "Toronto") {
      rect(158, 5, 1, 69, ink);
      rect(157, 19, 3, 55, ink);
      rect(156, 47, 5, 25, ink);
      rect(155, 60, 7, 16, ink);
      rect(151, 31, 15, 4, ink);
      rect(153, 29, 11, 7, ink);
      rect(151, 32, 15, 1, light);
      rect(155, 36, 7, 2, ink);
      rect(157, 20, 3, 2, sun);
      for (let x = -20; x <= 20; x++)
        rect(
          128 + x,
          67 - Math.round(Math.sqrt(400 - x * x) * 0.46),
          1,
          14,
          ink,
        );
    } else if (color === mid) {
      for (const x of [47, 178]) {
        rect(x, 39, 4, 42, ink);
        rect(x + 1, 33, 2, 9, ink);
      }
      for (let x = 0; x < 240; x++) {
        const y = Math.round(57 - 18 * ((x - 113) / 66) ** 2);
        if (x >= 48 && x <= 180) {
          rect(x, y, 1, 1, ink);
          if (x % 5 === 0) rect(x, y, 1, 63 - y, ink);
        }
      }
      rect(0, 62, 240, 2, ink);
    }
  }
  rect(0, 77, 240, 24, mid);
  rect(0, 77, 240, 2, ink);
  for (let i = 0; i < 420; i++) {
    const x = rand(240),
      y = 79 + rand(22);
    rect(
      x,
      y,
      rand(10),
      1,
      Math.abs(x - sx) < 13 ? (rand(2) ? sun : light) : rand(3) ? ink : far,
    );
  }
  // Keep detached rasters only. The live canvases belong to clickable rows.
  if (prints.size >= 48) prints.delete(prints.keys().next().value);
  const copy = canvas.cloneNode();
  copy.getContext("2d").drawImage(canvas, 0, 0);
  prints.set(key, copy);
}
function detail(el, e) {
  el.replaceChildren();
  if (!e) return;
  skyline(el, e);
  const banner = add(el, "div", "", "logo");
  add(banner, "small", e.topic);
  star(banner, e);
  add(el, "h3", e.title);
  add(
    el,
    "p",
    date(e.start) +
      (e.end !== e.start ? " – " + date(e.end) : "") +
      ", " +
      e.end.slice(0, 4) +
      " · " +
      e.mode,
  );
  const dl = add(el, "dl");
  function field(label, text) {
    add(dl, "dt", label);
    return add(dl, "dd", text);
  }
  field("Location", [e.venue, e.city, e.region].filter(Boolean).join(", "));
  field("Eligibility", e.eligibility || "Check the organizer’s requirements.");
  const status = e.deadline
    ? e.deadline +
      (e.deadline < today(e.zone) ? " · Date passed" : " · Check cutoff time")
    : "No verified deadline on file.";
  if (e.deadline) field("Apply by", status);
  const prior = feed.rows.find((r) => matchedEvent(r)?.id === e.id);
  if (prior)
    external(
      field("Same site in source sheet", ""),
      prior.label + " ↗",
      feed.source + "&range=A" + prior.line + ":C" + prior.line,
    );
  const other = items.filter((x) => saved.has(x.id) && overlap(x, e));
  if (other.length)
    field("Overlaps your saved dates", other.map((x) => x.title).join(", "));
  const actions = add(el, "div", "", "actions");
  const link = add(actions, "a", "Event site ↗");
  link.href = e.url;
  link.target = "_blank";
  link.rel = "noopener noreferrer";
  const download = add(actions, "a", "Add to calendar ↓");
  download.href = ics([e.id]);
  download.download = "";
  const age = Math.floor(
    (Date.parse(today(e.zone)) - Date.parse(e.checked)) / D,
  );
  add(
    el,
    "span",
    new URL(e.url).hostname +
      " · Checked " +
      e.checked +
      (age > 30 ? " · Recheck dates" : ""),
    "stamp",
  );
}
function render() {
  const shortlist = items.filter(
    (e) => saved.has(e.id) && ($("past").checked || e.end >= today(e.zone)),
  );
  if (tab === "archive" || tab === "projects") {
    $("savedCount").textContent = saved.size;
    return;
  }
  $("headline").textContent = view ? "Saved weekends" : "Hackathons";
  $("savedCount").textContent = saved.size;
  $("saved").setAttribute("aria-pressed", view);
  $("browse").setAttribute("aria-pressed", !view);
  $("export").hidden = !shortlist.length;
  $("export").href = ics(shortlist.map((e) => e.id));
  let clash = [];
  shortlist.forEach((a, i) => {
    for (const b of shortlist.slice(i + 1))
      if (overlap(a, b)) clash.push(a.title + " + " + b.title);
  });
  $("notice").textContent = [
    storageWarning,
    clash.length && !view
      ? "Saved dates overlap · " +
        clash.slice(0, 3).join(" / ") +
        (clash.length > 3 ? " and " + (clash.length - 3) + " more" : "")
      : "",
  ]
    .filter(Boolean)
    .join(" ");
  const q = fold($("search").value.trim());
  const filtered = items.filter(
    (e) =>
      (!view || saved.has(e.id)) &&
      ($("past").checked || e.end >= today(e.zone)) &&
      (!$("region").value || e.city === $("region").value) &&
      (!$("mode").value || e.mode === $("mode").value) &&
      fold(
        [e.title, e.topic, e.city, e.region, e.venue, e.eligibility].join(" "),
      ).includes(q),
  );
  const allWeeks = [
    ...new Set(
      filtered.flatMap((e) => {
        const keys = [];
        for (let m = monday(e.start); m <= e.end; m = plus(m, 7)) keys.push(m);
        return keys;
      }),
    ),
  ].sort();
  if (!allWeeks.includes(week)) week = "";
  $("weeks").replaceChildren();
  for (const m of ["", ...allWeeks]) {
    const count = m
      ? filtered.filter((e) => e.start <= plus(m, 6) && e.end >= m).length
      : filtered.length;
    const button = add($("weeks"), "button");
    add(
      button,
      "span",
      m
        ? date(m) +
            "–" +
            (m.slice(0, 7) === plus(m, 6).slice(0, 7)
              ? Number(plus(m, 6).slice(-2))
              : date(plus(m, 6)))
        : "All weeks",
    );
    if (m && new Set(allWeeks.map((v) => v.slice(0, 4))).size > 1)
      add(button, "small", " " + m.slice(0, 4));
    if (count > 1 && m) add(button, "b");
    button.title = encount(count);
    button.setAttribute("aria-label", button.textContent + ", " + button.title);
    button.setAttribute("aria-pressed", m === week);
    button.onclick = () => {
      week = m;
      render();
      $("weeks").querySelector("[aria-pressed=true]").focus();
    };
  }
  const shown = filtered.filter(
    (e) => !week || (e.start <= plus(week, 6) && e.end >= week),
  );
  if ($("sort").value === "az")
    shown.sort((a, b) => a.title.localeCompare(b.title));
  if ($("sort").value === "checked")
    shown.sort((a, b) => b.checked.localeCompare(a.checked));
  $("result").textContent = encount(shown.length) + (view ? " saved" : "");
  $("dates").textContent = view
    ? "Planning " + encount(shortlist.length)
    : shown.length
      ? [...new Set(shown.map((e) => e.start.slice(0, 4)))].join(" / ")
      : "";
  $("filtersBtn").classList.toggle(
    "filtered",
    !!(
      $("region").value ||
      $("mode").value ||
      $("past").checked ||
      $("sort").value !== "date"
    ),
  );
  $("list").replaceChildren();
  if (!shown.length)
    add(
      $("list"),
      "p",
      view && !saved.size
        ? "Choose the bookmark beside an event to save it here."
        : "No matches. Reset filters or include past events.",
      "empty",
    );
  if (!shown.some((x) => x.id === chosen)) {
    if ($("mobile").open) $("mobile").close();
    chosen = shown[0]?.id;
  }
  for (const e of shown) {
    const row = add(
      $("list"),
      "div",
      "",
      "row" + (chosen === e.id ? " selected" : ""),
    );
    const pick = add(row, "button", "", "pick");
    pick.setAttribute(
      "aria-expanded",
      String(chosen === e.id && !compact.matches),
    );
    const dt = add(pick, "span", "", "date");
    add(
      dt,
      "small",
      date(e.start, { month: "short" }) +
        (e.start.slice(0, 4) !== shown[0].start.slice(0, 4)
          ? " " + e.start.slice(0, 4)
          : ""),
    );
    add(
      dt,
      "span",
      Number(e.start.slice(-2)) +
        (e.start === e.end
          ? ""
          : "–" +
            (e.start.slice(0, 7) === e.end.slice(0, 7)
              ? Number(e.end.slice(-2))
              : date(e.end))),
    );
    const thumbnail = add(pick, "span", "", "thumbnail");
    skyline(thumbnail, e);
    const mid = add(pick, "span");
    add(mid, "strong", e.title);
    const subline = add(mid, "span", "", "sub");
    add(subline, "span", e.city + " · ", "phoneCity");
    add(subline, "span", e.topic, "topic");
    add(pick, "span", e.city + ", " + e.region, "city");
    pick.onkeydown = (event) => {
      const byKey = {
        ArrowDown: row.nextElementSibling,
        ArrowUp: row.previousElementSibling,
        Home: $("list").firstElementChild,
        End: $("list").lastElementChild,
      };
      const target = byKey[event.key]?.querySelector?.(".pick");
      if (!target || event.altKey || event.ctrlKey || event.metaKey) return;
      event.preventDefault();
      target.focus();
      if (!compact.matches) target.click();
    };
    pick.onclick = () => {
      chosen = e.id;
      for (const r of document.querySelectorAll(".row")) {
        r.classList.toggle("selected", r === row);
        r.firstElementChild.setAttribute("aria-expanded", String(r === row));
      }
      detail($("detail"), e);
      if (compact.matches) {
        detail($("sheet"), e);
        $("mobile").showModal();
      }
    };
    star(row, e);
  }
  const selected = shown.find((e) => e.id === chosen);
  detail($("detail"), selected);
  $("detail").hidden = !selected;
  if ($("mobile").open) detail($("sheet"), selected);
  drawPlan(shortlist);
}
function reset() {
  $("search").value = "";
  $("region").value = "";
  $("mode").value = "";
  $("sort").value = "date";
  $("past").checked = false;
  week = "";
  chosen = null;
  render();
}
let feed = { rows: [] },
  tab = "browse",
  planVersion = 0,
  searchVersion = 0,
  page = 0,
  timer;
const matchedEvent = (r) =>
  items.find(
    (e) => r.host && new URL(e.url).hostname.replace(/^www\./, "") === r.host,
  );
const external = (parent, label, url) => {
  const a = add(parent, "a", label);
  a.href = url;
  a.target = "_blank";
  a.rel = "noopener noreferrer";
  return a;
};
function drawSources() {
  const q = fold($("lookup").value.trim());
  const rows = feed.rows.filter(
    (r) =>
      (!$("partial").checked || !r.start) &&
      fold(r.org + " " + r.host).includes(q),
  );
  $("sourceCount").textContent = rows.length + " listings";
  $("sourceLink").hidden = !feed.source;
  if (feed.source) $("sourceLink").href = feed.source;
  $("fetchDate").textContent = feed.fetched
    ? "Read " + feed.fetched.slice(0, 10)
    : "";
  $("byline").textContent = feed.fetched
    ? "Nathan Yan and Adam Issa’s public sheet. Only dates checked with organizers appear in Explore."
    : "No sheet loaded. Run python3 app.py sync in the app folder, then reload.";
  $("history").replaceChildren();
  for (const r of rows) {
    const line = add($("history"), "div", "", "archiveRow");
    external(
      line,
      "@" + r.org,
      feed.source + "&range=A" + r.line + ":C" + r.line,
    );
    add(line, "span", r.label);
    const e = matchedEvent(r);
    if (e) {
      const btn = add(line, "button", e.title + " →");
      btn.onclick = () => {
        navigate("browse");
        $("search").value = e.title;
        $("past").checked = true;
        render();
        window.scrollTo(0, 0);
      };
    } else add(line, "small", r.host || "");
  }
}
async function searchProjects() {
  const seq = ++searchVersion;
  $("matches").textContent = "Searching…";
  $("hits").replaceChildren();
  $("pager").hidden = true;
  const query = $("idea").value,
    event = $("competition").value;
  try {
    const res = await fetch("/projects", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        query,
        event,
        mode: $("matchMode").value,
        offset: page * 10,
      }),
    });
    if (!res.ok) throw Error();
    const data = await res.json();
    if (seq !== searchVersion) return;
    const options = $("competition");
    options.replaceChildren(new Option("All events", ""));
    for (const f of data.events)
      options.append(new Option(f.title + " (" + f.count + ")", f.id));
    options.value = event;
    $("matches").textContent =
      data.total + " project" + (data.total === 1 ? "" : "s");
    if (!data.total)
      add(
        $("hits"),
        "p",
        "No matching projects in this archive. Try fewer words.",
        "empty",
      );
    for (const [i, r] of data.projects.entries()) {
      const row = external($("hits"), "", r.url);
      row.className = "hit";
      add(row, "small", String(i + 1 + page * 10).padStart(2, "0"));
      const body = add(row, "div");
      const matches = new Set(r.matches);
      for (const [tag, text] of [
        ["strong", r.name],
        ["p", r.tagline],
      ]) {
        const target = add(body, tag);
        for (const segment of text.split(/([\p{L}\p{N}\p{M}]+)/u)) {
          if (matches.has(segment)) add(target, "mark", segment);
          else target.append(segment);
        }
      }
      add(row, "span", r.event, "sourceName");
      add(row, "span", "↗", "arrow");
    }
    $("pager").hidden = data.total <= 10;
    $("prev").disabled = page === 0;
    $("next").disabled = (page + 1) * 10 >= data.total;
  } catch {
    if (seq === searchVersion)
      $("matches").textContent = "Project search unavailable. Reload to retry.";
  }
}
function slideTab() {
  const active = $(tab),
    nav = active.parentElement,
    bar = nav.querySelector("i");
  bar.style.width = active.offsetWidth + "px";
  bar.style.transform = "translateX(" + active.offsetLeft + "px)";
}
function navigate(to) {
  tab = to;
  for (const btn of document.querySelectorAll("nav button"))
    btn.setAttribute("aria-pressed", String(btn.id === tab));
  $("catalog").hidden = tab === "projects" || tab === "archive";
  $("research").hidden = tab !== "projects";
  $("sources").hidden = tab !== "archive";
  $("note").textContent =
    tab === "projects"
      ? "Local archive · Devpost links open externally"
      : "Confirm dates with organizers";
  if (tab === "projects") {
    searchProjects();
    $("idea").focus({ preventScroll: true });
  } else if (tab === "archive") drawSources();
  else {
    view = tab === "saved";
    reset();
  }
  slideTab();
}
async function drawPlan(shortlist) {
  const version = ++planVersion;
  $("planning").hidden = !view || !shortlist.length;
  $("planExport").hidden = true;
  if ($("planning").hidden) return;
  const pin = $("pin"),
    old = priority;
  pin.replaceChildren(new Option("No preference", ""));
  for (const e of shortlist) pin.append(new Option(e.title, e.id));
  pin.value = shortlist.some((e) => e.id === old) ? old : "";
  const params = new URLSearchParams(shortlist.map((e) => ["id", e.id]));
  params.set("hours", $("gap").value);
  params.set("pin", pin.value);
  try {
    const res = await fetch("/plan?" + params);
    if (!res.ok) throw Error();
    const plan = await res.json();
    if (version !== planVersion) return;
    const link = $("planExport");
    link.hidden = false;
    link.href = ics(plan.keep);
    link.textContent = "Export " + encount(plan.keep.length) + " ↓";
    $("export").hidden = plan.keep.length === shortlist.length;
    for (const row of document.querySelectorAll("#list .row")) {
      const reasons = plan.excluded[row.querySelector(".save").dataset.id];
      const sub = row.querySelector(".topic");
      if (reasons) {
        row.classList.add("excluded");
        sub.textContent = reasons
          .map(
            (r) =>
              (r.reason === "dates" ? "Overlaps " : "Too close to ") +
              items.find((e) => e.id === r.id).title,
          )
          .join(" · ");
      } else {
        sub.textContent = "✓ In plan";
        sub.classList.add("yes");
      }
    }
  } catch {
    if (version === planVersion)
      $("notice").textContent =
        "Schedule unavailable. All saved events can still be exported.";
  }
}
for (const btn of document.querySelectorAll("nav button"))
  btn.onclick = () => navigate(btn.id);
$("filtersBtn").onclick = () => {
  $("filters").hidden = !$("filters").hidden;
  $("filtersBtn").setAttribute("aria-expanded", !$("filters").hidden);
};
$("idea").oninput = () => {
  page = 0;
  searchVersion++;
  clearTimeout(timer);
  $("competition").value = "";
  timer = setTimeout(searchProjects, 140);
};
$("matchMode").onchange = () => {
  clearTimeout(timer);
  page = 0;
  $("competition").value = "";
  searchProjects();
};
$("competition").onchange = () => {
  page = 0;
  searchProjects();
};
for (const id of ["prev", "next"])
  $(id).onclick = () => {
    page += id === "prev" ? -1 : 1;
    searchProjects();
    window.scrollTo(0, 0);
  };
$("lookup").oninput = drawSources;
$("partial").onchange = drawSources;
$("pin").onchange = () => {
  priority = $("pin").value;
  savePlan();
  render();
};
$("gap").onchange = () => {
  savePlan();
  render();
};
const observer = new ResizeObserver(slideTab);
for (const el of document.querySelectorAll("nav,nav button"))
  observer.observe(el);

Promise.all(
  ["/events", "/features", "/archive"].map(async (path) => {
    const r = await fetch(path);
    if (!r.ok) throw Error();
    return r.json();
  }),
)
  .then(([data, features, archive]) => {
    $("projects").hidden = !features.search;
    feed = archive;
    items = data;
    readSaved();
    readPlan();
    for (const [id, key] of [
      ["region", "city"],
      ["mode", "mode"],
    ]) {
      for (const value of [...new Set(items.map((e) => e[key]))].sort())
        $(id).append(new Option(value, value));
    }
    $("search").oninput = render;
    for (const name of ["region", "mode", "past", "sort"])
      $(name).onchange = render;
    $("clear").onclick = reset;
    $("mobile").onclose = () => {
      for (const b of document.querySelectorAll(".pick"))
        b.setAttribute(
          "aria-expanded",
          String(
            !compact.matches && b.parentElement.classList.contains("selected"),
          ),
        );
    };
    compact.onchange = () => {
      if (!compact.matches) $("mobile").close();
      render();
    };
    window.addEventListener("storage", (ev) => {
      if (ev.key === savedKey || ev.key === planKey || ev.key === null) {
        readSaved();
        readPlan();
        render();
      }
    });
    reset();
    slideTab();
  })
  .catch(() => {
    $("result").textContent =
      "Catalog unavailable. Restart the local app and reload.";
  });
