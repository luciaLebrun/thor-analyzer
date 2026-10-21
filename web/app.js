"use strict";
/* Thor Analyzer front-end. Vanilla JS, no build step.
   Every value coming from the device goes through esc() before reaching innerHTML. */

// ------------------------------------------------------------------ helpers
const $ = (sel, root = document) => root.querySelector(sel);
const ESC = { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" };
const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => ESC[c]);
const store = {
  get(k, d = null) { try { const v = localStorage.getItem("thor." + k); return v === null ? d : v; } catch (e) { return d; } },
  set(k, v) { try { localStorage.setItem("thor." + k, v); } catch (e) { /* ignore */ } },
};
const plural = (n, w) => `${n} ${w}${n === 1 ? "" : "s"}`;
const gb = (kb) => (kb ? (kb / 1024 / 1024).toFixed(1) + " GB" : "—");
const bytes = (b) => {
  if (!b) return "0 B";
  const u = ["B", "KB", "MB", "GB", "TB"]; let i = 0;
  while (b >= 1024 && i < u.length - 1) { b /= 1024; i++; }
  return `${b.toFixed(b >= 10 || i === 0 ? 0 : 1)} ${u[i]}`;
};
const pct = (a, b) => (b ? Math.round((a / b) * 100) : 0);
const clamp = (v, lo, hi) => Math.max(lo, Math.min(hi, v));

const ICONS = {
  check: '<path d="M20 6 9 17l-5-5"/>',
  x: '<path d="M18 6 6 18M6 6l12 12"/>',
  alert: '<path d="M10.3 3.9 1.8 18a2 2 0 0 0 1.7 3h17a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0z"/><path d="M12 9v4M12 17h.01"/>',
  info: '<circle cx="12" cy="12" r="10"/><path d="M12 16v-4M12 8h.01"/>',
  help: '<circle cx="12" cy="12" r="10"/><path d="M9.1 9a3 3 0 0 1 5.8 1c0 2-3 3-3 3M12 17h.01"/>',
  sun: '<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/>',
  moon: '<path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z"/>',
  scan: '<path d="M21 12a9 9 0 1 1-2.6-6.4L21 8"/><path d="M21 3v5h-5"/>',
  gauge: '<path d="M12 14l4-4"/><path d="M3.3 19a10 10 0 1 1 17.4 0"/>',
  list: '<path d="M9 6h11M9 12h11M9 18h11M4 6h.01M4 12h.01M4 18h.01"/>',
  cpu: '<rect x="5" y="5" width="14" height="14" rx="2"/><rect x="9" y="9" width="6" height="6"/><path d="M9 2v3M15 2v3M9 19v3M15 19v3M2 9h3M2 15h3M19 9h3M19 15h3"/>',
  grid: '<rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/>',
  gamepad: '<rect x="2" y="6" width="20" height="12" rx="6"/><path d="M6 12h4M8 10v4M15 13h.01M18 11h.01"/>',
  sliders: '<path d="M4 21v-7M4 10V3M12 21v-9M12 8V3M20 21v-5M20 12V3M1 14h6M9 8h6M17 16h6"/>',
  plug: '<path d="M12 22v-5M9 8V2M15 8V2"/><path d="M18 8v5a6 6 0 0 1-12 0V8z"/>',
  wifi: '<path d="M5 12.55a11 11 0 0 1 14.08 0M1.42 9a16 16 0 0 1 21.16 0M8.53 16.11a6 6 0 0 1 6.95 0M12 20h.01"/>',
  download: '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><path d="M7 10l5 5 5-5M12 15V3"/>',
  chevron: '<path d="m6 9 6 6 6-6"/>',
  arrow: '<path d="M5 12h14M12 5l7 7-7 7"/>',
  wand: '<path d="M15 4V2M15 16v-2M8 9h2M20 9h2M17.8 11.8 19 13M17.8 6.2 19 5M3 21l9-9M12.2 6.2 11 5"/>',
  battery: '<rect x="2" y="7" width="16" height="10" rx="2"/><path d="M22 11v2"/>',
  thermo: '<path d="M14 14.76V3.5a2.5 2.5 0 0 0-5 0v11.26a4.5 4.5 0 1 0 5 0z"/>',
  disk: '<path d="M22 12H2M5.45 5.11 2 12v6a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2v-6l-3.45-6.89A2 2 0 0 0 16.76 4H7.24a2 2 0 0 0-1.79 1.11z"/><path d="M6 16h.01M10 16h.01"/>',
  monitor: '<rect x="2" y="3" width="20" height="14" rx="2"/><path d="M8 21h8M12 17v4"/>',
  ext: '<path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6M15 3h6v6M10 14 21 3"/>',
  search: '<circle cx="11" cy="11" r="8"/><path d="m21 21-4.3-4.3"/>',
  undo: '<path d="M3 7v6h6"/><path d="M21 17a9 9 0 0 0-15-6.7L3 13"/>',
  sparkle: '<path d="M12 3l1.9 5.8L20 10l-6.1 1.2L12 17l-1.9-5.8L4 10l6.1-1.2z"/>',
  shield: '<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/>',
  file: '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><path d="M14 2v6h6"/>',
  archive: '<rect x="2" y="3" width="20" height="5" rx="1"/><path d="M4 8v11a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8M10 12h4"/>',
};
const icon = (n) => `<svg class="i" viewBox="0 0 24 24" aria-hidden="true">${ICONS[n] || ""}</svg>`;
const STATUS_ICON = { pass: "check", warn: "alert", fail: "x", info: "info", unknown: "help" };
const STATUS_LABEL = { pass: "Passed", warn: "To improve", fail: "Problem", info: "Info", unknown: "Unknown" };
const DEMO = "demo";

// ------------------------------------------------------------------ state
const S = {
  status: null,
  devices: [],
  serial: store.get("serial"),
  result: null,
  view: "overview",
  scanning: false,
  scanStep: 0,
  filter: "todo",
  cat: "all",
  open: new Set(),
  undo: new Set(),
  appsQuery: "",
  advTab: "vendor",
  advQuery: "",
  mdns: null,
  offline: false,
  updates: null,
  updatesLoading: false,
  backups: null,         // {dir, default, exists, free_bytes, backups[]}
  backupsLoading: false,
  backupPlan: null,
  backupBusy: null,      // "plan" | "run" | "restore"
  jobs: {},              // package -> install job (B-25)
};

const NAV = [
  { id: "overview", label: "Overview", icon: "gauge" },
  { id: "recommendations", label: "Recommendations", icon: "list" },
  { id: "device", label: "Device", icon: "cpu" },
  { id: "apps", label: "Apps & emulators", icon: "grid" },
  { id: "emulators", label: "Emulator settings", icon: "wand" },
  { id: "library", label: "Game library", icon: "gamepad" },
  { id: "storage", label: "Storage", icon: "disk" },
  { id: "backups", label: "Backups", icon: "archive" },
  { id: "advanced", label: "Advanced", icon: "sliders" },
  { sep: true },
  { id: "connection", label: "Connection", icon: "plug" },
];

// ------------------------------------------------------------------ api
async function api(path, body) {
  const opts = body === undefined ? {} : {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
  };
  let res;
  try {
    res = await fetch(path, opts);
  } catch (e) {
    // fetch() only rejects when nothing answered: the local server is gone.
    setOffline(true);
    throw new Error("Can't reach the Thor Analyzer server. Is `python3 thor_analyzer.py` still running in its terminal?");
  }
  setOffline(false);
  let data;
  try { data = await res.json(); } catch (e) { data = { error: `HTTP ${res.status}` }; }
  if (!res.ok || data.error) throw new Error(data.error || `HTTP ${res.status}`);
  return data;
}

function toast(msg, opts = {}) {
  const el = document.createElement("div");
  el.className = "toast" + (opts.error ? " error" : "");
  el.innerHTML = `${icon(opts.error ? "alert" : "check")}<span>${esc(msg)}</span>`;
  if (opts.action) {
    const b = document.createElement("button");
    b.className = "btn sm"; b.textContent = opts.action.label;
    b.onclick = () => { el.remove(); opts.action.run(); };
    el.appendChild(b);
  }
  $("#toasts").appendChild(el);
  setTimeout(() => el.remove(), opts.timeout || (opts.error ? 7000 : 4500));
}

// ------------------------------------------------------------------ devices
async function refreshStatus() {
  try { S.status = await api("/api/status"); } catch (e) {
    if (!S.offline) S.status = { adb: null, error: e.message };  // offline: keep the last known status
  }
}

function setOffline(v) {
  if (S.offline === v) return;
  S.offline = v;
  $("#offline").classList.toggle("hidden", !v);
  if (!v) toast("Reconnected to Thor Analyzer");
}

async function refreshDevices() {
  if (!S.status || !S.status.adb) { S.devices = []; renderDeviceSelect(); return; }
  try { S.devices = await api("/api/devices").then((d) => d.devices); } catch (e) { S.devices = []; }
  renderDeviceSelect();
}

function selectableDevices() {
  return [...S.devices, { serial: DEMO, state: "device", model: "Demo console (sample data)", transport: "demo" }];
}

function renderDeviceSelect() {
  const sel = $("#deviceList");
  const devs = selectableDevices();
  if (!S.serial || !devs.some((d) => d.serial === S.serial)) {
    const ready = S.devices.find((d) => d.state === "device");
    S.serial = ready ? ready.serial : (S.serial === DEMO ? DEMO : null);
  }
  const opts = [];
  if (!S.serial) opts.push('<option value="">No console connected</option>');
  for (const d of devs) {
    const label = d.transport === "demo" ? d.model
      : `${d.model || d.serial} · ${d.transport === "wifi" ? "Wi-Fi" : "USB"}${d.state !== "device" ? " (" + d.state + ")" : ""}`;
    opts.push(`<option value="${esc(d.serial)}"${d.serial === S.serial ? " selected" : ""}>${esc(label)}</option>`);
  }
  sel.innerHTML = opts.join("");
  const cur = devs.find((d) => d.serial === S.serial);
  $("#deviceDot").className = "dot" + (cur ? (cur.state === "device" ? " on" : " warn") : "");
  updateScanButton();
}

function updateScanButton() {
  const b = $("#scanBtn");
  b.disabled = S.scanning || !S.serial;
  b.innerHTML = S.scanning ? '<span class="spinner"></span> Scanning…' : `${icon("scan")} ${S.result ? "Rescan" : "Scan"}`;
}

// ------------------------------------------------------------------ scan
const SCAN_STEPS = ["Reading system properties", "Checking Android & AYN settings", "Listing installed apps",
  "Scanning the game library", "Comparing with community recommendations"];

async function scan(serial = S.serial) {
  if (!serial || S.scanning) return;
  S.serial = serial; store.set("serial", serial);
  S.scanning = true; S.scanStep = 0; updateScanButton();
  if (S.view === "connection" || !S.result) go("overview"); else render();
  const timer = setInterval(() => { S.scanStep = Math.min(S.scanStep + 1, SCAN_STEPS.length - 1); if (!S.result || S.view === "overview") render(); }, 650);
  try {
    S.result = await api("/api/scan", { serial });
    S.undo = new Set();
    S.updates = null;
    if (store.get("autoUpdates") === "1") setTimeout(() => checkUpdates(false, true), 0);
    toast(`Scan complete – score ${S.result.analysis.score.value}/100`);
  } catch (e) {
    toast(e.message, { error: true });
  } finally {
    clearInterval(timer);
    S.scanning = false; updateScanButton(); renderNav(); render();
  }
}

// ------------------------------------------------------------------ updates (B-03)
async function checkUpdates(force = false, quiet = false) {
  if (!S.result || S.updatesLoading) return;
  S.updatesLoading = true; render();
  try {
    S.updates = await api(`/api/updates?serial=${encodeURIComponent(S.serial)}${force ? "&force=1" : ""}`);
    const n = S.updates.summary.update + S.updates.summary.maybe;
    if (!quiet || n) toast(n ? `${plural(n, "update")} available` : "Everything tracked is up to date");
  } catch (e) { toast(e.message, { error: true }); }
  S.updatesLoading = false; render();
}

const UPD_STATUS = {
  update: ["warn", "Update available"], maybe: ["warn", "Probably an update"], current: ["pass", "Up to date"],
  newer: ["info", "Ahead of release"], store: ["outline", "Play Store"], error: ["fail", "Couldn't check"], unknown: ["outline", "Can't compare"],
  frozen: ["warn", "No longer updated"],
};

const UPD_CHIP = {
  update: (n) => `${plural(n, "update")} available`, maybe: (n) => `${n} probable`, current: (n) => `${n} up to date`,
  newer: (n) => `${n} ahead of release`, store: (n) => `${n} via Play Store`, error: (n) => `${n} couldn't check`,
  frozen: (n) => `${n} no longer updated`,
};

function updatesCard() {
  const u = S.updates, auto = store.get("autoUpdates") === "1";
  const head = `<div class="card-head">${icon("download")}<h3>Updates</h3>
    <label class="row small muted" style="gap:6px;cursor:pointer"><input type="checkbox" data-toggle="auto-updates"${auto ? " checked" : ""}> Check after each scan</label>
    <button class="btn sm${u ? "" : " primary"}" data-action="check-updates" data-force="${u ? 1 : 0}"${S.updatesLoading ? " disabled" : ""}>
      ${S.updatesLoading ? '<span class="spinner"></span> Checking…' : `${icon("scan")} ${u ? "Check again" : "Check for updates"}`}</button></div>`;
  if (!u) {
    return `<div class="card">${head}<p class="muted" style="margin:0">Compares your emulators and launchers with their latest release on GitHub
      (or the project's own server). This is the only feature that goes online. Answers are cached for 6 hours and don't affect the score.</p></div>`;
  }
  const sm = u.summary, pending = sm.update + sm.maybe;
  const chips = [["update", sm.update], ["maybe", sm.maybe], ["current", sm.current], ["newer", sm.newer], ["store", sm.store], ["frozen", sm.frozen], ["error", sm.error]]
    .filter(([, n]) => n).map(([k, n]) => `<span class="badge ${UPD_STATUS[k][0]}">${UPD_CHIP[k](n)}</span>`).join(" ");
  const rows = u.rows.map((r) => {
    const [cls, lbl] = UPD_STATUS[r.status] || ["outline", r.status];
    const job = S.jobs[r.package];
    const canInstall = !S.result.demo && ["update", "maybe"].includes(r.status) && !jobActive(job);
    return `<tr><td><b>${esc(r.name)}</b><div class="mono muted">${esc(r.package)}</div></td>
      <td class="mono">${esc(r.installed || "—")}</td><td class="mono">${esc(r.latest || "—")}</td><td>${esc(r.released || "—")}</td>
      <td><span class="badge ${cls}">${lbl}</span>${r.note ? `<div class="small muted" style="margin-top:4px;max-width:280px">${esc(r.note)}</div>` : ""}
        ${job ? jobLine(job) : ""}</td>
      <td style="text-align:right;white-space:nowrap">${canInstall ? `<button class="btn sm primary" data-action="install" data-pkg="${esc(r.package)}">${icon("download")} Install</button> ` : ""}
        ${r.url ? `<a class="small" href="${esc(r.url)}" target="_blank" rel="noopener noreferrer">${icon("ext")} Release</a>` : ""}</td></tr>`;
  }).join("");
  return `<div class="card">${head}
    <div class="row" style="margin-bottom:12px">${chips || '<span class="muted small">No tracked apps installed.</span>'}</div>
    ${u.errors.map((e) => `<div class="callout warn" style="margin-bottom:12px">${icon("alert")}<div>${esc(e)}</div></div>`).join("")}
    ${pending && !u.has_obtainium ? `<div class="callout info" style="margin-bottom:12px">${icon("info")}<div><b>Tip:</b> Obtainium installs these updates for you
      (and is the top recommendation for your Thor). Without it, each update is a manual APK download.</div></div>` : ""}
    ${rows ? `<div class="tbl-wrap"><table class="tbl"><thead><tr><th>App</th><th>Installed</th><th>Latest</th><th>Released</th><th>Status</th><th></th></tr></thead><tbody>${rows}</tbody></table></div>` : ""}
    <p class="small muted" style="margin:8px 0 0">Checked ${new Date(u.checked_at * 1000).toLocaleString()} · only apps with a known upstream are listed.</p></div>`;
}

// ------------------------------------------------------------------ AYN controls (B-06)
// ---------------- install updates (B-25)
const JOB_LABEL = { starting: "Preparing…", downloading: "Downloading", checking: "Checking the APK…", installing: "Installing on the Thor…",
  done: "Installed", error: "Not installed" };
const jobActive = (j) => j && ["starting", "downloading", "checking", "installing"].includes(j.phase);
let jobTimer = null;

function jobLine(j) {
  const p = j.total ? pct(j.done, j.total) : 0;
  const bar = j.phase === "downloading" ? `<div class="bar" style="margin-top:4px;max-width:280px"><span style="width:${p}%"></span></div>
    <span class="small muted">${bytes(j.done)}${j.total ? ` of ${bytes(j.total)}` : ""}</span>` : "";
  const res = j.phase === "done" && j.result ? ` ${esc(j.result.version || "")}${j.result.data_kept ? " · data kept" : ""}` : "";
  return `<div class="small" style="margin-top:6px;max-width:320px"><span class="badge ${j.phase === "error" ? "fail" : j.phase === "done" ? "pass" : "info"}">
    ${jobActive(j) ? '<span class="spinner" style="width:10px;height:10px"></span> ' : ""}${JOB_LABEL[j.phase] || esc(j.phase)}${res}</span>${bar}
    ${j.phase === "installing" ? '<div class="small muted">If the Thor shows a Play Protect prompt, accept it on the console.</div>' : ""}
    ${j.error ? `<div class="small" style="color:var(--danger);margin-top:4px">${esc(j.error)}</div>` : ""}</div>`;
}

async function installUpdate(pkg) {
  let info;
  try { info = await api("/api/install/prepare", { serial: S.serial, package: pkg }); }
  catch (e) { toast(e.message, { error: true }); return; }
  const ok = await confirmDialog({
    title: `Update ${info.name} to ${info.latest}?`, confirm: "Download & install",
    body: `<p>Thor Analyzer downloads <code>${esc(info.file)}</code>${info.size ? ` (${bytes(info.size)})` : ""} from <b>${esc(info.host)}</b> to this computer,
      checks it (same app, newer build, published checksum), then updates ${esc(info.name)} ${esc(info.installed || "")} in place with <code>adb install -r</code>.</p>
      <p>Saves and settings are kept. It never uninstalls anything. A backup first is still a good idea (<b>Backups</b> page).</p>
      <p class="small muted">Keep the Thor awake: Wi-Fi debugging drops when it sleeps. Close ${esc(info.name)} if it's open.</p>`,
  });
  if (!ok) return;
  try { S.jobs[pkg] = await api("/api/install", { serial: S.serial, package: pkg }); render(); pollJobs(); }
  catch (e) { toast(e.message, { error: true }); }
}

function pollJobs() {
  if (jobTimer) return;
  jobTimer = setInterval(async () => {
    let jobs;
    try { jobs = (await api(`/api/install/status?serial=${encodeURIComponent(S.serial)}`)).jobs; } catch (e) { return; }
    const finished = [];
    for (const j of jobs) {
      const prev = S.jobs[j.package];
      if (jobActive(prev) && !jobActive(j)) finished.push(j);
      S.jobs[j.package] = j;
    }
    if (!jobs.some(jobActive)) { clearInterval(jobTimer); jobTimer = null; }
    for (const j of finished) {
      toast(j.phase === "done" ? `${j.name} updated to ${j.result.version}` : `${j.name}: ${j.error}`, { error: j.phase !== "done" });
    }
    if (finished.some((j) => j.phase === "done")) { await scan(); checkUpdates(false, true); }
    else if (S.view === "apps") render();
  }, 1000);
}

async function setVendor(key, value, label) {
  const ctl = S.result.analysis.vendor_controls.find((c) => c.key === key);
  if (!ctl || ctl.value === value) return;
  if (key === "fan_mode" && value === "0") {
    const ok = await confirmDialog({ title: "Turn the fan off?", confirm: "Turn off", danger: true,
      body: "<p>With the fan off, heavy games heat the SoC quickly and Android will throttle it. Only use this for light 2D games or reading.</p>" });
    if (!ok) return;
  }
  try {
    S.result = await api("/api/vendor", { serial: S.serial, key, value });
    S.undo = new Set(S.result.undo_available || []);
    render();
    toast(`${ctl.label}: ${label}`, { action: { label: "Undo", run: () => undoFix(`vendor:${key}`) } });
  } catch (e) { toast(e.message, { error: true }); }
}

function aynControlsCard() {
  const a = S.result.analysis, hw = a.ayn_hw || {};
  if (!a.vendor_controls.length) return "";
  const HINT = {
    performance_mode: "Standard for retro & 2D · High for PS2, GameCube, 3DS, Switch",
    fan_mode: "Smart follows your custom curve · Sport is loud but keeps heavy games cool",
    fan_thermal_management_area: "Which temperature drives the Smart curve · GPU suits upscaled emulation",
    percent_80_charge_limit: "Stops at 80% – worth it when the Thor lives on a charger or dock",
  };
  const ctrls = a.vendor_controls.map((c) => `<div><div class="row" style="justify-content:space-between;margin-bottom:6px">
      <b>${esc(c.label)}</b><span class="small muted">${esc(HINT[c.key] || "")}</span></div>
      <div class="seg" style="margin:0">${c.options.map((o) => `<button data-action="vendor" data-key="${esc(c.key)}" data-value="${esc(o.value)}"
        data-label="${esc(o.label)}" aria-pressed="${o.value === c.value}">${esc(o.label)}</button>`).join("")}</div></div>`).join("");
  const read = [
    hw.fan_rpm != null ? `Fan <b>${hw.fan_rpm} RPM</b>${hw.fan_duty_pct != null ? ` (${hw.fan_duty_pct}% duty)` : ""}` : "",
    hw.gpu_min_mhz ? `GPU floor <b>${hw.gpu_min_mhz} MHz</b> / max ${hw.gpu_max_mhz} MHz` : "",
    hw.charge_limit_kernel != null ? `Charge limit <b>${hw.charge_limit_kernel ? "active" : "inactive"}</b> in the kernel` : "",
  ].filter(Boolean).join(" · ");
  return `<div class="card"><div class="card-head">${icon("sliders")}<h3>AYN controls</h3><span class="badge pass">Verified on a real Thor</span></div>
    <div class="grid c2">${ctrls}</div>
    ${read ? `<p class="small muted" style="margin:12px 0 0">Live readings at scan time: ${read}. The fan needs a few seconds to change speed, so <b>Rescan</b> to see it.</p>` : ""}</div>`;
}

// ------------------------------------------------------------------ emulator settings (B-04)
function viewEmulators() {
  const a = S.result.analysis, entries = a.emulator_audit || [];
  const audited = entries.filter((e) => e.status === "audited");
  const cards = audited.map((e) => {
    const scored = e.findings.filter((f) => ["pass", "warn", "fail"].includes(f.status));
    const ok = scored.filter((f) => f.status === "pass").length, p = pct(ok, scored.length);
    const sorted = [...e.findings].sort((x, y) => ({ fail: 0, warn: 1, info: 2, unknown: 2, pass: 3 }[x.status] - { fail: 0, warn: 1, info: 2, unknown: 2, pass: 3 }[y.status]));
    return `<div class="card" style="margin-bottom:16px"><div class="card-head"><h3>${esc(e.name)} <span class="muted small" style="font-weight:400">${esc(e.version || "")}</span></h3>
        <span class="small muted">${ok}/${scored.length} checks</span></div>
      <div class="bar ${p >= 80 ? "success" : p >= 50 ? "warn" : "fail"}" style="margin-bottom:12px"><span style="width:${p}%"></span></div>
      ${sorted.map(findingCard).join("")}
      <p class="small muted mono" style="margin:8px 0 0">${e.files.map(esc).join(" · ")}</p></div>`;
  }).join("");
  const others = entries.filter((e) => e.status !== "audited").map((e) => {
    const meta = a.app_catalog[e.package];
    return `<tr><td><b>${esc(meta ? meta.name : e.name)}</b><div class="mono muted">${esc(e.package)}</div></td><td class="muted">${esc(e.reason || "")}</td></tr>`;
  }).join("");
  return `${pageHead("Emulator settings", "Each emulator's own configuration, checked against the setup guides. Only the checked settings are read; passwords and tokens in the same files never leave the Thor.")}
    ${cards || `<div class="callout">${icon("info")}<div>None of your installed emulators can be audited yet. RetroArch, Dolphin and ARMSX2 are supported today.</div></div>`}
    ${others ? `<h3 class="cat-title">Not audited</h3><div class="tbl-wrap"><table class="tbl"><tbody>${others}</tbody></table></div>` : ""}`;
}

// ------------------------------------------------------------------ fixes
function confirmDialog({ title, body, confirm = "Apply", danger = false, collect = null }) {
  return new Promise((resolve) => {
    const close = (v) => { root.innerHTML = ""; document.removeEventListener("keydown", onKey); resolve(v); };
    const onKey = (e) => { if (e.key === "Escape") close(false); };
    const root = $("#modalRoot");
    root.innerHTML = `<div class="backdrop" data-close><div class="modal sm" role="dialog" aria-modal="true" aria-labelledby="cTitle">
      <div class="modal-head"><h2 id="cTitle">${esc(title)}</h2></div>
      <div class="modal-body">${body}</div>
      <div class="modal-foot"><span class="spacer"></span><button class="btn" data-no>Cancel</button>
      <button class="btn ${danger ? "danger" : "primary"}" data-yes>${esc(confirm)}</button></div></div></div>`;
    root.querySelector("[data-no]").onclick = () => close(false);
    root.querySelector("[data-yes]").onclick = () => close(collect ? collect(root) : true);
    root.querySelector("[data-close]").onclick = (e) => { if (e.target.hasAttribute("data-close")) close(false); };
    document.addEventListener("keydown", onKey);
    root.querySelector("[data-yes]").focus();
  });
}

async function applyFix(fixId, findingId) {
  const label = S.result.analysis.fixes[fixId];
  const dev = S.serial === DEMO ? "the demo console" : "your Thor";
  const ok = await confirmDialog({
    title: label,
    body: `<p>This changes a standard Android setting on ${dev} through adb. The previous value is remembered so you can undo it.</p>`,
  });
  if (!ok) return;
  try {
    S.result = await api("/api/fix", { serial: S.serial, fix_id: fixId });
    S.undo = new Set(S.result.undo_available || []);
    S.open.add(findingId);
    render();
    toast(`${label} – done`, { action: { label: "Undo", run: () => undoFix(fixId) } });
  } catch (e) { toast(e.message, { error: true }); }
}

async function undoFix(fixId) {
  try {
    S.result = await api("/api/undo", { serial: S.serial, fix_id: fixId });
    S.undo = new Set(S.result.undo_available || []);
    render(); toast("Change reverted");
  } catch (e) { toast(e.message, { error: true }); }
}

// ------------------------------------------------------------------ navigation
function go(view, push = true) {
  S.view = NAV.some((n) => n.id === view) ? view : "overview";
  if (push && location.hash !== "#" + S.view) history.pushState(null, "", "#" + S.view);
  renderNav(); render();
  $("#view").focus({ preventScroll: true });
  window.scrollTo(0, 0);
}

function renderNav() {
  const counts = S.result ? S.result.analysis.score.counts : null;
  $("#nav").innerHTML = NAV.map((n) => {
    if (n.sep) return "<hr>";
    let extra = "";
    if (n.id === "recommendations" && counts && counts.warn + counts.fail) {
      extra = `<span class="badge ${counts.fail ? "fail" : "warn"} count">${counts.warn + counts.fail}</span>`;
    }
    return `<button data-go="${n.id}"${S.view === n.id ? ' aria-current="page"' : ""}>${icon(n.icon)}${n.label}${extra}</button>`;
  }).join("");
}

// ------------------------------------------------------------------ rendering
function render() {
  const v = $("#view");
  if (S.view === "connection") { v.innerHTML = viewConnection(); return; }
  if (S.scanning && !S.result) { v.innerHTML = viewScanning(); return; }
  if (!S.result) { v.innerHTML = viewEmpty(); return; }
  const views = { overview: viewOverview, recommendations: viewRecommendations, device: viewDevice,
    apps: viewApps, emulators: viewEmulators, library: viewLibrary, storage: viewStorage, backups: viewBackups,
    advanced: viewAdvanced };
  v.innerHTML = (S.scanning ? scanningBanner() : "") + demoBanner() + views[S.view]();
}

// Refresh only the live parts so forms the user is typing in are never wiped.
function renderLive() {
  if (S.view === "connection") {
    const parts = { adbBox: adbCard, devicesBox: devicesTable, mdnsBox: mdnsList };
    for (const [id, fn] of Object.entries(parts)) { const el = document.getElementById(id); if (el) el.innerHTML = fn(); }
  } else if (!S.result && !S.scanning) {
    render();
  }
}

function pageHead(title, sub, actions = "") {
  return `<div class="page-head"><div class="grow"><h1>${title}</h1>${sub ? `<p>${sub}</p>` : ""}</div>${actions}</div>`;
}

function demoBanner() {
  if (!S.result || !S.result.demo) return "";
  return `<div class="callout info" style="margin-bottom:16px">${icon("sparkle")}<div><b>You're exploring sample data.</b>
    Every value comes from a synthetic Thor Pro so you can try the app. <a href="#connection" data-go="connection">Connect your real console</a> when ready.
    <button class="btn sm ghost" data-action="demo-reset">Reset demo</button></div></div>`;
}

function scanningBanner() {
  return `<div class="callout" style="margin-bottom:16px"><span class="spinner"></span><div>${esc(SCAN_STEPS[S.scanStep])}…</div></div>`;
}

const DUAL_SCREEN_ART = `<svg class="illus" viewBox="0 0 220 170" aria-hidden="true">
  <rect x="40" y="6" width="140" height="78" rx="12" fill="var(--bg-subtle)" stroke="var(--border)" stroke-width="2"/>
  <rect x="52" y="16" width="116" height="58" rx="4" fill="var(--accent-subtle)"/>
  <path d="M96 45l10-10 10 10" stroke="var(--accent)" stroke-width="3" fill="none" stroke-linecap="round"/>
  <rect x="40" y="88" width="140" height="78" rx="12" fill="var(--bg-subtle)" stroke="var(--border)" stroke-width="2"/>
  <rect x="80" y="96" width="60" height="50" rx="4" fill="var(--neutral-subtle)"/>
  <circle cx="60" cy="112" r="9" fill="var(--border)"/><circle cx="60" cy="140" r="7" fill="var(--border)"/>
  <circle cx="160" cy="104" r="4" fill="var(--accent)"/><circle cx="168" cy="112" r="4" fill="var(--border)"/>
  <circle cx="152" cy="112" r="4" fill="var(--border)"/><circle cx="160" cy="120" r="4" fill="var(--border)"/>
  <circle cx="160" cy="142" r="7" fill="var(--border)"/><rect x="100" y="152" width="20" height="5" rx="2.5" fill="var(--border)"/></svg>`;

function viewEmpty() {
  const hasAdb = S.status && S.status.adb;
  const ready = S.devices.find((d) => d.state === "device");
  let primary;
  if (ready) primary = `<button class="btn primary lg" data-action="scan" data-serial="${esc(ready.serial)}">${icon("scan")} Scan ${esc(ready.model || ready.serial)}</button>`;
  else primary = `<button class="btn primary lg" data-go="connection">${icon("plug")} Connect my Thor</button>`;
  return `<div class="empty">${DUAL_SCREEN_ART}
    <h2>${ready ? "Your Thor is connected" : "Let's look at your Thor"}</h2>
    <p>Thor Analyzer reads your console's firmware, specs, apps and game library over adb, then compares everything with
    what the community's best AYN Thor guides recommend.${hasAdb ? "" : " First step: get adb (one click on the Connection page)."}</p>
    <div class="row" style="justify-content:center">${primary}
      <button class="btn lg" data-action="scan" data-serial="demo">${icon("sparkle")} Explore with demo data</button></div>
    <p class="small" style="margin-top:20px"><a href="#" data-action="tutorial">${icon("help")} Show the tutorial again</a></p></div>`;
}

function viewScanning() {
  return `<div class="empty">${DUAL_SCREEN_ART}<h2>Scanning ${S.serial === DEMO ? "demo console" : "your Thor"}…</h2>
    <p>This usually takes 5–15 seconds (longer over Wi-Fi or with a big game library).</p>
    <ul class="scan-steps">${SCAN_STEPS.map((s, i) => `<li class="${i < S.scanStep ? "done" : i === S.scanStep ? "active" : ""}">
      ${i < S.scanStep ? icon("check") : i === S.scanStep ? '<span class="spinner"></span>' : '<span style="width:16px"></span>'} ${s}</li>`).join("")}</ul></div>`;
}

// ---------------- overview
function scoreRing(value, grade) {
  const r = 70, c = 2 * Math.PI * r;
  const off = c * (1 - clamp(value || 0, 0, 100) / 100);
  return `<div class="score" role="img" aria-label="Optimisation score ${value} out of 100">
    <svg viewBox="0 0 168 168"><circle class="track" cx="84" cy="84" r="${r}"/>
    <circle class="value" cx="84" cy="84" r="${r}" stroke-dasharray="${c.toFixed(1)}" stroke-dashoffset="${off.toFixed(1)}"/></svg>
    <div class="label"><b>${value ?? "–"}</b><span>${esc(grade || "")}</span></div></div>`;
}

function tile(iconName, label, value, sub = "", badge = "") {
  return `<div class="card tile"><div class="label">${icon(iconName)}${label}</div>
    <div class="value">${value}</div><div class="sub">${sub} ${badge}</div></div>`;
}

function viewOverview() {
  const { snapshot: s, analysis: a } = S.result;
  const id = s.identity, hw = s.hardware, sc = a.score, c = sc.counts;
  const fwFinding = a.findings.find((f) => f.id === "firmware_version");
  const fwBadge = fwFinding ? `<span class="badge ${fwFinding.status}">${fwFinding.status === "pass" ? "Up to date" : fwFinding.status === "warn" ? "Update available" : "Check"}</span>` : "";
  const data = s.storage.data;
  const emus = s.apps.filter((p) => (a.app_catalog[p.package] || {}).cat === "emulator").length;
  const games = Object.values(s.library.systems).reduce((n, x) => n + (x.games || 0), 0);
  const todo = a.findings.filter((f) => f.status === "fail" || f.status === "warn");
  const summary = todo.length
    ? `${plural(c.fail, "problem")} and ${plural(c.warn, "improvement")} found. Fix the top items below to get closer to the community-recommended setup.`
    : "Your Thor matches the community-recommended setup. Nice!";
  const catBars = a.categories.map((cat) => {
    const items = a.findings.filter((f) => f.category === cat.id && ["pass", "warn", "fail"].includes(f.status));
    if (!items.length) return "";
    const ok = items.filter((f) => f.status === "pass").length;
    const p = pct(ok, items.length);
    return `<button class="btn ghost" style="display:block;height:auto;width:100%;padding:8px;text-align:left" data-action="cat" data-cat="${cat.id}">
      <div class="row" style="justify-content:space-between"><span>${esc(cat.label)}</span><span class="muted small">${ok}/${items.length}</span></div>
      <div class="bar ${p >= 80 ? "success" : p >= 50 ? "warn" : "fail"}" style="margin-top:6px"><span style="width:${p}%"></span></div></button>`;
  }).join("");
  return `${pageHead(esc(displayName(id)) + (hw.variant ? ` <span class="badge accent">${esc(hw.variant)}</span>` : ""),
    `Scanned ${new Date(a.generated_at * 1000).toLocaleString()}`,
    `<a class="btn" href="/api/report.md?serial=${encodeURIComponent(S.serial)}">${icon("download")} Export report</a>`)}
    <div class="card hero">${scoreRing(sc.value, sc.grade)}
      <div><h2>Optimisation score</h2><p class="muted" style="margin-top:6px">${summary}</p>
        <div class="stat-row">
          <div class="stat"><b style="color:var(--success)">${c.pass}</b><span>Passed</span></div>
          <div class="stat"><b style="color:var(--attention)">${c.warn}</b><span>To improve</span></div>
          <div class="stat"><b style="color:var(--danger)">${c.fail}</b><span>Problems</span></div>
          <div class="stat"><b style="color:var(--info)">${c.info + c.unknown}</b><span>Notes</span></div></div>
        <div class="row" style="margin-top:16px"><button class="btn primary" data-go="recommendations">See recommendations ${icon("arrow")}</button></div></div></div>
    <div class="grid tiles" style="margin-top:16px">
      ${tile("shield", "Firmware", id.firmware_version ? "v" + esc(id.firmware_version) : "Unknown", `Android ${esc(id.android)}`, fwBadge)}
      ${tile("cpu", "Chip", esc(hw.soc_name), `${hw.ram_gb || "?"} GB RAM`)}
      ${tile("disk", "Storage", data ? gb(data.avail_kb) + " free" : "—", data ? `of ${gb(data.total_kb)}${s.storage.sd_card ? " · microSD ✓" : ""}` : "")}
      ${tile("battery", "Battery", s.battery.level != null ? s.battery.level + "%" : "—", [s.battery.health, s.battery.temperature_c != null ? s.battery.temperature_c.toFixed(1) + " °C" : ""].filter(Boolean).join(" · "))}
      ${tile("grid", "Emulators", emus, `${plural(s.apps.length, "user app")}`,
        S.updates && S.updates.summary.update + S.updates.summary.maybe ? `<span class="badge warn">${plural(S.updates.summary.update + S.updates.summary.maybe, "update")}</span>` : "")}
      ${tile("gamepad", "Games", games, `${plural(Object.keys(s.library.systems).filter((k) => k !== "bios").length, "system")}`)}
    </div>
    <div class="grid c2" style="margin-top:16px;align-items:start">
      <div><div class="card-head"><h3>Top actions</h3><a href="#recommendations" data-go="recommendations" class="small">View all</a></div>
        ${todo.length ? todo.slice(0, 5).map(findingCard).join("") : `<div class="callout success">${icon("check")}<div>Nothing to fix. 🎉</div></div>`}</div>
      <div><div class="card-head"><h3>By area</h3></div><div class="card" style="padding:8px">${catBars}</div></div>
    </div>`;
}

function displayName(id) {
  const man = id.manufacturer || "", model = id.model || "";
  return (model.toLowerCase().startsWith(man.toLowerCase()) ? model : `${man} ${model}`).trim() || "Unknown device";
}

// ---------------- findings
function findingCard(f) {
  const a = S.result.analysis;
  const src = f.source && a.sources[f.source];
  const open = S.open.has(f.id);
  const sev = ["warn", "fail"].includes(f.status) ? `<span class="badge outline">${f.severity}</span>` : "";
  const inferred = f.inferred ? `<span class="badge outline" title="Read from an AYN vendor setting whose meaning was documented for the Odin 2 (OdinTools). Very likely identical on the Thor, but not verified.">inferred</span>` : "";
  const fixBtn = f.fix && f.status !== "pass" ? `<button class="btn sm primary" data-action="fix" data-fix="${esc(f.fix)}" data-fid="${esc(f.id)}">${icon("wand")} ${esc(a.fixes[f.fix])}</button>` : "";
  const undoBtn = f.fix && S.undo.has(f.fix) ? `<button class="btn sm" data-action="undo" data-fix="${esc(f.fix)}">${icon("undo")} Undo</button>` : "";
  return `<div class="finding${open ? " open" : ""}" data-fid="${esc(f.id)}">
    <button class="f-head" data-action="toggle" aria-expanded="${open}">
      <span class="status-ico ${f.status}" title="${STATUS_LABEL[f.status]}">${icon(STATUS_ICON[f.status])}</span>
      <span style="min-width:0"><span class="f-title">${esc(f.title)}</span> ${sev} ${inferred}
        ${f.current != null ? `<div class="f-cur">${esc(f.current)}</div>` : ""}</span>
      <span class="chev">${icon("chevron")}</span></button>
    <div class="f-body">
      ${f.current != null || f.recommended ? `<div class="compare"><div><small>Current</small>${esc(f.current ?? "—")}</div><div><small>Recommended</small>${esc(f.recommended ?? "—")}</div></div>` : ""}
      ${f.why ? `<p>${esc(f.why)}</p>` : ""}
      ${f.how.length ? `<b class="small">How to</b><ol class="how">${f.how.map((h) => `<li>${esc(h)}</li>`).join("")}</ol>` : ""}
      ${f.details && f.details.length ? `<b class="small">Details</b><ul class="details">${f.details.map((d) => `<li>${esc(d)}</li>`).join("")}</ul>` : ""}
      <div class="row" style="margin-top:8px">${fixBtn}${undoBtn}<span style="flex:1"></span>
        ${src ? `<a class="small" href="${esc(src.url)}" target="_blank" rel="noopener noreferrer">${icon("ext")} ${esc(src.label)}</a>` : ""}</div>
    </div></div>`;
}

function viewRecommendations() {
  const a = S.result.analysis;
  const FILTERS = { todo: ["fail", "warn"], info: ["info", "unknown"], pass: ["pass"], all: ["fail", "warn", "info", "unknown", "pass"] };
  const count = (k) => a.findings.filter((f) => FILTERS[k].includes(f.status) && (S.cat === "all" || f.category === S.cat)).length;
  const chips = [["todo", "To fix"], ["info", "Notes"], ["pass", "Passed"], ["all", "All"]].map(([k, l]) =>
    `<button class="chip" data-action="filter" data-filter="${k}" aria-pressed="${S.filter === k}">${l} · ${count(k)}</button>`).join("");
  const cats = [["all", "All areas"], ...a.categories.map((c) => [c.id, c.label])].map(([k, l]) =>
    `<button class="chip" data-action="cat" data-cat="${k}" aria-pressed="${S.cat === k}">${esc(l)}</button>`).join("");
  let body = "";
  for (const cat of a.categories) {
    if (S.cat !== "all" && S.cat !== cat.id) continue;
    const items = a.findings.filter((f) => f.category === cat.id && FILTERS[S.filter].includes(f.status));
    if (!items.length) continue;
    body += `<h3 class="cat-title">${esc(cat.label)} <span class="badge">${items.length}</span></h3>${items.map(findingCard).join("")}`;
  }
  if (!body) body = `<div class="callout success">${icon("check")}<div>Nothing here – ${S.filter === "todo" ? "everything in this area matches the recommendations." : "try another filter."}</div></div>`;
  return `${pageHead("Recommendations", "Each check compares your console with what the main AYN Thor guides recommend. Click a row for the why, the how and the source.")}
    <div class="stack"><div class="chips">${chips}</div><div class="chips">${cats}</div><div>${body}</div></div>`;
}

// ---------------- device
function kv(rows) {
  return `<dl class="kv">${rows.filter((r) => r && r[1] !== undefined && r[1] !== null && r[1] !== "").map(([k, v, raw]) =>
    `<dt>${esc(k)}</dt><dd>${raw ? v : esc(v)}</dd>`).join("")}</dl>`;
}

function viewDevice() {
  const { snapshot: s, analysis: a } = S.result;
  const id = s.identity, hw = s.hardware, b = s.battery, t = s.thermal;
  const up = s.uptime_s ? `${Math.floor(s.uptime_s / 86400)}d ${Math.floor((s.uptime_s % 86400) / 3600)}h` : null;
  const cpuRows = (hw.cpu || []).map((c) => `<tr><td>${esc(c.policy)}</td><td class="mono">${esc(c.cpus)}</td><td>${esc(c.governor)}</td>
    <td>${c.cap_mhz == null ? `<span class="muted" title="scaling_max_freq is root-only on this firmware">restricted</span> / ${c.max_mhz ?? "?"} MHz`
      : `${c.cap_mhz} / ${c.max_mhz ?? "?"} MHz <div class="bar ${c.cap_mhz < c.max_mhz ? "warn" : "success"}" style="margin-top:4px;width:120px"><span style="width:${pct(c.cap_mhz, c.max_mhz)}%"></span></div>`}</td></tr>`).join("");
  const ROLE = { top: 'Top screen · 6" AMOLED', bottom: 'Bottom screen · 3.92" OLED' };
  const peak = Math.round(parseFloat(s.settings.system.peak_refresh_rate));
  const displays = (s.displays || []).map((d) => `<div class="card subtle tile"><div class="label">${icon("monitor")}${esc(ROLE[d.role] || d.name)}</div>
    <div class="value">${d.width && d.height ? `${Math.max(d.width, d.height)}×${Math.min(d.width, d.height)}` : "?"}</div>
    <div class="sub">${d.supported_fps.length ? "Supports " + d.supported_fps.join(" / ") + " Hz" : ""}${peak ? ` · capped at ${peak} Hz` : ""}${d.fps ? ` · ${d.fps} Hz at scan time${d.state === "OFF" ? " (screen off)" : ""}` : ""}${d.density ? ` · ${d.density} dpi` : ""}</div></div>`).join("");
  const storageBars = [["Internal", s.storage.data], ...s.storage.external.map((e) => ["microSD " + e.uuid, e])].filter((x) => x[1]).map(([n, d]) => {
    const p = pct(d.used_kb, d.total_kb);
    return `<div style="margin-bottom:12px"><div class="row" style="justify-content:space-between"><span>${esc(n)}</span>
      <span class="muted small">${gb(d.avail_kb)} free of ${gb(d.total_kb)}</span></div>
      <div class="bar ${p > 90 ? "fail" : p > 80 ? "warn" : ""}" style="margin-top:6px"><span style="width:${p}%"></span></div></div>`;
  }).join("");
  const temps = (t.temps || []).map((x) => `<tr><td>${esc(x.name)}</td><td>${esc(x.type)}</td><td>${x.value} °C</td></tr>`).join("");
  return `${pageHead("Device", "Hardware, firmware and live health readings.")}
    ${aynControlsCard()}
    <div class="grid c2" style="align-items:start;margin-top:16px">
      <div class="card"><div class="card-head">${icon("shield")}<h3>System</h3></div>${kv([
        ["Model", displayName(id)], ["Variant", hw.variant ? `Thor ${hw.variant}` : "Unknown"],
        ["Firmware", id.firmware_version ? `v${id.firmware_version}${id.firmware_date ? ` (built ${id.firmware_date})` : ""}` : "Not detected"],
        ["Latest known", `v${a.latest_firmware.version} (${a.latest_firmware.date})`],
        ["Android", `${id.android} (API ${id.sdk})`], ["Security patch", id.security_patch], ["Build", id.display_id],
        ["Build type", id.build_type], ["Kernel", id.kernel], ["Uptime", up],
        ["Fingerprint", `<span class="mono">${esc(id.fingerprint)}</span>`, true]])}</div>
      <div class="card"><div class="card-head">${icon("cpu")}<h3>Chip & memory</h3></div>${kv([
        ["SoC", `${hw.soc_name} (${hw.soc_raw || hw.soc_model || "?"})`], ["Platform", hw.platform],
        ["GPU", hw.gpu.renderer], ["GPU driver", hw.gpu.driver ? `Qualcomm V@${hw.gpu.driver}` : ""], ["OpenGL", hw.gpu.gl_version],
        ["RAM", hw.ram_kb ? `${hw.ram_gb} GB (${(hw.ram_kb / 1024 / 1024).toFixed(1)} GiB usable)` : ""]])}
        ${cpuRows ? `<div class="tbl-wrap" style="margin-top:12px"><table class="tbl"><thead><tr><th>Cluster</th><th>CPUs</th><th>Governor</th><th>Cap / max</th></tr></thead><tbody>${cpuRows}</tbody></table></div>` : ""}</div>
    </div>
    <h3 class="cat-title" style="margin-top:24px">Screens</h3>
    <div class="grid c2">${displays || '<p class="muted">No display info.</p>'}</div>
    <div class="grid c2" style="margin-top:16px;align-items:start">
      <div class="card"><div class="card-head">${icon("battery")}<h3>Battery</h3></div>
        ${b.level != null ? `<div class="bar ${b.level < 20 ? "fail" : "success"}" style="height:12px;margin-bottom:12px"><span style="width:${b.level}%"></span></div>` : ""}
        ${kv([["Level", b.level != null ? b.level + "%" : null], ["Status", b.status], ["Health", b.health],
          ["Capacity", b.soh_pct ? b.soh_pct + "% of design" : (b.wear_tracked === false ? "Not reported by the battery gauge" : null)], ["Cycles", b.cycle_count],
          ["Temperature", b.temperature_c != null ? b.temperature_c.toFixed(1) + " °C" : null],
          ["Voltage", b.voltage_mv ? (b.voltage_mv / 1000).toFixed(2) + " V" : null], ["Plugged", b.plugged.join(", ") || "No"]])}</div>
      <div class="card"><div class="card-head">${icon("disk")}<h3>Storage</h3></div>${storageBars || '<p class="muted">No storage info.</p>'}</div>
    </div>
    <div class="card" style="margin-top:16px"><div class="card-head">${icon("thermo")}<h3>Thermals</h3>
      ${t.status_label ? `<span class="badge ${t.status ? "warn" : "pass"}">Throttling: ${esc(t.status_label)}</span>` : ""}</div>
      ${t.source && temps ? `<p class="small muted">Source: ${esc(t.source)}</p>` : ""}
      ${temps ? `<div class="tbl-wrap"><table class="tbl"><thead><tr><th>Sensor</th><th>Type</th><th>Value</th></tr></thead><tbody>${temps}</tbody></table></div>` : '<p class="muted">No thermal data exposed.</p>'}</div>`;
}

// ---------------- apps
const INSTALLERS = {
  "com.android.vending": "Play Store", "dev.imranr.obtainium": "Obtainium", "dev.imranr.obtainium.fdroid": "Obtainium",
  "com.google.android.packageinstaller": "APK (sideloaded)", "com.android.packageinstaller": "APK (sideloaded)",
  "org.fdroid.fdroid": "F-Droid", "com.aurora.store": "Aurora Store",
};
const COV_LABEL = { optimal: "Best-in-class", ok: "Works", outdated: "Outdated", missing: "Not installed" };

function viewApps() {
  const { snapshot: s, analysis: a } = S.result;
  const cov = a.coverage.map((r) => {
    const installed = r.installed.map((x) => `<span class="badge ${x.tier === "recommended" ? "pass" : x.tier === "outdated" ? "fail" : "warn"}">${esc(x.name)}</span>`).join("");
    const rec = r.state !== "optimal" && r.recommended.length ? `<div class="small muted">Recommended: ${r.recommended.map((x) => esc(x.name)).join(", ")}</div>` : "";
    const st = r.state === "missing" && r.games ? "missing-games" : r.state;
    return `<div class="cov ${r.state}${r.games ? " has-games" : ""}"><div class="row" style="justify-content:space-between">
      <b>${esc(r.name)}</b><span class="badge ${st}">${COV_LABEL[r.state]}</span></div>
      <div class="apps">${installed || '<span class="small muted">—</span>'}</div>${rec}
      <div class="small muted">${r.games ? plural(r.games, "game") + " in library" : "No games in library"}</div></div>`;
  }).join("");
  const q = S.appsQuery.toLowerCase();
  const rows = s.apps.filter((p) => {
    const meta = a.app_catalog[p.package];
    return !q || p.package.toLowerCase().includes(q) || (meta && meta.name.toLowerCase().includes(q));
  }).map((p) => {
    const meta = a.app_catalog[p.package];
    const tier = meta ? `<span class="badge ${meta.tier === "recommended" ? "pass" : meta.tier === "outdated" ? "fail" : meta.tier === "fallback" ? "warn" : "info"}">${esc(meta.tier)}</span>` : "";
    return `<tr><td><b>${esc(meta ? meta.name : p.package)}</b><div class="mono muted">${esc(p.package)}</div></td>
      <td>${meta ? esc({ emulator: "Emulator", frontend: "Frontend", utility: "Utility", files: "Files", streaming: "Streaming" }[meta.cat]) : '<span class="muted">Other</span>'} ${tier}</td>
      <td>${esc(p.version_name || "—")}</td><td>${esc(INSTALLERS[p.installer] || p.installer || "adb / unknown")}</td>
      <td>${esc((p.last_update || "").slice(0, 10))}</td></tr>`;
  }).join("");
  return `${pageHead("Apps & emulators", `${plural(s.apps.length, "user-installed app")} · ${s.system_package_count ?? "?"} system packages · ${s.disabled_packages.length} disabled.`)}
    ${updatesCard()}
    <h3 class="cat-title">Emulator coverage</h3>
    <p class="muted">For each system: what you have, and what the community recommends on the Thor. Red means games are waiting with no emulator to run them.</p>
    <div class="grid c3">${cov}</div>
    <div class="row" style="margin:24px 0 8px"><h3 style="flex:1">Installed apps</h3>
      <label class="row" style="gap:6px">${icon("search")}<input class="input" data-input="apps" placeholder="Filter apps…" value="${esc(S.appsQuery)}" aria-label="Filter apps"></label></div>
    <div class="tbl-wrap"><table class="tbl"><thead><tr><th>App</th><th>Type</th><th>Version</th><th>Installed via</th><th>Updated</th></tr></thead>
      <tbody>${rows || '<tr><td colspan="5" class="muted">No match.</td></tr>'}</tbody></table></div>`;
}

// ---------------- library
function viewLibrary() {
  const { snapshot: s, analysis: a } = S.result;
  const lib = s.library;
  if (!lib.roots.length) {
    return `${pageHead("Game library", "")}<div class="empty"><h2>No ROMs folder found</h2>
      <p>We looked for a <code>ROMs</code> folder at the root of internal storage and every microSD card.
      The community standard is the ES-DE layout (<code>roms/nds</code>, <code>roms/n3ds</code>, <code>roms/ps2</code>…).</p>
      <a class="btn primary" href="https://github.com/retrogamecorps/ES-DE-Directories" target="_blank" rel="noopener noreferrer">${icon("ext")} Get the ES-DE folder template</a></div>`;
  }
  const cov = Object.fromEntries(a.coverage.map((r) => [r.system, r]));
  const totalFiles = lib.roots.reduce((n, r) => n + r.files, 0), totalBytes = lib.roots.reduce((n, r) => n + r.bytes, 0);
  const rows = Object.entries(lib.systems).map(([folder, info]) => {
    const sysid = a.folder_systems[folder];
    const r = sysid && cov[sysid];
    const em = folder === "bios" ? '<span class="muted">—</span>'
      : r ? `<span class="badge ${r.state === "missing" ? "fail" : r.state === "optimal" ? "pass" : "warn"}">${r.installed.length ? esc(r.installed.map((x) => x.name).join(", ")) : "No emulator"}</span>`
      : '<span class="muted small">Unknown folder</span>';
    const exts = Object.entries(info.exts).map(([e, n]) => `<span class="badge outline">.${esc(e)} × ${n}</span>`).join(" ");
    return `<tr><td><b class="mono">${esc(folder)}</b></td><td>${folder === "bios" ? plural(info.files, "file") : info.games}</td><td>${bytes(info.bytes)}</td><td>${exts}</td><td>${em}</td></tr>`;
  }).join("");
  const libFindings = a.findings.filter((f) => f.category === "library" && f.status !== "pass");
  return `${pageHead("Game library", `${plural(totalFiles, "file")} · ${bytes(totalBytes)} · in ${lib.roots.map((r) => `<code>${esc(r.path)}</code>`).join(", ")}`)}
    ${libFindings.length ? `<div style="margin-bottom:16px">${libFindings.map(findingCard).join("")}</div>` : ""}
    <div class="tbl-wrap"><table class="tbl"><thead><tr><th>Folder</th><th>Games</th><th>Size</th><th>Formats</th><th>Emulator</th></tr></thead>
    <tbody>${rows}</tbody></table></div>
    <p class="small muted" style="margin-top:8px">File names never leave your computer. The scan reads folder listings only (6 levels deep).</p>`;
}

// ---------------- storage (B-12)
function viewStorage() {
  const { snapshot: s, analysis: a } = S.result;
  const st = a.storage || {};
  const d = s.storage.data || {};
  const head = pageHead("Storage", d.total_kb ? `${bytes(d.avail_kb * 1024)} free of ${bytes(d.total_kb * 1024)} internal storage` : "");
  if (!st.available) {
    return `${head}<div class="callout">${icon("info")}<div>Scan again to measure folders (needs Thor Analyzer 0.1 with the storage analyser).</div></div>`;
  }
  const findings = a.findings.filter((f) => f.id.startsWith("storage_") && f.status !== "pass");
  const max = Math.max(1, ...st.top.map((r) => r.bytes));
  const top = st.top.filter((r) => r.bytes >= 1048576).map((r) => `<tr><td class="mono">${esc(r.path)}</td>
    <td style="width:40%"><div class="bar"><span style="width:${pct(r.bytes, max)}%"></span></div></td><td style="text-align:right">${bytes(r.bytes)}</td></tr>`).join("");
  const apps = st.apps.filter((r) => r.bytes >= 1048576).map((r) => `<tr><td><b>${esc(r.name || r.package)}</b><div class="mono muted">${esc(r.package)}</div></td>
    <td>${r.installed ? "" : '<span class="badge warn">not installed</span>'}</td>
    <td style="text-align:right">${r.data ? bytes(r.data) : "—"}</td><td style="text-align:right">${r.media ? bytes(r.media) : "—"}</td>
    <td style="text-align:right">${r.obb ? bytes(r.obb) : "—"}</td><td style="text-align:right">${r.cache ? bytes(r.cache) : "—"}</td></tr>`).join("");
  const KIND = { installer: ["warn", "Installer"], extracted: ["warn", "Already extracted"], archive: ["outline", "Archive"], other: ["outline", "File"] };
  const dl = st.downloads.map((r) => `<tr><td class="mono">${esc(r.name)}</td><td><span class="badge ${KIND[r.kind][0]}">${KIND[r.kind][1]}</span></td>
    <td>${r.mtime ? new Date(r.mtime * 1000).toISOString().slice(0, 10) : ""}</td><td style="text-align:right">${bytes(r.bytes)}</td></tr>`).join("");
  const comp = st.compress.map((c) => `<tr><td class="mono">${esc(c.system)}</td><td>${bytes(c.bytes)}</td><td class="mono">${esc(c.target)}</td>
    <td>≈ ${bytes(c.save_low)} – ${bytes(c.save_high)}</td></tr>`).join("");
  const table = (title, sub, cols, rows) => rows ? `<h3 class="cat-title">${title}</h3>${sub ? `<p class="muted small">${sub}</p>` : ""}
    <div class="tbl-wrap" style="margin-bottom:16px"><table class="tbl"><thead><tr>${cols.map((c) => `<th>${c}</th>`).join("")}</tr></thead><tbody>${rows}</tbody></table></div>` : "";
  return `${head}
    ${findings.length ? `<div style="margin-bottom:16px">${findings.map(findingCard).join("")}</div>` : ""}
    <div class="callout" style="margin-bottom:16px">${icon("shield")}<div>Read-only: nothing on this page deletes files. Clean up with a file manager or Settings → Apps.</div></div>
    ${table("Biggest folders", "Top level of internal storage and microSD cards.", ["Folder", "", "Size"], top)}
    ${table("App folders", "Android/data, media and obb per app. Caches rebuild themselves.", ["App", "", "Data", "Media", "OBB", "Cache"], apps)}
    ${table("Download folder", "", ["File", "Type", "Date", "Size"], dl)}
    ${table("Compression estimate", "Rough estimate: lossless formats the recommended emulators read. Actual savings vary per game.", ["Folder", "Now", "Convert to", "Saves"], comp)}`;
}

// ---------------- backups (B-09)
async function loadBackups() {
  if (S.backupsLoading) return;
  S.backupsLoading = true;
  try { S.backups = await api("/api/backup/list"); } catch (e) { toast(e.message, { error: true }); S.backups = { error: e.message, backups: [] }; }
  S.backupsLoading = false;
  if (S.view === "backups") render();
}

async function backupAction(kind) {
  if (S.backupBusy) return;
  S.backupBusy = kind; render();
  try {
    if (kind === "plan") {
      S.backupPlan = await api("/api/backup/plan", { serial: S.serial });
    } else {
      const r = await api("/api/backup/run", { serial: S.serial });
      toast(`Backup saved: ${plural(r.files, "file")}, ${bytes(r.archive_bytes)}`);
      S.backupPlan = { sources: r.sources, bytes: r.bytes, running: r.running_during_backup || [] };
      S.backups = null;
    }
  } catch (e) { toast(e.message, { error: true }); }
  S.backupBusy = null; render();
}

async function restoreBackup(file) {
  const bk = (S.backups.backups || []).find((b) => b.file === file);
  if (!bk) return;
  const items = bk.sources.map((s) => `<label class="row" style="gap:8px;margin:6px 0"><input type="checkbox" value="${esc(s.id)}" checked>
    <span>${esc(s.label)} <span class="muted small">${bytes(s.bytes)}</span></span></label>`).join("");
  const sources = await confirmDialog({
    title: `Restore saves from ${bk.created.replace("T", " ").slice(0, 16)}?`, confirm: "Restore", danger: true,
    body: `<p>The selected saves are written back to the console, replacing the current version of each file. Saves created after
      this backup are kept.</p><p><b>Close the emulators first.</b> A safety backup of the current saves is taken before anything is written.</p>${items}`,
    collect: (root) => [...root.querySelectorAll("input[type=checkbox]:checked")].map((x) => x.value),
  });
  if (!sources) return;
  if (!sources.length) { toast("Nothing selected"); return; }
  S.backupBusy = "restore"; render();
  try {
    const r = await api("/api/backup/restore", { serial: S.serial, file, sources });
    const extra = r.failed.length ? ` · ${r.failed.length} failed` : "";
    toast(`Restored ${plural(r.restored, "file")}${extra}. Safety copy: ${r.safety_backup}`, { error: !!r.failed.length });
    S.backups = null;
  } catch (e) { toast(e.message, { error: true }); }
  S.backupBusy = null; render();
}

function viewBackups() {
  const b = S.backups;
  if (!b) { loadBackups(); return `${pageHead("Backups", "")}<p class="muted"><span class="spinner"></span> Loading…</p>`; }
  const demo = S.result.demo, busy = S.backupBusy;
  const dest = `<div class="card" style="margin-bottom:16px"><div class="card-head">${icon("disk")}<h3>Backup folder</h3></div>
    <form data-form="backup-dir" class="row" style="gap:8px;align-items:flex-end">
      <label class="field" style="flex:1">Folder on this computer<input class="input mono" name="dir" value="${esc(b.dir || "")}" placeholder="${esc(b.default || "~/ThorBackups")}" required></label>
      <button class="btn" type="submit">Save</button></form>
    <p class="small muted" style="margin:8px 0 0">${b.free_bytes != null ? `${bytes(b.free_bytes)} free here. ` : ""}To back up to your NAS, open the share in your
      file manager (e.g. <code>smb://192.168.0.25/…</code>), then paste the folder path it mounts under <code>/run/user/1000/gvfs/</code>.</p></div>`;
  const plan = S.backupPlan;
  const planRows = plan ? plan.sources.map((s) => `<tr><td><b>${esc(s.label)}</b>${s.verified ? "" : ' <span class="badge outline" title="Path from the emulator\'s documentation, not yet seen on a Thor">unverified path</span>'}
    <div class="mono muted small">${s.paths.map((x) => esc(x.path)).slice(0, 4).join("<br>")}${s.paths.length > 4 ? `<br>… ${s.paths.length - 4} more` : ""}</div></td>
    <td style="text-align:right">${bytes(s.bytes)}</td></tr>`).join("") : "";
  const running = plan && plan.running.length ? `<div class="callout warn" style="margin:12px 0">${icon("alert")}<div>Running now: ${plan.running.map((p) => esc((S.result.analysis.app_catalog[p] || {}).name || p)).join(", ")}.
    Close it before backing up so the latest progress is on disk.</div></div>` : "";
  const now = demo ? `<div class="callout info">${icon("info")}<div>Backups need a real console. The demo has no saves to copy.</div></div>`
    : `<div class="card" style="margin-bottom:16px"><div class="card-head">${icon("archive")}<h3>Back up this console</h3>
        <button class="btn sm" data-action="backup-plan"${busy ? " disabled" : ""}>${busy === "plan" ? '<span class="spinner"></span>' : icon("search")} What will be saved?</button>
        <button class="btn sm primary" data-action="backup-run"${busy ? " disabled" : ""}>${busy === "run" ? '<span class="spinner"></span> Backing up…' : `${icon("download")} Back up now`}</button></div>
      <p class="muted small" style="margin:0">Copies every emulator's saves, memory cards and save states into one dated archive.
        Game files, BIOS and settings aren't included. Over Wi-Fi this takes about 30 seconds per 100 MB.</p>
      ${running}${plan ? `<div class="tbl-wrap" style="margin-top:12px"><table class="tbl"><tbody>${planRows || '<tr><td class="muted">No save folders found.</td></tr>'}</tbody>
        <tfoot><tr><td><b>Total</b></td><td style="text-align:right"><b>${bytes(plan.bytes)}</b></td></tr></tfoot></table></div>` : ""}</div>`;
  const rows = (b.backups || []).map((x) => `<tr><td><b>${esc(x.created.replace("T", " ").slice(0, 16))}</b>
      ${x.label === "before-restore" ? ' <span class="badge info" title="Taken automatically before a restore">safety copy</span>' : ""}
      <div class="mono muted small">${esc(x.file)}</div></td>
    <td class="small">${x.sources.map((s) => esc(s.label)).join("<br>")}</td>
    <td>${plural(x.files, "file")}</td><td style="text-align:right">${bytes(x.archive_bytes)}</td>
    <td style="text-align:right">${demo ? "" : `<button class="btn sm" data-action="backup-restore" data-file="${esc(x.file)}"${busy ? " disabled" : ""}>${icon("undo")} Restore…</button>`}</td></tr>`).join("");
  return `${pageHead("Backups", "Your saves, copied to this computer or your NAS. Nothing is sent anywhere else.")}
    ${dest}${now}
    <h3 class="cat-title">Saved backups</h3>
    ${rows ? `<div class="tbl-wrap"><table class="tbl"><thead><tr><th>Date</th><th>Contents</th><th>Files</th><th>Size</th><th></th></tr></thead><tbody>${rows}</tbody></table></div>`
      : `<p class="muted">No backups in <code>${esc(b.dir || "")}</code> yet.</p>`}`;
}

// ---------------- advanced
function viewAdvanced() {
  const { snapshot: s, analysis: a } = S.result;
  const tabs = [["vendor", "AYN settings"], ["props", "Properties"], ["system", "System"], ["secure", "Secure"], ["global", "Global"]];
  const q = S.advQuery.toLowerCase();
  let rows = "";
  if (S.advTab === "vendor") {
    rows = a.vendor_settings.filter((r) => !q || r.key.toLowerCase().includes(q)).map((r) =>
      `<tr><td><span class="mono">${esc(r.key)}</span>${r.known ? ` <span class="badge accent">decoded</span>` : ""}</td><td class="mono">${esc(r.ns)}</td>
        <td class="mono">${esc(r.value)}</td><td>${esc(r.decoded ? `${r.label}: ${r.decoded}` : r.label || "")}</td></tr>`).join("");
  } else {
    const table = S.advTab === "props" ? s.props : s.settings[S.advTab];
    rows = Object.entries(table).filter(([k, v]) => !q || k.toLowerCase().includes(q) || String(v).toLowerCase().includes(q))
      .slice(0, 1500).map(([k, v]) => `<tr><td class="mono">${esc(k)}</td><td class="mono" colspan="3">${esc(v)}</td></tr>`).join("");
  }
  return `${pageHead("Advanced", "Raw data from the scan, for power users and for mapping AYN's undocumented settings.",
    `<div class="row"><a class="btn" href="/api/report.md?serial=${encodeURIComponent(S.serial)}">${icon("file")} Markdown</a>
     <a class="btn" href="/api/report.json?serial=${encodeURIComponent(S.serial)}">${icon("download")} JSON</a></div>`)}
    <div class="callout info" style="margin-bottom:16px">${icon("info")}<div><b>About “AYN settings”.</b> AYN does not document its settings keys.
      Decoded keys use the meaning documented by OdinTools for the Odin 2; other rows only <i>look</i> vendor-specific.
      Change a setting on the Thor, rescan, and compare to map new ones.</div></div>
    <div class="row" style="margin-bottom:12px"><div class="seg" style="margin:0">${tabs.map(([k, l]) =>
      `<button data-action="advtab" data-tab="${k}" aria-pressed="${S.advTab === k}">${l}</button>`).join("")}</div>
      <span style="flex:1"></span><label class="row" style="gap:6px">${icon("search")}<input class="input" data-input="adv" placeholder="Search keys…" value="${esc(S.advQuery)}" aria-label="Search"></label></div>
    <div class="tbl-wrap"><table class="tbl"><thead><tr><th>Key</th><th>${S.advTab === "vendor" ? "Namespace" : "Value"}</th>${S.advTab === "vendor" ? "<th>Value</th><th>Meaning</th>" : "<th></th><th></th>"}</tr></thead>
    <tbody>${rows || '<tr><td colspan="4" class="muted">No match.</td></tr>'}</tbody></table></div>`;
}

// ---------------- connection
function adbCard() {
  const st = S.status && S.status.adb;
  if (st) {
    return `<div class="callout success">${icon("check")}<div><b>adb is ready</b> – ${esc(st.version || "")}<div class="small mono muted">${esc(st.path)}</div></div></div>`;
  }
  return `<div class="callout warn">${icon("alert")}<div><b>adb is not installed.</b> Thor Analyzer uses Google's official Android platform-tools to talk to the console.
    <div class="row" style="margin-top:10px"><button class="btn primary" data-action="install-adb">${icon("download")} Download platform-tools (≈ 7 MB)</button>
    <span class="small muted">Saved to <code>~/.local/share/thor-analyzer</code>, no root needed.</span></div></div></div>`;
}

function devicesTable() {
  if (!S.devices.length) {
    return `<p class="muted">No console detected yet. Plug in USB, or pair over Wi-Fi above. This list refreshes automatically.</p>`;
  }
  const STATE = { device: ["pass", "Ready"], unauthorized: ["warn", "Waiting for approval on the Thor"], offline: ["fail", "Offline"], "no permissions": ["fail", "No USB permission"] };
  return `<div class="tbl-wrap"><table class="tbl"><thead><tr><th>Console</th><th>Link</th><th>State</th><th></th></tr></thead><tbody>${S.devices.map((d) => {
    const [cls, lbl] = STATE[d.state] || ["info", d.state];
    return `<tr><td><b>${esc(d.model || "Android device")}</b><div class="mono muted">${esc(d.serial)}</div></td>
      <td>${d.transport === "wifi" ? icon("wifi") + " Wi-Fi" : icon("plug") + " USB"}</td><td><span class="badge ${cls}">${esc(lbl)}</span></td>
      <td style="text-align:right">${d.state === "device" ? `<button class="btn sm primary" data-action="scan" data-serial="${esc(d.serial)}">Scan</button>` : ""}
      ${d.transport === "wifi" ? `<button class="btn sm" data-action="disconnect" data-serial="${esc(d.serial)}">Disconnect</button>` : ""}</td></tr>`;
  }).join("")}</tbody></table></div>`;
}

function mdnsList() {
  if (S.mdns === null) return "";
  if (!S.mdns.length) return `<p class="small muted" style="margin-top:8px">Nothing found. Make sure the Thor is on the same network with <span class="ui">Wireless debugging</span> on, or type the address manually.</p>`;
  return `<div style="margin-top:8px">${S.mdns.map((m) => `<div class="row small" style="padding:4px 0">${icon("wifi")}
    <span class="mono">${esc(m.host)}:${m.port}</span><span class="badge ${m.kind === "pairing" ? "accent" : "info"}">${m.kind}</span>
    <button class="btn sm" data-action="use-mdns" data-kind="${m.kind}" data-host="${esc(m.host)}" data-port="${m.port}">Use</button></div>`).join("")}</div>`;
}

const UDEV_RULE = 'SUBSYSTEM=="usb", ENV{DEVTYPE}=="usb_device", ENV{ID_USB_INTERFACES}=="*:ff4201:*", MODE="0660", TAG+="uaccess"';

function viewConnection() {
  return `${pageHead("Connection", "Link Thor Analyzer to your console over USB or Wi-Fi. Everything stays on this computer.")}
  <div class="stack">
    <div id="adbBox">${adbCard()}</div>
    <div class="grid c2" style="align-items:start">
      <div class="card"><div class="card-head">${icon("plug")}<h3>USB cable</h3><span class="badge pass">Fastest</span></div>
        <ol class="steps"><li>On the Thor: <span class="ui">Settings › About</span> → tap <span class="ui">Build number</span> 7 times.</li>
        <li><span class="ui">Settings › System › Developer options</span> → enable <span class="ui">USB debugging</span>.</li>
        <li>Plug the Thor into this computer with a data-capable USB-C cable.</li>
        <li>Accept <b>“Allow USB debugging?”</b> on the Thor (tick “Always allow”).</li></ol>
        <p class="small muted">Linux says “no permissions”? See troubleshooting below.</p></div>
      <div class="card"><div class="card-head">${icon("wifi")}<h3>Wi-Fi (wireless debugging)</h3><span class="badge info">No cable</span></div>
        <ol class="steps"><li>Thor and this computer on the same network.</li>
        <li><span class="ui">Developer options › Wireless debugging</span> → On → <span class="ui">Pair device with pairing code</span>.</li>
        <li>Enter the IP, port and 6-digit code shown on the Thor:</li></ol>
        <form data-form="pair" class="stack" autocomplete="off">
          <div class="form-row"><label class="field">IP address<input class="input" name="host" id="pairHost" placeholder="192.168.0.42" required></label>
            <label class="field">Pairing port<input class="input" name="port" id="pairPort" inputmode="numeric" placeholder="37199" required></label></div>
          <label class="field">Pairing code <span class="hint">6 digits, valid while the dialog is open</span>
            <input class="input code" name="code" inputmode="numeric" maxlength="6" pattern="\\d{6}" placeholder="••••••" required></label>
          <button class="btn primary" type="submit">Pair</button></form>
        <hr style="border:0;border-top:1px solid var(--border-muted);margin:16px 0">
        <p class="small"><b>Already paired?</b> Connect with the IP:port shown on the <span class="ui">Wireless debugging</span> screen (not the pairing port).</p>
        <form data-form="connect" class="form-row" autocomplete="off" style="align-items:end">
          <label class="field">IP address<input class="input" name="host" id="connHost" placeholder="192.168.0.42" required></label>
          <label class="field">Port<input class="input" name="port" id="connPort" inputmode="numeric" placeholder="41235" required></label>
          <button class="btn" type="submit" style="grid-column:1/-1">Connect</button></form>
        <button class="btn sm ghost" style="margin-top:8px" data-action="mdns">${icon("search")} Find my Thor on the network</button><div id="mdnsBox">${mdnsList()}</div></div>
    </div>
    <div class="card"><div class="card-head"><h3>Detected consoles</h3><button class="btn sm ghost" data-action="refresh">${icon("scan")} Refresh</button></div><div id="devicesBox">${devicesTable()}</div></div>
    <div><h3 class="cat-title">Troubleshooting</h3>
      <details class="trouble"><summary>“unauthorized”</summary><p>The Thor is waiting for you: unlock it and accept the <b>Allow USB debugging?</b> dialog. No dialog? Unplug, toggle USB debugging off/on, plug back in.</p></details>
      <details class="trouble"><summary>“no permissions” on Linux (Bazzite / Fedora)</summary>
        <p>Your user isn't allowed to open the USB device. Easiest: use Wi-Fi instead. Or add a udev rule once (works for every Android device):</p>
        <pre class="code">echo '${esc(UDEV_RULE)}' | sudo tee /etc/udev/rules.d/51-android.rules
sudo udevadm control --reload-rules && sudo udevadm trigger</pre><p>Then unplug and replug the Thor.</p></details>
      <details class="trouble"><summary>Wi-Fi pairing fails</summary><p>The code expires when the pairing dialog closes – keep it open. Use the <b>pairing</b> port for Pair and the port on the main Wireless debugging screen for Connect; they're different. Guest networks and client isolation block adb.</p></details>
      <details class="trouble"><summary>Device not listed at all</summary><p>Try another cable (many USB-C cables are charge-only) and a USB port directly on the computer. Check that Developer options › USB debugging is still on – an OTA update can turn it off.</p></details>
    </div>
  </div>`;
}

// ------------------------------------------------------------------ tutorial
const TUT_ART = {
  welcome: DUAL_SCREEN_ART,
  dev: `<svg viewBox="0 0 170 170" aria-hidden="true"><rect x="35" y="10" width="100" height="150" rx="14" fill="var(--bg)" stroke="var(--border)" stroke-width="2"/>
    <rect x="47" y="30" width="76" height="12" rx="3" fill="var(--neutral-subtle)"/><rect x="47" y="50" width="76" height="12" rx="3" fill="var(--neutral-subtle)"/>
    <rect x="47" y="70" width="76" height="16" rx="3" fill="var(--accent-subtle)" stroke="var(--accent)"/><rect x="47" y="94" width="76" height="12" rx="3" fill="var(--neutral-subtle)"/>
    <circle cx="112" cy="78" r="16" fill="var(--accent)" opacity=".18"/><circle cx="112" cy="78" r="7" fill="var(--accent)"/>
    <text x="85" y="140" text-anchor="middle" font-size="13" font-weight="600" fill="var(--accent)">× 7</text></svg>`,
  link: `<svg viewBox="0 0 170 170" aria-hidden="true"><rect x="10" y="40" width="70" height="50" rx="6" fill="var(--bg)" stroke="var(--border)" stroke-width="2"/>
    <rect x="30" y="94" width="30" height="6" rx="2" fill="var(--border)"/><rect x="100" y="30" width="60" height="38" rx="7" fill="var(--bg)" stroke="var(--border)" stroke-width="2"/>
    <rect x="100" y="72" width="60" height="38" rx="7" fill="var(--bg)" stroke="var(--border)" stroke-width="2"/>
    <path d="M80 65 C 92 65, 88 90, 100 90" stroke="var(--accent)" stroke-width="3" fill="none" stroke-dasharray="5 5"/>
    <path d="M118 128a14 14 0 0 1 24 0M123 135a7 7 0 0 1 14 0" stroke="var(--info)" stroke-width="3" fill="none" stroke-linecap="round"/></svg>`,
  scan: `<svg viewBox="0 0 170 170" aria-hidden="true"><circle cx="85" cy="85" r="60" fill="none" stroke="var(--neutral-subtle)" stroke-width="14"/>
    <circle cx="85" cy="85" r="60" fill="none" stroke="var(--accent)" stroke-width="14" stroke-linecap="round" stroke-dasharray="377" stroke-dashoffset="90" transform="rotate(-90 85 85)"/>
    <text x="85" y="96" text-anchor="middle" font-size="34" font-weight="600" fill="var(--fg)">76</text></svg>`,
};

let tutStep = 0, tutConn = "usb", tutTimer = null;

function tutorialSteps() {
  const adbOk = S.status && S.status.adb;
  const ready = S.devices.find((d) => d.state === "device");
  const unauth = S.devices.find((d) => d.state === "unauthorized");
  return [
    { art: "welcome", title: "Welcome to Thor Analyzer", body: `
      <p>In about two minutes you'll know how your AYN Thor compares with the setup recommended by the community's best guides.</p>
      <ul class="how"><li><b>Reads</b> firmware, specs, settings, installed apps and your ROM folders.</li>
      <li><b>Scores</b> your setup and explains every recommendation with a source.</li>
      <li><b>Fixes</b> a few safe Android settings in one click – only when you confirm, always with Undo.</li></ul>
      <div class="callout" style="margin-top:12px">${icon("shield")}<div class="small">Everything runs locally on this computer. Nothing is uploaded anywhere.</div></div>` },
    { art: "dev", title: "Unlock Developer options", body: `
      <p>adb (Android Debug Bridge) is how a computer talks to an Android console. It's hidden behind Developer options:</p>
      <ol class="steps"><li>Open <span class="ui">Settings › About</span> on the Thor (Android settings, not Thor Settings).</li>
      <li>Tap <span class="ui">Build number</span> seven times until “You are now a developer!”.</li>
      <li>Go to <span class="ui">Settings › System › Developer options</span>.</li></ol>
      <p class="small muted">Bonus: the guides also recommend setting the three animation scales there to 0.5× – Thor Analyzer can do it for you later.</p>` },
    { art: "link", title: "Choose how to connect", body: `
      <div class="seg"><button data-action="tut-conn" data-conn="usb" aria-pressed="${tutConn === "usb"}">${icon("plug")} USB cable</button>
      <button data-action="tut-conn" data-conn="wifi" aria-pressed="${tutConn === "wifi"}">${icon("wifi")} Wi-Fi</button></div>
      ${tutConn === "usb" ? `<ol class="steps"><li>In Developer options, enable <span class="ui">USB debugging</span>.</li>
        <li>Plug the Thor into this computer (data cable, not charge-only).</li>
        <li>On the Thor, accept <b>Allow USB debugging?</b> and tick <i>Always allow</i>.</li></ol>`
      : `<ol class="steps"><li>Same Wi-Fi network for the Thor and this computer.</li>
        <li>In Developer options, enable <span class="ui">Wireless debugging</span>, open it and tap <span class="ui">Pair device with pairing code</span>.</li>
        <li>On the next step, open the Connection page and type the IP, port and code.</li></ol>
        <p class="small muted">Wi-Fi needs no driver or udev rule – handy on Linux.</p>`}` },
    { art: "link", title: "Get adb on this computer", body: adbOk
      ? `<div class="callout success">${icon("check")}<div><b>adb is ready.</b><div class="small muted">${esc(S.status.adb.version || "")}</div></div></div><p style="margin-top:12px">Nothing to do here.</p>`
      : `<p>Thor Analyzer uses Google's official <b>platform-tools</b>. One click downloads them (≈ 7 MB) to <code>~/.local/share/thor-analyzer</code>. No root, nothing installed system-wide.</p>
        <button class="btn primary" data-action="install-adb">${icon("download")} Download platform-tools</button>` },
    { art: "scan", title: "Connect & run your first scan", body: `
      ${ready ? `<div class="callout success">${icon("check")}<div><b>${esc(ready.model || ready.serial)}</b> is connected and ready.</div></div>
        <button class="btn primary lg" style="margin-top:16px" data-action="tut-scan" data-serial="${esc(ready.serial)}">${icon("scan")} Scan it now</button>`
      : unauth ? `<div class="callout warn">${icon("alert")}<div><b>Almost there.</b> Look at the Thor and accept <b>Allow USB debugging?</b></div></div>`
      : `<div class="callout">${adbOk ? '<span class="spinner"></span>' : icon("info")}<div>${adbOk ? "Waiting for your Thor… (USB devices appear automatically)" : "Install adb first (previous step)."}</div></div>
        ${tutConn === "wifi" ? `<button class="btn" style="margin-top:12px" data-action="tut-goconn">${icon("wifi")} Open Wi-Fi pairing</button>` : ""}`}
      <p class="muted" style="margin-top:20px">No Thor at hand? <a href="#" data-action="tut-scan" data-serial="demo">Explore with demo data</a> instead.</p>` },
  ];
}

function openTutorial(step = 0) {
  tutStep = step;
  renderTutorial();
  clearInterval(tutTimer);
  tutTimer = setInterval(async () => { if (tutStep >= 3) { await refreshStatus(); await refreshDevices(); renderTutorial(); } }, 2500);
  document.addEventListener("keydown", tutKeys);
}

function closeTutorial() {
  clearInterval(tutTimer);
  document.removeEventListener("keydown", tutKeys);
  $("#modalRoot").innerHTML = "";
  store.set("tutorialDone", "1");
}

function tutKeys(e) {
  if (e.target.matches("input")) return;
  if (e.key === "Escape") closeTutorial();
  if (e.key === "ArrowRight" && tutStep < 4) { tutStep++; renderTutorial(); }
  if (e.key === "ArrowLeft" && tutStep > 0) { tutStep--; renderTutorial(); }
}

function renderTutorial() {
  const steps = tutorialSteps();
  const st = steps[tutStep];
  $("#modalRoot").innerHTML = `<div class="backdrop" data-tut-backdrop><div class="modal" role="dialog" aria-modal="true" aria-labelledby="tutTitle">
    <div class="modal-head"><div class="progress-dots" aria-label="Step ${tutStep + 1} of ${steps.length}">${steps.map((_, i) => `<span class="${i <= tutStep ? "on" : ""}"></span>`).join("")}</div>
      <span class="spacer" style="flex:1"></span><span class="small muted">Step ${tutStep + 1} of ${steps.length}</span>
      <button class="btn icon ghost" data-action="tut-close" aria-label="Close tutorial">${icon("x")}</button></div>
    <div class="modal-body"><div class="tut-step"><div class="art">${TUT_ART[st.art]}</div>
      <div><h3 id="tutTitle">${st.title}</h3>${st.body}</div></div></div>
    <div class="modal-foot"><button class="btn ghost" data-action="tut-close">Skip tutorial</button><span class="spacer"></span>
      ${tutStep > 0 ? '<button class="btn" data-action="tut-prev">Back</button>' : ""}
      ${tutStep < steps.length - 1 ? `<button class="btn primary" data-action="tut-next">Next ${icon("arrow")}</button>` : '<button class="btn" data-action="tut-close">Finish</button>'}</div>
  </div></div>`;
}

// ------------------------------------------------------------------ events
document.addEventListener("click", async (e) => {
  const goEl = e.target.closest("[data-go]");
  if (goEl) { e.preventDefault(); if ($("#modalRoot").innerHTML && goEl.closest("#modalRoot")) closeTutorial(); go(goEl.dataset.go); return; }
  const el = e.target.closest("[data-action]");
  if (!el) return;
  const act = el.dataset.action;
  if (el.tagName === "A") e.preventDefault();
  switch (act) {
    case "scan": return scan(el.dataset.serial);
    case "toggle": {
      const card = el.closest(".finding"), fid = card.dataset.fid;
      S.open.has(fid) ? S.open.delete(fid) : S.open.add(fid);
      card.classList.toggle("open"); el.setAttribute("aria-expanded", card.classList.contains("open"));
      return;
    }
    case "filter": S.filter = el.dataset.filter; return render();
    case "cat": S.cat = el.dataset.cat; if (S.view !== "recommendations") { S.filter = "all"; return go("recommendations"); } return render();
    case "fix": return applyFix(el.dataset.fix, el.dataset.fid);
    case "undo": return undoFix(el.dataset.fix);
    case "advtab": S.advTab = el.dataset.tab; return render();
    case "check-updates": return checkUpdates(el.dataset.force === "1");
    case "install": return installUpdate(el.dataset.pkg);
    case "backup-plan": return backupAction("plan");
    case "backup-run": return backupAction("run");
    case "backup-restore": return restoreBackup(el.dataset.file);
    case "vendor": return setVendor(el.dataset.key, el.dataset.value, el.dataset.label);
    case "demo-reset": await api("/api/demo/reset", {}); return scan(DEMO);
    case "tutorial": return openTutorial(0);
    case "refresh": await refreshStatus(); await refreshDevices(); return renderLive();
    case "install-adb": {
      el.disabled = true; el.innerHTML = '<span class="spinner"></span> Downloading…';
      try { S.status = await api("/api/adb/install", {}); toast("adb installed"); await refreshDevices(); }
      catch (err) { toast(err.message, { error: true }); }
      if ($("#modalRoot").innerHTML) renderTutorial();
      return renderLive();
    }
    case "disconnect":
      try { await api("/api/disconnect", { serial: el.dataset.serial }); toast("Disconnected"); } catch (err) { toast(err.message, { error: true }); }
      await refreshDevices(); return renderLive();
    case "mdns":
      el.disabled = true;
      try { S.mdns = (await api("/api/mdns")).services; } catch (err) { S.mdns = []; toast(err.message, { error: true }); }
      el.disabled = false;
      return renderLive();
    case "use-mdns": {
      const pre = el.dataset.kind === "pairing" ? ["#pairHost", "#pairPort"] : ["#connHost", "#connPort"];
      $(pre[0]).value = el.dataset.host; $(pre[1]).value = el.dataset.port;
      (el.dataset.kind === "pairing" ? $('[data-form="pair"] [name="code"]') : $(pre[1])).focus();
      return;
    }
    case "tut-next": tutStep++; return renderTutorial();
    case "tut-prev": tutStep--; return renderTutorial();
    case "tut-close": return closeTutorial();
    case "tut-conn": tutConn = el.dataset.conn; return renderTutorial();
    case "tut-goconn": closeTutorial(); return go("connection");
    case "tut-scan": closeTutorial(); return scan(el.dataset.serial);
  }
});

document.addEventListener("submit", async (e) => {
  const form = e.target.closest("[data-form]");
  if (!form) return;
  e.preventDefault();
  const data = Object.fromEntries(new FormData(form));
  if (form.dataset.form === "backup-dir") {
    try { S.backups = await api("/api/backup/config", { dir: data.dir }); toast("Backup folder saved"); render(); }
    catch (err) { toast(err.message, { error: true }); }
    return;
  }
  const btn = form.querySelector("button[type=submit]");
  const label = btn.textContent;
  btn.disabled = true; btn.innerHTML = '<span class="spinner"></span>';
  try {
    if (form.dataset.form === "pair") {
      const r = await api("/api/pair", { host: data.host.trim(), port: data.port, code: data.code.trim() });
      toast(r.message);
      $("#connHost").value = data.host.trim();
      $("#connPort").focus();
    } else {
      const r = await api("/api/connect", { host: data.host.trim(), port: data.port });
      toast(r.message);
      await refreshDevices(); renderLive();
    }
  } catch (err) { toast(err.message, { error: true }); }
  btn.disabled = false; btn.textContent = label;
});

document.addEventListener("input", (e) => {
  const kind = e.target.dataset && e.target.dataset.input;
  if (!kind) return;
  const pos = e.target.selectionStart;
  if (kind === "apps") S.appsQuery = e.target.value;
  if (kind === "adv") S.advQuery = e.target.value;
  render();
  const again = document.querySelector(`[data-input="${kind}"]`);
  if (again) { again.focus(); again.setSelectionRange(pos, pos); }
});

document.addEventListener("change", (e) => {
  if (e.target.dataset && e.target.dataset.toggle === "auto-updates") {
    store.set("autoUpdates", e.target.checked ? "1" : "0");
    if (e.target.checked && !S.updates) checkUpdates();
  }
});

$("#deviceList").addEventListener("change", (e) => {
  S.serial = e.target.value || null;
  store.set("serial", S.serial || "");
  if (S.result && S.result.serial !== S.serial) { S.result = null; S.updates = null; S.backupPlan = null; S.jobs = {}; render(); }
  renderDeviceSelect();
});
$("#scanBtn").addEventListener("click", () => scan());
$("#helpBtn").innerHTML = icon("help");
$("#helpBtn").addEventListener("click", () => openTutorial(0));

function setThemeIcon() {
  const dark = document.documentElement.dataset.theme
    ? document.documentElement.dataset.theme === "dark"
    : matchMedia("(prefers-color-scheme: dark)").matches;
  $("#themeBtn").innerHTML = icon(dark ? "sun" : "moon");
  return dark;
}
$("#themeBtn").addEventListener("click", () => {
  const next = setThemeIcon() ? "light" : "dark";
  document.documentElement.dataset.theme = next;
  store.set("theme", next);
  setThemeIcon();
});
matchMedia("(prefers-color-scheme: dark)").addEventListener("change", setThemeIcon);
window.addEventListener("popstate", () => go(location.hash.slice(1) || "overview", false));

// ------------------------------------------------------------------ boot
(async function boot() {
  setThemeIcon();
  S.view = location.hash.slice(1) || "overview";
  renderNav(); render(); updateScanButton();
  await refreshStatus();
  await refreshDevices();
  render();
  if (!store.get("tutorialDone")) openTutorial(0);
  setInterval(async () => {
    if (document.hidden || S.scanning) return;
    if (S.offline || !S.status || !S.status.adb) await refreshStatus();  // also detects the server coming back
    await refreshDevices();
    renderLive();
  }, 4000);
})();
