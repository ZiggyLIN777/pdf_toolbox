(function () {
  "use strict";

  const LEVELS = [
    { id: "light", name: "轻度", hint: "只做无损清理,画质完全不变" },
    { id: "balanced", name: "推荐", hint: "画质接近原文件,体积明显变小" },
    { id: "strong", name: "高压缩", hint: "体积更小,放大看图片略模糊" },
    { id: "extreme", name: "极限", hint: "体积最小,适合屏幕阅读或发送" },
  ];

  const state = {
    compress: { files: [], outDir: null, level: "balanced", busy: false },
    merge: { files: [], outDir: null, busy: false },
    word: { files: [], outDir: null, busy: false },
  };

  const $ = (id) => document.getElementById(id);

  function h(tag, attrs, ...children) {
    const node = document.createElement(tag);
    if (attrs) {
      for (const key of Object.keys(attrs)) {
        const value = attrs[key];
        if (value === null || value === undefined || value === false) continue;
        if (key.startsWith("on")) node.addEventListener(key.slice(2), value);
        else if (key === "class") node.className = value;
        else node.setAttribute(key, value === true ? "" : value);
      }
    }
    for (const child of children.flat()) {
      if (child === null || child === undefined || child === false) continue;
      node.append(child instanceof Node ? child : document.createTextNode(String(child)));
    }
    return node;
  }

  function fmtSize(bytes) {
    if (bytes < 1024) return bytes + " B";
    if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(0) + " KB";
    return (bytes / 1024 / 1024).toFixed(1) + " MB";
  }

  function baseName(path) {
    const parts = String(path).split(/[\\/]/);
    return parts[parts.length - 1];
  }

  let apiPromise = null;
  function getApi() {
    if (apiPromise) return apiPromise;
    if (window.pywebview && window.pywebview.api) {
      apiPromise = Promise.resolve(window.pywebview.api);
      return apiPromise;
    }
    apiPromise = new Promise((resolve) => {
      window.addEventListener("pywebviewready", () => resolve(window.pywebview.api), { once: true });
    });
    return apiPromise;
  }

  async function call(name, ...args) {
    try {
      const api = await getApi();
      const result = await api[name](...args);
      return result || { ok: false, error: "没有返回结果" };
    } catch (err) {
      return { ok: false, error: String((err && err.message) || err) };
    }
  }

  let toastTimer = null;
  function toast(message) {
    const node = $("toast");
    node.textContent = message;
    node.classList.remove("hidden");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => node.classList.add("hidden"), 3200);
  }

  let pollTimer = null;
  function startProgress() {
    $("progress").classList.remove("hidden");
    $("progress-fill").style.width = "0%";
    $("progress-label").textContent = "准备中…";
    if (pollTimer) return;
    pollTimer = setInterval(async () => {
      const p = await call("get_progress");
      if (!p || typeof p.value !== "number") return;
      $("progress-fill").style.width = Math.round(p.value * 100) + "%";
      $("progress-label").textContent = p.label || "";
    }, 180);
  }

  function stopProgress() {
    if (pollTimer) {
      clearInterval(pollTimer);
      pollTimer = null;
    }
    $("progress").classList.add("hidden");
  }

  function resultCard(kind, name, detailNodes, actions) {
    const main = h("div", { class: "result-main" },
      h("div", { class: "result-name", title: name }, name),
      h("div", { class: "result-detail" }, detailNodes)
    );
    const actionBox = h("div", { class: "result-actions" }, actions);
    return h("div", { class: "result-card " + kind }, main, actionBox);
  }

  function outputActions(path) {
    return [
      h("button", { class: "btn primary-sm", onclick: () => call("open_path", path) }, "打开"),
      h("button", { class: "btn", onclick: () => call("reveal", path) }, "打开位置"),
    ];
  }

  function errorCard(message) {
    return resultCard("err", "出错了", message, []);
  }

  function emptyListNote(kind) {
    const list = $("list-" + kind);
    list.replaceChildren();
  }

  async function addFiles(kind, paths) {
    const clean = paths.filter(Boolean);
    if (!clean.length) return;
    const res = await call("inspect", clean);
    if (!res.ok) {
      toast(res.error || "读取文件失败");
      return;
    }
    const current = state[kind].files;
    if (kind === "word") {
      current.length = 0;
    }
    for (const item of res.items) {
      if (kind !== "word" && current.some((f) => f.path === item.path)) continue;
      current.push(item);
    }
    renderList(kind);
  }

  function renderList(kind) {
    const list = $("list-" + kind);
    const files = state[kind].files;
    list.replaceChildren();
    files.forEach((file, index) => {
      const meta = [];
      if (file.error) meta.push(h("span", { class: "file-warn" }, file.error));
      else meta.push(file.pages + " 页 · " + fmtSize(file.size));
      const main = h("div", { class: "file-main" },
        h("div", { class: "file-name", title: file.path }, file.name),
        h("div", { class: "file-meta" }, meta)
      );
      const row = h("li", { class: "file-row" }, h("div", { class: "file-index" }, index + 1), main);

      if (kind === "merge") {
        const input = h("input", {
          class: "range-input",
          placeholder: "页码范围",
          title: "可选,例如 1-3,5;留空表示全部页面",
        });
        input.value = file.pages || "";
        input.addEventListener("input", () => { file.pages = input.value.trim(); });
        row.append(input);
        row.append(h("button", { class: "icon-btn", title: "上移", disabled: index === 0, onclick: () => moveFile(kind, index, -1) }, "↑"));
        row.append(h("button", { class: "icon-btn", title: "下移", disabled: index === files.length - 1, onclick: () => moveFile(kind, index, 1) }, "↓"));
      }
      row.append(h("button", { class: "icon-btn danger", title: "移除", onclick: () => { files.splice(index, 1); renderList(kind); } }, "✕"));
      list.append(row);
    });
  }

  function moveFile(kind, index, delta) {
    const files = state[kind].files;
    const target = index + delta;
    if (target < 0 || target >= files.length) return;
    const [item] = files.splice(index, 1);
    files.splice(target, 0, item);
    renderList(kind);
  }

  function setBusy(kind, busy) {
    state[kind].busy = busy;
    const buttons = {
      compress: $("run-compress"),
      merge: $("run-merge"),
      word: $("run-word"),
    };
    const labels = { compress: "开始压缩", merge: "合并为一个 PDF", word: "转换为 Word" };
    buttons[kind].disabled = busy;
    buttons[kind].textContent = busy ? "处理中…" : labels[kind];
  }

  function renderLevels() {
    const box = $("levels");
    box.replaceChildren();
    for (const level of LEVELS) {
      const card = h("div", { class: "level" + (state.compress.level === level.id ? " selected" : ""), onclick: () => {
        state.compress.level = level.id;
        renderLevels();
      } },
        h("div", { class: "level-name" }, level.name),
        h("div", { class: "level-hint" }, level.hint)
      );
      box.append(card);
    }
  }

  async function runCompress() {
    const s = state.compress;
    if (s.busy) return;
    if (!s.files.length) return toast("请先添加要压缩的 PDF 文件");
    setBusy("compress", true);
    $("res-compress").replaceChildren();
    startProgress();
    const res = await call("compress", s.files.map((f) => f.path), s.level, s.outDir);
    stopProgress();
    setBusy("compress", false);
    const box = $("res-compress");
    if (!res.ok) {
      box.append(errorCard(res.error || "压缩失败"));
      return;
    }
    for (const item of res.results || []) {
      if (!item.ok) {
        box.append(resultCard("err", baseName(item.src || "文件"), item.error || "压缩失败", []));
      } else if (item.smaller) {
        const saved = Math.max(0, Math.round((1 - item.out_size / item.in_size) * 100));
        box.append(resultCard(
          "ok",
          baseName(item.dst),
          [fmtSize(item.in_size) + " → " + fmtSize(item.out_size) + " ", h("span", { class: "good" }, "减小 " + saved + "%")],
          outputActions(item.dst)
        ));
      } else {
        box.append(resultCard("warn", baseName(item.src), item.note || "压缩后体积没有变小", []));
      }
    }
  }

  async function runMerge() {
    const s = state.merge;
    if (s.busy) return;
    if (s.files.length < 1) return toast("请先添加要合并的 PDF 文件");
    if (s.files.length === 1) return toast("至少需要两个文件,或只点“合并”也会得到一份副本");
    setBusy("merge", true);
    $("res-merge").replaceChildren();
    startProgress();
    const items = s.files.map((f) => ({ path: f.path, pages: f.pages || "" }));
    const res = await call("merge", items, s.outDir);
    stopProgress();
    setBusy("merge", false);
    const box = $("res-merge");
    if (!res.ok) {
      box.append(errorCard(res.error || "合并失败"));
      return;
    }
    box.append(resultCard(
      "ok",
      baseName(res.dst),
      "共 " + res.pages + " 页,来自 " + res.files + " 个文件",
      outputActions(res.dst)
    ));
  }

  async function runWord() {
    const s = state.word;
    if (s.busy) return;
    if (!s.files.length) return toast("请先选择一个 PDF 文件");
    setBusy("word", true);
    $("res-word").replaceChildren();
    startProgress();
    const res = await call("to_word", s.files[0].path, $("pages-word").value.trim(), s.outDir);
    stopProgress();
    setBusy("word", false);
    const box = $("res-word");
    if (!res.ok) {
      box.append(errorCard(res.error || "转换失败"));
      return;
    }
    box.append(resultCard(
      "ok",
      baseName(res.dst),
      "共 " + res.pages + " 页,已保存为 Word 文档",
      outputActions(res.dst)
    ));
  }

  function bindDropzone(zone) {
    const kind = zone.dataset.kind;
    zone.addEventListener("click", async () => {
      const res = await call("pick_pdfs", kind !== "word");
      if (!res.ok) return toast(res.error || "无法选择文件");
      addFiles(kind, res.paths || []);
    });
    zone.addEventListener("dragover", (event) => {
      event.preventDefault();
      zone.classList.add("dragover");
    });
    zone.addEventListener("dragleave", () => zone.classList.remove("dragover"));
    zone.addEventListener("drop", (event) => {
      event.preventDefault();
      zone.classList.remove("dragover");
    });
  }

  window.onNativeDrop = function (paths) {
    const panel = document.querySelector(".panel.active");
    if (!panel) return;
    const kind = panel.id.replace("panel-", "");
    addFiles(kind, Array.isArray(paths) ? paths : []);
  };

  function highlightDropzone(on) {
    const panel = document.querySelector(".panel.active");
    if (!panel) return;
    const zone = panel.querySelector(".dropzone");
    if (zone) zone.classList.toggle("dragover", on);
  }

  function bindOutdir() {
    for (const button of document.querySelectorAll("[data-pick]")) {
      const kind = button.dataset.pick;
      button.addEventListener("click", async () => {
        const res = await call("pick_folder");
        if (!res.ok) return toast(res.error || "无法选择文件夹");
        if (!res.path) return;
        state[kind].outDir = res.path;
        $("outdir-" + kind).textContent = res.path;
        button.parentElement.querySelector("[data-clear]").classList.remove("hidden");
      });
    }
    for (const button of document.querySelectorAll("[data-clear]")) {
      const kind = button.dataset.clear;
      button.addEventListener("click", () => {
        state[kind].outDir = null;
        $("outdir-" + kind).textContent = "与原文件相同的文件夹";
        button.classList.add("hidden");
      });
    }
  }

  function bindTabs() {
    for (const tab of document.querySelectorAll(".tab")) {
      tab.addEventListener("click", () => {
        for (const other of document.querySelectorAll(".tab")) other.classList.toggle("active", other === tab);
        for (const panel of document.querySelectorAll(".panel")) {
          panel.classList.toggle("active", panel.id === "panel-" + tab.dataset.tab);
        }
      });
    }
  }

  function init() {
    renderLevels();
    bindTabs();
    bindOutdir();
    for (const zone of document.querySelectorAll(".dropzone")) bindDropzone(zone);
    $("run-compress").addEventListener("click", runCompress);
    $("run-merge").addEventListener("click", runMerge);
    $("run-word").addEventListener("click", runWord);
    window.addEventListener("dragover", (event) => {
      event.preventDefault();
      highlightDropzone(true);
    });
    window.addEventListener("dragleave", (event) => {
      if (!event.relatedTarget) highlightDropzone(false);
    });
    window.addEventListener("drop", (event) => {
      event.preventDefault();
      highlightDropzone(false);
    });
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();
})();
