# The Darkstar

A daily, static research newspaper about black holes and neutron stars. The publisher reads recent arXiv abstracts, selects previously unused papers, uses Sol to select and draft attributed reporting and Terra for an independent source audit, creates a research-inspired cover illustration, and writes a dated edition plus an archive. Every article links to the source preprint, preferably its current arXiv HTML rendering (falling back to the abstract page when HTML is unavailable). It does **not** represent preprints as peer-reviewed findings.

## Repository branches

- [`main`](https://github.com/kenost/the-darkstar/tree/main) contains only the generated static website served by GitHub Pages.
- [`source`](https://github.com/kenost/the-darkstar/tree/source) contains this publisher, its deployment script and timer definitions, dependencies, and documentation. It does not contain generated editions, the local issue-data archive, machine credentials, or the legacy tunnel/notification configuration.

The generator runs on Ken's machine because its OpenClaw model authentication is local. Changes to this branch do not themselves deploy an edition. The 07:20 Helsinki timer builds `site/`; the 08:00 timer mirrors that directory to `main`. Commit and push publisher changes to `source` separately. GitHub Pages is configured to serve `main` from its root; it never serves this source branch.

## Search discovery and future monetization

Every saved story has a permanent, paper-ID-based URL such as `issues/2026-12-03/stories/2612.02588/`; changing a headline does not change that path. The front page, dated editions, and RSS entries link to those story pages. Stories have unique titles, descriptions, canonical and social metadata, plus `Article` structured data citing the original preprint. The build writes `sitemap.xml` and a `robots.txt` for the whole archive. On the current GitHub *project* URL, only the origin-root `/robots.txt` is authoritative, so submit the sitemap in Search Console rather than relying on `/the-darkstar/robots.txt`; the latter becomes useful if the site moves to its own domain. `python3 publish.py --rebuild-site` regenerates these pages from the *already audited* issue JSON without calling a model or changing issue content. Public CSS and theme JavaScript are versioned in `public_assets/` and copied into `site/` by that rebuild.

The archive also has an [all-stories index](https://kenost.github.io/the-darkstar/topics/) and three topic indexes: black holes, neutron stars/pulsars, and gravitational waves. Labels are derived conservatively from explicit article and source-paper title terms; multiple labels are possible and an unlabelled story remains in All stories. Each article page and in-edition article offers up to three links to older reports ranked by shared topic and distinctive title terms. This is a navigation aid, not a scientific equivalence claim. Full article text remains on edition pages; no front-page reading flow was removed. Topic URLs are included in the sitemap.

The site owner can add `https://kenost.github.io/the-darkstar/` as a URL-prefix property in [Google Search Console](https://search.google.com/search-console/about). For HTML-file verification, put the exact `google<token>.html` file supplied by Google in `site_support/`, run `python3 publish.py --rebuild-site`, deploy, and verify in Search Console. The build copies only matching verification files to the public root. Then submit `https://kenost.github.io/the-darkstar/sitemap.xml` in Search Console. Search Console account access is required; producing a sitemap does **not** submit or verify the property. If a custom domain is introduced later, update the canonical base and verify the new property before switching it live.

No AdSense code, account, ads, consent manager, or tracking is enabled. If monetization is approved later, the owner can place Google's exact `ads.txt` in `site_support/` for root deployment. An `ads.txt` file alone does not display ads: separately implement the approved ad script/slot, privacy notice and applicable EEA consent handling after editorial and hosting-policy review. Do not put an AdSense publisher ID, a guessed verification token, or placeholder ad code into the site now.

## Local edition

```sh
python3 -m pip install -r requirements.txt
# OpenClaw must have usable openai/gpt-6.2-sol, openai/gpt-6.1-terra,
# and openai/gpt-image-2.5-flare routes for the preferred raster cover
python3 publish.py
python3 -m http.server 8000 --directory site
```

`publish.py --date YYYY-MM-DD` makes a dated edition. It exits without changing anything if that edition already exists; `--force` replaces it. `--dry-run` reports the eligible shortlist without calling AI. An editorial AI pass chooses 3–7 articles according to the strength of that day's research. Before assigning a people profile, the publisher checks earlier publications by the proposed team and searches alternative candidate teams if the first choice lacks a documented collaboration. The writer and reviewer can exchange specific repair requests for up to three writer passes; a malformed reviewer response receives one retry. Every revision is re-audited. If a substantive profile still lacks evidence, the editor tries another team or publishes research analysis instead of inventing biography. An incomplete run never updates the front page. `site/` is the deployable static artifact; `issues/` is the source archive used for duplicate checks. If the raster route is unavailable, Sol attempts a validated SVG cover; if that also fails, a deterministic illustration directed by the research-specific image brief keeps the edition publishable. The site labels the method used.

## Daily automation

The active `darkstar-publish.timer` runs the publisher at 07:20 Helsinki time on Ken's machine. It selects and drafts with `openai/gpt-6.2-sol`, then audits with `openai/gpt-6.1-terra` through the authenticated OpenClaw Gateway, using a dedicated `darkstar-editor` agent with no personal memory or messaging bindings. The publisher verifies the actual model returned and stops rather than publishing on a silent provider fallback. The preferred cover route is `openai/gpt-image-2.5-flare` through the installed OpenClaw image CLI and its existing local OAuth authentication; it does not need a Gemini API key. If the image route is unavailable, Sol attempts a validated SVG illustration before the deterministic fallback. The service allows up to 30 minutes for research and generation. The publisher calls the installed OpenClaw CLI at `~/.npm-global/bin/openclaw` (override with `DARKSTAR_OPENCLAW_BIN`); the agent ID can be overridden with `DARKSTAR_OPENCLAW_AGENT`. Back issues and duplicate checks persist in `issues/`.

Generation is not run by GitHub Actions because the Gateway's local OAuth profile is not available to a GitHub-hosted runner. If moving generation to GitHub later, configure a supported hosted model credential and an equivalent publishing route first.

## Stable free hosting: GitHub Pages

The primary public address is `https://kenost.github.io/the-darkstar/`. This is a GitHub Pages project site: static files live at the root of the **public** repository `kenost/the-darkstar`'s `main` branch, with Pages set to **Deploy from a branch → main → /(root)**. The machine's SSH key authenticates as `kenost`, so no API token is needed for the daily upload. Do not put secrets or publisher source on the Pages **branch**.

`python3 ops/deploy_github_pages.py` pushes the current site and dated issues to its `main` branch. The script uses a separate checkout in `~/.local/state/the-darkstar/pages-checkout`, mirrors **only** the public `site/` tree, and pushes `main`. It is idempotent and never puts `.git` under the local web server's document root. The Pages URL serves the current front page, both archived editions and shared assets independently of the local tunnel. Generated pages carry canonical links to the stable address.

The upload service and timer are installed and enabled under `~/.config/systemd/user`. The existing 07:20 publisher continues to use local Sol/Terra credentials; the upload timer runs at 08:00 Helsinki time and retries every six hours, without requiring those credentials on GitHub. Its first manual run succeeded. The old quick tunnel still serves previously shared links as a legacy route, but its changing-URL notification timer is disabled now that Pages is primary.

Cloudflare Pages Direct Upload is a good alternative if a Cloudflare account becomes available: its free plan provides a fixed `*.pages.dev` name, 500 builds/month and 20,000 static files; a local Wrangler upload can deploy the same `site/` folder. It needs an account, a Pages project, and a Pages-edit API token. Netlify's current 300-credit free plan charges 15 credits per production deployment, so a daily issue would exhaust its deploy allowance in about 20 days even before bandwidth use.

## Local service setup

The versioned `ops/darkstar-publish.*` and `ops/darkstar-pages-deploy.*` systemd units document the live daily schedule. Install them under `~/.config/systemd/user` on the publishing machine, then reload and enable the timers. The unit files currently contain that machine's absolute workspace path; adjust it on another host. The earlier Cloudflare Quick Tunnel is a legacy route for old links, not the primary host, and its local service files are not stored on this branch.

The masthead has a light/dark switch. It saves each reader's preference in local storage, including across dated issues; the generated pages and archived editions share `site/theme.js` and `site/style.css`.

## Email subscription path

The publisher now writes `site/feed.xml`: one RSS item per dated edition, with the permanent edition link and every article's title, deck (ingress), and direct anchor. Items use edition URLs as stable identifiers so repeated uploads do not create new entries. Every generated page advertises the feed and links to a Follow section. Readers can use an RSS reader or ask follow.it to deliver feed updates by email. follow.it handles opt-in and unfollowing; subscriber emails are never stored in `site/` or `issues/`. Readers can unfollow from a received message or their follow.it feed list. Free-plan delivery may lag publication by several hours.

Current free options (checked 27 Nov 2026): [follow.it](https://follow.it/publishers/features-and-pricing) offers a basic RSS-to-email plan with unlimited followers/emails, but its free polling is up to six hours and messages may carry provider branding/ads. [EmailOctopus](https://emailoctopus.com/pricing) offers 2,500 subscribers and 10,000 sends/month, enough for about 333 daily recipients in a 30-day month, with more control over the exact email. [MailerLite](https://www.mailerlite.com/pricing) offers 250 subscribers and 2,500 sends/month, about 83 daily recipients. [Buttondown](https://buttondown.com/pricing) is free for the first 100 subscribers but RSS-to-email is a paid add-on. There is no publisher-owned follow.it account or subscriber list configured; the site's email Follow link opens follow.it's add-a-website flow.

If the daily publisher fails, its locally configured failure handler alerts Ken; the previous edition stays live. That private notification unit is not versioned here.

## Editorial contract

See [EDITORIAL.md](EDITORIAL.md) for the publication's style principles, compact-object beat map, and approach to avoiding repetitive editions.

The generator uses arXiv Atom entries and bounded excerpts from the original PDFs when available. It prioritizes recent black-hole/neutron-star research, excludes previously used arXiv IDs, checks title similarity, and passes prior headlines into every drafting prompt. Its editorial brief asks for question-led, mechanism-first explanations of *why* a result matters, not abstract paraphrases or sensational headlines. It requests distinct deep and accessible treatments, explicit uncertainty and original-paper citations. It validates source IDs/links and rejects unsupported reference URLs. The people profile now follows the researchers and their collaboration beyond the current paper, with enough space for a substantive 650–850-word account. The generator reads affiliations from the paper's first page and fetches earlier arXiv publications shared by at least two current authors. It also retrieves representative prior work by individual authors and cites earlier papers separately. It builds the collaboration story from documented coauthor overlap and methods, and silently omits unsupported personal details instead of writing defensive asides. It does not invent degrees, personal history, or project roles. The publisher can attach a real, appropriately licensed team or instrument photograph from its curated library; it never depicts synthetic people as actual researchers. For up to two non-lead stories, the AI may plan a source-grounded, text-free editorial illustration of the physical scene or structure if it adds visual understanding. No prose cards, flowcharts or labels are drawn inside the image; captions carry the explanation and distinguish conceptual art from data. It never invents a researcher portrait or passes illustration off as an observation. The full paper should still be read before treating any quantitative claim as settled.

Source-grounded equations, when useful, are converted at publication time into native MathML with plain-language captions; the converter is self-hosted in `vendor/` (MIT license), so readers need no external math script. On phones, story text uses larger type and responsive images; the page has no horizontal overflow at 320, 390 or 500 CSS-pixel widths. Cover captions explain the depicted physics and identify the source paper. The About section discloses AI assistance without making production method the caption's headline.

Publication is intentionally stopped if source retrieval, text generation, or a material source/citation issue remains unresolved after bounded repair. Optional visuals are trimmed rather than blocking an issue; the cover uses SVG and deterministic fallbacks if raster generation fails. This avoids silently publishing an empty or misleading daily edition.
