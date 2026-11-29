const colors = ["#4c7ce2", "#c77238", "#27866f", "#976acb", "#9a7820", "#3581a5", "#b95381"];
const usdFormat = new Intl.NumberFormat("en-US", { style: "currency", currency: "USD" });
const percent = new Intl.NumberFormat("en-US", { style: "percent", maximumFractionDigits: 1 });
const amountPattern = /^\d+(?:\.\d+)?$/;
const chatPattern = /^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/;
const refreshTool = "refresh_chat_spend";
const svg = "http://www.w3.org/2000/svg";

function requireAmount(value) {
  if (typeof value !== "string" || !amountPattern.test(value) || value.length > 750) {
    throw new Error("Invalid spend amount");
  }
  return value;
}

export function dollars(value, compact = false) {
  const [whole, decimals = ""] = requireAmount(value).split(".");
  const digits = compact && (BigInt(whole) > 0n || /[1-9]/.test(decimals.slice(0, 2))) ? 2 : 6;
  if (BigInt(whole) === 0n && !/[1-9]/.test(decimals.slice(0, digits)) &&
      /[1-9]/.test(decimals.slice(digits))) return "<$0.000001";
  const scale = 10n ** BigInt(digits);
  const padded = decimals.padEnd(digits + 1, "0");
  const units = BigInt(whole) * scale + BigInt(padded.slice(0, digits)) +
    (Number(padded[digits]) >= 5 ? 1n : 0n);
  const fraction = String(units % scale).padStart(digits, "0").replace(/0+$/, "").padEnd(2, "0");
  return usdFormat.format(units / scale).replace(/\.00$/, "." + fraction);
}

function validName(value) { return value === null || (typeof value === "string" && !!value.trim()); }
function validCount(value) { return Number.isSafeInteger(value) && value >= 0; }
function isAmount(value) {
  try { requireAmount(value); return true; } catch { return false; }
}

export function decode(result) {
  const envelope = result?._meta?.chatSpend;
  if (envelope?.status !== "ok") throw new Error("Chat spend unavailable");
  const data = envelope.snapshot;
  if (!data || !chatPattern.test(data.thread_id) || !Array.isArray(data.models) ||
      ![data.reported_calls, data.plan_calls, data.unavailable_calls].every(
        (count) => Number.isSafeInteger(count) && count >= 0,
      )) throw new Error("Invalid spend snapshot");
  for (const record of [data, ...(Array.isArray(data.subagents) ? data.subagents : [])]) {
    for (const field of ["subscription_usd", "full_usd"]) {
      if (Object.hasOwn(record, field)) requireAmount(record[field]);
    }
  }
  const history = data.history;
  if (history !== undefined) {
    if (!history || !validCount(history.responses) || !validCount(history.token_only)) {
      throw new Error("Invalid historical usage");
    }
    for (const field of ["recovered_calls", "reconciled_calls", "overlap_calls", "unrecovered_calls"]) {
      if (!validCount(history[field])) throw new Error("Invalid historical usage count");
    }
    if (history.overlap_calls > 0) requireAmount(history.overlap_usd);
    if (Object.hasOwn(history, "historical_plan_usd")) requireAmount(history.historical_plan_usd);
  }
  const effortRows = (rows) => {
    if (!Array.isArray(rows)) throw new Error("Invalid efforts");
    return rows.map((row) => {
      if (!validName(row.model) || !validName(row.effort) || !validCount(row.calls)) {
        throw new Error("Invalid effort row");
      }
      return { ...row, usd: requireAmount(row.usd) };
    });
  };
  const efforts = effortRows(data.efforts ?? []);
  const validRouted = (routed) => Array.isArray(routed) && !routed.some((row) => !validName(row.route) || !validName(row.model) ||
      ![row.calls, row.reported_calls, row.plan_calls, row.unavailable_calls].every(validCount) ||
      row.calls !== row.reported_calls + row.plan_calls + row.unavailable_calls ||
      (row.usd !== null && !isAmount(row.usd)) ||
      (Object.hasOwn(row, "subscription_usd") && !isAmount(row.subscription_usd)));
  const routed = data.routed_attempts ?? [];
  if (!validRouted(routed)) throw new Error("Invalid request attempts");
  const subagents = data.subagents ?? [];
  if (!Array.isArray(subagents)) throw new Error("Invalid subagents");
  for (const row of subagents) {
    if (!chatPattern.test(row.thread_id) || !Array.isArray(row.models) ||
        (row.total_usd !== null && !isAmount(row.total_usd)) ||
        row.models.some((entry) => !validName(entry.model) || !isAmount(entry.usd))) {
      throw new Error("Invalid subagent");
    }
    effortRows(row.efforts ?? []);
    if (!validRouted(row.routed_attempts ?? []) ||
        ![row.reported_calls ?? 0, row.plan_calls ?? 0, row.unavailable_calls ?? 0].every(validCount)) {
      throw new Error("Invalid subagent attempts");
    }
  }
  const total = data.total_usd === null ? null : requireAmount(data.total_usd);
  const models = data.models.map(({ model, usd }) => {
    if (model !== null && (typeof model !== "string" || !model.trim())) throw new Error("Invalid model");
    return { model, usd: requireAmount(usd) };
  });
  // Compare and divide integer units on a common scale before rendering.
  const values = [total ?? "0", ...models.map(({ usd }) => usd)].map((value) => value.split("."));
  const precision = values.reduce((max, [, decimal = ""]) => Math.max(max, decimal.length), 0);
  const [denominator, ...units] = values.map(([whole, decimal = ""]) =>
    BigInt(whole + decimal.padEnd(precision, "0")),
  );
  if (denominator !== units.reduce((sum, value) => sum + value, 0n) ||
      (total === null) !== (data.reported_calls === 0) ||
      (models.length === 0) !== (total === null)) throw new Error("Invalid spend breakdown");
  const series = models.map((entry, index) => ({
    ...entry, units: units[index],
    fraction: denominator ? Number(units[index] * 1_000_000n / denominator) / 1_000_000 : 0,
  })).sort((a, b) => {
    if (a.units === b.units) return (a.model ?? "").localeCompare(b.model ?? "");
    return a.units > b.units ? -1 : 1;
  });
  return { ...data, efforts, routed_attempts: routed, subagents, positive: denominator > 0n, total, series };
}

function counts(count, name) {
  return `${name} · ${count} ${count === 1 ? "call" : "calls"}`;
}

export function makeView(doc) {
  const byId = (id) => doc.getElementById(id);
  const status = byId("status");
  let last;
  function write(id, label) {
    const element = byId(id);
    element.hidden = !label;
    element.textContent = label;
  }
  function appendEstimate(element, amount, label) {
    const value = doc.createElement("s");
    value.textContent = "~" + dollars(amount);
    const info = doc.createElement("abbr");
    info.textContent = "(i)";
    info.title = "Estimated at OpenAI standard text API rates. See Methodology and sources.";
    element.append(value, " ", info, " · " + label);
  }
  function tableRow(values) {
    const row = doc.createElement("tr");
    values.forEach((value, index) => {
      const cell = doc.createElement(index ? "td" : "th");
      if (!index) cell.scope = "row";
      cell.textContent = String(value);
      row.append(cell);
    });
    return row;
  }
  const modelName = (name) => name ?? "Model unavailable";
  const effortName = (name) => name ?? "Unavailable";
  const sourceName = (route) => ({ openrouter: "OpenRouter", openai: "ChatGPT plan", bedrock: "Bedrock" })[route] ??
    route ?? "Source unavailable";
  return (snapshot, paused) => {
    byId("retry").hidden = !paused;
    const partial = snapshot?.total != null && snapshot.unavailable_calls > 0;
    const label = paused ? (snapshot ? "Updates paused" : "Couldn’t load spend for this chat.") : "";
    const message = [partial && "Some tracked costs are unavailable.", label].filter(Boolean).join(" ");
    if (status.textContent !== message) status.textContent = message;
    if (!snapshot) {
      byId("full").hidden = true;
      byId("history").hidden = true;
      byId("total").textContent = paused ? "Chat spend unavailable" : "Checking chat spend…";
      for (const id of ["basis", "coverage", "breakdown", "plan", "unknown", "prompts", "activity", "effort-section", "subagent-section", "methodology"]) byId(id).hidden = true;
      byId("models").replaceChildren();
      byId("chart").replaceChildren();
      last = undefined;
      return;
    }
    if (snapshot === last) return;
    last = snapshot;
    const { total, positive, series } = snapshot;
    byId("total").textContent = total !== null ? dollars(total, true) + " USD" :
      snapshot.unavailable_calls || snapshot.history?.unrecovered_calls ? "Cost unavailable" :
        snapshot.plan_calls ? "Plan usage" : "No tracked usage";
    const full = byId("full");
    full.replaceChildren();
    full.hidden = snapshot.full_usd === undefined;
    if (!full.hidden) {
      appendEstimate(full, snapshot.full_usd, "Total at API rates, including subscription usage");
      if (total === null && !snapshot.unavailable_calls && !snapshot.history?.unrecovered_calls &&
          !snapshot.history?.overlap_calls && !snapshot.history?.token_only) byId("total").textContent = "$0.00 USD";
    }
    const history = byId("history");
    history.hidden = snapshot.history === undefined;
    history.replaceChildren();
    if (!history.hidden) {
      const { responses, token_only, recovered_calls, reconciled_calls, overlap_calls, unrecovered_calls,
        overlap_usd, historical_plan_usd } = snapshot.history;
      const paragraph = (label) => {
        const item = doc.createElement("p");
        item.textContent = label;
        history.append(item);
        return item;
      };
      paragraph(`${responses.toLocaleString()} responses found in retained Codex history.`);
      if (token_only) paragraph(`${token_only.toLocaleString()} tokens lack a usable price breakdown.`);
      if (recovered_calls || reconciled_calls) {
        paragraph(`${recovered_calls + reconciled_calls} recovered OpenRouter charges are included above.`);
      }
      if (overlap_calls) {
        paragraph(`${overlap_calls} OpenRouter charges (${dollars(overlap_usd, true)}) may overlap with Router records.`);
      }
      if (unrecovered_calls) paragraph(`${unrecovered_calls} OpenRouter charges still need provider records.`);
      if (historical_plan_usd !== undefined) {
        appendEstimate(paragraph("OpenAI history · "), historical_plan_usd, "May overlap with tracked usage");
      }
    }
    byId("basis").hidden = total === null;
    byId("coverage").hidden = !history.hidden;
    byId("breakdown").hidden = !series.length;
    const draw = positive && series.filter(({ units }) => units > 0n).length > 1 && series.length <= colors.length;
    const rings = [];
    let offset = 0;
    const rows = series.map(({ model, usd, units, fraction }, i) => {
      const row = doc.createElement("tr");
      const name = doc.createElement("th");
      name.scope = "row";
      if (draw) {
        const key = doc.createElement("span");
        key.className = "key";
        key.style.backgroundColor = colors[i];
        key.setAttribute("aria-hidden", "true");
        name.append(key);
        const ring = doc.createElementNS(svg, "circle");
        for (const [key, value] of Object.entries({ cx: 18, cy: 18, r: 15.915494, fill: "none",
          stroke: colors[i], "stroke-width": 5, "stroke-dasharray": `${fraction * 100} 100`,
          "stroke-dashoffset": -offset, transform: "rotate(-90 18 18)" })) ring.setAttribute(key, value);
        offset += fraction * 100;
        rings.push(ring);
      }
      name.append(model ?? "Model unavailable");
      const price = doc.createElement("td");
      price.textContent = dollars(usd);
      const share = doc.createElement("td");
      share.textContent = !positive ? "—" : units > 0n && fraction < .001 ? "<0.1%" : percent.format(fraction);
      if (!positive) share.setAttribute("aria-label", "Not applicable");
      const attempts = doc.createElement("td");
      attempts.textContent = snapshot.efforts.length ? String(snapshot.efforts
        .filter((entry) => entry.model === model).reduce((sum, entry) => sum + entry.calls, 0)) : "Unavailable";
      const prompts = doc.createElement("td");
      prompts.textContent = "Unavailable";
      row.append(name, price, share, attempts, prompts);
      return row;
    });
    byId("models").replaceChildren(...rows);
    byId("chart").replaceChildren(...rings);
    byId("chart").hidden = !draw;
    byId("prompts").hidden = false;
    byId("methodology").hidden = false;
    byId("activity").hidden = !snapshot.routed_attempts.length;
    byId("attempts").replaceChildren(...snapshot.routed_attempts.map((entry) => tableRow([
      sourceName(entry.route), modelName(entry.model), entry.calls, entry.reported_calls,
      entry.plan_calls, entry.unavailable_calls,
    ])));
    byId("effort-section").hidden = !snapshot.efforts.length;
    byId("efforts").replaceChildren(...snapshot.efforts.map((entry) => tableRow([
      modelName(entry.model), effortName(entry.effort), dollars(entry.usd), entry.calls,
    ])));
    byId("subagent-section").hidden = !snapshot.subagents.length;
    byId("subagents").replaceChildren(...snapshot.subagents.map((entry, index) => {
      const section = doc.createElement("section");
      const heading = doc.createElement("h3");
      const headline = entry.total_usd !== null ? dollars(entry.total_usd) + " reported USD" :
        entry.plan_calls && !entry.unavailable_calls ? "Usage included in subscription" : "Cost unavailable";
      heading.textContent = `Subagent ${index + 1}: ${headline}`;
      section.append(heading);
      const models = doc.createElement("p");
      models.textContent = entry.models.length ? entry.models.map((item) =>
        `${modelName(item.model)}: ${dollars(item.usd)} reported USD`).join("; ") : "No reported model charges";
      section.append(models);
      for (const item of entry.routed_attempts ?? []) {
        const activity = doc.createElement("p");
        const categories = [];
        if (item.reported_calls) categories.push(`${item.reported_calls} reported`);
        if (item.plan_calls) categories.push(`${item.plan_calls} included in subscription`);
        if (item.unavailable_calls) categories.push(`${item.unavailable_calls} cost unavailable`);
        activity.textContent = `${sourceName(item.route)}; ${modelName(item.model)}: ${item.calls} request ${item.calls === 1 ? "attempt" : "attempts"}` +
          ` (${categories.join("; ")})`;
        section.append(activity);
        if (item.subscription_usd !== undefined) {
          const included = doc.createElement("p");
          appendEstimate(included, item.subscription_usd, "Usage included in subscription");
          section.append(included);
        }
      }
      if (entry.efforts?.length) {
        const effort = doc.createElement("p");
        effort.textContent = "Requested effort: " + entry.efforts.map((item) =>
          `${modelName(item.model)} / ${effortName(item.effort)}: ${dollars(item.usd)} (${item.calls} reported attempts)`
        ).join("; ");
        section.append(effort);
      }
      return section;
    }));
    write("plan", snapshot.plan_calls ? counts(snapshot.plan_calls, "Usage included in subscription") : "");
    if (snapshot.subscription_usd !== undefined) {
      byId("plan").append(" · ");
      appendEstimate(byId("plan"), snapshot.subscription_usd, "API equivalent");
    }
    write("unknown", snapshot.unavailable_calls ? counts(snapshot.unavailable_calls, "Cost unavailable") : "");
  };
}

export function connect(win, doc, render) {
  const parent = win.parent;
  let nextId = 0;
  const pending = new Map();
  let timer;
  let snapshot;
  let thread;
  let fingerprint;
  let checking = false;
  let ready = false;
  let closed = false;
  let failures = 0;

  function post(message) {
    parent.postMessage({ jsonrpc: "2.0", ...message }, "*");
  }

  function call(method, params) {
    const id = ++nextId;
    return new Promise((resolve, reject) => {
      const timeout = win.setTimeout(() => {
        pending.delete(id);
        reject(new Error("Codex did not respond"));
      }, 10_000);
      pending.set(id, { resolve, reject, timeout });
      post({ id, method, params });
    });
  }

  function accept(result) {
    const data = decode(result);
    if (thread && data.thread_id !== thread) {
      snapshot = undefined;
      fingerprint = undefined;
      throw new Error("Chat changed");
    }
    thread = data.thread_id;
    const key = JSON.stringify(result._meta.chatSpend.snapshot);
    if (key !== fingerprint) {
      snapshot = data;
      fingerprint = key;
    }
    failures = 0;
    render(snapshot, false);
  }

  function schedule() {
    win.clearTimeout(timer);
    if (ready && !closed && !doc.hidden) {
      timer = win.setTimeout(refresh, Math.min(30_000, 3_000 * 2 ** failures));
    }
  }

  async function refresh() {
    if (!ready || checking || closed || doc.hidden) return;
    win.clearTimeout(timer);
    checking = true;
    try {
      const result = await call("tools/call", { name: refreshTool, arguments: {} });
      if (!closed) accept(result);
    } catch {
      if (!closed) {
        failures += 1;
        render(snapshot, true);
      }
    } finally {
      checking = false;
      schedule();
    }
  }

  function dispose() {
    closed = true;
    win.clearTimeout(timer);
    for (const { timeout, reject } of pending.values()) {
      win.clearTimeout(timeout);
      reject(new Error("Panel closed"));
    }
    pending.clear();
  }

  function message(event) {
    const data = event.data;
    if (event.source !== parent || data?.jsonrpc !== "2.0") return;
    const wait = pending.get(data.id);
    if (wait) {
      pending.delete(data.id);
      win.clearTimeout(wait.timeout);
      if (data.error) wait.reject(new Error("Codex request failed"));
      else wait.resolve(data.result);
    } else if (data.method === "ui/notifications/tool-result" && !closed && !thread) {
      try {
        accept(data.params);
      } catch {
        render(snapshot, true);
      }
    } else if (data.method === "ui/resource-teardown") {
      dispose();
      post({ id: data.id, result: {} });
    }
  }

  let initializing = false;
  async function start() {
    if (initializing || closed) return;
    if (ready) return refresh();
    initializing = true;
    try {
      await call("ui/initialize", {
        protocolVersion: "2026-01-26", appInfo: { name: "Chat spend", version: "0.1.3" }, appCapabilities: {},
      });
      if (!closed) {
        ready = true;
        post({ method: "ui/notifications/initialized" });
        schedule();
      }
    } catch {
      if (!closed) render(snapshot, true);
    } finally {
      initializing = false;
    }
  }

  win.addEventListener("message", message);
  win.addEventListener("pagehide", dispose);
  doc.addEventListener("visibilitychange", () => doc.hidden ? win.clearTimeout(timer) : refresh());
  doc.getElementById("retry").addEventListener("click", start);
  return start();
}
