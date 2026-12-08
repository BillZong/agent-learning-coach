// 共用的前端工具：API 客户端、DOM 小工具、当前学习者/目标的记忆。
//
// **为什么自己写而不是引框架** ✓✓：这个界面只有四个页面 ✓✓——
// **引一个框架要带构建步骤与依赖树** ✗✗，**而这里要做的是「把 API 讲给��看」**
// ✓✓。**多写几百行 JS 换掉一整条工具链** ✓✓，**这笔账划算** ✓✓。
//
// **为什么要自己包一层 fetch** ✓✓：**后端的错误体是统一的** ✓✓
// （`{"error": {"code", "message", "detail"}}` ✓✓），**前端要把它变成一个能
// 抛的异常** ✗✗，**而不是各处 `if (!res.ok)` 判一遍** ✗✗ ✓✓。

export const API = "/api/v1";

export class ApiError extends Error {
  /**后端返回的错误。 */
  constructor(status, code, message, detail) {
    super(message);
    this.status = status;
    this.code = code;
    this.detail = detail;
  }
}

/**
 * 调一次 API。
 *
 * @param {string} path 相对于 `/api/v1` 的路径。
 * @param {{method?: string, body?: unknown, key?: string}} options 请求选项。
 *   `key` 是**这一次要用的那把密钥**——登录时手里拿着的可能是另一把。
 * @returns {Promise<any>} 响应体。
 */
export async function api(path, options = {}) {
  const init = { method: options.method || "GET", headers: {} };
  const key = options.key || currentApiKey();
  if (key) {
    init.headers["Authorization"] = `Bearer ${key}`;
  }
  if (options.body !== undefined) {
    init.headers["Content-Type"] = "application/json";
    init.body = JSON.stringify(options.body);
  }
  const response = await fetch(API + path, init);
  if (!response.ok) {
    throw await toError(response);
  }
  if (response.status === 204) {
    return null;
  }
  return response.json();
}

/**把错误响应变成一个能抛的异常。 */
async function toError(response) {
  let payload = null;
  try {
    payload = await response.json();
  } catch {
    payload = null;
  }
  const error = (payload && payload.error) || {};
  return new ApiError(
    response.status,
    error.code || "unknown",
    error.message || `请求失败（${response.status}）`,
    error.detail,
  );
}

/**建一个元素。 */
export function el(tag, props = {}, children = []) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(props)) {
    if (key === "class") {
      node.className = value;
    } else if (key === "text") {
      node.textContent = value;
    } else if (key.startsWith("on")) {
      node.addEventListener(key.slice(2).toLowerCase(), value);
    } else if (value !== undefined && value !== null) {
      node.setAttribute(key, value);
    }
  }
  for (const child of [].concat(children)) {
    if (child === null || child === undefined) {
      continue;
    }
    node.append(child.nodeType ? child : document.createTextNode(String(child)));
  }
  return node;
}

/**清空一个容器。 */
export function clear(node) {
  while (node.firstChild) {
    node.removeChild(node.firstChild);
  }
}

/**把一条错误显示出来。 */
export function showError(node, error) {
  clear(node);
  const code = error instanceof ApiError ? `（${error.code}）` : "";
  const hint =
    error instanceof ApiError && error.status === 401
      ? "——这个浏览器没有那个学习者的密钥，请到「学习目标」页登记一次"
      : "";
  node.append(el("div", { class: "error", text: `出错了${code}：${error.message}${hint}` }));
}

/**显示一条普通提示。 */
export function showNotice(node, message, kind = "") {
  clear(node);
  node.append(el("div", { class: `notice ${kind}`.trim(), text: message }));
}

/**当前的学习者标识。 */
export function currentLearner() {
  return localStorage.getItem("aglc.learner") || "";
}

/**记住当前的学习者。 */
export function setCurrentLearner(id) {
  localStorage.setItem("aglc.learner", id);
}

/**
 * 当前学习者的凭证。
 *
 * 学习者作用域的端点都要凭证（ADR-0070）——**密钥只在登记那一刻给一次**，
 * 所以这个浏览器得自己留着它。
 */
export function currentApiKey() {
  return localStorage.getItem("aglc.apikey") || "";
}

/**记住（或忘掉）当前学习者的凭证。 */
export function setApiKey(key) {
  if (key) {
    localStorage.setItem("aglc.apikey", key);
  } else {
    localStorage.removeItem("aglc.apikey");
  }
}

/**当前的目标标识。 */
export function currentGoal() {
  return localStorage.getItem("aglc.goal") || "";
}

/**记住当前的目标。 */
export function setCurrentGoal(id) {
  localStorage.setItem("aglc.goal", id);
}

/**
 * 进度页的链接——**带上已经知道的上下文** ✓✓。
 *
 * **进度的身份是「（学习者, 课程）」这一对** ✓✓（ADR-0018 ✓✓）--**页面知道
 * 谁在看谁，就把谁带过去** ✓✓--**「点进去看到的是空的」是死胡同** ✗✗ ✓✓。
 *
 * **只给目标标识也行** ✓✓--**目标正好带着这一对** ✓✓--**计划页只有目标**
 * ✓✓ ✓✓。
 *
 * @param {{learner?: string, course?: string, goal?: string}} context 已知上下文 ✓✓。
 * @returns {string} 带参数的进度页地址 ✓✓。
 */
export function progressHref(context) {
  const params = new URLSearchParams();
  if (context.learner) {
    params.set("learner", context.learner);
  }
  if (context.course) {
    params.set("course", context.course);
  }
  if (context.goal) {
    params.set("goal", context.goal);
  }
  const query = params.toString();
  return query ? `/ui/progress.html?${query}` : "/ui/progress.html";
}

/**把时间戳写成「几月几号几点」。 */
export function formatTime(at) {
  if (!at) {
    return "";
  }
  const date = new Date(at * 1000);
  const pad = (value) => String(value).padStart(2, "0");
  return `${date.getMonth() + 1} 月 ${date.getDate()} 日 ${pad(date.getHours())}:${pad(
    date.getMinutes(),
  )}`;
}

/**学习状态的中文说法 ✓✓——**与领域层的状态词表一一对应** ✓✓。 */
export const STATE_LABELS = {
  not_started: "未开始",
  in_progress: "学习中",
  learned: "已学会",
};

/**
 * 会话页的链接--**带上已经知道的上下文** ✓✓（与 ``progressHref`` 同一路子 ✓✓）。
 *
 * **页面之间传上下文不靠人抄** ✓✓（ADR-0081 ✓✓）--**复习那条链接要带上那个
 * 知识点** ✓✓，**「下一步」那条只带学习者与课程** ✓✓--**要学哪个点由学习者
 * 在会话页挑** ✓✓ ✓✓。
 *
 * @param {{learner?: string, course?: string, point?: string}} context 已知上下文 ✓✓。
 * @returns {string} 带参数的会话页地址 ✓✓。
 */
export function sessionHref(context) {
  const params = new URLSearchParams();
  if (context.learner) {
    params.set("learner", context.learner);
  }
  if (context.course) {
    params.set("course", context.course);
  }
  if (context.point) {
    params.set("point", context.point);
  }
  const query = params.toString();
  return query ? `/ui/session.html?${query}` : "/ui/session.html";
}

/**闭环六段--**顺序就是学习动线的顺序** ✓✓。 */
export const RAIL_SEGMENTS = ["诊断", "计划", "学习", "练习", "评估", "调整"];

/**
 * 闭环六段各自的状态：done / current / todo ✓✓。
 *
 * **只用 ``GET /dashboard`` 已经给的字段** ✓✓--**不问别的端点** ✓✓--**不新增
 * 字段** ✓✓ ✓✓。
 *
 * - 诊断 done：计划里记着诊断，或已经有知识点不是「未开始」 ✓✓--**诊断会把判定
 *   同步进进度** ✓✓（ADR-0027 ✓✓）✓✓；
 * - 计划 done：``board.plan`` 非空 ✓✓；
 * - 学习 done：有计划，且下一步不是「要学的新单元」 ✓✓--**复习单元、薄弱点、
 *   学完了、什么都没有都算学完** ✓✓ ✓✓；
 * - 练习 done：有点留下了依据（``point.evidence`` 非空） ✓✓；
 * - 评估 done：有点有掌握度估计（``point.mastery`` 非空--**「不知道」不是 0** ✓✓，
 *   ADR-0023 ✓✓）✓✓；
 * - 调整 done：计划改过（``board.changes`` 多于一个版本--**首版不算调整** ✓✓）
 *   ✓✓。
 *
 * ``current`` 是第一个没做完的段 ✓✓；六段都做完就没有 current ✓✓。
 *
 * @param {any} board 看板响应体 ✓✓。
 * @returns {{name: string, state: string}[]} 六段与它们的状态 ✓✓。
 */
export function railStates(board) {
  const plan = (board && board.plan) || null;
  const points = (board && board.points) || [];
  const step = (board && board.next_step) || {};
  const changes = (board && board.changes) || [];
  const diagnosed =
    Boolean(plan && plan.plan && plan.plan.diagnosis_id) ||
    points.some((point) => point.state && point.state !== "not_started");
  const planned = Boolean(plan);
  const learning = planned && !(step.kind === "unit" && step.unit_kind === "learn");
  const practiced = points.some((point) => (point.evidence || []).length > 0);
  const assessed = points.some((point) => point.mastery !== null && point.mastery !== undefined);
  const adjusted = changes.length > 1;
  const done = [diagnosed, planned, learning, practiced, assessed, adjusted];
  const current = done.indexOf(false);
  return RAIL_SEGMENTS.map((name, index) => ({
    name,
    state: done[index] ? "done" : index === current ? "current" : "todo",
  }));
}

/**任务状态的中文说法。 */
export const TASK_LABELS = {
  queued: "排队中",
  running: "在跑",
  waiting_confirmation: "等你点头",
  succeeded: "做完了",
  failed: "失败了",
  cancelled: "已叫停",
  rejected: "你说了不",
};
