const $ = (s) => document.querySelector(s),
  E = (v) =>
    String(v ?? "").replace(
      /[&<>"']/g,
      (c) =>
        ({
          "&": "&amp;",
          "<": "&lt;",
          ">": "&gt;",
          '"': "&quot;",
          "'": "&#39;",
        })[c],
    );
const token = location.hash.slice(1) || sessionStorage.pilot;
if (token) {
  sessionStorage.pilot = token;
  history.replaceState(null, "", "/");
}
let D,
  view = "Overview",
  page = 0,
  mode = "Table",
  opened = 0,
  busy = "",
  filters = {
    q: "",
    source: "",
    geo: "",
    status: "",
    sort: "Best match",
    active: true,
  };
const views = [
  "Overview",
  "Discovery",
  "Queue",
  "Tracker",
  "Analytics",
  "Inbox",
  "Settings",
  "Logs",
];
const paths = [
  "M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z",
  "M20 20l-5-5M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0",
  "M9 5h12M9 12h12M9 19h12M3 5h1M3 12h1M3 19h1",
  "M3 4h18v16H3zM9 4v16M15 4v16",
  "M3 3v18h18M8 16v-5M13 16V5M18 16V9",
  "M3 5h18v14H3zM3 6l9 7 9-7",
  "M3 6h5m4 0h9M3 12h11m4 0h3M3 18h3m4 0h11M8 4v4M16 10v4M8 16v4",
  "M4 4h16v16H4zM8 9h8M8 14h6",
];
const icon = (i) =>
  `<svg width="18" height="18" viewBox="0 0 24 24" stroke="currentColor" stroke-width="1.8" fill="none" stroke-linecap="round" stroke-linejoin="round"><path d="${paths[i]}"/></svg>`;
async function api(path, data, file = false) {
  const r = await fetch("/api/" + path, {
    method: data === undefined ? "GET" : "POST",
    headers: { "X-Pilot": token || "", "Content-Type": "application/json" },
    body: data === undefined ? undefined : JSON.stringify(data),
  });
  if (!r.ok)
    throw Error(
      r.status === 401
        ? "Relaunch start.ps1 to open your private session."
        : (await r.json().catch(() => ({}))).detail ||
            "Request failed. Check Logs.",
    );
  return file ? r.blob() : r.json();
}
let timer;
function notify(msg) {
  let t = $("#toast");
  ($("#drawer").open ? $("#drawer") : document.body).append(t);
  t.hidden = false;
  t.textContent = msg;
  clearTimeout(timer);
  timer = setTimeout(() => (t.hidden = true), 5000);
}
window.addEventListener("unhandledrejection", (e) => notify(e.reason.message));
const tag = (v, c = "") => `<span class="tag ${c}">${E(v)}</span>`,
  tags = (list, c = "") =>
    (list || []).map((v) => tag(v, c)).join("") ||
    "<small>None detected</small>",
  num = (n) => Number(n).toLocaleString("en-IN"),
  date = (t) =>
    t
      ? new Date(t).toLocaleString("en-IN", {
          month: "short",
          day: "numeric",
          hour: "2-digit",
          minute: "2-digit",
        })
      : "Never";
const btn = (text, attr, c = "") =>
    `<button class="${c}" ${attr}>${text}</button>`,
  go = (v, t) => btn(t, `data-view="${v}"`, "link"),
  run = (v, t, c = "") => btn(t, `data-run="${v}"`, c),
  score = (j) =>
    `<span class="score ${j.score >= 80 ? "" : j.score >= 60 ? "mid" : "low"}">${j.score ?? "–"}</span>`;
const link = (url, t) =>
    `<a href="${E(url)}" target="_blank" rel="noopener noreferrer">${E(t)} ↗</a>`,
  source = (j) =>
    link(
      j.original,
      {
        remoteok: "Remote OK",
        remotive: "Remotive",
        himalayas: "Himalayas",
        arbeitnow: "Arbeitnow",
      }[j.source] || j.source.split("/")[0],
    );
const action = (id, t, c = "") => btn(t, `data-action="${id}"`, c),
  count = (v) => D.jobs.filter((j) => j.status === v).length,
  queue = (j) =>
    [
      "Approved",
      "Awaiting review",
      "Shortlisted",
      "Resume generated",
      "Application in progress",
    ].includes(j.status) && j.active,
  tracked = (j) =>
    j.blocked ||
    [
      "Application failed",
      "Approved",
      "Application in progress",
      "Resume generated",
    ].includes(j.status) ||
    j.followup ||
    j.interview;
function hero(t, p, right = "") {
  return `<div class="row hero"><div><h1>${E(t)}</h1><p>${E(p)}</p></div>${right}</div>`;
}
function metric(k, v) {
  return `<div class="metric"><span>${E(k)}</span><b>${E(v)}</b></div>`;
}
function job(j) {
  return `<div tabindex="0" role="button" class="job" data-id="${j.id}"><div class="avatar tone${j.id % 4}">${E(j.company.slice(0, 2).toUpperCase())}</div><div><h3>${E(j.title)}</h3><p>${E(j.company)} · ${E(j.geo)}</p><small>${source(j)} &nbsp; ${E(j.status)}</small></div>${score(j)}</div>`;
}
function stats() {
  const n = D.jobs.filter((j) => j.active && j.eligible).length;
  return `<div class="stats">${[
    [
      "Jobs discovered",
      D.jobs.length,
      "Across " + D.health.length + " feeds",
      1,
    ],
    ["Eligible jobs", n, "Remote fit · verify details", 4],
    ["Awaiting review", count("Awaiting review"), "Check requirements", 2],
    [
      "Applications sent",
      D.jobs.filter((j) => j.submitted).length,
      "Confirmed submissions",
      5,
    ],
  ]
    .map(
      ([a, b, c, i]) =>
        `<div class="stat"><div>${a}<span class="glyph">${icon(i)}</span></div><strong>${num(b)}</strong><small>${c}</small></div>`,
    )
    .join("")}</div>`;
}
function overview() {
  const picks = D.jobs
    .filter((j) => queue(j) && j.recommendation === "Shortlist")
    .slice(0, 5);
  const due = D.jobs.filter(
    (j) =>
      (j.followup && j.followup <= D.today) ||
      (j.interview && j.interview >= D.today),
  );
  return (
    hero(
      D.profile.first ? "Welcome back, " + D.profile.first : "Your job search",
      new Date().toLocaleDateString("en-IN", {
        weekday: "long",
        month: "long",
        day: "numeric",
      }) +
        "  ·  " +
        D.jobs.filter(
          (j) => j.active && !j.blocked && j.recommendation === "Shortlist",
        ).length +
        " shortlisted",
      action("import", "＋ Import job"),
    ) +
    stats() +
    `<div class="columns"><div class="stack"><section class="card"><div class="row"><h2>Top matches</h2>${go("Discovery", "Browse jobs →")}</div>${picks.map(job).join("") || '<p class="empty">No roles cleared every check. Review the queue for potential matches.</p>'}</section>
 ${
   D.jobs.some(
     (j) => j.version && !j.blocked && j.recommendation !== "Shortlist",
   )
     ? `<section class="card"><div class="row"><h2>Prepared for review</h2>${go("Tracker", "Documents →")}</div>${D.jobs
         .filter(
           (j) => j.version && !j.blocked && j.recommendation !== "Shortlist",
         )
         .slice(0, 4)
         .map(job)
         .join("")}</section>`
     : ""
 }
 <section class="card"><div class="row"><h2>Needs your review</h2>${go("Queue", "Open queue →")}</div>${
   D.jobs
     .filter((j) => j.status === "Awaiting review" && j.active)
     .slice(0, 4)
     .map(job)
     .join("") || "<p>No unresolved listings.</p>"
 }</section></div><div class="stack">
 <section class="card"><div class="row"><h2>Application pipeline</h2>${go("Tracker", "View →")}</div>${["Shortlisted", "Resume generated", "Approved", "Recruiter responded", "Interview scheduled", "Interview completed", "Rejected", "Offer received", "Application failed"].map((k) => metric(k, k === "Shortlisted" ? D.jobs.filter((j) => j.active && !j.blocked && j.recommendation === "Shortlist").length : count(k))).join("")}</section>
 <section class="card"><h2>Upcoming & due</h2>${due.map((j) => btn(E(j.company) + " · " + E(j.followup || j.interview), `data-id="${j.id}"`, "link")).join("") || "<p>Follow-ups and interviews will appear here.</p>"}</section>
 <section class="card"><div class="row"><h2>Source health</h2>${go("Logs", "Logs →")}</div>${D.health.map((h) => metric(h.source, h.error || num(h.found))).join("") || "<p>Run discovery to check your sources.</p>"}</section></div></div>`
  );
}
const opts = (list, v) =>
  list
    .map(
      (k) =>
        `<option ${k === v ? "selected" : ""} value="${E(k)}">${E(k)}</option>`,
    )
    .join("");
function catalogue() {
  const sel = (k, label, a) =>
    `<select aria-label="${label}" data-filter="${k}"><option value="">${label}</option>${opts(a, filters[k])}</select>`;
  return (
    hero(
      view,
      view === "Queue"
        ? "Check eligibility, prepare documents and approve each application."
        : view === "Tracker"
          ? "Keep a record of applications, interviews and follow-ups."
          : "Scores measure resume fit. They are not offer probabilities.",
      view === "Tracker"
        ? action("layout", mode === "Table" ? "Kanban view" : "Table view")
        : action("import", "＋ Import job"),
    ) +
    `<div class="toolbar"><input id="search" value="${E(filters.q)}" placeholder="Search titles, companies, skills…" aria-label="Search jobs">${sel("source", "All sources", [...new Set(D.jobs.map((j) => j.source))])}${sel("geo", "All locations", [...new Set(D.jobs.map((j) => j.geo).filter(Boolean))])}${sel("status", "All stages", D.statuses)}${sel("sort", "Sort by", ["Best match", "Latest", "Company"])}</div><div class="row"><label class="check"><input type="checkbox" id="active" ${filters.active ? "checked" : ""}> Active listings only</label><div>${action("csv", "Export CSV", "link")} ${action("json", "Export JSON", "link")}</div></div><div id="results" class="spaced"></div>`
  );
}
function results() {
  let a = D.jobs.filter(
    (j) =>
      (view === "Discovery" || (view === "Queue" ? queue(j) : tracked(j))) &&
      (!filters.active || j.active) &&
      ["source", "geo", "status"].every(
        (k) => !filters[k] || filters[k] === j[k],
      ) &&
      [
        j.company,
        j.title,
        j.location,
        ...(j.matching || []),
        ...(j.missing || []),
      ]
        .join(" ")
        .toLowerCase()
        .includes(filters.q.toLowerCase()),
  );
  if (filters.sort === "Latest")
    a.sort((x, y) => y.discovered.localeCompare(x.discovered) || y.id - x.id);
  else if (filters.sort === "Company")
    a.sort((x, y) => x.company.localeCompare(y.company));
  else a.sort((x, y) => y.score - x.score);
  if (view === "Tracker" && mode === "Kanban") {
    $("#results").innerHTML = `<div class="board">${
      D.statuses
        .filter((k) => a.some((j) => j.status === k))
        .map(
          (k) =>
            `<div class="lane"><h3>${k}</h3>${a
              .filter((j) => j.status === k)
              .map(job)
              .join("")}</div>`,
        )
        .join("") || "<p>No tracked applications yet.</p>"
    }</div>`;
    return;
  }
  page = Math.min(page, Math.max(0, Math.ceil(a.length / 30) - 1));
  $("#results").innerHTML =
    `<div class="card"><div class="scroll"><table><thead><tr><th>Position / company</th><th>Fit</th><th>Eligibility</th><th>Stage</th><th>Source</th></tr></thead><tbody>${a
      .slice(page * 30, page * 30 + 30)
      .map(
        (j) =>
          `<tr tabindex="0" data-id="${j.id}"><td><b>${E(j.title)}</b><small>${E(j.company)} · #${j.id} ${j.active ? "" : " · Expired"}</small></td><td>${score(j)}</td><td>${E(j.geo)}<small>${E(j.gaps?.[0])}</small></td><td>${tag(j.status)}<small>${E(j.followup || j.interview)}</small></td><td>${source(j)}</td></tr>`,
      )
      .join(
        "",
      )}</tbody></table></div>${a.length ? "" : '<p class="empty">No listings in this view.</p>'}<div class="row pager"><small>${num(a.length)} jobs · Page ${page + 1} of ${Math.max(1, Math.ceil(a.length / 30))}</small><div>${page ? action("prev", "Previous") : ""} ${a.length > (page + 1) * 30 ? action("next", "Next") : ""}</div></div></div>`;
}
function bars(title, values) {
  let m = new Map();
  values.forEach((v) => m.set(v, (m.get(v) || 0) + 1));
  let a = [...m].sort((a, b) => b[1] - a[1]).slice(0, 9);
  return `<section class="card"><h2>${title}</h2>${a.map(([k, v]) => `<div class="barrow"><div class="row"><span>${E(k)}</span><b>${v}</b></div><div class="bar"><span style="width:${(100 * v) / a[0][1]}%"></span></div></div>`).join("") || "<p>No observations yet.</p>"}</section>`;
}
function analytics() {
  let sent = D.jobs.filter((j) => j.submitted),
    ids = (pat) =>
      new Set(D.history.filter((x) => pat.test(x[1])).map((x) => x[0])),
    rate = (pat, base = sent) =>
      base.length
        ? Math.round(
            (base.filter((j) => ids(pat).has(j.id)).length * 100) / base.length,
          ) + "%"
        : "—";
  return (
    hero(
      "Analytics",
      "Conversion rates use confirmed submissions and recorded status history.",
    ) +
    stats() +
    `<div class="grid"><section class="card"><h2>Outcomes</h2>${
      metric("Recruiter response", rate(/Recruiter responded/)) +
      metric("Interview conversion", rate(/Interview/)) +
      metric("Rejection rate", rate(/Rejected/)) +
      metric(
        "Failure rate per attempted job",
        rate(
          /Application failed/,
          D.jobs.filter(
            (j) =>
              j.submitted ||
              ids(/Application failed|Application in progress/).has(j.id),
          ),
        ),
      ) +
      metric(
        "Mean local inference",
        D.latency.length
          ? Math.round(
              D.latency.reduce((a, b) => a + b, 0) / D.latency.length,
            ) + " ms"
          : "—",
      )
    }</section>
 ${bars(
   "Match score distribution",
   D.jobs
     .filter((j) => j.score != null)
     .map((j) =>
       j.score >= 80
         ? "80–100"
         : j.score >= 60
           ? "60–79"
           : j.score >= 40
             ? "40–59"
             : "0–39",
     ),
 )}
 ${bars(
   "Requested skills",
   D.jobs.flatMap((j) => [...(j.matching || []), ...(j.missing || [])]),
 )}${bars(
   "Missing skills",
   D.jobs.flatMap((j) => j.missing || []),
 )}${bars(
   "Applications per day",
   sent.map((j) => j.submitted.slice(0, 10)),
 )}${bars(
   "Applications by role",
   sent.map((j) => j.title),
 )}${bars(
   "Applications by source",
   sent.map((j) => j.source),
 )}
 <section class="card"><h2>Responses by source</h2>${
   [...new Set(sent.map((j) => j.source))]
     .map((k) =>
       metric(
         k,
         rate(
           /Recruiter responded/,
           sent.filter((j) => j.source === k),
         ),
       ),
     )
     .join("") || "<p>No submissions yet.</p>"
 }</section></div>`
  );
}

const field = (k, t, v = "", type = "text") =>
    `<label>${t}<input type="${type}" name="${k}" value="${E(v)}"></label>`,
  area = (k, t, v = "") =>
    `<label>${t}<textarea name="${k}">${E(v)}</textarea></label>`,
  check = (k, t, v) =>
    `<label class="check"><input name="${k}" type="checkbox" ${v ? "checked" : ""}>${t}</label>`;
function settings() {
  const s = D.settings,
    sel = (k, t, a) =>
      `<label>${t}<select name="${k}">${opts(a, s[k])}</select></label>`;
  return (
    hero("Settings", "Preferences are stored on this computer.") +
    `<form id="settings" class="grid"><div class="stack"><section class="card settings"><h2>Discovery & matching</h2>${field("keywords", "Search keywords, separated by commas", s.keywords.join(", "))}${["greenhouse", "lever", "ashby"].map((k) => field(k, k + " board slugs", (s.boards[k] || []).join(", "))).join("")}<div class="actions">${["himalayas", "remoteok", "remotive", "arbeitnow"].map((k) => check(k, k, s.feeds.includes(k))).join("")}</div>${field("interval", "Run every (hours)", s.interval, "number") + field("pages", "Pages per search", s.pages, "number") + field("threshold", "Shortlist threshold", s.threshold, "number") + field("weights", "Scoring weights · JSON totaling 100", JSON.stringify(s.weights)) + check("remote_only", "Remote only", s.remote_only) + check("require_india", "Require India eligibility", s.require_india)}</section>
 <section class="card settings"><h2>Resume & documents</h2><p>${D.profile.checked ? "Master PDF verified · " + D.profile.skills.length + " skills" : "Run the import command in README to verify a master."}</p>${tags(D.profile.projects)}${field("max_pages", "Page limit", s.max_pages, "number") + check("letter", "Generate a cover letter", s.letter)}</section></div>
 <div class="stack"><section class="card settings"><h2>Application policy</h2>${sel("mode", "Operating mode", ["supervised", "dry", "automatic"]) + field("daily_limit", "Daily limit", s.daily_limit, "number")}<p>No platform is approved for automatic submission. Supervised filling may upload personal data before final submission. Enable only where permission is established.</p>${["greenhouse", "lever", "ashby"].map((k) => check("fill_" + k, "Allow supervised filling on " + k, s.fill.includes(k))).join("")}${area("answers", "Approved answers · exact question and answer JSON", JSON.stringify(D.answers, null, 2))}</section>
 <section class="card settings"><h2>Local intelligence</h2>${sel("runtime", "Evidence selection", ["off", "llama", "ollama"]) + field("model", "Ollama local model", s.model) + check("embeddings", "MiniLM project similarity", s.embeddings)}<p>Use the local model button on a job to select supporting evidence.</p><div id="hardware"></div></section>
 <section class="card settings"><h2>Read-only inbox</h2><p>Connect via the OAuth command in README before enabling sync.</p>${["gmail", "outlook"].map((k) => check(k, k, s.mail.includes(k))).join("")}</section><button class="primary">Save settings & rescore</button></div></form>`
  );
}
function logs() {
  return (
    hero(
      "Activity logs",
      "Local scheduler, source health and recovery history.",
    ) +
    `<div class="stack"><section class="card"><h2>Source health</h2><p>Last completed cycle · ${date(Number(D.last) * 1000)} · interval ${D.settings.interval}h</p>${D.health.map((h) => metric(h.source, (h.error || h.found + " jobs") + " · " + date(h.checked))).join("")}</section><section class="card"><h2>Recent activity</h2>${D.logs.map((r) => metric(date(r.at) + " · " + r.category, r.message)).join("")}</section></div>`
  );
}
function inbox() {
  return (
    hero(
      "Inbox",
      "Review suggested associations. Linking a message leaves the application stage unchanged.",
    ) +
    `<div class="stack">${D.inbox.map((m) => `<section class="card"><h2>${E(m.subject)}</h2>${tag(m.kind)} ${tags(JSON.parse(m.dates))}<p>${E(m.excerpt)}</p><h3 class="spaced">Suggested draft</h3><p>${E(m.draft)}</p>${m.review ? `<form class="actions spaced" data-mail="${E(m.uid)}">${field("job", "Job ID to link", m.job || "", "number")}<button>Confirm link</button></form>` : btn("View #" + m.job, `data-id="${m.job}"`)}</section>`).join("") || '<section class="card"><h2>No messages to review</h2><p>Optional Gmail and Outlook connections are available in Settings. No messages are sent.</p></section>'}</div>`
  );
}
function render() {
  let s = D.settings;
  $("#nav").innerHTML = views
    .map((v, i) =>
      btn(
        icon(i) +
          v +
          (v === "Queue" ? "<b>" + D.jobs.filter(queue).length + "</b>" : ""),
        `data-view="${v}"`,
        v === view ? "active" : "",
      ),
    )
    .join("");
  $("#crumb").innerHTML = "Workspace &nbsp; / &nbsp; " + view;
  $("#runstate").innerHTML =
    `<i class="dot"></i> ${s.stopped ? "Stopped" : s.paused ? "Paused" : busy ? "Running · " + E(busy) : "Scheduler active"}<small>Local only · ${E(s.mode)}</small>`;
  $("#controls").innerHTML =
    tag(s.mode, "good") +
    (s.stopped || s.paused
      ? btn("Resume", 'data-control="resume"')
      : btn("Pause", 'data-control="pause"')) +
    (busy
      ? btn("Cancel " + E(busy), 'data-control="cancel"')
      : run("discover", "↻ &nbsp; Discover jobs", "primary"));
  $("#page").innerHTML =
    (s.stopped || s.paused
      ? '<div class="notice bad">Background and browser tasks are suspended.</div>'
      : "") +
    (!D.profile.checked
      ? '<div class="notice">Import your master resume before preparing documents.</div>'
      : "") +
    (
      {
        Overview: overview,
        Settings: settings,
        Analytics: analytics,
        Inbox: inbox,
        Logs: logs,
      }[view] || catalogue
    )();
  if ($("#results")) results();
  if (view === "Settings")
    api("hardware").then((h) => {
      if ($("#hardware"))
        $("#hardware").innerHTML =
          metric("Free RAM", h.free_GiB + " GiB") +
          metric("Suggested", h.recommended) +
          metric("Available runtimes", h.runtimes.join(", ") || "None");
    });
}
async function refresh() {
  D = await api("state");
  busy = D.busy;
  render();
}
function show(html) {
  $("#detail").innerHTML = html;
  if (!$("#drawer").open) $("#drawer").showModal();
  $("#drawer").scrollTop = 0;
}
async function detail(id) {
  let r = await api("jobs/" + id),
    j = r.body,
    m = r.analysis;
  opened = id;
  const docs = r.versions
    .filter((v) => v === r.version || r.blocked)
    .map(
      (v) =>
        `<div class="actions"><small>${v === r.version ? "Current" : v.slice(0, 7)}</small>${r.files[v].map((k) => btn(k, `data-file="file/${id}/${v}/${k}"`, "link")).join("")}</div>`,
    )
    .join("");
  show(`<div class="row">${tag("#" + id + " · " + r.status)} ${action("close", "×", "close")}</div>
 <h1>${E(j.title)}</h1><p>${E(j.company)} · ${E(j.location || "Location unknown")} · ${E(j.employment)}</p>
 <div class="actions">${link(j.apply, "Application page")} ${r.origins.map((x) => source(x)).join(" ")} ${score(m)} ${tag(m.recommendation)}</div>
 ${!r.active ? '<div class="notice bad">Unavailable or expired</div>' : ""}${r.blocked ? '<div class="notice">Submission lock active. Check the employer receipt.</div>' : ""}
 <section class="card"><h2>Fit & eligibility</h2>${tag(m.geo, m.eligible ? "good" : "warn")} ${tag("Evidence confidence " + (m.confidence ?? "–") + "/100")}<p>${E(m.experience)}</p><p>${E(m.reasons?.join(" · "))}</p>
 ${tags(m.gaps, "warn")}<h3 class="spaced">Skills in your resume</h3>${tags(m.matching, "good")}<h3 class="spaced">Skills to check</h3>${tags(m.missing)}<p>Required signals · ${E(m.required?.join(", ") || "None explicit")}</p><p>Preferred · ${E(m.preferred?.join(", ") || "None explicit")}</p><h3 class="spaced">Project alignment</h3>${tags(m.projects)}<p>${E(m.changes?.join(" "))}</p>
 <details class="spaced"><summary>Compare evidence</summary><h3>Job description</h3><p class="copy">${E(m.evidence?.join("\n"))}</p><h3>Master resume</h3><p class="copy">${E(m.resume_evidence?.join("\n"))}</p></details>
 ${m.advice ? `<p class="notice">${E(m.advice.project)} · ${E(m.advice.skill)}<br>“${E(m.advice.quote)}”</p>` : ""}${D.settings.runtime !== "off" ? run("explain", "Select evidence with local model", "link") : ""}</section>
 <section class="card"><h2>Application documents</h2>${docs}${!r.blocked && r.active ? `<div class="actions">${run("prepare", "Prepare documents", "primary")}${action("approve", "Approve")}${action("dismiss", "Dismiss")}</div>${r.adapter && r.status === "Approved" && r.version ? run("browser", "Start supervised filling") : ""}` : ""}
 <p>${r.adapter ? E(r.adapter) + " · supervised only with permission" : "Manual application page"} </p><details><summary>Screening answers</summary><pre>${E(JSON.stringify(r.blocked ? r.answers : D.answers, null, 2))}</pre></details></section>
 <section class="card"><details><summary>Full job description</summary><p>${E(j.salary)} ${E(j.currency)} · Posted ${E(j.posted || "unknown")} · Deadline ${E(j.deadline || "unknown")}</p><pre>${E(j.description)}</pre></details></section>
 <form id="track" class="card settings"><h2>Tracking</h2><label>Stage<select name="status">${opts(D.statuses, r.status)}</select></label>${field("detail", "Confirmation evidence or reason", r.confirmation || r.failure)}<div class="grid">${field("followup", "Follow-up", r.followup, "date") + field("interview", "Interview", r.interview, "date")}</div>${area("notes", "Notes", r.notes)}<button class="primary">Save tracking</button></form>
 <section class="card"><h2>History</h2>${r.events.map((x) => `<p>${tag(x.status)} ${date(x.at)}<br>${E(x.detail)}</p>`).join("")}</section>`);
}
async function download(path) {
  let name = path.split("/").pop(),
    blob = await api(path, undefined, true),
    url = URL.createObjectURL(blob),
    a = document.createElement("a");
  a.href = url;
  if (path.startsWith("export") || name.endsWith("tex"))
    a.download = path.startsWith("export") ? "jobs." + name : name;
  else {
    a.target = "_blank";
    a.rel = "noopener";
  }
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 120000);
}
document.addEventListener("click", async (e) => {
  const el = e.target.closest("button,[data-id],a");
  if (!el || el.tagName === "A") return;
  const { view: v, id, action: a, control, run: k, file } = el.dataset;
  if (v) {
    view = v;
    page = 0;
    filters = {
      q: "",
      status: "",
      geo: "",
      source: "",
      sort: "Best match",
      active: v !== "Tracker",
    };
    render();
    window.scrollTo(0, 0);
  }
  if (id) return detail(Number(id));
  if (control) {
    await api("control/" + control, {});
    await refresh();
  }
  if (file) return download(file);
  if (k) {
    if (
      k === "browser" &&
      !confirm(
        "I verified that this employer permits filling. Upload my resume and approved answers to this site. I will review and submit personally.",
      )
    )
      return;
    await api("run/" + k + "/" + (opened || 0), { consent: k === "browser" });
    busy = k;
    render();
    notify("Started " + k + ". Check Logs for results.");
  }
  if (a === "close") $("#drawer").close();
  if (a === "layout") {
    mode = mode === "Table" ? "Kanban" : "Table";
    render();
  }
  if (a === "next" || a === "prev") {
    page += a === "next" ? 1 : -1;
    results();
    window.scrollTo(0, 0);
  }
  if (["csv", "json"].includes(a)) return download("export/" + a);
  if (a === "import") {
    opened = 0;
    show(
      `<div class="row"><h2>Import a listing</h2>${action("close", "×", "close")}</div><form id="import" class="settings card"><p>Paste public details from a listing or alert. No page is fetched.</p>${field("title", "Title") + field("company", "Company") + field("original", "Original HTTPS URL") + field("apply", "Direct application URL (optional)") + field("location", "Location and restrictions") + field("workplace", "Remote, hybrid or on-site") + area("description", "Job description")}<button class="primary">Save job</button></form>`,
    );
  }
  if (a === "approve" || a === "dismiss") {
    if (
      a === "approve" &&
      !confirm(
        "I reviewed eligibility and requirements. Approve document preparation?",
      )
    )
      return;
    await api("jobs/" + opened, {
      status: a === "approve" ? "Approved" : "Closed",
      detail: "Personal review",
    });
    await refresh();
    await detail(opened);
  }
});
$("#drawer").addEventListener("close", () => {
  opened = 0;
  document.body.append($("#toast"));
});
document.addEventListener("keydown", (e) => {
  if (e.key === "Enter" && e.target.matches("[data-id]"))
    detail(Number(e.target.dataset.id));
});
document.addEventListener("input", (e) => {
  if (e.target.id === "search") {
    filters.q = e.target.value;
    page = 0;
    results();
  }
});
document.addEventListener("change", (e) => {
  let k = e.target.dataset.filter;
  if (k || e.target.id === "active") {
    filters[k || "active"] = k ? e.target.value : e.target.checked;
    page = 0;
    results();
  }
});
document.addEventListener("submit", async (e) => {
  e.preventDefault();
  let f = e.target,
    b = Object.fromEntries(new FormData(f));
  if (f.id === "track") {
    if (b.status === D.jobs.find((j) => j.id === opened).status)
      delete b.status;
    await api("jobs/" + opened, b);
    await refresh();
    await detail(opened);
  }
  if (f.id === "import") {
    let j = await api("import", b);
    $("#drawer").close();
    await refresh();
    notify("Saved job #" + j.id);
  }
  if (f.dataset.mail) {
    await api("associate", { uid: f.dataset.mail, job: b.job });
    await refresh();
  }
  if (f.id === "settings") {
    let s = { ...D.settings },
      list = (k) =>
        b[k]
          .split(",")
          .map((x) => x.trim())
          .filter(Boolean);
    for (const k of [
      "interval",
      "threshold",
      "pages",
      "daily_limit",
      "max_pages",
    ])
      s[k] = Number(b[k]);
    for (const k of ["mode", "runtime", "model"]) s[k] = b[k];
    for (const k of ["letter", "remote_only", "require_india", "embeddings"])
      s[k] = !!b[k];
    s.boards = Object.fromEntries(
      ["greenhouse", "lever", "ashby"].map((k) => [k, list(k)]),
    );
    s.fill = Object.keys(s.boards).filter((k) => b["fill_" + k]);
    s.keywords = list("keywords");
    s.weights = JSON.parse(b.weights);
    s.feeds = ["himalayas", "remoteok", "remotive", "arbeitnow"].filter(
      (k) => b[k],
    );
    s.mail = ["gmail", "outlook"].filter((k) => b[k]);
    if (
      s.mode === "automatic" &&
      D.settings.mode !== "automatic" &&
      !confirm("Enable automatic policy mode? No live adapters are authorized.")
    )
      return;
    if (
      b.answers !== JSON.stringify(D.answers, null, 2) &&
      !confirm(
        "Are all answers accurate and explicitly approved for the exact questions shown?",
      )
    )
      return;
    const answers = JSON.parse(b.answers);
    await api("settings", s);
    await api("answers", answers);
    if (!busy && !s.stopped && !s.paused) await api("run/match/0", {});
    await refresh();
  }
  notify("Saved locally");
});
refresh().catch((e) => ($("#page").textContent = e.message));
setInterval(async () => {
  try {
    let p = await api("pulse");
    if (p.busy !== busy || (D && p.last !== D.last)) {
      let was = busy;
      await refresh();
      if (opened && was && !busy) {
        await detail(opened);
        notify(D.logs[0]?.message || "Task ended");
      }
    }
  } catch {}
}, 3000);
