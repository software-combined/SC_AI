const colors = ["#4c7ce2", "#c77238", "#27866f", "#976acb", "#9a7820", "#3581a5", "#b95381"];
const usdFormat = new Intl.NumberFormat("en-US", { style: "currency", currency: "USD" });
const percent = new Intl.NumberFormat("en-US", { style: "percent", maximumFractionDigits: 1 });
const amountPattern = /^\d+(?:\.\d+)?$/;
const chatPattern = /^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/;
const refreshTool = "refresh_chat_spend";
const svg = "http://www.w3.org/2000/svg";
const tabOrder = ["models", "calls", "agents", "notes"];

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
function scaleUnits(amounts) {
  const parts = amounts.map((value) => value.split("."));
  const precision = parts.reduce((max, [, decimal = ""]) => Math.max(max, decimal.length), 0);
  return parts.map(([whole, decimal = ""]) => BigInt(whole + decimal.padEnd(precision, "0")));
}
function callsText(count, kind = "") { const word = count === 1 ? "call" : "calls"; return kind ? `${count} ${kind} ${word}` : `${count} ${word}`; }
function callSplit({ reported_calls, plan_calls, unavailable_calls }) {
  const parts = [];
  if (reported_calls) parts.push(`${reported_calls} reported`);
  if (plan_calls) parts.push(`${plan_calls} plan`);
  if (unavailable_calls) parts.push(`${unavailable_calls} no price`);
  return parts;
}
const modelName = (name) => name ?? "Model unavailable";
const effortName = (name) => name ?? "Not available";
const sourceName = (route) => ({ openrouter: "OpenRouter", openai: "ChatGPT plan", bedrock: "Bedrock" })[route] ??
  route ?? "Source unavailable";

export function decode(result) {
  const envelope = result?._meta?.chatSpend;
  if (envelope?.status !== "ok") throw new Error("Chat spend unavailable");
  const data = envelope.snapshot;
  if (!data || !chatPattern.test(data.thread_id) || !Array.isArray(data.models) ||
      ![data.reported_calls, data.plan_calls, data.unavailable_calls].every(validCount)) {
    throw new Error("Invalid spend snapshot");
  }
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
    if (!validName(model)) throw new Error("Invalid model");
    return { model, usd: requireAmount(usd) };
  });
  // Compare and divide integer units on a common scale before rendering.
  const [denominator, ...units] = scaleUnits([total ?? "0", ...models.map(({ usd }) => usd)]);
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

export function viewModel(snapshot, paused) {
  if (!snapshot) {
    return {
      headline: paused ? "Chat spend unavailable" : "Checking chat spend…",
      showBasis: false,
      pill: null,
      banners: paused ? ["Could not load spend for this chat. Select Try again."] : [],
      status: paused ? "Could not load spend for this chat." : "",
      totalCalls: 0,
      visibleTabs: [],
      defaultTab: "models",
    };
  }
  const h = snapshot.history;
  const unrecovered = h?.unrecovered_calls ?? 0;
  const overlap = h?.overlap_calls ?? 0;
  const tokenOnly = h?.token_only ?? 0;
  const hasCaveat = snapshot.unavailable_calls > 0 || unrecovered > 0 || overlap > 0 || tokenOnly > 0;
  const totalCalls = snapshot.reported_calls + snapshot.plan_calls + snapshot.unavailable_calls;
  let headline = snapshot.total !== null ? dollars(snapshot.total, true) + " USD" :
    snapshot.unavailable_calls || unrecovered ? "Cost unavailable" :
      snapshot.plan_calls ? "Plan usage" : "No tracked usage";
  if (snapshot.total === null && snapshot.full_usd !== undefined && !hasCaveat) {
    headline = "$0.00 USD";
  }
  const banners = [];
  if (paused) banners.push("Updates stopped. Amounts can be out of date. Select Try again.");
  if (snapshot.unavailable_calls) {
    const n = snapshot.unavailable_calls;
    banners.push(`${callsText(n)} ${n === 1 ? "has" : "have"} no price. The total does not include ${n === 1 ? "it" : "them"}.`);
  }
  if (unrecovered) {
    banners.push(`${callsText(unrecovered)} in history still ${unrecovered === 1 ? "needs" : "need"} OpenRouter records.`);
  }
  if (overlap) {
    banners.push(`${callsText(overlap)} (${dollars(h.overlap_usd, true)}) may overlap earlier Router logs and stay out of the total.`);
  }
  if (tokenOnly) {
    banners.push(`${tokenOnly.toLocaleString()} older tokens have no price data.`);
  }
  let pill = null;
  if (hasCaveat) pill = { text: "Partial data", tone: "warn" };
  else if (snapshot.total !== null) pill = { text: `${callsText(snapshot.reported_calls)} reported`, tone: "" };
  else if (snapshot.plan_calls) pill = { text: "Included in plan", tone: "info" };
  const visibleTabs = ["models", "calls", ...(snapshot.subagents.length ? ["agents"] : []), "notes"];
  const defaultTab = snapshot.series.length ? "models" : (totalCalls || snapshot.routed_attempts.length ? "calls" : "notes");
  return {
    headline,
    showBasis: snapshot.total !== null,
    pill,
    banners,
    status: banners.join(" "),
    totalCalls,
    visibleTabs,
    defaultTab,
  };
}

function makeIcon(doc, pathD) {
  const el = doc.createElementNS(svg, "svg");
  for (const [k, v] of Object.entries({ width: 14, height: 14, viewBox: "0 0 24 24", fill: "none",
    stroke: "currentColor", "stroke-width": 2, "stroke-linecap": "round", "stroke-linejoin": "round",
    "aria-hidden": "true" })) el.setAttribute(k, v);
  const path = doc.createElementNS(svg, "path");
  path.setAttribute("d", pathD);
  el.append(path);
  return el;
}

export function makeView(doc) {
  const byId = (id) => doc.getElementById(id);
  const status = byId("status");
  const openAgents = new Set();
  let lastSnapshot;
  let lastThread;
  let activeTab = "models";
  let visibleTabs = [];

  function appendEstimate(element, amount, label) {
    const value = doc.createElement("s");
    value.className = "struck";
    value.textContent = "~" + dollars(amount);
    const sr = doc.createElement("span");
    sr.className = "sr-only";
    sr.textContent = " estimate at API rates";
    element.append(value, sr);
    if (label) element.append(" · " + label);
  }

  function applyTabs(tabs) {
    visibleTabs = tabs;
    if (!tabs.length) {
      byId("tabs").hidden = true;
      for (const name of tabOrder) byId("panel-" + name).hidden = true;
      return;
    }
    byId("tabs").hidden = false;
    if (!tabs.includes(activeTab)) activeTab = tabs[0];
    for (const name of tabOrder) {
      const shown = tabs.includes(name);
      const selected = shown && name === activeTab;
      const btn = byId("tab-" + name);
      btn.hidden = !shown;
      btn.setAttribute("aria-selected", String(selected));
      btn.setAttribute("tabindex", selected ? "0" : "-1");
      byId("panel-" + name).hidden = !selected;
    }
  }

  function selectTab(name, focus = false) {
    activeTab = name;
    applyTabs(visibleTabs);
    if (focus) byId("tab-" + name).focus?.();
  }

  for (const name of tabOrder) {
    const btn = byId("tab-" + name);
    btn.addEventListener("click", () => selectTab(name));
    btn.addEventListener("keydown", (event) => {
      const index = visibleTabs.indexOf(name);
      if (index < 0) return;
      let next = -1;
      if (event.key === "ArrowRight") next = (index + 1) % visibleTabs.length;
      else if (event.key === "ArrowLeft") next = (index - 1 + visibleTabs.length) % visibleTabs.length;
      else if (event.key === "Home") next = 0;
      else if (event.key === "End") next = visibleTabs.length - 1;
      if (next >= 0) {
        event.preventDefault?.();
        selectTab(visibleTabs[next], true);
      }
    });
  }

  function setCount(id, count) {
    const el = byId(id);
    el.hidden = !count;
    el.textContent = count ? String(count) : "";
  }

  function kvRow(label, valueText, estimate) {
    const row = doc.createElement("div");
    row.className = "kv-row";
    const key = doc.createElement("span");
    key.className = "kv-k";
    key.textContent = label;
    const val = doc.createElement("span");
    val.className = "kv-v";
    if (valueText) val.textContent = valueText;
    if (estimate) {
      if (valueText) val.append(" · ");
      appendEstimate(val, estimate, "");
    }
    row.append(key, val);
    return row;
  }

  function agentBlock(label) {
    const block = doc.createElement("div");
    block.className = "agent-block";
    const heading = doc.createElement("div");
    heading.className = "agent-label";
    heading.textContent = label;
    block.append(heading);
    return block;
  }

  function renderSubagents(subagents) {
    const container = byId("subagents");
    const focusedThread = doc.activeElement?.dataset?.agentThread;
    let restoreFocus;
    container.replaceChildren(...subagents.map((entry, index) => {
      const item = doc.createElement("details");
      item.className = "agent-item";
      if (openAgents.has(entry.thread_id)) item.open = true;
      item.addEventListener("toggle", () => {
        if (item.open) openAgents.add(entry.thread_id);
        else openAgents.delete(entry.thread_id);
      });
      const summary = doc.createElement("summary");
      summary.dataset.agentThread = entry.thread_id;
      if (focusedThread === entry.thread_id) restoreFocus = summary;
      const titleBox = doc.createElement("div");
      const title = doc.createElement("div");
      title.className = "agent-title";
      title.textContent = `Subagent ${index + 1}`;
      const sub = doc.createElement("div");
      sub.className = "agent-sub";
      const totalCalls = (entry.reported_calls ?? 0) + (entry.plan_calls ?? 0) + (entry.unavailable_calls ?? 0);
      const modelList = entry.models.length ? entry.models.map((m) => modelName(m.model)).join(", ") :
        (entry.plan_calls ? "ChatGPT plan" : "No reported models");
      sub.textContent = totalCalls ? `${modelList} · ${callsText(totalCalls)}` : modelList;
      titleBox.append(title, sub);
      const amt = doc.createElement("span");
      amt.className = "agent-amt";
      amt.textContent = entry.total_usd !== null ? dollars(entry.total_usd) :
        (entry.plan_calls && !entry.unavailable_calls ? "Plan" : "No price");
      const chevron = makeIcon(doc, "m6 9 6 6 6-6");
      chevron.setAttribute("class", "chevron");
      summary.append(titleBox, amt, chevron);
      const body = doc.createElement("div");
      body.className = "agent-body";
      if (entry.models.length) {
        const block = agentBlock("OpenRouter cost by model");
        block.append(...entry.models.map((m) => kvRow(modelName(m.model), dollars(m.usd))));
        body.append(block);
      }
      if (entry.routed_attempts?.length) {
        const block = agentBlock("Calls by source");
        for (const route of entry.routed_attempts) {
          block.append(kvRow(
            `${sourceName(route.route)} · ${modelName(route.model)}`,
            `${callsText(route.calls)} (${callSplit(route).join(", ")})`,
            route.subscription_usd,
          ));
        }
        body.append(block);
      }
      if (entry.efforts?.length) {
        const block = agentBlock("Cost by reasoning level");
        block.append(...entry.efforts.map((ef) =>
          kvRow(`${modelName(ef.model)} · ${effortName(ef.effort)}`, `${dollars(ef.usd)} (${callsText(ef.calls)})`),
        ));
        body.append(block);
      }
      item.append(summary, body);
      return item;
    }));
    restoreFocus?.focus?.({ preventScroll: true });
  }

  return (snapshot, paused) => {
    const vm = viewModel(snapshot, paused);
    if (status.textContent !== vm.status) status.textContent = vm.status;
    byId("total").textContent = vm.headline;
    byId("basis").hidden = !vm.showBasis;
    const pill = byId("pill");
    pill.hidden = !vm.pill;
    pill.textContent = vm.pill?.text ?? "";
    pill.className = vm.pill?.tone ? `pill ${vm.pill.tone}` : "pill";
    const banner = byId("banner");
    const bannerList = byId("banner-list");
    bannerList.replaceChildren(...vm.banners.map((text) => {
      const li = doc.createElement("li");
      li.className = "banner-item";
      li.append(makeIcon(doc, "M12 9v4M12 17h.01M10.3 3.9 1.8 18.2A2 2 0 0 0 3.5 21h17a2 2 0 0 0 1.7-2.8L13.7 3.9a2 2 0 0 0-3.4 0Z"));
      const span = doc.createElement("span");
      span.textContent = text;
      li.append(span);
      return li;
    }));
    byId("retry").hidden = !paused;
    banner.hidden = !vm.banners.length;

    if (!snapshot) {
      byId("full").hidden = true;
      byId("facts").hidden = true;
      byId("coverage").hidden = true;
      byId("models").replaceChildren();
      byId("chart").replaceChildren();
      byId("attempts").replaceChildren();
      byId("efforts").replaceChildren();
      byId("subagents").replaceChildren();
      byId("history").replaceChildren();
      applyTabs([]);
      lastSnapshot = undefined;
      lastThread = undefined;
      openAgents.clear();
      return;
    }
    if (snapshot === lastSnapshot) return;
    if (snapshot.thread_id !== lastThread) {
      lastThread = snapshot.thread_id;
      activeTab = vm.defaultTab;
      openAgents.clear();
    }
    lastSnapshot = snapshot;

    const full = byId("full");
    full.replaceChildren();
    full.hidden = snapshot.full_usd === undefined;
    if (!full.hidden) {
      appendEstimate(full, snapshot.full_usd, "Total at API rates, including ChatGPT plan");
    }

    const facts = byId("facts");
    facts.hidden = !vm.totalCalls;
    const plan = byId("plan");
    plan.replaceChildren();
    plan.textContent = callsText(snapshot.plan_calls);
    if (snapshot.subscription_usd !== undefined) {
      plan.append(" ");
      appendEstimate(plan, snapshot.subscription_usd, "");
    }
    byId("second-label").textContent = snapshot.unavailable_calls ? "No price" : "Total calls";
    byId("unknown").textContent = snapshot.unavailable_calls ? callsText(snapshot.unavailable_calls) : callsText(vm.totalCalls);
    byId("coverage").hidden = snapshot.history !== undefined;

    setCount("count-models", snapshot.series.length);
    setCount("count-calls", vm.totalCalls);
    setCount("count-agents", snapshot.subagents.length);
    applyTabs(vm.visibleTabs);

    // Models tab
    const { positive, series } = snapshot;
    const draw = positive && series.filter(({ units }) => units > 0n).length > 1 && series.length <= colors.length;
    byId("breakdown").hidden = !series.length;
    byId("models-empty").hidden = !!series.length;
    byId("models-empty-copy").textContent = snapshot.plan_calls && !snapshot.unavailable_calls && !snapshot.history
      ? `All ${callsText(snapshot.plan_calls)} used your ChatGPT plan. OpenRouter models appear here when used.`
      : "No reported OpenRouter cost for this chat yet.";
    byId("models-total").textContent = vm.showBasis ? vm.headline : "";
    const segments = [];
    const modelRows = series.map(({ model, usd, units, fraction }, index) => {
      const li = doc.createElement("li");
      li.className = "model-row";
      const head = doc.createElement("div");
      head.className = "model-head";
      if (draw) {
        const swatch = doc.createElement("span");
        swatch.className = "swatch";
        swatch.style.backgroundColor = colors[index];
        swatch.setAttribute("aria-hidden", "true");
        head.append(swatch);
        if (units > 0n) {
          const seg = doc.createElement("span");
          seg.className = "share-seg";
          seg.style.flexGrow = String(Math.max(fraction, 0.001));
          seg.style.backgroundColor = colors[index];
          segments.push(seg);
        }
      }
      const name = doc.createElement("span");
      name.className = "model-name";
      name.textContent = modelName(model);
      head.append(name);
      const cost = doc.createElement("span");
      cost.className = "model-cost";
      cost.textContent = dollars(usd);
      const sub = doc.createElement("div");
      sub.className = draw ? "model-sub indented" : "model-sub";
      const callCount = snapshot.efforts.length
        ? callsText(snapshot.efforts.filter((e) => e.model === model).reduce((sum, e) => sum + e.calls, 0), "reported")
        : "Calls unavailable";
      const left = doc.createElement("span");
      left.textContent = callCount;
      const right = doc.createElement("span");
      right.textContent = !positive ? "—" : units > 0n && fraction < 0.001 ? "<0.1%" : percent.format(fraction);
      if (!positive) right.setAttribute("aria-label", "Not applicable");
      sub.append(left, right);
      li.append(head, cost, sub);
      return li;
    });
    byId("chart").replaceChildren(...segments);
    byId("chart").hidden = !draw;
    byId("models").replaceChildren(...modelRows);

    // Calls tab
    byId("activity").hidden = !snapshot.routed_attempts.length;
    byId("calls-total").textContent = callsText(vm.totalCalls);
    byId("attempts").replaceChildren(...snapshot.routed_attempts.map((entry) => {
      const tr = doc.createElement("tr");
      const head = doc.createElement("th");
      head.scope = "row";
      head.textContent = modelName(entry.model);
      const src = doc.createElement("span");
      src.className = "sub-line";
      src.textContent = sourceName(entry.route);
      head.append(src);
      const callsCell = doc.createElement("td");
      callsCell.textContent = String(entry.calls);
      const splitParts = callSplit(entry);
      if (splitParts.length > 1) {
        const split = doc.createElement("span");
        split.className = "sub-line";
        split.textContent = splitParts.join(" · ");
        callsCell.append(split);
      }
      const costCell = doc.createElement("td");
      if (entry.usd !== null) {
        costCell.textContent = dollars(entry.usd);
        if (entry.unavailable_calls) {
          const warn = doc.createElement("span");
          warn.className = "sub-line warn";
          warn.textContent = `${entry.unavailable_calls} no price`;
          costCell.append(warn);
        }
      } else if (entry.plan_calls && !entry.unavailable_calls) {
        costCell.textContent = "Plan";
      } else {
        costCell.textContent = "No price";
      }
      if (entry.subscription_usd !== undefined) {
        const est = doc.createElement("span");
        est.className = "sub-line";
        appendEstimate(est, entry.subscription_usd, "");
        costCell.append(est);
      }
      tr.append(head, callsCell, costCell);
      return tr;
    }));

    byId("effort-section").hidden = !snapshot.efforts.length;
    const effortUnits = scaleUnits(snapshot.efforts.map((e) => e.usd));
    const maxUnit = effortUnits.reduce((m, u) => (u > m ? u : m), 0n);
    byId("efforts").replaceChildren(...snapshot.efforts.map((entry, idx) => {
      const row = doc.createElement("div");
      row.className = "effort-row";
      const top = doc.createElement("div");
      top.className = "effort-top";
      const label = doc.createElement("span");
      label.className = "effort-label";
      const badge = doc.createElement("span");
      badge.className = "effort-badge";
      badge.textContent = effortName(entry.effort);
      const model = doc.createElement("span");
      model.className = "effort-model";
      model.textContent = modelName(entry.model);
      label.append(badge, model);
      const amt = doc.createElement("span");
      amt.className = "effort-amt";
      amt.textContent = `${dollars(entry.usd)} · ${callsText(entry.calls, "reported")}`;
      top.append(label, amt);
      const track = doc.createElement("div");
      track.className = "effort-track";
      track.setAttribute("aria-hidden", "true");
      const fill = doc.createElement("div");
      fill.className = "effort-fill";
      const pctWidth = effortUnits[idx] > 0n ? Math.max(4, Number(effortUnits[idx] * 100n / maxUnit)) : 0;
      fill.style.width = pctWidth + "%";
      track.append(fill);
      row.append(top, track);
      return row;
    }));
    byId("calls-empty").hidden = !!(snapshot.routed_attempts.length || snapshot.efforts.length);

    // Agents tab
    renderSubagents(snapshot.subagents);

    // Notes tab (history)
    const historyCard = byId("history-card");
    const historyList = byId("history");
    historyList.replaceChildren();
    historyCard.hidden = snapshot.history === undefined;
    if (!historyCard.hidden) {
      const h = snapshot.history;
      const addItem = (text, warn = false) => {
        const li = doc.createElement("li");
        if (warn) li.className = "warn";
        li.textContent = text;
        historyList.append(li);
        return li;
      };
      addItem(`${h.responses.toLocaleString()} responses found in retained Codex history.`);
      if (h.token_only) addItem(`${h.token_only.toLocaleString()} older tokens have no price data.`);
      if (h.recovered_calls || h.reconciled_calls) {
        const rec = h.recovered_calls + h.reconciled_calls;
        addItem(`${callsText(rec)} recovered from OpenRouter ${rec === 1 ? "is" : "are"} included above.`);
      }
      if (h.overlap_calls) {
        addItem(`${callsText(h.overlap_calls)} (${dollars(h.overlap_usd, true)}) may overlap earlier Router logs.`, true);
      }
      if (h.unrecovered_calls) {
        addItem(`${callsText(h.unrecovered_calls)} still ${h.unrecovered_calls === 1 ? "needs" : "need"} OpenRouter records.`, true);
      }
      if (h.historical_plan_usd !== undefined) {
        const li = addItem("ChatGPT plan history · ");
        appendEstimate(li, h.historical_plan_usd, "May overlap tracked usage");
      }
    }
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
        protocolVersion: "2026-01-26", appInfo: { name: "Chat spend", version: "0.1.4" }, appCapabilities: {},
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
