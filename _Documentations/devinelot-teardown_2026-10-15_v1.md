# DevineLot — what it is, how it's built, what it does

Source: `00_Sources/DevineLot/` (frozen copy, also at `~/Downloads/DevineLot.zip`).
Written 2026-10-15 from reading the code; nothing was run against the live site.

## In one paragraph

DevineLot is a **web version of Guanyin divination sticks (观音灵签 / kau cim)** for BW Monastery (吉祥宝聚寺), Singapore. The visitor reads some guidance, recites Guanyin's name, then drags/taps a stick cylinder (签筒) on screen. It shakes with a sound for 4 seconds, one numbered stick (1–100) floats out, and a button takes them to the result page showing that lot's poem and interpretation in Chinese and English. Live, it sits under `bwmonastery.org.sg/guanyinqian/` (the Home button points to `https://bwmonastery.org.sg/guanyinqian/lots`). A code comment mentions `chanmh-dev.github.io`, so it seems to have started on GitHub Pages.

## Tech stack

| Layer | What | Notes |
|---|---|---|
| Pages | Plain static HTML, inline `<script>` and `<style>` | No build step, no framework, no package manager |
| Template | BootstrapMade **"Mentor" v2.1.0** (free education theme) | Only `about.html` and `index.html` use it; it brings `assets/css/style.css`, `assets/js/main.js` and the `assets/vendor/` folder |
| CSS/JS libs | Bootstrap 4.5.2, jQuery 3.5.1, Popper | Template pages load local copies from `assets/vendor/`; the app pages (`index1`, `lot`, `guide2`) load them from CDNs (maxcdn, googleapis, cdnjs) |
| Unused template libs | AOS, animate.css, Owl Carousel, Waypoints, CounterUp, icofont, boxicons, remixicon, php-email-form | Loaded by the template pages; little or none of it does anything here. ~8 MB of the folder is these |
| Backend | **Firebase Realtime Database** (JS SDK 8.1.1, project `hitcounter-4ecc7`) | Used only for a global "number of draws" counter. No other server |
| State between pages | `sessionStorage["number"]` | The drawn lot number, handed from the shake page to the result page |
| Content | Pre-rendered images | 100 Chinese result pages + 100 English result pages as JPGs, 100 stick PNGs. There is **no text data file**; the lot text exists only inside the images |

## User flow (page by page)

```
about.html ──Next──▶ guide2.html ──Next──▶ index.html ──Continue──▶ index1.html ──解签──▶ lot.html
 what is it          calm your mind         recite name 3x          shake & draw          the result
```

1. **`about.html`** — "What is the Goddess of Mercy Divine Lot?", EN + 中文, plus "the correct attitude when seeking guidance" (bad lot = karma, repent; good lot = don't be overjoyed). Mentor-template page with a GuanYin image.
2. **`guide2.html`** — cloud background, 『千处祈求千处应，苦海常做度人舟。』, ask one question at a time.
3. **`index.html`** — "put your palms together and recite *Namo Guan Shi Yin Bodhisattva* three times" (EN + 中文), Continue button.
4. **`index1.html`** — the core page. Details below.
5. **`lot.html`** — shows the result for the drawn number, with a sticky bar: **Donation** (opens `offering.bwmonastery.org.sg`), **Lot Interpretation Service** (a modal with the two halls' addresses and hours, which also opens automatically on load), **Home**.

Other files:
- `index2.html` — an early prototype of the drag mechanic (blue background, references a `GuanYin.jpg` that doesn't exist). Not linked from anywhere.
- Root-level `qian*.png`, `qian.pdn` (Paint.NET source of the stick graphic), `qtong.png`, `qtong-small.png` — design working files. The app uses the copies in `assets/img/`.

Which page is the entry point is a hosting question: `index.html` is the "recite" step, but the natural first page is `about.html`. On the live site the "lots" landing page likely links into `about.html`.

## How the draw works (`index1.html`)

The page stacks images with absolute positioning inside `#imgBanner` (max 550px wide, mobile-first):

- `GuanYinPink1.jpg` — Guanyin backdrop
- `qian-tong.png` (`#item`) — the stick cylinder, bottom-left, on top
- 100 `<img class="qian">` sticks (`qian1.png` … `qian100.png`), all `display:none`, positioned to sit inside the cylinder
- `#lot_btn` "Lot number interpretation 解签" — hidden at first
- `.counter` — the global draw count, top-left

Sequence:

1. **Press** the cylinder (`touchstart`/`mousedown`) → `shake.mp3` starts looping. `dragStart` hides the previous stick and the 解签 button, and resets the animation.
2. **Drag** (optional) → the cylinder follows the finger via `transform: translate3d(...)`. A plain tap works too, since press and release are enough.
3. **Release** (`touchend`/`mouseup`) → `dragEnd`:
   - snaps the cylinder back and plays the CSS `shake` keyframes for `0.5s × 8` = 4 s
   - `showLot()` picks `random_num = Math.floor(Math.random()*100) + 1` and shows `#qian{n}`. Its CSS `floatQian` animation slides it from `top:62%` to `top:50%` over 5 s, so it rises out of the cylinder
   - `runHitCounter()` adds 1 to the Firebase counter
   - after 4 s, `stopSound()` pauses the audio and shows the 解签 button
4. **解签** → `sessionStorage.setItem("number", n)` → go to `lot.html`.

`lot.html` reads `sessionStorage.number` and sets two `<img>` sources: `assets/img/lot/lotC{n}.jpg` (Chinese) then `assets/img/lot/lotE{n}.jpg` (English), stacked.

Randomness is a plain uniform `Math.random()` pick in the browser, with no seeding or weighting. Drawing again on the same page just picks again.

## The lot content (`assets/img/lot/`)

Each lot is an A4-portrait image (1654×2339) laid out as a printed temple lot sheet:

- **Header:** lot number + fortune grade (吉凶: 上签 / … — EN "Prophesy: Auspicious")
- **签诗 Lot Verse:** the four-line poem
- **解曰 Interpretation**, **诗意 Meaning of this lot** (e.g. the Pan Gu creation story for lot 1)
- **签诗 / 签解 explanation:** a paragraph of plain-language interpretation
- **事项 Celestial Message:** verdicts for 17 life areas: household, self, investment, business, agriculture/commerce, career, exams, marriage, childbirth, travel, livestock, missing person, lost items, lawsuits, change, sickness, ancestral grave
- **签语:** a one-line summary

The 100-lot Guanyin set is the traditional one, so 1–100 is complete for both languages (200 images). To fix or retranslate a lot you have to re-export its image; there's no source text in this folder.

## Firebase hit counter

- Config (apiKey, `databaseURL: https://hitcounter-4ecc7.firebaseio.com`) is hard-coded in `index1.html`, twice. A Firebase web apiKey being public is normal; what actually protects the data is the database rules, which aren't in this folder.
- Data shape: `/pageCounts/{pushKey} = { page: location.pathname, count, lastvisit, lastreferrer }`. The counter is keyed by URL path, so a different host path starts a new count.
- On page load, `getHitCounter()` initialises Firebase, reads the count and animates the number up from 0 over 4 s.
- On each draw, `runHitCounter()` reads the count, adds 1 and writes it back. That's a read-then-write, not a transaction, so draws happening at the same moment can overwrite each other and get lost.
- **Running the site locally still writes to the production counter** (the hostname check is commented out), though under the path `/…/index1.html` of wherever you serve it.

## Hard-coded business content

All of this is in the HTML, not config:

- Interpretation service, in the `lot.html` modal:
  - BW Monastery Guanyin Hall, Level 1, 1 Woodlands Drive 16 No.1, Singapore 737764 — Mon–Fri 11.30am–1.30pm; weekends 10.30am–12.30pm, 1–3pm
  - BW Monastery Guanyin Hall (Bencoolen), 180 Bencoolen St #01-03, Singapore 189646 — 9.30am–5pm
- Donation URL: `https://offering.bwmonastery.org.sg/`
- Home URL: `https://bwmonastery.org.sg/guanyinqian/lots`
- An out-of-date Zoom notice ("Feb 12, Zoom ID 93847123") is still in the `lot.html` JS. Its `#notification` element is commented out, so it never shows.

## Running it

It's static, so any file server works:

```
cd 00_Sources/DevineLot
python -m http.server 8000
# open http://localhost:8000/about.html
```

It needs internet for the CDN libraries, Google Fonts and Firebase. To deploy, upload the folder as-is to any static host.

## Known quirks and leftovers

Worth knowing before rebuilding or changing it:

- **Dead code in `index1.html`:**
  - `start()`, `timer()`, `disp()` and the whole `getViewport()` table of `y_limit` values by screen height. These are an old JS-driven float animation, replaced by the CSS `floatQian` keyframes; only the `maxWidth` tweaks in `getViewport()` still do anything.
  - `enableLoop()`/`disableLoop()` refer to an undefined `x`.
- `item.addEventListener(...)` relies on the browser making `id="item"` available as a global variable.
- In the Firebase `.catch` handlers, `console.log(error)` refers to an undefined `error`.
- `runHitCounter()` never calls `initializeApp`; it only works because `getHitCounter()` already did on page load.
- Invalid CSS: `//` comments inside `<style>` blocks, duplicate `<head>` tags in `index1.html`/`lot.html`, and `index.html`'s viewport meta uses `;` separators. Browsers tolerate all of these.
- Favicons (`assets/img/favicon.png`, `apple-touch-icon.png`) are referenced but missing.
- About 100 hidden `<img>` tags load up-front, so all 100 stick PNGs are downloaded on page load (~600 KB). Result pages only load the 2 images they need.
- The lot images have no `alt` text. Screen readers and search engines get nothing, and the text can't be copied.
- Spelling: "Devine"/"Goddness" in titles and the folder name. The rendered images say "Divine".

## If rebuilding (pointers for `01_Drafts/`)

- Move the 100 lots into structured data (JSON: number, grade, poem, interpretation, 17 categories × 2 languages), then render as HTML. That makes them accessible, searchable, easy to fix and lighter, and the images can stay as a "printable" view.
- Use one stick image plus the number drawn as text, instead of 100 PNGs.
- Replace the counter's read-then-write with a Firebase `transaction()` or a server increment, and guard it by hostname.
- Put the halls, hours and donation/home URLs in a single config.
- Drop the unused Mentor template vendor files.
