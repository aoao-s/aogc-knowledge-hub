"use strict";

const state = { sessionId: null, toastTimer: null };
const $ = (selector) => document.querySelector(selector);
const $$ = (selector) => [...document.querySelectorAll(selector)];

async function api(path, options = {}) {
  const response = await fetch(path, {
    headers: { "Content-Type": "application/json", ...(options.headers || {}) },
    ...options,
  });
  if (response.status === 204) return null;
  const payload = await response.json();
  if (!response.ok) throw new Error(payload.detail || `请求失败（${response.status}）`);
  return payload;
}

function toast(message) {
  const node = $("#toast");
  node.textContent = message;
  node.classList.add("show");
  clearTimeout(state.toastTimer);
  state.toastTimer = setTimeout(() => node.classList.remove("show"), 3200);
}

function emptyItem(text) {
  const node = document.createElement("div");
  node.className = "empty-list";
  node.textContent = text;
  return node;
}

function switchView(name) {
  $$(".view").forEach((view) => view.classList.toggle("active", view.id === `view-${name}`));
  $$(".nav-item").forEach((item) => item.classList.toggle("active", item.dataset.view === name));
  if (location.hash !== `#${name}`) history.replaceState(null, "", `#${name}`);
}

async function refreshStats() {
  const stats = await api("/api/stats");
  ["documents", "chunks", "memories", "runs"].forEach((key) => {
    $(`#stat-${key}`).textContent = stats[key];
  });
}

async function refreshDocuments() {
  const documents = await api("/api/documents");
  const list = $("#document-list");
  list.replaceChildren();
  $("#document-count").textContent = `${documents.length} 项`;
  if (!documents.length) {
    list.append(emptyItem("档案室还是空的，先留下一份资料。"));
    return;
  }
  documents.forEach((document, index) => {
    const item = documentElement("article", "document-item");
    item.append(documentElement("span", "item-index", String(index + 1).padStart(2, "0")));
    const body = documentElement("div");
    body.append(documentElement("h3", "", document.title));
    body.append(documentElement("p", "", `${document.source} · ${document.chunks} 个证据切片 · ${formatDate(document.created_at)}`));
    item.append(body);
    const remove = documentElement("button", "icon-button", "×");
    remove.title = `删除 ${document.title}`;
    remove.addEventListener("click", async () => {
      if (!confirm(`确定删除“${document.title}”及其全部证据切片吗？`)) return;
      await api(`/api/documents/${document.id}`, { method: "DELETE" });
      toast("文档已删除");
      await Promise.all([refreshDocuments(), refreshStats()]);
    });
    item.append(remove);
    list.append(item);
  });
}

async function refreshMemories() {
  const memories = await api("/api/memories");
  const list = $("#memory-list");
  list.replaceChildren();
  $("#memory-count").textContent = `${memories.length} 项`;
  if (!memories.length) {
    list.append(emptyItem("暂无长期记忆。主动权始终在你手里。"));
    return;
  }
  const kindNames = { preference: "偏好", fact: "事实", goal: "目标" };
  memories.forEach((memory, index) => {
    const item = documentElement("article", "memory-item");
    item.append(documentElement("span", "item-index", String(index + 1).padStart(2, "0")));
    const body = documentElement("div");
    body.append(documentElement("span", "memory-tag", kindNames[memory.kind] || memory.kind));
    body.append(documentElement("h3", "", memory.content));
    body.append(documentElement("p", "", formatDate(memory.created_at)));
    item.append(body);
    const remove = documentElement("button", "icon-button", "×");
    remove.title = "删除这条记忆";
    remove.addEventListener("click", async () => {
      await api(`/api/memories/${memory.id}`, { method: "DELETE" });
      toast("长期记忆已删除");
      await Promise.all([refreshMemories(), refreshStats()]);
    });
    item.append(remove);
    list.append(item);
  });
}

function documentElement(tag, className = "", text = "") {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text) node.textContent = text;
  return node;
}

function formatDate(value) {
  return new Intl.DateTimeFormat("zh-CN", { month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit" }).format(new Date(value));
}

function renderAnswer(result) {
  $("#answer").classList.remove("empty-state");
  $("#answer").textContent = result.answer;
  const badge = $("#review-badge");
  const labels = { passed: "引用审核通过", insufficient_evidence: "证据不足", needs_review: "需要复核" };
  badge.textContent = labels[result.review.status] || result.review.status;
  badge.className = `badge ${result.review.status === "passed" ? "passed" : "warning"}`;

  const citations = $("#citations");
  citations.replaceChildren();
  result.citations.forEach((citation, index) => {
    const button = documentElement("button", "citation");
    button.append(documentElement("strong", "", `[${index + 1}] ${citation.title}`));
    button.append(documentElement("span", "", `切片 ${citation.ordinal} · 融合分 ${citation.score.toFixed(4)}`));
    button.addEventListener("click", () => openEvidence(citation, index));
    citations.append(button);
  });

  const steps = $("#steps");
  steps.replaceChildren();
  result.steps.forEach((step) => {
    const item = documentElement("li", step.status === "warning" ? "warning" : "");
    item.append(documentElement("strong", "", `${step.role} · ${step.action}`));
    item.append(documentElement("p", "", step.detail));
    item.append(documentElement("small", "", `${step.duration_ms.toFixed(2)} ms / ${step.status}`));
    steps.append(item);
  });
}

function openEvidence(citation, index) {
  $("#evidence-title").textContent = `[${index + 1}] ${citation.title}`;
  $("#evidence-meta").textContent = `${citation.source} · 第 ${citation.ordinal} 个切片 · 文档编号 ${citation.document_id}`;
  $("#evidence-text").textContent = citation.text;
  $("#evidence-dialog").showModal();
}

const demoContent = `# 知屿使用手册

知屿是敖广川的本地优先个人知识工作台。它把文档、证据、记忆、会话和运行轨迹放在同一个本地数据库中，默认不需要外部模型或网络服务。

## 混合检索
知屿先分别计算 BM25 词项相关度与本地特征哈希向量的余弦相关度，再通过倒数排名融合统一排序。词项通道擅长精确术语，向量通道补充字面不完全相同的表达。最终结果保留文档标题、来源、切片序号与原文。

## 记忆边界
短期记忆用于衔接同一会话的最近消息。长期记忆只保存用户主动添加的内容，或用户在问题里明确要求“记住”的内容。用户可以在记忆页面查看与删除任何长期记忆。

## 角色协作
规划员把复合问题拆成研究子任务，检索员执行混合召回并去重，撰写员从证据中选取原文摘录，审核员检查每个事实性条目是否带有有效引用。四个角色共享同一份应用状态。

## 质量评测
离线评测支持检索命中率、倒数排名均值、引用覆盖率、关键词覆盖率与平均延迟。评测数据由问题、期望文档和期望关键词组成，可以重复运行并比较改动前后的结果。`;

const demoCases = [
  { question: "知屿如何融合两种检索信号？", expected_document: "知屿使用手册", expected_keywords: ["BM25", "倒数排名融合"] },
  { question: "长期记忆如何写入？", expected_document: "知屿使用手册", expected_keywords: ["主动", "记住"] },
  { question: "审核员负责什么？", expected_document: "知屿使用手册", expected_keywords: ["引用"] }
];

$("#ask-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const question = $("#question").value.trim();
  const button = $("#ask-submit");
  button.disabled = true;
  button.textContent = "正在研究…";
  try {
    const result = await api("/api/ask", { method: "POST", body: JSON.stringify({ question, session_id: state.sessionId }) });
    state.sessionId = result.session_id;
    renderAnswer(result);
    await Promise.all([refreshStats(), refreshMemories()]);
  } catch (error) { toast(error.message); }
  finally { button.disabled = false; button.innerHTML = "开始研究 <span>↗</span>"; }
});

$$('.example').forEach((button) => button.addEventListener("click", () => {
  $("#question").value = button.dataset.question;
  $("#question").focus();
}));

$("#document-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  try {
    await api("/api/documents", { method: "POST", body: JSON.stringify({
      title: $("#document-title").value,
      source: $("#document-source").value,
      content: $("#document-content").value
    }) });
    event.target.reset();
    $("#document-source").value = "敖广川的个人笔记";
    toast("知识已归档，索引已更新");
    await Promise.all([refreshDocuments(), refreshStats()]);
  } catch (error) { toast(error.message); }
});

$("#load-demo").addEventListener("click", async () => {
  try {
    await api("/api/documents", { method: "POST", body: JSON.stringify({ title: "知屿使用手册", source: "敖广川示例资料", content: demoContent }) });
    toast("示例手册已导入，可以开始提问");
    await Promise.all([refreshDocuments(), refreshStats()]);
  } catch (error) { toast(error.message); }
});

$("#memory-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  try {
    await api("/api/memories", { method: "POST", body: JSON.stringify({ content: $("#memory-content").value, kind: $("#memory-kind").value }) });
    event.target.reset();
    toast("长期记忆已写入");
    await Promise.all([refreshMemories(), refreshStats()]);
  } catch (error) { toast(error.message); }
});

$("#fill-evaluation").addEventListener("click", () => {
  $("#evaluation-cases").value = JSON.stringify(demoCases, null, 2);
});

$("#evaluation-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  try {
    const cases = JSON.parse($("#evaluation-cases").value);
    if (!Array.isArray(cases)) throw new Error("评测内容必须是 JSON 数组");
    const report = await api("/api/evaluate", { method: "POST", body: JSON.stringify({ cases }) });
    const metrics = report.metrics;
    $("#metric-hit").textContent = percent(metrics.retrieval_hit_rate);
    $("#metric-mrr").textContent = metrics.mrr === null ? "—" : metrics.mrr.toFixed(2);
    $("#metric-citation").textContent = percent(metrics.citation_coverage);
    $("#metric-keyword").textContent = percent(metrics.keyword_coverage);
    const details = $("#evaluation-details");
    details.replaceChildren();
    report.details.forEach((detail) => {
      const item = documentElement("article", "evaluation-case");
      item.append(documentElement("strong", "", detail.question));
      item.append(documentElement("p", "", `命中：${detail.retrieval_hit ? "是" : "否"} · 引用：${percent(detail.citation_coverage)} · 关键词：${percent(detail.keyword_coverage)} · ${detail.latency_ms} ms`));
      details.append(item);
    });
    await refreshStats();
  } catch (error) { toast(error.message); }
});

function percent(value) { return value === null || value === undefined ? "—" : `${Math.round(value * 100)}%`; }

$$('.nav-item').forEach((button) => button.addEventListener("click", () => switchView(button.dataset.view)));
$("#close-dialog").addEventListener("click", () => $("#evidence-dialog").close());
$("#evidence-dialog").addEventListener("click", (event) => { if (event.target === $("#evidence-dialog")) $("#evidence-dialog").close(); });

async function initialize() {
  switchView(location.hash.slice(1) || "ask");
  $("#evaluation-cases").value = JSON.stringify(demoCases, null, 2);
  try {
    await api("/api/health");
    $(".health").classList.add("online");
    $("#health-text").textContent = "本地服务已就绪";
    await Promise.all([refreshStats(), refreshDocuments(), refreshMemories()]);
  } catch (error) {
    $("#health-text").textContent = "服务连接失败";
    toast(error.message);
  }
}

initialize();
