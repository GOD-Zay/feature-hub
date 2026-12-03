const ICONS = {
  terminal: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="4 17 10 11 4 5"/><line x1="12" y1="19" x2="20" y2="19"/></svg>`,
  zap: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2"/></svg>`,
  shield: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/></svg>`,
  globe: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><line x1="2" y1="12" x2="22" y2="12"/><path d="M12 2a15.3 15.3 0 0 1 4 10 15.3 15.3 0 0 1-4 10 15.3 15.3 0 0 1-4-10 15.3 15.3 0 0 1 4-10z"/></svg>`,
  trash: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="3 6 5 6 21 6"/><path d="M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6"/><path d="M10 11v6"/><path d="M14 11v6"/><path d="M9 6V4a1 1 0 0 1 1-1h4a1 1 0 0 1 1 1v2"/></svg>`,
  moon: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"/></svg>`,
  cpu: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="4" y="4" width="16" height="16" rx="2"/><rect x="9" y="9" width="6" height="6"/><line x1="9" y1="1" x2="9" y2="4"/><line x1="15" y1="1" x2="15" y2="4"/><line x1="9" y1="20" x2="9" y2="23"/><line x1="15" y1="20" x2="15" y2="23"/><line x1="20" y1="9" x2="23" y2="9"/><line x1="20" y1="14" x2="23" y2="14"/><line x1="1" y1="9" x2="4" y2="9"/><line x1="1" y1="14" x2="4" y2="14"/></svg>`,
  folder: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5l2 3h9a2 2 0 0 1 2 2z"/></svg>`,
};

const TYPE_LABELS = {
  toggle: "开关",
  service: "后台服务",
  action: "一键运行",
};

const state = {
  features: [],
  logs: [],
  view: "all", // all | active | favorites | cat:<name>
  search: "",
  theme: "dark",
  logsCollapsed: false,
  expandedParams: new Set(),
};

function api() {
  return window.pywebview && window.pywebview.api;
}

function escapeHtml(str) {
  return String(str ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function toast(msg, type = "info") {
  const container = document.getElementById("toast-container");
  const el = document.createElement("div");
  el.className = `toast ${type}`;
  el.textContent = msg;
  container.appendChild(el);
  setTimeout(() => {
    el.style.opacity = "0";
    setTimeout(() => el.remove(), 220);
  }, 2600);
}

// Callbacks pushed from Python backend
window.__onLog = (entry) => {
  state.logs.push(entry);
  if (state.logs.length > 800) state.logs = state.logs.slice(-600);
  appendLogLine(entry);
  document.getElementById("log-count").textContent = state.logs.length;
};

window.__onStateChange = (patch) => {
  const feat = state.features.find((f) => f.id === patch.featureId);
  if (!feat) return;
  if (typeof patch.running === "boolean") feat.running = patch.running;
  if (typeof patch.enabled === "boolean") feat.enabled = patch.enabled;
  renderAll();
};

function appendLogLine(entry) {
  const body = document.getElementById("log-body");
  const placeholder = body.querySelector(".log-placeholder");
  if (placeholder) placeholder.remove();

  const line = document.createElement("div");
  line.className = "log-line";
  line.innerHTML = `
    <span class="log-time">[${escapeHtml(entry.time)}]</span>
    <span class="log-tag">[${escapeHtml(entry.featureName)}]</span>
    <span class="log-msg ${escapeHtml(entry.level)}">${escapeHtml(entry.message)}</span>
  `;
  body.appendChild(line);
  body.scrollTop = body.scrollHeight;
}

function renderLogs() {
  const body = document.getElementById("log-body");
  body.innerHTML = "";
  if (!state.logs.length) {
    body.innerHTML = `<div class="log-placeholder">运行或切换任意功能后，实时输出将显示在这里...</div>`;
  } else {
    state.logs.forEach(appendLogLine);
  }
  document.getElementById("log-count").textContent = state.logs.length;
}

function applyTheme(theme) {
  state.theme = theme;
  document.documentElement.setAttribute("data-theme", theme);
  document.getElementById("theme-icon").textContent = theme === "dark" ? "☀" : "🌙";
}

function getFilteredFeatures() {
  const q = state.search.trim().toLowerCase();
  return state.features.filter((f) => {
    if (state.view === "active" && !(f.enabled || f.running)) return false;
    if (state.view === "favorites" && !f.favorite) return false;
    if (state.view.startsWith("cat:")) {
      const cat = state.view.slice(4);
      if (f.category !== cat) return false;
    }
    if (q) {
      const hay = `${f.name} ${f.description} ${f.category} ${f.id}`.toLowerCase();
      if (!hay.includes(q)) return false;
    }
    return true;
  });
}

function renderSidebar() {
  const activeCount = state.features.filter((f) => f.enabled || f.running).length;
  const favCount = state.features.filter((f) => f.favorite).length;

  document.getElementById("count-all").textContent = state.features.length;
  document.getElementById("count-active").textContent = activeCount;
  document.getElementById("count-favorites").textContent = favCount;

  // Categories
  const catMap = new Map();
  state.features.forEach((f) => {
    const c = f.category || "未分类";
    catMap.set(c, (catMap.get(c) || 0) + 1);
  });

  const catList = document.getElementById("category-list");
  catList.innerHTML = "";
  Array.from(catMap.entries())
    .sort((a, b) => a[0].localeCompare(b[0], "zh-CN"))
    .forEach(([cat, count]) => {
      const btn = document.createElement("button");
      const viewKey = `cat:${cat}`;
      btn.className = `nav-item ${state.view === viewKey ? "active" : ""}`;
      btn.dataset.view = viewKey;
      btn.innerHTML = `
        <span class="nav-icon">#</span>
        <span class="nav-name">${escapeHtml(cat)}</span>
        <span class="nav-count">${count}</span>
      `;
      btn.addEventListener("click", () => selectView(viewKey));
      catList.appendChild(btn);
    });

  document.querySelectorAll(".nav-item[data-view]").forEach((el) => {
    el.classList.toggle("active", el.dataset.view === state.view);
  });
}

function renderHeader() {
  const titleEl = document.getElementById("view-title");
  if (state.view === "all") titleEl.textContent = "全部功能";
  else if (state.view === "active") titleEl.textContent = "已开启 / 运行中";
  else if (state.view === "favorites") titleEl.textContent = "常用收藏";
  else if (state.view.startsWith("cat:")) titleEl.textContent = state.view.slice(4);

  const activeCount = state.features.filter((f) => f.enabled || f.running).length;
  const pills = document.getElementById("status-pills");
  pills.innerHTML = `
    <span class="pill">共 ${state.features.length} 项功能</span>
    ${activeCount > 0 ? `<span class="pill green">● ${activeCount} 项开启中</span>` : ""}
  `;
}

function collectParamsFromCard(featureId) {
  const feat = state.features.find((f) => f.id === featureId);
  if (!feat) return {};
  return { ...(feat.paramValues || {}) };
}

function renderCards() {
  const grid = document.getElementById("cards-grid");
  const empty = document.getElementById("empty-state");
  const list = getFilteredFeatures();

  grid.innerHTML = "";
  if (!list.length) {
    empty.classList.remove("hidden");
    return;
  }
  empty.classList.add("hidden");

  list.forEach((f) => {
    const isActive = f.type === "toggle" || f.type === "service" ? f.enabled : false;
    const isRunning = Boolean(f.running);
    const hasParams = Array.isArray(f.params) && f.params.length > 0;
    const paramsOpen = state.expandedParams.has(f.id);

    const card = document.createElement("div");
    card.className = `feature-card ${isActive ? "is-active" : ""} ${isRunning ? "is-running" : ""}`;

    const iconSvg = ICONS[f.icon] || ICONS.terminal;
    const typeLabel = TYPE_LABELS[f.type] || "脚本";

    let controlHtml = "";
    if (f.type === "toggle" || f.type === "service") {
      const stateText = isRunning && f.type === "toggle"
        ? "切换中..."
        : isActive
          ? (f.type === "service" ? "运行中" : "已开启")
          : "已关闭";
      controlHtml = `
        <div class="switch-wrap">
          <span class="switch-state-text ${isActive ? "on" : ""}">${stateText}</span>
          <label class="switch">
            <input type="checkbox" class="js-toggle" data-id="${escapeHtml(f.id)}" ${isActive ? "checked" : ""} ${isRunning && f.type === "toggle" ? "disabled" : ""} />
            <span class="slider"></span>
          </label>
        </div>
      `;
    } else {
      controlHtml = isRunning
        ? `<button class="run-btn stop js-stop" data-id="${escapeHtml(f.id)}">■ 停止</button>`
        : `<button class="run-btn js-run" data-id="${escapeHtml(f.id)}">▶ 运行</button>`;
    }

    let paramsHtml = "";
    if (hasParams && paramsOpen) {
      const rows = f.params
        .map((p) => {
          const val = (f.paramValues && f.paramValues[p.key]) ?? p.default ?? "";
          if (p.type === "select" && Array.isArray(p.options)) {
            const opts = p.options
              .map((o) => `<option value="${escapeHtml(o)}" ${String(o) === String(val) ? "selected" : ""}>${escapeHtml(o)}</option>`)
              .join("");
            return `
              <div class="param-row">
                <label class="param-label">${escapeHtml(p.label || p.key)}</label>
                <select class="param-input js-param" data-id="${escapeHtml(f.id)}" data-key="${escapeHtml(p.key)}">${opts}</select>
              </div>
            `;
          }
          return `
            <div class="param-row">
              <label class="param-label">${escapeHtml(p.label || p.key)}</label>
              <input class="param-input js-param" type="${p.type === "number" ? "number" : "text"}"
                data-id="${escapeHtml(f.id)}" data-key="${escapeHtml(p.key)}"
                value="${escapeHtml(val)}" placeholder="${escapeHtml(p.placeholder || "")}" />
            </div>
          `;
        })
        .join("");
      paramsHtml = `<div class="card-params">${rows}</div>`;
    }

    card.innerHTML = `
      <div class="card-top">
        <div class="card-title-wrap">
          <div class="card-icon">${iconSvg}</div>
          <div class="card-meta">
            <div class="card-name">${escapeHtml(f.name)}</div>
            <div class="card-badges">
              <span class="badge ${escapeHtml(f.type)}">${typeLabel}</span>
              <span class="badge">${escapeHtml(f.category)}</span>
              ${f.admin ? `<span class="badge admin">管理员</span>` : ""}
            </div>
          </div>
        </div>
      </div>

      <div class="card-desc">${escapeHtml(f.description || "暂无描述")}</div>

      ${paramsHtml}

      <div class="card-footer">
        <div class="card-tools">
          <button class="tool-icon-btn ${f.favorite ? "fav-on" : ""} js-fav" data-id="${escapeHtml(f.id)}" title="${f.favorite ? "取消收藏" : "加入收藏"}">★</button>
          ${hasParams ? `<button class="tool-icon-btn js-params-btn" data-id="${escapeHtml(f.id)}" title="参数设置">⚙</button>` : ""}
          <button class="tool-icon-btn js-edit" data-id="${escapeHtml(f.id)}" title="用记事本编辑脚本">✎</button>
          <button class="tool-icon-btn js-folder" data-id="${escapeHtml(f.id)}" title="打开功能文件夹">📂</button>
          <button class="tool-icon-btn danger js-delete" data-id="${escapeHtml(f.id)}" title="删除此功能">🗑</button>
        </div>
        ${controlHtml}
      </div>
    `;

    grid.appendChild(card);
  });

  bindCardEvents();
}

function bindCardEvents() {
  document.querySelectorAll(".js-toggle").forEach((el) => {
    el.addEventListener("change", async (e) => {
      const id = e.target.dataset.id;
      const targetState = e.target.checked;
      const params = collectParamsFromCard(id);
      if (state.logsCollapsed) toggleLogsDrawer(false);
      await api().toggle_feature(id, targetState, params);
    });
  });

  document.querySelectorAll(".js-run").forEach((el) => {
    el.addEventListener("click", async () => {
      const id = el.dataset.id;
      const params = collectParamsFromCard(id);
      if (state.logsCollapsed) toggleLogsDrawer(false);
      await api().run_action(id, params);
    });
  });

  document.querySelectorAll(".js-stop").forEach((el) => {
    el.addEventListener("click", async () => {
      await api().stop_feature(el.dataset.id);
    });
  });

  document.querySelectorAll(".js-fav").forEach((el) => {
    el.addEventListener("click", async () => {
      const id = el.dataset.id;
      const res = await api().toggle_favorite(id);
      if (res && res.ok) {
        const feat = state.features.find((f) => f.id === id);
        if (feat) feat.favorite = res.favorite;
        renderAll();
      }
    });
  });

  document.querySelectorAll(".js-params-btn").forEach((el) => {
    el.addEventListener("click", () => {
      const id = el.dataset.id;
      if (state.expandedParams.has(id)) state.expandedParams.delete(id);
      else state.expandedParams.add(id);
      renderCards();
    });
  });

  document.querySelectorAll(".js-param").forEach((el) => {
    el.addEventListener("change", async () => {
      const id = el.dataset.id;
      const key = el.dataset.key;
      const feat = state.features.find((f) => f.id === id);
      if (!feat) return;
      feat.paramValues = feat.paramValues || {};
      feat.paramValues[key] = el.value;
      await api().save_params(id, feat.paramValues);
    });
  });

  document.querySelectorAll(".js-edit").forEach((el) => {
    el.addEventListener("click", () => api().edit_feature_script(el.dataset.id));
  });

  document.querySelectorAll(".js-folder").forEach((el) => {
    el.addEventListener("click", () => api().open_feature_folder(el.dataset.id));
  });

  document.querySelectorAll(".js-delete").forEach((el) => {
    el.addEventListener("click", async () => {
      const id = el.dataset.id;
      const feat = state.features.find((f) => f.id === id);
      if (!feat) return;
      if (!confirm(`确定要从功能库中删除「${feat.name}」吗？（将删除其在 features/ 中的目录）`)) return;
      const res = await api().delete_feature(id);
      if (res && res.ok) {
        toast(`已删除「${feat.name}」`, "success");
        await reloadFeatures();
      }
    });
  });
}

function renderAll() {
  renderSidebar();
  renderHeader();
  renderCards();
}

function selectView(view) {
  state.view = view;
  renderAll();
}

function toggleLogsDrawer(forceCollapse) {
  const drawer = document.getElementById("log-drawer");
  const btn = document.getElementById("btn-collapse-logs");
  state.logsCollapsed = typeof forceCollapse === "boolean" ? forceCollapse : !state.logsCollapsed;
  drawer.classList.toggle("collapsed", state.logsCollapsed);
  btn.textContent = state.logsCollapsed ? "展开 ▴" : "收起 ▾";
}

async function reloadFeatures(showToast = false) {
  const features = await api().reload_features();
  state.features = features || [];
  renderAll();
  if (showToast) toast(`功能库已刷新，共 ${state.features.length} 项功能`, "success");
}

// Import Modal
function openImportModal() {
  document.getElementById("imp-script-path").value = "";
  document.getElementById("imp-off-script-path").value = "";
  document.getElementById("imp-name").value = "";
  document.getElementById("imp-desc").value = "";
  document.getElementById("imp-category").value = "已导入";
  document.getElementById("imp-type").value = "action";
  document.getElementById("imp-admin").checked = false;
  document.getElementById("imp-delete-orig").checked = false;
  document.getElementById("imp-off-group").classList.add("hidden");
  document.getElementById("import-modal").classList.remove("hidden");
}

function closeImportModal() {
  document.getElementById("import-modal").classList.add("hidden");
}

async function scanDesktop() {
  const chips = document.getElementById("desktop-chips");
  chips.innerHTML = `<span class="hint-text">正在扫描桌面...</span>`;
  const files = await api().scan_desktop_scripts();
  if (!files || !files.length) {
    chips.innerHTML = `<span class="hint-text">桌面上未发现 .bat / .cmd / .ps1 文件</span>`;
    return;
  }
  chips.innerHTML = "";
  files.forEach((f) => {
    const btn = document.createElement("button");
    btn.className = "desktop-chip";
    btn.textContent = f.filename;
    btn.title = f.path;
    btn.addEventListener("click", () => {
      document.getElementById("imp-script-path").value = f.path;
      if (!document.getElementById("imp-name").value) {
        document.getElementById("imp-name").value = f.name;
      }
      toast(`已选中 ${f.filename}`);
    });
    chips.appendChild(btn);
  });
}

function setupStaticListeners() {
  document.querySelectorAll(".nav-item[data-view]").forEach((el) => {
    el.addEventListener("click", () => selectView(el.dataset.view));
  });

  document.getElementById("search-input").addEventListener("input", (e) => {
    state.search = e.target.value;
    renderCards();
  });

  document.addEventListener("keydown", (e) => {
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
      e.preventDefault();
      document.getElementById("search-input").focus();
    }
    if (e.key === "Escape") closeImportModal();
  });

  document.getElementById("btn-open-dir").addEventListener("click", () => api().open_feature_folder(""));
  document.getElementById("btn-reload").addEventListener("click", () => reloadFeatures(true));

  document.getElementById("btn-toggle-theme").addEventListener("click", async () => {
    const next = state.theme === "dark" ? "light" : "dark";
    applyTheme(next);
    await api().set_theme(next);
  });

  document.getElementById("btn-toggle-logs").addEventListener("click", () => toggleLogsDrawer());
  document.getElementById("btn-collapse-logs").addEventListener("click", (e) => {
    e.stopPropagation();
    toggleLogsDrawer();
  });
  document.getElementById("log-header").addEventListener("click", () => toggleLogsDrawer());
  document.getElementById("btn-clear-logs").addEventListener("click", async (e) => {
    e.stopPropagation();
    await api().clear_logs();
    state.logs = [];
    renderLogs();
  });

  // Import modal controls
  document.getElementById("btn-open-import").addEventListener("click", openImportModal);
  document.getElementById("btn-close-import").addEventListener("click", closeImportModal);
  document.getElementById("btn-cancel-import").addEventListener("click", closeImportModal);
  document.getElementById("btn-scan-desktop").addEventListener("click", scanDesktop);

  document.getElementById("imp-type").addEventListener("change", (e) => {
    document.getElementById("imp-off-group").classList.toggle("hidden", e.target.value !== "toggle");
  });

  document.getElementById("btn-pick-script").addEventListener("click", async () => {
    const res = await api().pick_script_file();
    if (res && res.ok) {
      document.getElementById("imp-script-path").value = res.path;
      if (!document.getElementById("imp-name").value) {
        document.getElementById("imp-name").value = res.stem;
      }
    }
  });

  document.getElementById("btn-pick-off-script").addEventListener("click", async () => {
    const res = await api().pick_script_file();
    if (res && res.ok) {
      document.getElementById("imp-off-script-path").value = res.path;
    }
  });

  document.getElementById("btn-confirm-import").addEventListener("click", async () => {
    const scriptPath = document.getElementById("imp-script-path").value.trim();
    const ftype = document.getElementById("imp-type").value;
    const offScriptPath = document.getElementById("imp-off-script-path").value.trim();

    if (!scriptPath) {
      toast("请先选择一个脚本文件", "error");
      return;
    }
    if (ftype === "toggle" && !offScriptPath) {
      toast("开关型功能需要同时选择「关闭脚本」", "error");
      return;
    }

    const payload = {
      name: document.getElementById("imp-name").value.trim(),
      description: document.getElementById("imp-desc").value.trim(),
      category: document.getElementById("imp-category").value.trim() || "已导入",
      type: ftype,
      icon: document.getElementById("imp-icon").value,
      admin: document.getElementById("imp-admin").checked,
      deleteOriginal: document.getElementById("imp-delete-orig").checked,
      scriptPath,
      offScriptPath,
    };

    const res = await api().import_feature(payload);
    if (res && res.ok) {
      closeImportModal();
      toast(`已成功导入「${res.feature.name}」`, "success");
      await reloadFeatures();
    } else {
      toast(res?.error || "导入失败", "error");
    }
  });
}

async function initApp() {
  setupStaticListeners();
  const data = await api().get_initial_data();
  state.features = data.features || [];
  state.logs = data.logs || [];
  applyTheme(data.theme || "dark");
  renderAll();
  renderLogs();
}

window.addEventListener("pywebviewready", initApp);
