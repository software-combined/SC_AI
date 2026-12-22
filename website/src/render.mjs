// Turns src/content/site.json into static HTML. Layout lives here; wording
// lives in the content file. No inline scripts or style attributes, so the
// page works under a strict content security policy.

const esc = (value) => String(value)
  .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
  .replace(/"/g, '&quot;');

const ICONS = {
  shield: '<path d="M12 3l7 3v5c0 4.5-3 8.3-7 10-4-1.700-7-5.500-7-10V6z"/><path d="M9 12l2 2 4-4"/>',
  rocket: '<path d="M5 15c-1 1-1.500 4-1.500 4s3-.5 4-1.500"/><path d="M9 15l-2-2c1-4 4-8 12-9-1 8-5 11-9 12z"/><circle cx="14.500" cy="9.500" r="1.500"/>',
  people: '<circle cx="9" cy="8" r="3"/><path d="M3 20c0-3.300 2.700-6 6-6s6 2.700 6 6"/><path d="M16 5.500a3 3 0 010 5.800M18 14.500c1.800.9 3 2.900 3 5.500"/>',
  lock: '<rect x="5" y="11" width="14" height="9" rx="2"/><path d="M8 11V8a4 4 0 018 0v3"/>',
  gauge: '<path d="M4 17a8 8 0 1116 0"/><path d="M12 17l4-6"/><path d="M4 20h16"/>',
  chart: '<path d="M4 20V4M4 20h16"/><path d="M8 16v-4M12 16V8M16 16v-6"/>',
  plug: '<path d="M9 3v5M15 3v5"/><path d="M6 8h12v3a6 6 0 01-12 0z"/><path d="M12 17v4"/>',
  layers: '<path d="M12 3l9 5-9 5-9-5z"/><path d="M3 12l9 5 9-5M3 16l9 5 9-5"/>',
  refresh: '<path d="M20 11a8 8 0 10-2.300 5.700"/><path d="M20 5v6h-6"/>',
  arrow: '<path d="M5 12h14M13 6l6 6-6 6"/>',
};

const icon = (name) =>
  `<svg class="icon" viewBox="0 0 24 24" aria-hidden="true" focusable="false">${ICONS[name]}</svg>`;

const sectionHead = (s, id) => `
    <header class="section-head reveal">
      <p class="eyebrow">${esc(s.eyebrow)}</p>
      <h2 id="${id}-title">${esc(s.title)}</h2>
      ${s.lead ? `<p class="lead">${esc(s.lead)}</p>` : ''}
    </header>`;

const action = (a, cls) =>
  `<a class="button ${cls}" href="${esc(a.href)}">${esc(a.label)}${cls === 'primary' ? icon('arrow') : ''}</a>`;

function hero(s) {
  return `
  <section id="hero" data-section="hero" class="hero" aria-labelledby="hero-title">
    <p class="eyebrow">${esc(s.eyebrow)}</p>
    <h1 id="hero-title">${esc(s.title)}</h1>
    <p class="lead">${esc(s.lead)}</p>
    <div class="actions">${action(s.primaryAction, 'primary')}${action(s.secondaryAction, 'ghost')}</div>
    <ul class="badges">${s.badges.map((b) => `<li>${esc(b)}</li>`).join('')}</ul>
    <dl class="facts">${s.facts.map((f) => `
      <div><dt>${esc(f.value)}</dt><dd>${esc(f.label)}</dd></div>`).join('')}
    </dl>
  </section>`;
}

function explorer(s) {
  const e = s.explorer;
  const radios = (name, items) => items.map((item, i) => `
        <label class="choice">
          <input type="radio" name="${name}" value="${esc(item.id)}"${item.family ? ` data-family="${esc(item.family)}"` : ''}${i === 0 ? ' checked' : ''}>
          <span>${esc(item.label)}${item.badge ? ` <em class="badge">${esc(item.badge)}</em>` : ''}</span>
        </label>`).join('');
  const first = e.results[0];
  const results = e.results.map((r) => `
      <dl class="route-result" data-source="${esc(r.source)}" data-family="${esc(r.family || '')}" data-provider="${esc(r.provider)}"${r === first ? '' : ' hidden'}>
        ${['goes', 'signin', 'billed', 'rule'].map((key) => `<div class="row-${key}"><dt>${esc(e.rowLabels[key])}</dt><dd>${esc(r[key])}</dd></div>`).join('')}
      </dl>`).join('');
  return `
  <section id="router" data-section="router" class="router" aria-labelledby="router-title">
    ${sectionHead(s, 'router')}
    <form class="explorer panel reveal" aria-labelledby="explorer-title">
      <h3 id="explorer-title">${esc(e.title)}</h3>
      <p class="hint">${esc(e.hint)}</p>
      <fieldset><legend>${esc(e.assistantLegend)}</legend><div class="choices">${radios('assistant', e.assistants)}</div></fieldset>
      <fieldset><legend>${esc(e.sourceLegend)}</legend><div class="choices">${radios('source', e.sources)}</div></fieldset>
      <div class="route-results" aria-live="polite">${results}</div>
    </form>
  </section>`;
}

function scene(s) {
  const n = s.scene.nodes;
  const node = (id, zone) => `<li data-node="${id}" data-zone="${zone}">${esc(n[id])}</li>`;
  return `
  <figure class="scene" id="scene">
    <div class="scene-canvas" aria-hidden="true"></div>
    <ul class="scene-nodes">
      <li class="zone" data-node="zone-local">${esc(s.scene.zones.local)}</li>
      ${['codex', 'claude-code', 'claude-desktop'].map((id) => node(id, 'assistant')).join('')}
      ${node('router', 'router')}
      <li class="zone" data-node="zone-remote">${esc(s.scene.zones.remote)}</li>
      ${['openai', 'anthropic', 'openrouter', 'bedrock'].map((id) => node(id, 'provider')).join('')}
    </ul>
    <figcaption>
      <span class="caption-text">${esc(s.scene.caption)}</span>
      <span class="legend">${s.scene.legend.map((l) => `<span class="legend-item tone-${esc(l.tone)}">${esc(l.label)}</span>`).join('')}</span>
    </figcaption>
  </figure>`;
}

function outcomes(s) {
  return `
  <section id="outcomes" data-section="outcomes" class="band" aria-labelledby="outcomes-title">
    ${sectionHead(s, 'outcomes')}
    <div class="grid three">${s.items.map((item) => `
      <article class="card tilt reveal">${icon(item.icon)}<h3>${esc(item.title)}</h3><p>${esc(item.body)}</p></article>`).join('')}
    </div>
  </section>`;
}

function controls(s) {
  return `
  <section id="controls" data-section="controls" class="band" aria-labelledby="controls-title">
    ${sectionHead(s, 'controls')}
    <div class="grid three">${s.items.map((item) => `
      <article class="card control tilt reveal tone-${esc(item.tone)}">
        ${icon(item.icon)}<h3>${esc(item.title)}</h3>
        <ul>${item.points.map((p) => `<li>${esc(p)}</li>`).join('')}</ul>
      </article>`).join('')}
    </div>
  </section>`;
}

function routerApp(s) {
  const a = s.app;
  const sp = s.spend;
  return `
  <section id="router-app" data-section="router-app" class="band app-band" aria-labelledby="router-app-title">
    <div class="app-copy">
      ${sectionHead(s, 'router-app')}
      <dl class="app-points reveal">${s.points.map((p) => `<div><dt>${esc(p.title)}</dt><dd>${esc(p.body)}</dd></div>`).join('')}</dl>
    </div>
    <div class="mock-stage reveal" role="img" aria-label="${esc(`${a.name} desktop app and ${sp.name} panel. ${s.note}`)}">
      <div class="mock-tilt" aria-hidden="true">
        <div class="mock window">
          <div class="window-bar"><i></i><i></i><i></i><span>${esc(a.name)}</span></div>
          <div class="window-body">
            <div class="rail">
              <img src="assets/router-icon.png" alt="" width="28" height="28">
              ${a.nav.map((item, i) => `<span class="rail-item${i === 0 ? ' current' : ''}">${esc(item)}</span>`).join('')}
              <span class="status">${esc(a.status)}</span>
            </div>
            <div class="page">
              <strong class="page-title">${esc(a.pageTitle)}</strong>
              ${a.cards.map((c) => `
              <div class="harness">
                <div><strong>${esc(c.name)}</strong><span class="state">${esc(c.state)}</span><small>${esc(c.detail)}</small></div>
                <span class="mock-button">${esc(c.action)}</span>
              </div>`).join('')}
              <span class="mock-button quiet">${esc(a.footerAction)}</span>
            </div>
          </div>
        </div>
        <div class="mock spend">
          <div class="spend-top"><span>${esc(sp.name)}</span><strong>${esc(sp.amount)}</strong><small>${esc(sp.basis)}</small></div>
          <div class="spend-tabs">${sp.tabs.map((t, i) => `<span${i === 0 ? ' class="current"' : ''}>${esc(t)}</span>`).join('')}</div>
          <span class="spend-heading">${esc(sp.heading)}</span>
          <div class="spend-bar">${sp.rows.map((r) => `<i class="tone-${esc(r.tone)}" data-share="${parseInt(r.share, 10)}"></i>`).join('')}</div>
          <div class="spend-table">
            <div class="spend-row head">${sp.columns.map((c) => `<span>${esc(c)}</span>`).join('')}</div>
            ${sp.rows.map((r) => `<div class="spend-row"><span><i class="dot tone-${esc(r.tone)}"></i>${esc(r.model)}</span><span>${esc(r.usd)}</span><span>${esc(r.share)}</span></div>`).join('')}
          </div>
        </div>
      </div>
      <p class="mock-note">${esc(s.note)}</p>
    </div>
  </section>`;
}

function codebase(s) {
  const first = s.modes[0];
  const byId = Object.fromEntries(s.stages.map((stage) => [stage.id, stage]));
  return `
  <section id="codebase" data-section="codebase" class="band" aria-labelledby="codebase-title">
    ${sectionHead(s, 'codebase')}
    <fieldset class="segmented reveal"><legend>${esc(s.modeLegend)}</legend>${s.modes.map((m, i) => `
      <label><input type="radio" name="mode" value="${esc(m.id)}" data-order="${esc(m.order.join(','))}"${i === 0 ? ' checked' : ''}><span>${esc(m.label)}</span></label>`).join('')}
    </fieldset>
    <div class="mode-summaries reveal" aria-live="polite">${s.modes.map((m, i) => `
      <p class="mode-summary" data-mode="${esc(m.id)}"${i === 0 ? '' : ' hidden'}>${esc(m.summary)}</p>`).join('')}
    </div>
    <ol class="stages">${first.order.map((id) => byId[id]).map((stage) => `
      <li class="stage card tilt reveal tone-${esc(stage.tone)}" data-stage="${esc(stage.id)}">
        <h3>${esc(stage.title)}</h3>
        <p class="stage-summary">${esc(stage.summary)}</p>
        <dl>${stage.items.map((item) => `<div><dt>${esc(item.name)}</dt><dd>${esc(item.body)}</dd></div>`).join('')}</dl>
      </li>`).join('')}
    </ol>
  </section>`;
}

function skills(s) {
  const label = Object.fromEntries(s.domains.map((d) => [d.id, d.label]));
  return `
  <section id="skills" data-section="skills" class="band" aria-labelledby="skills-title">
    ${sectionHead(s, 'skills')}
    <div class="chips reveal" role="group" aria-label="${esc(s.title)}">
      <button type="button" class="chip" data-filter="all" aria-pressed="true">${esc(s.allLabel)} <span>${s.items.length}</span></button>${s.domains.map((d) => `
      <button type="button" class="chip" data-filter="${esc(d.id)}" aria-pressed="false">${esc(d.label)} <span>${s.items.filter((i) => i.domain === d.id).length}</span></button>`).join('')}
    </div>
    <ul class="skill-grid">${s.items.map((item) => `
      <li class="skill card tilt" data-domain="${esc(item.domain)}">
        <span class="skill-domain">${esc(label[item.domain])}</span>
        <h3>${esc(item.name)}</h3>
        <p>${esc(item.body)}</p>
        <code>${esc(item.plugin)}</code>
      </li>`).join('')}
    </ul>
  </section>`;
}

function rollout(s) {
  return `
  <section id="rollout" data-section="rollout" class="band" aria-labelledby="rollout-title">
    ${sectionHead(s, 'rollout')}
    <ol class="steps">${s.steps.map((step) => `
      <li class="reveal"><h3>${esc(step.title)}</h3><p>${esc(step.body)}</p></li>`).join('')}
    </ol>
  </section>`;
}

function download(s) {
  return `
  <section id="download" data-section="download" class="band download" aria-labelledby="download-title">
    ${sectionHead(s, 'download')}
    <p class="version reveal">${esc(s.versionLabel)}</p>
    <div class="grid three">${s.platforms.map((p) => `
      <article class="card platform tilt reveal">
        <span class="platform-icon"><img src="assets/${esc(p.icon)}.svg" alt="" width="28" height="28"></span>
        <h3>${esc(p.name)}</h3>
        <p>${esc(p.detail)}</p>
        ${action(p.action, 'primary')}
      </article>`).join('')}
    </div>
    <p class="hint download-note reveal">${esc(s.note)}</p>
    <div class="prompts panel reveal">
      <h3>${esc(s.prompts.title)}</h3>
      <p class="hint">${esc(s.prompts.lead)}</p>
      <fieldset class="segmented"><legend>${esc(s.prompts.legend)}</legend>${s.prompts.items.map((item, i) => `
        <label><input type="radio" name="prompt" value="${esc(item.id)}"${i === 0 ? ' checked' : ''}><span>${esc(item.label)}</span></label>`).join('')}
      </fieldset>${s.prompts.items.map((item) => `
      <div class="prompt" data-prompt="${esc(item.id)}">
        <div class="prompt-head">
          <p><strong>${esc(item.label)}.</strong> ${esc(item.summary)}</p>
          <button type="button" class="button ghost small copy" data-copied="${esc(s.prompts.copiedLabel)}" data-failed="${esc(s.prompts.failedLabel)}" hidden>${esc(s.prompts.copyLabel)}</button>
        </div>
        <pre tabindex="0" aria-label="${esc(item.label)}">${esc(item.text.join('\n\n'))}</pre>
        <p class="copy-status hint" role="status"></p>
      </div>`).join('')}
    </div>
    <h3 class="links-title reveal">${esc(s.linksTitle)}</h3>
    <ul class="link-grid">${s.links.map((l) => `
      <li class="reveal"><a class="link-card" href="${esc(l.href)}"><strong>${esc(l.label)}${icon('arrow')}</strong><span>${esc(l.body)}</span></a></li>`).join('')}
    </ul>
  </section>`;
}

function limits(s) {
  const c = s.cta;
  return `
  <section id="limits" data-section="limits" class="band limits" aria-labelledby="limits-title">
    <div class="limits-list reveal">
      <p class="eyebrow">${esc(s.eyebrow)}</p>
      <h2 id="limits-title">${esc(s.title)}</h2>
      <ul>${s.items.map((item) => `<li>${esc(item)}</li>`).join('')}</ul>
    </div>
    <div class="cta panel reveal">
      <h2>${esc(c.title)}</h2>
      <p>${esc(c.body)}</p>
      <div class="actions">${action(c.primaryAction, 'primary')}${action(c.secondaryAction, 'ghost')}</div>
      <p class="hint">${esc(c.secondaryNote)}</p>
    </div>
  </section>`;
}

function shell(site, body, { title, script }) {
  const m = site.meta;
  return `<!doctype html>
<html lang="en-AU">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>${esc(title)}</title>
  <meta name="description" content="${esc(m.description)}">
  <meta name="theme-color" content="#171922">
  <meta property="og:type" content="website">
  <meta property="og:site_name" content="${esc(m.siteName)}">
  <meta property="og:title" content="${esc(m.title)}">
  <meta property="og:description" content="${esc(m.description)}">
  <meta property="og:url" content="${esc(m.url)}">
  <link rel="canonical" href="${esc(m.url)}">
  <link rel="icon" href="assets/router-icon.png" type="image/png">
  <link rel="preload" href="assets/fonts/SpaceGrotesk.woff2" as="font" type="font/woff2" crossorigin>
  <link rel="preload" href="assets/fonts/Inter.woff2" as="font" type="font/woff2" crossorigin>
  <link rel="stylesheet" href="assets/styles.css">
  ${script ? '<script type="module" src="assets/main.js"></script>' : ''}
</head>
<body>
  <a class="skip" href="#main">Skip to content</a>
  <header class="site-header">
    <a class="brand" href="/" aria-label="${esc(m.siteName)}"><img src="assets/logo-dark.png" alt="Software Combined" width="132" height="46"></a>
    <nav aria-label="Sections">${site.nav.map((n) => `<a href="${esc(n.href)}">${esc(n.label)}</a>`).join('')}<a class="button primary small" href="${esc(site.navAction.href)}">${esc(site.navAction.label)}</a></nav>
  </header>
  <main id="main">${body}
  </main>
  <footer class="site-footer">
    <div class="footer-brand">
      <img src="assets/logo-dark.png" alt="Software Combined" width="132" height="46">
      <p>${esc(site.footer.line)}</p>
    </div>${site.footer.columns.map((c) => `
    <nav aria-label="${esc(c.title)}"><h2>${esc(c.title)}</h2>${c.links.map((l) => `<a href="${esc(l.href)}">${esc(l.label)}</a>`).join('')}</nav>`).join('')}
  </footer>
</body>
</html>
`;
}

export function renderIndex(site) {
  const body = `
  <div class="stage-wrap">
    <div class="stage-copy">${hero(site.hero)}${explorer(site.router)}</div>
    <div class="stage-scene">${scene(site.router)}</div>
  </div>
  ${controls(site.controls)}
  ${routerApp(site['router-app'])}
  ${outcomes(site.outcomes)}
  ${codebase(site.codebase)}
  ${skills(site.skills)}
  ${download(site.download)}
  ${rollout(site.rollout)}
  ${limits(site.limits)}`;
  return shell(site, body, { title: site.meta.title, script: true });
}

export function renderNotFound(site) {
  const n = site.footer.notFound;
  const body = `
  <section class="band not-found">
    <h1>${esc(n.title)}</h1>
    <p class="lead">${esc(n.body)}</p>
    <div class="actions">${action(n.action, 'primary')}</div>
  </section>`;
  // The error page is served at any path, so its assets and section links
  // need absolute URLs.
  return shell(site, body, { title: `${n.title} | ${site.meta.siteName}`, script: false })
    .replaceAll('"assets/', '"/assets/').replaceAll('href="#', 'href="/#');
}
