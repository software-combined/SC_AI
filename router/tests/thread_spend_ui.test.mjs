import assert from "node:assert/strict";
import { setImmediate as afterMicrotasks } from "node:timers/promises";
import test from "node:test";

class Element {
  constructor() {
    this.children = [];
    this.hidden = true;
    this.style = {};
    this.writes = 0;
  }

  set textContent(text) {
    this.text = text;
    this.writes += 1;
  }

  get textContent() {
    return this.text;
  }

  append(...children) {
    this.children.push(...children);
  }

  replaceChildren(...children) {
    this.children = children;
  }

  setAttribute(name, value) {
    this[name] = value;
  }
}

function documentFixture(hasCanvas = true) {
  const ids = new Map();
  const arcs = [];
  const canvas = {
    width: 256,
    getContext: () => hasCanvas ? {
      clearRect() {},
      beginPath() {},
      arc: (...args) => arcs.push(args),
      stroke() {},
    } : null,
  };

  const document = {
    getElementById(id) {
      if (!ids.has(id)) ids.set(id, new Element());
      return ids.get(id);
    },
    createElement: () => new Element(),
  };
  ids.set("donut", canvas);
  document.getElementById("headline").textContent = "Waiting for usage";
  return { document, view: (id) => document.getElementById(id), arcs };
}

const thread = "example-thread";
function snapshot(changes = {}) {
  return {
    thread_id: thread,
    total_usd: null,
    models: [],
    reported_calls: 0,
    plan_calls: 0,
    unavailable_calls: 0,
    ...changes,
  };
}

function reported(total, models, changes = {}) {
  return snapshot({
    total_usd: total,
    models: models.map(([model, usd]) => ({ model, usd })),
    reported_calls: models.length,
    ...changes,
  });
}

const page = documentFixture();
const browserRequests = [];
const timers = [];
let browserResponse = { ok: false };
globalThis.document = page.document;
globalThis.window = { setTimeout: (refresh, delay) => timers.push({ refresh, delay }) };
globalThis.fetch = async (url, options) => {
  browserRequests.push({ url, options });
  return browserResponse;
};

const { makeView, startPolling } = await import("../ai_router/thread_spend_ui/app.mjs");

function runner(render) {
  const scheduled = [];
  const states = [];
  let input = snapshot();
  const first = startPolling({
    request: async () => input,
    render: (state) => {
      states.push(state);
      render?.(state);
    },
    schedule: (refresh, delay) => scheduled.push({ refresh, delay }),
    now: () => new Date("2026-01-01T00:00:00.000Z"),
  });

  return {
    first,
    get state() { return states.at(-1); },
    get delay() { return scheduled[0].delay; },
    async push(source) {
      input = source;
      await scheduled.shift().refresh();
    },
  };
}

function rows(view) {
  return view("models").children.map((row) => row.children);
}

test("entry point fetches locally and recovers after a failed response", async () => {
  await afterMicrotasks();
  const first = browserRequests[0];
  assert.equal(first.url, "./snapshot.json");
  assert.equal(first.options.cache, "no-store");
  assert.equal(first.options.redirect, "error");
  assert.ok(first.options.signal instanceof AbortSignal);
  assert.equal(page.view("paused").hidden, false);
  assert.equal(page.view("updated").hidden, true);
  assert.equal(timers[0].delay, 4_000);

  browserResponse = { ok: true, json: async () => snapshot({ demo: true }) };
  await timers.shift().refresh();
  assert.equal(page.view("paused").hidden, true);
  assert.equal(page.view("demo").hidden, false);
  assert.equal(page.view("thread").textContent, "Thread example-");
  assert.equal(page.view("updated").hidden, false);
  assert.equal(timers[0].delay, 2_000);
});

test("labels waiting, plan, unknown, observed zero, and partial states", async () => {
  const { document, view } = documentFixture();
  const viewer = runner(makeView(document));
  await viewer.first;
  assert.equal(view("headline").textContent, "Waiting for usage");
  assert.equal(view("chart").hidden, true);

  await viewer.push(snapshot({ plan_calls: 1 }));
  assert.equal(view("headline").textContent, "Plan usage");
  assert.equal(view("plan").textContent, "ChatGPT plan · USD unavailable · 1 call");

  await viewer.push(snapshot({ plan_calls: 2, unavailable_calls: 1 }));
  assert.equal(view("headline").textContent, "Cost unavailable");
  assert.equal(view("plan").textContent, "ChatGPT plan · USD unavailable · 2 calls");
  assert.equal(view("unavailable").textContent, "Cost unavailable · 1 call");

  await viewer.push(reported("0", [["Model A", "0"]], { unavailable_calls: 2 }));
  assert.equal(view("headline").textContent, "$0.00 USD");
  assert.equal(view("chart").hidden, false);
  assert.equal(view("donut").hidden, true);
  assert.deepEqual(rows(view)[0].slice(1).map((cell) => cell.textContent), ["$0.00", "0%"]);
  assert.equal(view("coverage").hidden, false);
  assert.equal(view("announcement").textContent, "$0.00 USD · Partial");
  assert.equal(view("reported").textContent, "OpenRouter cost reported · 1 call");
  assert.equal(view("checked-at").dateTime, "2026-01-01T00:00:00.000Z");
});

test("renders priced rows and changes slices without reassigning model colors", async () => {
  const { document, view, arcs } = documentFixture();
  const viewer = runner(makeView(document));
  await viewer.first;
  const first = reported("0.18", [["Model A", "0.12"], ["Model B", "0.06"]]);
  await viewer.push(first);
  assert.equal(view("headline").textContent, "$0.18 USD");
  assert.equal(view("coverage").hidden, true);
  assert.equal(view("chart").hidden, false);
  assert.equal(view("donut").hidden, false);
  const [[a, price, portion], [b]] = rows(view);
  assert.equal(a.scope, "row");
  assert.equal(a.children[0]["aria-hidden"], "true");
  assert.equal(a.children[1], "Model A");
  assert.equal(price.textContent, "$0.12");
  assert.equal(portion.textContent, "66.7%");
  assert.equal(arcs.length, 2);

  const announcements = view("announcement").writes;
  await viewer.push(first);
  assert.equal(view("announcement").writes, announcements);
  assert.equal(arcs.length, 2);

  await viewer.push(reported("0.2", [["Model A", "0.02"], ["Model B", "0.18"]]));
  const [[newB], [newA]] = rows(view);
  assert.equal(newB.children[1], "Model B");
  assert.equal(newB.children[0].style.backgroundColor, b.children[0].style.backgroundColor);
  assert.equal(newA.children[0].style.backgroundColor, a.children[0].style.backgroundColor);
  assert.equal(arcs.length, 4);
});

test("displays sub-cent shares, tiny positive amounts, and unattributed usage", async () => {
  const { document, view } = documentFixture(false);
  const viewer = runner(makeView(document));
  await viewer.first;
  await viewer.push(reported("0.0000009", [[null, "0.0000009"], ["Model A", "0"]]));
  assert.equal(view("headline").textContent, "<$0.000001 USD");
  const [[name, amount, portion], [, , zeroShare]] = rows(view);
  assert.equal(name.children[1], "Unattributed model");
  assert.equal(amount.textContent, "<$0.000001");
  assert.equal(portion.textContent, "100%");
  assert.equal(zeroShare.textContent, "0%");

  await viewer.push(reported("0.004001", [["Model A", "0.004"], ["Model B", "0.000001"]]));
  assert.equal(view("headline").textContent, "$0.004001 USD");
  assert.equal(rows(view)[1][2].textContent, "<0.1%");

  await viewer.push(reported("0.002", [["Model A", "0.001"], [null, "0.001"], ["Model B", "0"]]));
  assert.equal(rows(view)[0][0].children[1], "Unattributed model");
  await viewer.push(reported("0.002", [[null, "0.001"], ["Model A", "0.001"]]));
  assert.equal(rows(view)[1][0].children[1], "Model A");
});

test("retains the last good view and backs off for invalid or misattributed data", async () => {
  const { document, view } = documentFixture();
  const viewer = runner(makeView(document));
  await viewer.first;
  await viewer.push(reported("0.02", [["Model A", "0.02"]]));

  const invalid = [
    null,
    snapshot({ thread_id: 3 }),
    snapshot({ thread_id: " " }),
    snapshot({ models: null }),
    snapshot({ reported_calls: -1 }),
    snapshot({ plan_calls: 0.5 }),
    reported(0, [["Model A", "0"]]),
    reported("Infinity", [["Model A", "0"]]),
    reported("9".repeat(400), [["Model A", "0"]]),
    reported("0." + "0".repeat(400) + "1", [["Model A", "0"]]),
    reported("0", [[32, "0"]]),
    reported("0", [[" ", "0"]]),
    reported("0.01", [["Model A", "0"]]),
    reported("9" + "0".repeat(307), [["A", "9" + "0".repeat(307)], ["B", "9" + "0".repeat(307)]]),
    reported("0.03", [["Model B", "0.03"]], { thread_id: "another-thread" }),
  ];
  for (const source of invalid) {
    await viewer.push(source);
    assert.equal(viewer.state.paused, true);
    assert.equal(viewer.state.snapshot.thread, thread);
    assert.equal(view("headline").textContent, "$0.02 USD");
  }
  assert.equal(viewer.delay, 30_000);
  assert.equal(view("paused").hidden, false);
  assert.equal(view("announcement").textContent, "$0.02 USD · Updates paused");
  await viewer.push(reported("0.03", [["Model A", "0.03"]]));
  assert.equal(view("paused").hidden, true);
  assert.equal(view("headline").textContent, "$0.03 USD");
  assert.equal(viewer.delay, 2_000);
});
