// Launcher UI — registry-driven.
// Reads /api/apps for the list of bundled apps, /api/status for their runtime
// state, and shells out to bin/bundle-cli through POST endpoints.

const $ = (sel, root = document) => root.querySelector(sel);
const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));

const appsSection = $("#apps-section");
const appsLoading = $("#apps-loading");
const cardTemplate = $("#app-card-template");
const updateList = $("#update-list");
const checkUpdatesBtn = $("#check-updates");
const quitBtn = $("#quit");
const logSection = $("#log-section");
const logEl = $("#log");
const logTitle = $("#log-title");
const logClose = $("#log-close");

let registry = [];          // [{ name, label, description, kind, open_url, port_label, asset }]
let registryByName = {};
let statusCache = {};

async function apiJson(path, options = {}) {
  const res = await fetch(path, options);
  if (!res.ok) {
    const text = await res.text().catch(() => "");
    throw new Error(`${path} → ${res.status}: ${text}`);
  }
  return res.json();
}

function cardFor(name) {
  return appsSection.querySelector(`article.app[data-app="${name}"]`);
}

function setStatus(name, text, kind = "") {
  const card = cardFor(name);
  if (!card) return;
  const el = card.querySelector('[data-role="status"]');
  el.textContent = text || "";
  el.className = "status" + (kind ? " " + kind : "");
}

function setPrimary(name, label, handler, disabled = false) {
  const card = cardFor(name);
  const btn = card.querySelector('button[data-action="primary"]');
  btn.textContent = label;
  btn.disabled = disabled;
  btn.onclick = handler;
}

function showStop(name, show) {
  const card = cardFor(name);
  const btn = card.querySelector('button[data-action="stop"]');
  btn.hidden = !show;
}

function showLog(title) {
  logTitle.textContent = title;
  logEl.textContent = "";
  logSection.hidden = false;
  logSection.scrollIntoView({ behavior: "smooth", block: "nearest" });
}

logClose.onclick = () => { logSection.hidden = true; };

async function streamLog(path, options = {}) {
  const res = await fetch(path, { method: "POST", ...options });
  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  for (;;) {
    const { value, done } = await reader.read();
    if (done) break;
    logEl.textContent += decoder.decode(value, { stream: true });
    logEl.scrollTop = logEl.scrollHeight;
  }
}

function renderRegistry() {
  appsLoading?.remove();
  appsSection.innerHTML = "";
  for (const app of registry) {
    const node = cardTemplate.content.firstElementChild.cloneNode(true);
    node.dataset.app = app.name;
    node.querySelector('[data-role="label"]').textContent = app.label;
    node.querySelector('[data-role="port"]').textContent = app.port_label || "";
    node.querySelector('[data-role="description"]').textContent = app.description || "";
    const stopBtn = node.querySelector('button[data-action="stop"]');
    stopBtn.onclick = () => doStop(app.name);
    appsSection.appendChild(node);
  }
}

async function loadRegistry() {
  const data = await apiJson("/api/apps");
  registry = data.apps || [];
  registryByName = Object.fromEntries(registry.map((a) => [a.name, a]));
  renderRegistry();
}

async function refreshStatus() {
  try {
    const data = await apiJson("/api/status");
    statusCache = data.apps || {};
    for (const app of registry) renderApp(app.name);
  } catch (err) {
    for (const app of registry) setStatus(app.name, "Can't reach launcher: " + err.message, "err");
  }
}

function renderApp(name) {
  const app = registryByName[name];
  if (!app) return;
  const s = statusCache[name] || {};
  if (app.kind === "static-html") return renderStaticHtml(app, s);
  if (app.kind === "docker") return renderDocker(app, s);
  setStatus(name, `Unknown kind: ${app.kind}`, "err");
  setPrimary(name, "Unsupported", () => {}, true);
}

function renderStaticHtml(app, s) {
  if (!s.image_present) {
    setStatus(app.name, "Asset missing on disk.", "err");
    setPrimary(app.name, "Unavailable", () => {}, true);
    return;
  }
  setStatus(app.name, "Ready (static HTML, no Docker needed).", "ok");
  setPrimary(app.name, `Launch ${app.label}`, () => {
    window.open(`/assets/${app.asset}`, "_blank", "noopener");
  });
}

function renderDocker(app, s) {
  if (!s.image_present) {
    setStatus(app.name, "Not set up yet — needs a download.", "warn");
    setPrimary(app.name, `Set up ${app.label}`, () => doSetup(app.name));
    showStop(app.name, false);
    return;
  }
  if (s.running) {
    setStatus(app.name, `Running on ${app.open_url}`, "ok");
    setPrimary(app.name, `Open ${app.label}`, () => doOpen(app.name));
    showStop(app.name, true);
    return;
  }
  setStatus(app.name, "Installed. Not running.");
  setPrimary(app.name, `Launch ${app.label}`, () => doStart(app.name));
  showStop(app.name, false);
}

async function doSetup(name) {
  showLog(`Setting up ${registryByName[name].label}…`);
  try {
    await streamLog(`/api/setup/${name}`);
    await refreshStatus();
  } catch (err) {
    setStatus(name, "Setup failed: " + err.message, "err");
  }
}

async function doStart(name) {
  setStatus(name, "Starting…");
  try {
    const res = await apiJson(`/api/start/${name}`, { method: "POST" });
    if (!res.ok) throw new Error(res.stderr || "start failed");
    await refreshStatus();
    const url = registryByName[name].open_url;
    if (url) setTimeout(() => window.open(url, "_blank", "noopener"), 800);
  } catch (err) {
    setStatus(name, "Start failed: " + err.message, "err");
  }
}

function doOpen(name) {
  const url = registryByName[name].open_url;
  if (url) window.open(url, "_blank", "noopener");
}

async function doStop(name) {
  setStatus(name, "Stopping…");
  try {
    await apiJson(`/api/stop/${name}`, { method: "POST" });
    await refreshStatus();
  } catch (err) {
    setStatus(name, "Stop failed: " + err.message, "err");
  }
}

checkUpdatesBtn.onclick = async () => {
  updateList.innerHTML = `<li class="empty">Checking…</li>`;
  try {
    const data = await apiJson("/api/check-updates");
    renderUpdateList(data.apps || {});
  } catch (err) {
    updateList.innerHTML = `<li class="empty">Check failed: ${err.message}</li>`;
  }
};

function renderUpdateList(map) {
  const entries = registry
    .map((a) => [a.name, map[a.name]])
    .filter(([, info]) => info);
  if (entries.length === 0) {
    updateList.innerHTML = `<li class="empty">No update info.</li>`;
    return;
  }
  updateList.innerHTML = "";
  for (const [name, info] of entries) {
    const app = registryByName[name];
    const li = document.createElement("li");
    const left = document.createElement("div");
    left.innerHTML = `<strong>${app?.label || name}</strong><br><span class="ver">${info.current || "?"} → ${info.latest || "?"}</span>`;
    const right = document.createElement("div");
    if (info.update_available) {
      const btn = document.createElement("button");
      btn.textContent = "Update";
      btn.onclick = () => doUpdate(name);
      right.appendChild(btn);
    } else {
      right.textContent = "Up to date";
      right.style.color = "var(--ok)";
      right.style.fontSize = "13px";
    }
    li.appendChild(left);
    li.appendChild(right);
    updateList.appendChild(li);
  }
}

async function doUpdate(name) {
  showLog(`Updating ${registryByName[name]?.label || name}…`);
  try {
    await streamLog(`/api/update/${name}`);
    await refreshStatus();
    checkUpdatesBtn.click();
  } catch (err) {
    logEl.textContent += "\nUpdate failed: " + err.message;
  }
}

quitBtn.onclick = async () => {
  try { await apiJson("/api/quit", { method: "POST" }); } catch {}
  document.body.innerHTML = "<main style='padding:40px;font-family:system-ui;color:#9aa3b2'>Launcher stopped. You can close this tab.</main>";
};

(async () => {
  try {
    await loadRegistry();
    await refreshStatus();
    setInterval(refreshStatus, 5000);
  } catch (err) {
    appsSection.innerHTML = `<p class="loading" style="color:var(--err)">Couldn't load app registry: ${err.message}</p>`;
  }
})();
