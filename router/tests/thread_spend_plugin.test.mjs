import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import { connect, decode, dollars, makeView } from "../../plugins/development/scg-chat-spend/panel.mjs";

const a = "00000000-0000-4000-8000-000000000001";
const b = "00000000-0000-4000-8000-000000000002";
const data = (total, values = [], changes = {}) => ({
  thread_id: a, total_usd: total, models: values.map(([model, usd]) => ({ model, usd })),
  reported_calls: values.length, plan_calls: 0, unavailable_calls: 0, ...changes,
});
const envelope = (snapshot, status = "ok") => ({ _meta: { chatSpend: { status, snapshot } } });

test("model breakdown starts expanded", () => {
  const html = readFileSync(new URL("../../plugins/development/scg-chat-spend/panel.html", import.meta.url), "utf8");
  assert.match(html, /<details\s+id="breakdown"\s+open\s+hidden>/);
});

class Element {
  children = [];
  style = {};
  handlers = {};
  addEventListener(name, fn) { this.handlers[name] = fn; }
  append(...items) { this.children.push(...items); }
  replaceChildren(...items) { this.children = items; }
  setAttribute(name, value) { this[name] = value; }
}

function dom() {
  const doc = new Element();
  const elements = new Map();
  doc.createElementNS = doc.createElement = () => new Element();
  doc.getElementById = (id) => {
    if (!elements.has(id)) elements.set(id, new Element());
    return elements.get(id);
  };
  return [doc, doc.getElementById];
}

function host() {
  const [doc, view] = dom();
  const win = new Element();
  const sent = [];
  const timers = new Map();
  const states = [];
  let current = 0;
  win.setTimeout = (fn, delay) => (timers.set(++current, { fn, delay }), current);
  win.clearTimeout = (id) => timers.delete(id);
  win.parent = { postMessage(message) { sent.push(message); } };
  const receive = (message, source = win.parent) => win.handlers.message({ source, data: message });
  const answer = (result, id = sent.at(-1).id) => receive({ jsonrpc: "2.0", id, result });
  const error = () => receive({ jsonrpc: "2.0", id: sent.at(-1).id, error: {} });
  const opening = (result) => receive({ jsonrpc: "2.0", method: "ui/notifications/tool-result", params: result });
  const runTimer = (delay) => {
    const [id, entry] = [...timers].find(([, value]) => value.delay === delay);
    timers.delete(id);
    return entry.fn();
  };
  const start = connect(win, doc, (...state) => states.push(state));
  return { doc, view, win, sent, states, start, receive, answer, error, opening, runTimer, timers };
}

test("exact amounts, sorting, precision, and invalid snapshots", () => {
  const snapshot = decode(envelope(data("9007199254740993.156", [
    ["Small", "0.006"], ["Large", "9007199254740993.15"], ["A", "0"], [null, "0"], ["Z", "0"],
  ])));
  assert.equal(dollars(snapshot.total, true), "$9,007,199,254,740,993.16");
  assert.equal(dollars("0.0000009"), "<$0.000001");
  assert.equal(dollars("0.0004", true), "$0.0004");
  assert.equal(dollars("0"), "$0.00");
  assert.deepEqual(snapshot.series.map(({ model }) => model), ["Large", "Small", null, "A", "Z"]);
  for (const amount of [0, "-1", "1e3", "1".repeat(751)]) assert.throws(() => dollars(amount));
  for (const input of [undefined, {}, envelope(null, "unavailable"), envelope(undefined),
    envelope(data(null, [], { thread_id: b + "0" })), envelope(data(null, [], { models: null })),
    envelope(data(null, [], { plan_calls: -1 })), envelope(data(null, [], { plan_calls: 1.1 })),
    envelope(data("1", [[13, "1"]])), envelope(data("1", [[" ", "1"]])),
    envelope(data("1", [["A", "2"]])), envelope(data("0")),
    envelope(data("0", [], { reported_calls: 1 })),
  ]) assert.throws(() => decode(input));
});

test("rejects malformed requested effort, routing counts, and subagent spend", () => {
  const effort = { model: "Serving A", effort: "medium", usd: "0.01", calls: 1 };
  const route = { route: "openrouter", model: "Requested A", usd: "0.01",
    calls: 1, reported_calls: 1, plan_calls: 0, unavailable_calls: 0 };
  const agent = { thread_id: b, total_usd: "0.01", models: [{ model: "Serving A", usd: "0.01" }] };
  for (const changes of [
    { efforts: {} },
    ...[{ model: false }, { effort: "" }, { calls: -1 }].map((bad) => ({ efforts: [{ ...effort, ...bad }] })),
    { routed_attempts: {} },
    ...[{ route: false }, { model: "" }, { plan_calls: 0.5 }, { calls: 2 }, { usd: "-0.01" }]
      .map((bad) => ({ routed_attempts: [{ ...route, ...bad }] })),
    { subagents: {} },
    ...[{ thread_id: "wrong" }, { models: {} }, { total_usd: "unknown" }, { routed_attempts: {} }, { plan_calls: -1 },
      { models: [{ model: true, usd: "0.01" }] }, { models: [{ model: "Serving A", usd: -1 }] }]
      .map((bad) => ({ subagents: [{ ...agent, ...bad }] })),
  ]) assert.throws(() => decode(envelope(data("0.01", [["Serving A", "0.01"]], changes))));
});

test("model breakdown and accessible state labels", () => {
  const [doc, view] = dom();
  const display = makeView(doc);
  display(null, false);
  assert.equal(view("total").textContent, "Checking chat spend…");
  display(null, true);
  assert.equal(view("total").textContent, "Chat spend unavailable");
  assert.equal(view("retry").hidden, false);
  display(decode(envelope(data(null))), false);
  assert.equal(view("total").textContent, "No tracked usage");
  display(decode(envelope(data(null, [], { plan_calls: 1 }))), false);
  assert.equal(view("total").textContent, "Plan usage");
  assert.equal(view("plan").textContent, "Usage included in subscription · 1 call");
  display(decode(envelope(data(null, [], { unavailable_calls: 2 }))), false);
  assert.equal(view("total").textContent, "Cost unavailable");
  assert.equal(view("unknown").textContent, "Cost unavailable · 2 calls");
  display(decode(envelope(data("0", [[null, "0"]]))), false);
  assert.equal(view("total").textContent, "$0.00 USD");
  assert.equal(view("chart").hidden, true);
  assert.equal(view("models").children[0].children[2]["aria-label"], "Not applicable");
  const partial = decode(envelope(data("1", [["A", "0.9999"], ["B", "0.0001"]], { unavailable_calls: 1 })));
  display(partial, false);
  assert.equal(view("chart").children.length, 2);
  assert.equal(view("models").children[1].children[2].textContent, "<0.1%");
  assert.equal(view("status").textContent, "Some tracked costs are unavailable.");
  display(partial, true);
  assert.equal(view("status").textContent, "Some tracked costs are unavailable. Updates paused");
  display(decode(envelope(data("1", Array.from({ length: 10 }, (_, i) => [String(i), "0.1"])))), false);
  assert.equal(view("chart").hidden, true);
  display(decode(envelope(data("1", [["Only", "1"]]))), false);
  assert.equal(view("chart").hidden, true);
  display(undefined, true);
  assert.equal(view("breakdown").hidden, true);
  assert.equal(view("models").children.length, 0);
});

test("strikes through the API equivalent and leaves subscription usage out of spend", () => {
  const [doc, view] = dom();
  const display = makeView(doc);
  const estimate = { subscription_usd: "0.05", full_usd: "0.05" };
  const route = { route: "openai", model: "gpt-6-luna", calls: 1, reported_calls: 0,
    plan_calls: 1, unavailable_calls: 0, usd: null, subscription_usd: "0.05" };
  const agent = { ...estimate, thread_id: b, total_usd: null, models: [], plan_calls: 1,
    routed_attempts: [route] };
  display(decode(envelope(data(null, [], { ...estimate, plan_calls: 1, subagents: [agent] }))), false);
  assert.equal(view("total").textContent, "$0.00 USD");
  assert.equal(view("full").children[0].textContent, "~$0.05");
  assert.equal(view("plan").children.at(-2).textContent, "(i)");
  assert.equal(view("subagents").children[0].children.at(-1).children[0].textContent, "~$0.05");
  const mixed = data("0.10", [["Paid model", "0.10"]], { ...estimate, full_usd: "0.15",
    plan_calls: 1, routed_attempts: [route] });
  display(decode(envelope(mixed)), false);
  assert.equal(view("total").textContent, "$0.10 USD");
  assert.equal(view("full").children[0].textContent, "~$0.15");
  assert.throws(() => decode(envelope({ ...mixed, routed_attempts: [{ ...route, subscription_usd: "-" }] })));
});

test("historical charges and coverage are visible without adding uncertain overlap", () => {
  const [doc, view] = dom();
  const display = makeView(doc);
  const history = { responses: 5, token_only: 0, recovered_calls: 0, reconciled_calls: 0,
    overlap_calls: 0, unrecovered_calls: 0 };
  const show = (changes, total = null) => display(decode(envelope(data(total,
    total === null ? [] : [["Backfilled model", total]], { history: { ...history, ...changes } }))), false);
  show({}, "0.12");
  assert.equal(view("history").children.length, 1);
  show({ token_only: 90, recovered_calls: 2, reconciled_calls: 1, overlap_calls: 1,
    overlap_usd: "4.20", unrecovered_calls: 1, historical_plan_usd: "0.05" }, "0.12");
  const rows = view("history").children;
  assert.equal(rows.length, 6);
  assert.match(rows[1].textContent, /90 tokens/);
  assert.match(rows[2].textContent, /3 recovered OpenRouter charges/);
  assert.match(rows[3].textContent, /\$4.20.*overlap/);
  assert.match(rows[4].textContent, /1 OpenRouter charge/);
  assert.equal(rows[5].children[0].textContent, "~$0.05");
  assert.equal(view("total").textContent, "$0.12 USD");
  assert.equal(view("coverage").hidden, true);
  show({ unrecovered_calls: 1 });
  assert.equal(view("total").textContent, "Cost unavailable");
  show({ reconciled_calls: 1 }, "0.01");
  assert.match(view("history").children[1].textContent, /1 recovered OpenRouter charge/);
  const bad = [null, { ...history, responses: -1 }, { ...history, token_only: -1 },
    { ...history, unrecovered_calls: null }, { ...history, overlap_calls: 1 },
    { ...history, historical_plan_usd: "bad" }];
  for (const value of bad) assert.throws(() => decode(envelope(data(null, [], { history: value }))));
  for (const incomplete of [{ unrecovered_calls: 1 }, { overlap_calls: 1, overlap_usd: "3" }, { token_only: 5 }]) {
    const snapshot = data(null, [], { plan_calls: 1, full_usd: "0.2", history: { ...history, ...incomplete } });
    display(decode(envelope(snapshot)), false);
    assert.notEqual(view("total").textContent, "$0.00 USD");
  }
});

test("chart shares use reported USD while attempts and prompts have separate counts", () => {
  const [doc, view] = dom();
  const display = makeView(doc);
  const effort = (model, name, usd) => ({ model, effort: name, usd, calls: 1 });
  const route = (route, model, reported_calls, plan_calls, unavailable_calls, usd) => ({
    route, model, calls: reported_calls + plan_calls + unavailable_calls,
    reported_calls, plan_calls, unavailable_calls, usd,
  });
  const agent = (thread_id, usd, name) => ({
    thread_id, total_usd: usd, models: usd ? [{ model: "Serving A", usd }] : [],
    efforts: usd ? [effort("Serving A", name, usd)] : [],
  });
  const snapshot = data("0.10", [["Serving A", "0.07"], ["Serving B", "0.03"]], {
    reported_calls: 5, plan_calls: 1, unavailable_calls: 4, human_prompt_count: null,
    efforts: [
      effort("Serving A", "xhigh", "0.04"), effort("Serving B", null, "0.03"),
      effort("Serving A", "high", "0.02"), effort("Serving A", "medium", "0.01"),
      effort("Serving A", null, "0"),
    ],
    routed_attempts: [
      route("bedrock", "Other provider model", 0, 0, 1, null),
      route("openai", "Subscription model", 0, 1, 0, null),
      route("openrouter", "Requested A", 3, 0, 1, "0.07"),
      route("openrouter", "Requested B", 2, 0, 0, "0.03"),
      route(null, null, 0, 0, 1, null),
      route("additional-provider", null, 0, 0, 1, null),
    ],
    subagents: [
      { ...agent(b, "0.02", "high"), reported_calls: 1, unavailable_calls: 1,
        routed_attempts: [route("openrouter", "Requested A", 1, 0, 1, "0.02")] },
      agent(b.slice(0, -1) + "3", "0.04", "xhigh"),
      { thread_id: b.slice(0, -1) + "4", total_usd: null, models: [], plan_calls: 1,
        routed_attempts: [route("openai", "Subscription model", 0, 1, 0, null)] },
    ],
  });
  display(decode(envelope(snapshot)), false);
  const cells = (id) => view(id).children.map((row) => row.children.map((cell) => cell.textContent));
  assert.equal(view("total").textContent, "$0.10 USD");
  assert.equal(view("chart").hidden, false);
  assert.deepEqual(view("chart").children.map((ring) => ring["stroke-dasharray"]), ["70 100", "30 100"]);
  assert.deepEqual(cells("models").map((row) => row.slice(1)), [
    ["$0.07", "70%", "4", "Unavailable"], ["$0.03", "30%", "1", "Unavailable"],
  ]);
  assert.deepEqual(cells("attempts"), [
    ["Bedrock", "Other provider model", "1", "0", "0", "1"],
    ["ChatGPT plan", "Subscription model", "1", "0", "1", "0"],
    ["OpenRouter", "Requested A", "4", "3", "0", "1"],
    ["OpenRouter", "Requested B", "2", "2", "0", "0"],
    ["Source unavailable", "Model unavailable", "1", "0", "0", "1"],
    ["additional-provider", "Model unavailable", "1", "0", "0", "1"],
  ]);
  assert.deepEqual(cells("efforts").map((row) => row.slice(1)), [
    ["xhigh", "$0.04", "1"], ["Unavailable", "$0.03", "1"], ["high", "$0.02", "1"],
    ["medium", "$0.01", "1"], ["Unavailable", "$0.00", "1"],
  ]);
  assert.match(cells("subagents")[0][0], /\$0\.02 reported USD/);
  assert.match(cells("subagents")[0][1], /Serving A: \$0\.02 reported USD/);
  assert.match(cells("subagents")[0][2], /Requested A: 2 request attempts.*1 reported.*1 cost unavailable/);
  assert.match(cells("subagents")[1][0], /\$0\.04 reported USD/);
  assert.match(cells("subagents")[2][0], /Usage included in subscription/);
  assert.match(cells("subagents")[2][2], /ChatGPT plan; Subscription model: 1 request attempt.*included in subscription/);
  assert.equal(view("plan").textContent, "Usage included in subscription · 1 call");
  assert.equal(view("unknown").textContent, "Cost unavailable · 4 calls");
  assert.equal(view("prompts").hidden, false);
  assert.equal(view("methodology").hidden, false);
  display(decode(envelope(data(null, [], {
    subagents: [{ thread_id: b, total_usd: null, models: [], plan_calls: 1, unavailable_calls: 1 }],
  }))), false);
  assert.match(cells("subagents")[0][0], /Cost unavailable/);
});

test("host bridge reads and refreshes only in the visible pane and rejects another chat", async () => {
  const h = host();
  h.receive({ jsonrpc: "2.0", method: "ui/notifications/tool-result" }, {});
  h.receive({ jsonrpc: "invalid", method: "ui/notifications/tool-result" });
  await h.view("retry").handlers.click();
  assert.equal(h.sent[0].method, "ui/initialize");
  h.answer({});
  await h.start;
  assert.equal(h.sent[1].method, "ui/notifications/initialized");
  h.opening(envelope(data("0.18", [["A", "0.18"]])));
  h.opening(envelope(data("1", [["A", "1"]])));
  assert.equal(h.states.at(-1)[0].total, "0.18");
  const same = h.runTimer(3000);
  const first = h.states.at(-1)[0];
  h.answer(envelope(data("0.18", [["A", "0.18"]])));
  await same;
  assert.equal(h.states.at(-1)[0], first);
  const refresh = h.runTimer(3000);
  assert.deepEqual(h.sent.at(-1).params, { name: "refresh_chat_spend", arguments: {} });
  await h.view("retry").handlers.click();
  h.answer(envelope(data("0.42", [["B", "0.42"]], { thread_id: b })));
  await refresh;
  assert.deepEqual(h.states.at(-1), [undefined, true]);
  h.doc.hidden = true;
  await h.doc.handlers.visibilitychange();
  await h.view("retry").handlers.click();
  assert.equal(h.timers.size, 0);
  h.doc.hidden = false;
  const visible = h.doc.handlers.visibilitychange();
  h.answer(envelope(data("0.19", [["A", "0.19"]])));
  await visible;
  assert.equal(h.states.at(-1)[0].total, "0.19");
  const flight = h.runTimer(3000);
  const old = h.sent.at(-1).id;
  h.receive({ jsonrpc: "2.0", method: "ui/resource-teardown", id: 900 });
  h.answer(envelope(data("0.20", [["A", "0.20"]])), old);
  await flight;
  assert.equal(h.sent.at(-1).id, 900);
  assert.equal(h.timers.size, 0);
  await h.view("retry").handlers.click();
  assert.equal(h.states.at(-1)[0].total, "0.19");
});

test("host failures allow retry and do not accept late replies", async () => {
  const h = host();
  h.runTimer(10000);
  await h.start;
  assert.deepEqual(h.states.at(-1), [undefined, true]);
  const init = h.view("retry").handlers.click();
  h.answer({});
  await init;
  h.opening(envelope(null, "read_failed"));
  assert.deepEqual(h.states.at(-1), [undefined, true]);
  const refresh = h.runTimer(3000);
  h.error();
  await refresh;
  assert.equal([...h.timers.values()][0].delay, 6000);
  const ending = host();
  ending.doc.hidden = true;
  ending.answer({});
  ending.win.handlers.pagehide();
  await ending.start;
  assert.equal(ending.timers.size, 0);
});
