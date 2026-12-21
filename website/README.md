# SC_AI website

The public landing page for SC_AI, served at `ai.softwarecombined.com`. It
explains what the Router and the plugins do, in plain language, for people who
have never seen this repository.

## Build

Use Node 22 or later.

```sh
cd website
npm ci
npm run build     # writes the static site to website/dist/
npm run check     # builds, then checks the content and the output
npm run preview   # builds, then serves dist/ on http://127.0.0.1:4173
```

`dist/` holds `index.html`, `404.html` and `assets/`. Every asset is
self-hosted. The pages have no inline scripts or styles, so they run under a
strict content security policy (`script-src 'self'; style-src 'self'`). The
preview server sends that policy.

## Where things live

| Path | Holds |
|---|---|
| `src/content/site.json` | Every word on the page. Change wording here only. |
| `src/render.mjs` | The HTML structure for each section |
| `src/styles.css` | Layout and the Software Combined dark theme |
| `src/main.js` | Page behaviour: route explorer, filters, reveals |
| `src/scene/scene.js` | The 3D route diagram (three.js) |
| `src/assets/` | Fonts and images |

Each top-level key in `site.json` is one page section, and the built
`<section>` carries the same name in `id` and `data-section`: `hero`, `router`,
`controls`, `router-app`, `outcomes`, `codebase`, `skills`, `download`,
`rollout` and `limits`.

Five values come from the repository at build time, so they cannot go stale.
Write them in `site.json` as tokens:

| Token | Source |
|---|---|
| `{modelCount}` | OpenRouter rows in `router/ai_router/models.json` |
| `{vendorCount}` | Distinct vendors across those rows |
| `{skillCount}` | `SKILL.md` files under `plugins/` and `skills/` |
| `{routerVersion}` | `router/packaging/VERSION` |
| `{pluginList}` | Plugin names in `.agents/plugins/marketplace.json` |

## Rules for the copy

- The page is public. Describe only what this repository does. Leave out
  internal names, amounts, hostnames and anything marked private.
- State limits plainly. Preview features carry a Preview badge.
- Use Australian English, short sentences and no em dashes.
- The install prompts in the `download` section follow
  `docs/start/agent-install-prompt.md` and the marketplace commands in
  `docs/plugins/agent-plugins.md`. Keep them in step with those pages.
- The desktop app picture is a drawn illustration with sample data. Keep its
  labels in step with `docs/start/desktop-menu.md` and
  `docs/clients/thread-spend.md`.

## Design

The page follows the Software Combined dark treatment: a charcoal canvas, SC
Pink for actions, cyan for information and yellow for emphasis, with Space
Grotesk for display and Inter for body text. Motion stops under
`prefers-reduced-motion`, and the route diagram falls back to a flat labelled
layout where WebGL is unavailable.
