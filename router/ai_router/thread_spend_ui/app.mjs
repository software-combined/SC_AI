const POLL_MS = 2_000;
const MAX_RETRY_MS = 30_000;
const COLORS = [
  "#457be8", "#cf663d", "#27937b", "#9369ca", "#a78429",
  "#287f9f", "#ce5879", "#657e3e", "#796354", "#7486a3",
];
const compactUsd = new Intl.NumberFormat("en-US", {
  style: "currency", currency: "USD", maximumFractionDigits: 2,
});
const detailedUsd = new Intl.NumberFormat("en-US", {
  style: "currency", currency: "USD", maximumFractionDigits: 6,
});
const percent = new Intl.NumberFormat("en-US", {
  style: "percent", maximumFractionDigits: 1,
});
const checkTime = new Intl.DateTimeFormat(undefined, {
  dateStyle: "medium", timeStyle: "medium",
});

function dollars(value) {
  if (typeof value !== "string" || !/^\d+(?:\.\d+)?$/.test(value)) {
    throw new Error("Invalid spend amount");
  }
  const amount = Number(value);
  if (!Number.isFinite(amount) || (amount === 0 && /[1-9]/.test(value))) {
    throw new Error("Invalid spend amount");
  }
  return amount;
}

function decodeSnapshot(source) {
  if (!source || typeof source.thread_id !== "string" || !source.thread_id.trim() ||
      !Array.isArray(source.models)) {
    throw new Error("Invalid spend snapshot");
  }
  const { reported_calls: reported, plan_calls: plan, unavailable_calls: unavailable } = source;
  if (![reported, plan, unavailable].every((count) => Number.isSafeInteger(count) && count >= 0)) {
    throw new Error("Invalid usage count");
  }
  const total = source.total_usd === null ? null : dollars(source.total_usd);
  const models = source.models.map(({ model, usd }) => {
    if (model !== null && (typeof model !== "string" || !model.trim())) {
      throw new Error("Invalid model");
    }
    return { model, amount: dollars(usd) };
  });
  const modelTotal = models.reduce((sum, entry) => sum + entry.amount, 0);
  const error = Math.max(total, modelTotal) * 16 * Number.EPSILON;
  if (!Number.isFinite(modelTotal) || Math.abs(total - modelTotal) > error) {
    throw new Error("Invalid spend breakdown");
  }
  models.sort((left, right) =>
    right.amount - left.amount || (left.model ?? "").localeCompare(right.model ?? "")
  );
  return { thread: source.thread_id, demo: source.demo === true, total, models, reported, plan, unavailable };
}

function usd(amount, compact = false) {
  if (amount > 0 && amount < 0.000001) return "<$0.000001";
  return (compact && amount >= 0.01 ? compactUsd : detailedUsd).format(amount);
}

function share(fraction) {
  if (fraction > 0 && fraction < 0.001) return "<0.1%";
  return percent.format(fraction);
}

function headline(snapshot) {
  if (snapshot && snapshot.total !== null) return usd(snapshot.total, true) + " USD";
  if (snapshot?.unavailable) return "Cost unavailable";
  if (snapshot?.plan) return "Plan usage";
  return "Waiting for usage";
}

function countLabel(count, description) {
  return `${description} · ${count} ${count === 1 ? "call" : "calls"}`;
}

function drawDonut(canvas, series) {
  const drawing = canvas.getContext("2d");
  if (!drawing) return;
  const size = canvas.width;
  drawing.clearRect(0, 0, size, size);
  drawing.lineWidth = size * 0.155;
  let angle = -Math.PI / 2;
  for (const { color, fraction } of series) {
    const next = angle + fraction * 2 * Math.PI;
    drawing.beginPath();
    drawing.strokeStyle = color;
    drawing.arc(size / 2, size / 2, size * 0.4, angle, next);
    drawing.stroke();
    angle = next;
  }
}

function makeView(document) {
  const byId = (id) => document.getElementById(id);
  const colors = new Map();
  let lastData;
  let lastAnnouncement = headline(null);
  const chart = byId("chart");
  const donut = byId("donut");
  const setUsage = (id, count, description) => {
    const element = byId(id);
    element.hidden = !count;
    if (count) element.textContent = countLabel(count, description);
  };

  function renderBreakdown(snapshot) {
    chart.hidden = snapshot.models.length === 0;
    donut.hidden = !snapshot.total;
    if (!chart.hidden) {
      const series = snapshot.models.map(({ model, amount }) => {
        if (!colors.has(model)) colors.set(model, COLORS[colors.size % COLORS.length]);
        const fraction = snapshot.total ? amount / snapshot.total : 0;
        return { model, amount, color: colors.get(model), fraction };
      });
      const rows = series.map(({ model, amount, color, fraction }) => {
        const row = document.createElement("tr");
        const name = document.createElement("th");
        name.scope = "row";
        const key = document.createElement("span");
        key.className = "chart-key";
        key.hidden = donut.hidden;
        key.setAttribute("aria-hidden", "true");
        key.style.backgroundColor = color;
        name.append(key, model ?? "Unattributed model");
        const price = document.createElement("td");
        price.textContent = usd(amount);
        const portion = document.createElement("td");
        portion.textContent = share(fraction);
        row.append(name, price, portion);
        return row;
      });
      byId("models").replaceChildren(...rows);
      if (!donut.hidden) drawDonut(donut, series);
    }

    setUsage("plan", snapshot.plan, "ChatGPT plan · USD unavailable");
    setUsage("unavailable", snapshot.unavailable, "Cost unavailable");
    setUsage("reported", snapshot.reported, "OpenRouter cost reported");
  }

  return ({ snapshot, checkedAt, paused }) => {
    const title = headline(snapshot);
    const partial = snapshot?.total != null && snapshot.unavailable > 0;
    const announcement = [title, partial && "Partial", paused && "Updates paused"].filter(Boolean).join(" · ");
    if (announcement !== lastAnnouncement) {
      byId("headline").textContent = title;
      byId("coverage").hidden = !partial;
      byId("paused").hidden = !paused;
      byId("announcement").textContent = announcement;
      lastAnnouncement = announcement;
    }
    if (snapshot) {
      const data = JSON.stringify(snapshot);
      if (data !== lastData) {
        byId("thread").textContent = `Thread ${snapshot.thread.slice(0, 8)}`;
        byId("demo").hidden = !snapshot.demo;
        renderBreakdown(snapshot);
        lastData = data;
      }
    }
    if (checkedAt) {
      const time = byId("checked-at");
      time.dateTime = checkedAt.toISOString();
      time.textContent = checkTime.format(checkedAt);
      byId("updated").hidden = false;
    }
  };
}

async function readSnapshot() {
  const response = await fetch("./snapshot.json", {
    cache: "no-store",
    redirect: "error",
    signal: AbortSignal.timeout(8_000),
  });
  if (!response.ok) throw new Error("Spend snapshot unavailable");
  return response.json();
}

function startPolling({ request, render, schedule, now }) {
  let snapshot = null;
  let checkedAt = null;
  let failures = 0;

  async function refresh() {
    try {
      const received = decodeSnapshot(await request());
      if (snapshot && received.thread !== snapshot.thread) {
        throw new Error("Snapshot belongs to another thread");
      }
      snapshot = received;
      checkedAt = now();
      failures = 0;
    } catch {
      failures += 1;
    }

    render({ snapshot, checkedAt, paused: failures > 0 });
    schedule(refresh, Math.min(POLL_MS * 2 ** failures, MAX_RETRY_MS));
  }

  return refresh();
}

startPolling({
  request: readSnapshot,
  render: makeView(document),
  schedule: (refresh, delay) => window.setTimeout(refresh, delay),
  now: () => new Date(),
});

export { makeView, startPolling };
