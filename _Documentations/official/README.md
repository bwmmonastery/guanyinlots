# Official documentation for the DevineLot stack

Fetched 2026-10-25. Official docs for each technology `DevineLot/` uses, pinned to the version in the code where the docs are published per version. The breakdown of the app is in `../devinelot-teardown_2026-10-15_v1.md`.

## What's here

| Folder | Technology (version in code) | Source of these docs | Used in DevineLot for |
|---|---|---|---|
| `firebase-v8-realtime-database/` | Firebase JS SDK **8.1.1** (namespaced API), Realtime Database | firebase.google.com/docs, converted from HTML to Markdown | The global draw counter in `index1.html`: `initializeApp`, `database().ref()`, `child`, `orderByChild().equalTo().once("value")`, `push().key`, `update()`, `ServerValue.TIMESTAMP` |
| `bootstrap-4.5.2/` | Bootstrap **4.5.2** (CDN). The local `assets/vendor/bootstrap` copy is 4.5.0 | `twbs/bootstrap` tag `v4.5.2`, `site/docs/4.5` (Markdown) | Layout grid, buttons, the sticky bar and the **modal** in `lot.html` |
| `popper-1.16.0/` | Popper.js **1.16.0** (CDN) | `popperjs/popper-core` tag `v1.16.0`, docs Markdown | Required by Bootstrap 4's JS (dropdowns, tooltips). Not called directly |
| `jquery-api/` | jQuery **3.5.1** | `jquery/api.jquery.com` (`entries/*.xml`, one file per method; `<added>` tags give the version each was added in) | DOM work such as `$(".counter").text(...)`, show/hide, and the Mentor template's `main.js` |
| `mdn-web-platform/` | Browser APIs (no version) | `mdn/content`, one page per API, file named after its MDN path | `sessionStorage` (lot number handoff), `new Audio` / `play` / `pause` / `loop` (shake sound, autoplay rules), touch and mouse events (drag the cylinder), CSS `@keyframes` / `animation` / `translate3d` (shake and float), `Math.random` (the draw), `setTimeout`, `document.referrer`, `location.pathname`, viewport meta |
| `template-libs/` | Libraries bundled by the BootstrapMade **Mentor 2.1.0** template | Each project's own repo at the bundled version | Loaded only by `about.html` and `index.html`; mostly unused (see teardown) |

`template-libs/` contains:
- `aos-2.3.4/` — AOS scroll animations (README, CHANGELOG)
- `animate.css-4.1.0/` — README plus the doc site's Markdown sections
- `owl.carousel-2.3.4/` — README plus doc pages (`.hbs` HTML templates)
- `waypoints-4.0.1/` — API, guides and shortcuts from the `gh-pages` site source
- `counterup/` — jquery.counterup README (bundled 2.1.0)
- `jquery.easing/` — README
- `boxicons/`, `remixicon-2.5.0/` — README

## Not included
- **BootstrapMade Mentor template / `php-email-form`**: the only docs are BootstrapMade's product pages, not a docs set. See bootstrapmade.com/mentor-free-education-bootstrap-theme/.
- **IcoFont 1.0.1**: no public docs repo, only the icon search at icofont.com.
- **Firebase Auth** (`firebase-auth.js` is loaded but never called) and the modular v9+ API reference. `firebase-v8-realtime-database/web__modular-upgrade.md` covers moving from v8 to the modular API.

## Notes for whoever uses these
- Firebase guide pages show both "Web modular" and "Web namespaced" code. DevineLot uses the **namespaced** (v8) style. The `ref-v8__*.md` files are the exact v8 API reference.
- To fix the counter race noted in the teardown, read `database__web__read-and-write.md` → "Save data as transactions" and `ref-v8__firebase.database.Reference.md` → `transaction`. `ServerValue.increment` is in `ref-v8__firebase.database.ServerValue.md`.
- For whether the public apiKey matters, read `projects__api-keys.md` and `database__security__*.md` (the rules are what protect the data).
- jQuery's API docs are not split by version; check an entry's `<added>` tag against 3.5.1.
