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
      ? "——这个浏览器没有那个学习者的密钥，请到「学习台」页登记一次"
      : "";
  node.append(el("div", { class: "error", text: `出错了${code}：${error.message}${hint}` }));
}

/**显示一条普通提示。 */
export function showNotice(node, message, kind = "") {
  clear(node);
  node.append(el("div", { class: `notice ${kind}`.trim(), text: message }));
}

/**
 * 把一次作答的评估画出来--**旅程与会话页共用这一份** ✓✓(ADR-0015 ✓✓)。
 *
 * **判定只有三态** ✓✓(对 / 错 / 判不了 ✓✓),**「判不了」不许折算成对或错**
 * ✓✓(ADR-0023 ✓✓);**判不了也没有分数** ✗✗--**而那也不是 0** ✗✗ ✓✓。
 *
 * @param {HTMLElement} node 画到哪儿(会被清空)。
 * @param {any} data 一次作答的反馈:verdict / score / feedback / criteria / attempt。
 */
export function renderFeedback(node, data) {
  clear(node);
  node.append(
    el("div", { class: "item-title" }, [
      el("strong", { text: GRADING_LABELS[data.verdict] || data.verdict }),
      data.score === null || data.score === undefined
        ? el("span", { class: "muted small", text: "没有分数" })
        : el("span", { class: "tag on", text: `${Math.round(data.score * 100)} 分` }),
      el("span", { class: "muted small", text: `第 ${data.attempt} 次尝试` }),
    ]),
  );
  node.append(el("p", { text: data.feedback }));
  for (const criterion of data.criteria || []) {
    node.append(
      el("div", { class: "criterion" }, [
        el("div", { class: "head" }, [
          el("strong", { text: criterion.name || criterion.criterion_id }),
          el("span", { class: "tag", text: GRADING_LABELS[criterion.verdict] || criterion.verdict }),
          el("span", { class: "muted small", text: `权重 ${Math.round(criterion.weight * 100)}%` }),
        ]),
        criterion.feedback ? el("p", { class: "small", text: criterion.feedback }) : null,
        el("div", { class: "bar" }, [
          el("span", { style: `width:${Math.round(criterion.score * 100)}%` }),
        ]),
      ]),
    );
  }
}

/**任务事件的种类--**服务端每条事件都带名字** ✓✓--**客户端按名字听** ✓✓ ✓✓。 */
export const TASK_EVENT_KINDS = [
  "queued",
  "started",
  "progress",
  "waiting_confirmation",
  "confirmed",
  "rejected",
  "cancelled",
  "succeeded",
  "failed",
];

/****到这些种类，服务端就收尾了** ✓✓--**客户端要主动关流** ✓✓（ADR-0095 ✓✓）✓✓。 */
export const QUIESCENT_EVENT_KINDS = [
  "waiting_confirmation",
  "succeeded",
  "failed",
  "rejected",
  "cancelled",
];

/**
 * 读一条任务事件流--**EventSource + 一次性票据** ✓✓（ADR-0095 ✓✓）。
 *
 * **EventSource 带不了 Authorization 头** ✗✗--**凭证进不了请求** ✗✗--
 * **把密钥放进查询串也不行** ✗✗（**会进日志、进浏览器历史、进 Referer** ✓✓，
 * ADR-0070 ✓✓）。**所以先换一张一次性票** ✓✓，**再用票开流** ✓✓--
 * **密钥本身始终不进 URL** ✓✓ ✓✓。
 *
 * **票只用一次** ✓✓--**流结束（或到终态/等人确认）就把连接关掉** ✓✓--
 * **要重订就再调一次**（会换一张新票 ✓✓）✓✓。
 *
 * @param {string} url 事件流地址（不带查询串）✓✓。
 * @param {(kind: string, payload: any) => unknown} onEvent 每条事件 ✓✓。
 * @param {{after?: number, kinds?: string[], signal?: AbortSignal}} [options] ✓✓。
 * @returns {Promise<void>} **流结束就 resolve** ✓✓；**开不成或中途被拒就 reject**
 *   ✓✓ ✓✓。
 */
export async function streamEvents(url, onEvent, options = {}) {
  const { after = 0, kinds = [], signal } = options;
  if (signal && signal.aborted) {
    return;
  }
  // **换票要带凭证头** ✓✓--**`api()` 自己会加** ✓✓；**它也会加 `/api/v1`** ✓✓--
  // **所以路径要先去掉那个前缀** ✗✗（不去就是 `/api/v1/api/v1/...`）✓✓。
  const path = url.startsWith(API) ? url.slice(API.length) : url;
  const { ticket } = await api(`${path}/ticket`, { method: "POST" });
  await new Promise((resolve, reject) => {
    const source = new EventSource(
      `${url}?ticket=${encodeURIComponent(ticket)}&after=${after}`,
    );
    let settled = false;
    const settle = (error) => {
      if (settled) {
        return;
      }
      settled = true;
      // **关掉就不能再重连** ✓✓--**票已经用掉了** ✗✗ ✓✓。
      source.close();
      if (error) {
        reject(error);
      } else {
        resolve();
      }
    };
    if (signal) {
      signal.addEventListener("abort", () => settle(null));
    }
    for (const kind of kinds) {
      source.addEventListener(kind, (event) => {
        let payload = null;
        try {
          payload = JSON.parse(event.data);
        } catch {
          payload = null;
        }
        Promise.resolve(onEvent(kind, payload)).catch((error) => settle(error));
        if (QUIESCENT_EVENT_KINDS.includes(kind)) {
          // **服务端到这儿就收尾了** ✓✓--**不关的话浏览器会自动重连** ✗✗--
          // **而票已经用掉了** ✗✗--**那会是一个 401** ✗✗ ✓✓。
          settle(null);
        }
      });
    }
    source.onerror = () => {
      // **被拒（票无效 / 已用过 / 过期）是 CLOSED** ✓✓--**重连不了** ✓✓--
      // **那是失败** ✗✗；**连接断了是 CONNECTING** ✓✓--**流到此为止** ✓✓ ✓✓。
      const refused = source.readyState === EventSource.CLOSED;
      settle(refused ? new Error("事件流被拒绝了（票据可能已失效）") : null);
    };
  });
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

/**有没有凭证——学习者与密钥两样都要有。 */
export function hasCredential() {
  return Boolean(currentLearner()) && Boolean(currentApiKey());
}

/**
 * 这一页的上下文：地址参数优先，其次记住的目标（目标带着学习者与课程）。
 *
 * **只有缺学习者或课程时才去问目标** ✓✓--**两样都有就不必多发一次请求** ✓✓--
 * **代价是这时拿不到目标陈述** ✗✗--**上下文条上显示目标标识** ✓✓ ✓✓。
 *
 * @param {string} search 地址里的查询串（页面传 location.search）。
 * @returns {Promise<{goal: string, goalStatement: string, learner: string, course: string}>}
 *   这一页的上下文 ✓✓。
 */
export async function resolveContext(search) {
  const params = new URLSearchParams(search || "");
  const goal = params.get("goal") || currentGoal();
  let learner = params.get("learner") || currentLearner();
  let course = params.get("course") || "";
  let goalStatement = "";
  if (goal && (!learner || !course)) {
    try {
      const record = await api(`/goals/${encodeURIComponent(goal)}`);
      goalStatement = record.statement || "";
      learner = learner || record.learner_id;
      course = course || record.course_id;
    } catch (error) {
      if (error instanceof ApiError && error.status === 404) {
        // 目标没了：别让它一直指着空气。
        localStorage.removeItem("aglc.goal");
        return { goal: "", goalStatement: "", learner, course };
      }
      throw error; // 401 要冒上去——页面要说人话。
    }
  }
  return { goal, goalStatement, learner, course };
}

/**把上下文画进上下文条，并接上「切换」。 */
export function renderContext(context) {
  document.getElementById("context-learner").textContent = `当前学习者：${context.learner}`;
  document.getElementById("context-goal").textContent = context.goal
    ? `目标：${context.goalStatement || context.goal}`
    : "目标：还没有";
  document.getElementById("context-course").textContent = context.course
    ? `课程：${context.course}`
    : "课程：还不知道";
  document.getElementById("context-bar").hidden = false;
  document.getElementById("context-empty").hidden = true;
  // **用 onclick 不用 addEventListener** ✓✓--**「刷新」会重画一次** ✓✓--**监听
  // 不能越挂越多** ✗✗ ✓✓。
  document.getElementById("context-switch").onclick = switchLearner;
}

/**没有凭证：一行提示 + 一个去学习台的链接，别的都不画、不请求。 */
export function renderNoCredential() {
  document.getElementById("context-bar").hidden = true;
  document.getElementById("context-empty").hidden = false;
  document.getElementById("page-body").hidden = true;
  document.getElementById("page-empty").hidden = true;
}

/**「切换」：把这台机器上记着的三样都抹掉，回到学习台。 */
export function switchLearner() {
  setApiKey("");
  setCurrentLearner("");
  localStorage.removeItem("aglc.goal");
  location.href = "/ui/index.html";
}

/**诊断判定的三态--**会 / 不会 / 未判定** ✓✓（ADR-0023 ✓✓）。 */
export const VERDICT_LABELS = {
  known: "会",
  gap: "不会",
  unknown: "未判定",
};
/**判官对一次作答的结论--**对 / 错 / 判不了** ✓✓。 */
export const GRADING_LABELS = {
  correct: "对",
  incorrect: "错",
  undecided: "判不了",
};
/**依据里的对错 → 判定 ✓✓--**「判不了」不许折算成对或错** ✓✓（ADR-0023 ✓✓）。 */
export const VERDICT_BY_GRADING = {
  correct: "known",
  incorrect: "gap",
  undecided: "unknown",
};
/**判定 → 依据里的对错 ✓✓--**「会」意味着答对** ✓✓。 */
export const GRADING_BY_VERDICT = {
  known: "correct",
  gap: "incorrect",
  unknown: "undecided",
};
