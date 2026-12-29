# Roccobot Design System

The design system of the personal brand of Rocco Casadei, a.k.a. Roccobot, graphic designer and
photographer: the AIV and Aomidori apps, the roccobot.me photography site, and the pages and
documents that bear his name. The app rules were born in AIV, and
Aomidori for Android adopts them; Aomidori for Mac follows the macOS interface guidelines, and
takes colors, mark and voice from here.

This is the English version of the manual (`design/README.md` is the Italian one, and the Italian
text wins if the two ever disagree). It goes with the page for designers,
[Roccobot Design System](https://roccobot.github.io/design/), which is the only source of the
design system. It is a service page of the `Roccobot/roccobot.github.io` hub, in the
`design/` folder, served by GitHub Pages. The same folder holds:

- `design/tokens.json`, the color, type and size tokens, where the page takes every value from;
- `design/README.md`, the manual in Italian, and `design/README.en.md`, this English version;
- `design/components/`, the sheets of the Tondo and of the Start menu, in Italian and in English;
- `design/assets/`, the brand files: the sign (`mark/`), the Roccobot icon (`icon/`), the
  wordmark (`wordmark/`), the animated logo (`logo-anim/`), the name in giant letters
  (`letters/`), the identity sheet (`identity/`) and the AIV icon (`icons/`);
- `design/build/`, the generator: `build.py` with `template.html` and `contrast.py`, `assets.py`
  and `bold.py` for the mark files, `logoanim.sh` for the animated logo, and the browser check `check.cjs` with `fonts.py`.

Every file can also be read without cloning the hub, at the page address followed by the path
(<https://roccobot.github.io/design/tokens.json>).

- **How it changes**: edit the tokens, the manual or the template, run `design/build/build.py`
  (and `design/build/bold.py`, then `design/build/assets.py`, for the mark files), then
  `design/build/fonts.py` and `design/build/check.cjs` for the check, and commit everything together. The page
  (`design/index.html`) is never edited by hand. `design/build/brandcheck.py` compares the
  paths of the icon, the wordmark, the sheet and the giant letters with the other copies of the
  same drawing, `hub/` included, and runs after every change to those files. `check.cjs` takes a
  width and a theme (`390 light`), so the four checks can run at the same time, and the `CHROMIUM`
  variable tells it which browser to use.
- **The version** is a whole number, `version` in `design/tokens.json`, one more at every
  publication: it is the version of the design system and of the page together. It shows small in
  the top bar, with a `v` in front, and with its date at the bottom of the page.
- The page is not in search engines (`noindex`) and not in `sitemap.xml`, like `hub/`: it
  opens for whoever has the link.
- **Two languages, Italian first**: the page opens in Italian, and the `L` key without
  modifiers, or the button at the top right next to the theme button, switches to English; a link
  with `?lang=en` opens it in English. Language and theme are not remembered (`Roccobot.md`
  § '🌗 Lingua e tema: le domande prima di cominciare'): no `localStorage` and no cookies, and
  switching the language drops `?lang=en` from the address, so a reload opens the page in Italian
  with the system theme again. The two buttons keep the same width in every language and theme,
  because each holds all its labels stacked and shows only one: switching moves nothing. Every
  text of the template and of the tokens exists in both
  languages (in the template as a pair of `lang="it"` and `lang="en"` elements, in the tokens as
  the `usage_en`, `name_en`, `sample_en` and `value_en` fields), and the browser check measures the
  lines in both. New text enters in both languages at once, written with `/microcopy-it` and
  `/microcopy-en`; the English is American.

## How to use it

- Colors, sizes and radii are the tokens of this system: code uses the token, never a copied
  value.
- App rules apply to AIV and to Aomidori on Android, except where an entry says **AIV only** or
  **Aomidori only**.
- App sizes are in Android dp, written in px because the format asks for it: 1 px equals 1 dp.
- The design system is a reference, not the history of the work: it doesn't say who chose what,
  when, or under which code. Where an approval is really needed, the owner gives it. The two
  themes are light and dark, with no other names.
- An entry marked **Proposal** isn't decided yet, and is used only after the owner's choice.
- A new or changed rule enters here in the same round it enters a product. Sources: the AIV rules
  (`Rules.md` and `docs/` in its repo), the Aomidroid map (`.scratch/aomidroid/` in the Aomidori
  repo) and, for the web, the presentation page (the hub's `index.html`) and RoccoHub (`hub/`).

## The mark

Roccobot's personal sign, drawn as a path (`design/assets/mark/`). It is always used from the original file.

- **Never modified**: the path is never redrawn, rounded, distorted or matched to other glyphs,
  not even where a product rule prescribes it for every other drawing. Only its color changes. The
  only thicker version is the one that goes with the name in giant letters (§ 'The icon, the
  wordmark and the watermark').
- **Allowed colors**: `marchio` (turquoise) on the dark background, at 6.93, the main form;
  turquoise on the light background, at 2.43 (2.06 on `servizio-fondo`, the light background of
  card-based pages), large only; `contenuto-su-accento` on turquoise, at 5.19; mint
  on petrol, at 5.46.
- **Weighted centering** (the official reference): center the **ideal square** of
  the sign, not the box of the drawing; some strokes stick out of it, and that is how the glyph
  looks centered to the eye. The measures are relative, so they hold at any size:
  - in a tile the ideal square takes **58.5% of the side**, in width and in height, and it is
    centered, leaving 20.75% of the side clear on each edge;
  - as a share of the ideal square's side, the drawing sticks out by 5.8% on the left, 6.2% on the
    right and 3.1% at the bottom, and at the top it starts 1.3% below the square's edge;
  - so the center of the drawing's box is 2.2% of the side lower than the center of the square,
    and weighted centering moves it.

  The files in `design/assets/mark/` already have their frame centered this way, and the
  coordinates for anyone writing a `viewBox` are in the generator (`design/build/build.py`,
  `MARK_SQUARE`).
- **Clear space**: a tenth of the ideal square's height clear on
  every side.
- **Minimum size**: 16 px on screen; below 24 px only on full-contrast backgrounds. The only
  exception is a few smaller favicons, even though they read less well.

## The icon, the wordmark and the watermark

- **The Roccobot icon** (`design/assets/icon/`): the sign on the supercircle tile, mint
  `#EBFFF7` on turquoise `#43B59E`, and the inverse, with the two colors swapped. The tile is a
  supercircle drawn in the file, not a square with rounded corners: never rebuild it with a
  `border-radius`, and never crop it.
- **The wordmark** is the sign followed by the name, in two weights.
  - **Giant letters** (`design/assets/letters/`), for headers and titles: `roccobot-lockup.svg` on
    turquoise and `roccobot-lockup-dark.svg` on dark backgrounds. The three O's are colored and the
    sign takes the color of the second one; the drawing is described below, in the entries on the
    name in giant letters and on the sign before it.
  - **Thin** (`design/assets/wordmark/`), for everything else, in three versions. On light, black
    letters at 60% and a turquoise sign; on dark, letters in `#FCFBF8` at 70% and a turquoise sign;
    on turquoise, letters in `#FCFBF8` at 70% and a mint sign. The letters never take the accent,
    and the sign never takes the color of the letters.
- **The animated logo** (`design/assets/logo-anim/`): the sign draws itself in the center, then
  the name arrives. Like the wordmark, it comes in two weights.
  - **Giant letters**, for dark (`dark`) and light (`light`) backgrounds: the one for light
    backgrounds has the letters, the coral and the petrol of `roccobot-lockup.svg`, with the sign
    and the second O in turquoise. `roccobot-logo-giant-dark.webp` and
    `roccobot-logo-giant-light.webp` are the transparent animations for pages, lossless WebP files
    1024 px wide, and the two `-still.png` files their last frame, for those who ask for less motion.
    The sign is written in brushstrokes with the bristles showing, and the name starts at once and
    slows down for a long time.
  - **Giant letters, playful**: the same animation, with the same colors and formats
    (`roccobot-logo-playful-dark.webp`, `roccobot-logo-playful-light.webp` and their `-still.png`
    files), but the T and the R arrive crooked and straighten up while the logo is still coming to
    rest. The two versions are in sync.
  - The transparent videos, 3840 × 900 px, 60 frames per second and 6.15 seconds long (`playful`
    in the name for the playful one), are in the
    hub's release
    [`roccobot-logo-animated`](https://github.com/Roccobot/roccobot.github.io/releases/tag/roccobot-logo-animated),
    because GitHub refuses files over 100 MB in a repo: in ProRes 4444 with premultiplied
    alpha for editing, in HEVC with straight alpha for a light file (WebKit multiplies by it anyway,
    and the blurred edges would turn dark), whose transparency shows in Safari and in Apple's apps.
  - All these files are made by `design/build/logoanim.sh <folder> [versions]`, on a Mac: it draws
    the paths of `roccobot-lockup-dark.svg` with `logoanim.swift`, which holds the timing and the
    motion blur (the shutter stays open for 1/40 of a second), and leaves
    the videos in the given folder, to be uploaded with
    `gh release upload roccobot-logo-animated --clobber`.
  - **Thin**, in 105 frames made for a dark background. `roccobot-logo-frames.zip` holds the
    transparent 2048 × 480 px PNG frames, as delivered; `roccobot-logo.mp4` is the near-lossless
    H.264 video, on the `#151B1A` background, with colors converted in BT.709, because H.264 has no
    alpha channel; `roccobot-logo-animated.webp` is the transparent animation for pages, a lossless
    animated WebP 1024 px wide, and `roccobot-logo-still.png` its last frame. It runs at 24 frames
    per second, so 4.4 seconds.
  - On the page the animations show over a barely visible checkerboard, which reveals the
    transparency.
- **The name in giant letters** (`design/assets/letters/`): ROCCOBOT built from lines and circles,
  with 'Rocco' above the R and 'Casadei' below the T in Archivo, for the header of a mosaic page.
  - The O's and the C's pass the straight letters by 4 units above and 4 below (284 against 276): a
    round letter as tall as the others would look shorter. The same goes for any round letter or
    figure added to them, such as the 2 of the year in a signature.
  - It is thirteen pieces with a single thickness. The leg of the R is straight, and the space after
    the two C's is tighter than between the other letters, because the C is open on the right. The
    three O's are colored, in the order coral, light and petrol (in the dark theme the light one is
    turquoise), and the rest takes the text color. The colors are the tokens `mosaico-testata`,
    `mosaico-su-turchese` and `mosaico-lettera-`.
  - The letters have 6.48 in the light theme and 12.05 in the dark one. In the light theme the
    three O's stay below 3 (1.19, 2.43 and 2.26): a logotype has no threshold (WCAG 1.4.3), and the
    alternative text with the full name, Rocco 'Roccobot' Casadei, is never missing.
  - It is still at rest. Under the mouse, or on tap, the wave starts from the closest letter, the
    pieces move away from the pointer and the two C's spin in place; with reduced motion it stays
    still.
  - It goes once per page, at the top: it fills the window on the presentation page, and is at most
    920 px wide in RoccoHub and on the userscripts page. It doesn't replace the sign or the thin
    wordmark in favicons, icons, signatures and watermarks.
  - `roccobot-letters.svg` is the original, for the turquoise background; `assets.py` writes
    `roccobot-letters-dark.svg`, for the dark theme. They hold the thirteen pieces, without the two
    words.
- **The sign before the giant name** (`design/assets/letters/`): the thicker sign, which lives
  before ROCCOBOT in giant letters, and in the icon of roccobot.me.
  Everywhere else the original sign is used.
  - **The shape doesn't change**: every edge of the original path moves outward by the same amount,
    so angles, curves and cuts stay the same. The thickness gives the sign the same visual weight as
    the letters, that is the same share of its box covered; at the full thickness of the letters the
    inner spaces would almost close.
  - It is exactly as tall as the straight letters, and its distance from the R is about half a word space.
    The measures are the constants of `design/build/bold.py`.
  - **One color only**, the one of the second O (`mosaico-lettera-chiara`): light on turquoise,
    turquoise on dark.
  - `bold.py` writes `tian-bold.svg`, the sign alone, and `roccobot-lockup.svg`, the sign with the
    name; `roccobot-outline.svg` is the name as closed outlines, for where it stands still. They are
    for turquoise, and `assets.py`, which runs next, writes their `-dark` versions for dark
    backgrounds. `brandcheck.py` computes the sign again from the original and compares it with the
    files.
  - `roccobot-me-icon.svg` is the icon of roccobot.me (browser tab and installed app): the sign in
    white on a full `#43B59E` square, with no shape, because the system does the masking; `bold.py`
    writes it. `roccobot-me-icon.png`, 300 px, is the same drawing for Squarespace.
- **The logo in the header of roccobot.me** (`design/assets/letters/`): the sign and ROCCOBOT in
  letters thinner than the giant ones, for the dark background. It lives only in that header,
  without 'Rocco' or 'Casadei'.
  - The letters keep the outer edges of the giant ones: only the thickness changes, and the leg of
    the R leans a little more. The strokes of the sign are as thick as the letters. The measures are
    the constants of `design/build/melogo.py`.
  - `melogo.py` writes `roccobot-me-logo.svg`, and `brandcheck.py` computes it again. The transparent
    PNG next to it, 2500 px wide, is the one uploaded to Squarespace, which doesn't take SVG: if the
    drawing changes, it is made again at the same size and uploaded again.
  - Under the mouse, on computers only, the three O's swap colors, one after the other from left to
    right, and go back when the mouse leaves; nothing moves, and with reduced motion it stays still.
    They are three rings in the custom CSS of Squarespace: `melogo.py` prints their places, to copy
    there if the drawing changes.
- **The watermark**: a photograph is signed by the watermark, not by the mark. It is the sign
  with the name and the year (`ROCCOBOT '25`) or with the domain (`ROCCOBOT.ME`), in gray
  `#BABABA` at 60%, never in the accent. The identity sheet (`design/assets/identity/`) puts
  together the sign, the icon, the wordmark and the two watermarks.
- These are the owner's vector files: `assets.py` writes the other versions by changing the
  colors only, and the paths are never touched.

## Colors

The two **primary accents** are `turchese`, turquoise (`#43B59E`), and `petrolio`, petrol
(`#00727B`), and they complete each other: turquoise reads on the dark background (6.93), petrol
on the light one (5.50). `accento` is turquoise in the light theme and petrol in the dark one, and it
is the color of the icon.

- **Text and accent**: the accent never carries body text, nor thin graphics, that is marks that
  stay below 3:1 on their background (a thin line, a bracket, a handle). Accent text and those
  marks use `testo-accento` (`#0B6B5B` and `#4FD9BE`), and text on the filled accent uses
  `contenuto-su-accento`.
- **The checkerboard**: behind a transparent image there is a checkerboard of `scacchiera` (12)
  squares, because in a viewer transparency is information.
- **A background with its own theme**: text and marks drawn straight on a background that has a
  theme of its own (the viewer's black, the checkerboard) take that theme's colors, not the app's:
  with the app's light theme and a dark background, a dark message would be unreadable.
- **Backgrounds**: `fondo` (`#FCFBF8`, `#151B1A`) for screens and pages; `superficie` for the
  cards of web pages; `superficie-scheda` (`#F3F1EE`, `#283130`) for bottom sheets, windows, panels
  and editors in the apps, which is also Material 3's default window background; `superficie-alta`
  for fields and highlighted rows. The dark background is a gray with a touch of blue and green,
  not a green.
- **Error**: `errore` (`#B3261E`, `#F2B8B5`, Material 3's default red) for errors and for the
  button that does what can't be undone (`Delete`, `Discard`); the accent stays for actions. On the
  window background (`superficie-scheda`) it reads at 5.80 and 7.82, on the background at 6.32 and
  10.22. The red of used-up quotas, in RoccoHub, is `soglia-rosso-intenso`.
- **Mosaic pages** (the presentation page and RoccoHub): the `mosaico-` family, with one text color
  for each background (§ 'The mosaic style'). Coral lives only there, and never marks an error. A
  used-up quota has three levels, `soglia-arancio` from 50%, `soglia-rosso` from 70% and
  `soglia-rosso-intenso` from 90%, always with the number beside it and measured on
  `mosaico-carta`.
- **Card-based service pages** (RUIAS, the hub's `ruias/` page): they have backgrounds of their own,
  `servizio-fondo` and `servizio-scheda` (in the dark theme `fondo-intermedio` and
  `scheda-intermedia`), so text colors of their own, in the `servizio-` family. Filled buttons use
  `servizio-accento`, the accent reversed from `accento`: petrol with white text in the light
  theme, turquoise with dark `servizio-su-accento` in the dark one, because white on turquoise
  would read at 2.52.
- **Text**: `testo` (16.55 and 14.21), `testo-secondario` for notes and captions, `contorno` for
  control borders, `linea` for dividers that carry no information.
- **A slider's rail holds 3:1 on the background it sits on**: the default color of the off track
  disappears on a darker background, and on `superficie-scheda` the rail is `contorno` (3.55 and
  4.27). A slider on a new background gets its own color, measured.
- **Aomidori palette**: `turchese-luce`, `menta-chiaro`, `ardesia`.
- **The theme chosen inside an app isn't the system one**: every color goes through the app's
  palette.
- **Contrast**: 4.5:1 for text, 3:1 for graphics (icons, control borders, focus indicator). It is
  measured on the component's real background and declared; the owner approves any exception, with
  its number stated. The two declared exceptions are turquoise in the light theme (2.43, and 2.06 on
  `servizio-fondo`) and the
  AIV icon in the light theme (2.42).
- **Color by role**: the accent is action, headings
  are structure, neutral is text, and a new element takes the color of its role, not the one that
  looks best where it happens to sit. One hue at several depths makes a scale; nearby hues
  shouting together make noise.
- **Color is never alone**: wherever color tells something apart (an active item, an emphasis),
  weight or position does too.
- **How to add a color**:
  1. decide its role (action, structure or text);
  2. pick the value in both themes, never looking at only one;
  3. measure the contrast on the worst background it can land on;
  4. check the hue distance from the colors that can sit next to it: a colored heading stays at
     least 20 degrees away from the link hue, or it reads as a link;
  5. if it stays below the threshold, either fix it or make it a declared exception, with the
     number and the reason, approved by the owner;
  6. write it in this design system first, and only then in the code.

## Iconography

- **The AIV icon** is the most representative of the brand: the A with the sun disc
  (`design/assets/icons/`). In the light theme mint on turquoise, in the dark one light turquoise
  on petrol:
  both layers change.
  - **Centering**: the glyph is centered on the tile and then raised by **8.33% of its own
    height** (one twelfth), not of the tile's side: it is the optical adjustment that moves the
    rounded triangle toward its tip, with the disc following. The app icon is the reference. On a
    512 icon with a 257 px tall glyph that means 21.4 px above the center. The value lives in
    `tokens.json` (`centratura-icona-aiv`) also as a **point of the drawing**: in path units it is
    (54, 54), and it goes on the tile's center at any scale. For a glyph at scale `s` on a 108
    canvas the translation is therefore `54 - 54 x s` in both directions.
- **The Aomidori icon for macOS** is the example of an adaptive icon in the Liquid Glass style:
  the system shows the version for the current theme, and the tile shape is drawn in the file.
  The page shows the two files of the Aomidori download page (the hub's `Aomidori/assets/`),
  copied unchanged from the app repo.
- **Android app icons are adaptive**: a full square, with the subject in the safe zone at about
  45% of the side, and no drawn shape; the crop is up to the phone.
- An app drawing lives in `res/drawable/ic_<name>.xml`, and a catalog lists them all. Convex
  corners are rounded with a radius of 0.4 on 24; Material glyphs aren't, except the ones the
  owner picks; the app marks and the hand-drawn folders are untouchable.

## Typefaces

- **Brand and web**: Archivo (Google Fonts), with `"Helvetica Neue", Arial` as fallback, like the
  roccobot.me site. Text at 17 px with line height 1.5; uppercase kickers at 12 px with 0.08 em
  letter spacing.
- **Mosaic pages**: Archivo with its variable width, loaded with the `wdth` axis. Tile titles have
  weight 800, width 104% and a line height below 1; the tokens are `mosaico-titolo`,
  `mosaico-nome`, `mosaico-testo`, `mosaico-etichetta` and `lettere-nomi`.
- **App interface**: system Roboto, with the Material 3 scale, which AIV uses without overriding
  it; the interface follows Android's font scale.
- **Reading in Aomidori**: set by the styles (Aomidori Flex and its variants) in Roboto Flex; verse
  and quotations in Noto Serif; code in JetBrains Mono. The `Carattere personalizzato` setting
  (custom typeface) chooses among Literata, Noto Serif, Roboto Flex and Inter.
- **Fixed-width digits where they change** (a running time, a value being adjusted, `tnum`): with
  proportional digits the number changes width at every step and moves what sits next to it.
- **No word is left alone at either end of a sentence** in paragraphs: it is tied with a
  non-breaking space, on the web paragraphs use `text-wrap: pretty` and headings
  `text-wrap: balance`, and a consequence sign (`→`, `>`, `›`) wraps together with the words next to
  it. Where that can't be done, the owner is told before the release.

## Sizes

- The base step is `passo-griglia` (8): distances are multiples of it (`spazio-2`, `spazio-3`,
  `spazio-6`).
- The **Tondo**: `tondo` (44) in diameter, `tondo-fianco` (24) from the side and `tondo-basso`
  (16) from the bottom, on the side chosen in `Preferred button position`.
- Every touch target is at least `bersaglio-minimo` (48) in the apps, 44 on the web.
- Windows: a phone is below 600 on its short side, narrow up to 800; a dialog is at most 520 wide
  and sits 15% below the center, with `aria-dialogo` around it.
- On the web body text is at most `misura-testo` (40 rem) wide, cards have `raggio-scheda-web`
  (14) and buttons are pills (`raggio-pieno`).
- **Nothing moves because some content changes or arrives later**: digits that change have a fixed
  width; a panel that swaps two contents is as tall as the taller one; the name under a thumbnail
  always keeps its lines, even when short or not there yet; what arrives later has its place
  reserved from the start.
- **A one-line text shrinks down to a minimum size**, which each element declares, and only below
  that minimum does it wrap; it is cut only as a last resort, and what doesn't show stays in the
  screen reader's description.

## Motion

AIV's transitions, Back gesture and animations, which are the house rules (AIV's `Rules.md`,
§ '🎬 Le animazioni dentro una schermata che arriva', and the comments on the constants in its
code). The values are also in the tokens, family `movimento`, each with its constant in the
`source` field. `FastOutSlowIn` is Compose's default curve.

| what | duration and curve | source |
| --- | --- | --- |
| screen change | 180 ms, `FastOutSlowIn` | `SCHERMO_MS` |
| viewer, entrance and exit | 100 ms, `FastOutSlowIn` | `CUT_FADE_MS` |
| Back gesture | 180 ms with the finger at the end, linear | `PredictiveBack.kt` |
| Back into the thumbnail | 300 ms, quartic ease-out | `SWIPE_MS` |
| Back on a menu | down to 90%; 100 ms if canceled | `BACK_SCALE` |
| scrim behind panels | rises with the panel's movement and goes down in a straight line over 270 ms; behind the sheet it follows its travel | `Veil.kt`, `LabMotion.IN_MS`, `LabMotion.VEIL_OUT_MS`, `Sheet.kt` |
| menu entrance | 120 ms from scale 0.96, `CubicBezier(0.2, 0, 0, 1)` | `MENU_IN` |
| menu exit | 75 ms, linear | `MENU_OUT_MS` |
| Fluido curve, motion with no finger that is neither an entrance nor an exit | `cubic-bezier(0.25, 1, 1, 1)` | `GENTLE` |
| movement spring, of the panels | stiffness 540, damping 1: 320 ms; `cubic-bezier(0.26, 0.28, 0.12, 1)` approximates it | `LabMotion.SPATIAL`, `SPATIAL_MS` |
| fade spring, of the panels | stiffness 2820, damping 1: 140 ms, the same shape | `LabMotion.EFFECTS`, `EFFECTS_MS` |
| exit fade spring | stiffness 1150, damping 1: 220 ms, played backwards | `LabMotion.EFFECTS_OUT`, `EFFECTS_OUT_MS`, `lab_fade_out.xml` |
| bottom sheet entrance and exit | 320 ms, the movement spring, with the trail; no fade (the selection sheet and the notices also have it, 140 ms on entrance and 220 on exit) | `LabMotion.SHEET`, `SHEET_MS`, `Sheet.kt` |
| centred window entrance | 320 ms from 92%, the movement spring; opaque on the 140 ms spring; no trail | `lab_window_in.xml`, `SPATIAL_MS`, `EFFECTS_MS` |
| centred window exit | 320 ms down to 92%, the same spring; fades on the exit spring, 220 ms played backwards; no trail | `lab_window_out.xml`, `SPATIAL_MS`, `EFFECTS_OUT_MS` |
| trail of a travelling sheet | vertical blur, peak of 10 dp on entrance and 5 on exit, in proportion to the way the spring covers in one frame; past the edge it fades into transparency; where `Effetto movimento` has `Pannelli dal basso` on | `SHEET_TRAIL_IN_DP`, `SHEET_TRAIL_OUT_DP`, `LabMotion.blurDp`, `verticalTrail` |
| window gliding with the keyboard | 250 ms, the Fluido curve | `GLIDE_MS` |
| pill, opening and closing | 160 ms, exponential | `PILL_OPEN_MS` |
| Start menu, from its corner | 110 ms, the pill's curve | `START_IN_MS` |
| jump to top and bottom | 280 ms plus 0.16 ms per pixel, at most 800 | `Jump.kt` |
| swipe and image settling, and the change of space for the info bar | 220 ms; with the finger still the Fluido curve, with the finger moving `cubic-bezier(0.3, 0.3 x v, 0.3, 1)`, with v the finger's speed divided by the average speed, between 0 and 3 | `SNAP_MS`, `BAR_ROOM_MS`, `releaseEasing` |
| stand-in giving way | 150 ms | `THUMB_FADE_MS` |
| header stopped halfway | after 2,000 ms, in 250 ms | `FRONT_REST_MS` |
| Tondo while reading | after 2,000 ms, in 150 ms | `READING_SHOW_MS` |
| cover going back to recents | 300 ms | Aomidori |
| notices | 2,000 or 3,000 ms on screen | `NOTICE_MS` |
| web pages, hover | 160 ms | `design/` |
| mosaic, runs (a tile that opens, a photo that turns to color) | 750-900 ms, `cubic-bezier(0.78, 0, 0.14, 1)` | `mosaico-corsa` |
| mosaic, arrivals (the sheet of color, the arrow, the screenshot) | 500-1,100 ms, `cubic-bezier(0.16, 1, 0.3, 1)` | `mosaico-arrivo` |
| giant name, wave | 1,820 ms per letter, 136 ms between one and the next | `lettere-onda` |
| giant name, spin of the C's | 1,300 ms, the curve of the runs | `lettere-giro` |

### The rules of motion

- **No screen change is a hard cut**: a 180 ms fade, and 100 ms only for the viewer's entrance and
  exit.
- **Opacities multiply.** An animation played under the screen fade shows only its tail: what must
  be seen waits for the screen to arrive, and what arrives with the screen (a background, a band,
  the content) stays still.
- **Duration follows distance.** A fixed time for short steps; for a sheet that travels its own
  height a longer time (320 ms) on a spring that starts at rest, speeds up and arrives at rest, with
  no bounce; for a long jump a duration that grows with the distance, with a cap.
- **The exit has the same movement spring as the entrance, except for the menu.** The bottom sheet
  and the centred window come in and leave on the movement spring (320 ms); a menu enters in 120 ms
  and exits in 75, with a single fade.
- **The exit fade is the entrance played backwards** (220 ms against 140): the opacity stays nearly
  full in the first half and drops in the last third. Flipping the entrance in value (`1 - spring`)
  would take away half the opacity in the first quarter of the duration, with any spring, and the
  exit would look like a cut. The scrim and the blur behind a centred window go down in a straight
  line over 270 ms, 50 ms longer than the window, so the background turns sharp after the window
  is gone.
- **Declared exception: a window that opens another one on top of itself** (a notice, a small
  panel) doesn't leave, it steps aside and comes back. It stays full until the other one has fully
  come in, then fades out in 140 ms on the entrance spring; when the other one leaves it comes back
  full, on the same spring. It stays on screen the whole time, so no frame is without a panel and
  the scrim doesn't go down; while hidden, the screen reader doesn't read it. The two fades run one
  after the other: together, for a moment the background would show through both windows.
- **The fade has a spring of its own**, shorter than the movement (140 ms against 320), and starts
  together with it. The bottom sheet has no fade; the selection sheet, the notices and the centred
  windows do.
- **What travels has the trail, what stays centred grows and shrinks**: the sheet blurs along its
  motion as fast as the spring runs, the centred window comes and goes from 92%.
- **No flashes between two surfaces.** The scrim does not go down while another surface is coming
  in, a window that opens over a scrim already on screen blurs to full at once, and the arriving
  surface's scrim starts from the one already painted.
- **A stand-in gives way with a fade**, in 150 ms: the thumbnail to the full image, the copy that
  arrives late, a video's cover to its first frame.
- **Two crossing glyphs use an exponent below one** (0.8): with two linear opacities, halfway
  through both glyphs are at 9% and the button looks empty.
- **A fade of a few frames is counted in frames**, not milliseconds, so it lasts the same at 60 and
  at 120 Hz.
- **Where the start of a fade must be seen, the ramp is linear**: a curve that starts with zero
  slope hides it.
- **A tapped button answers with motion, symbol and color**, with no shadows or blur: a few points
  of indent on an isolated tile cannot be seen.
- **The Tondo leaves faster than the screen fade**: any longer, it would end under a scrim that lets
  nothing show.
- **On the web** transitions respect the system's reduced motion (`prefers-reduced-motion`):
  without it, there is no smooth scrolling either.

### The predictive Back gesture

- **It is the screen-change fade, driven by the finger.** The Back button and three-button
  navigation, which have no steps, change screen with the usual fade.
- **Outside the viewer** the leaving screen fades in place; the arriving one comes in blurred by
  6 dp and at 97%, and is whole at 80% of the gesture, a few frames before the end. Below
  Android 12 there is no blur: it only fades and grows.
- **A flick**, under 200 ms from the first step to the release, drops blur and scale within a fifth
  of the remaining way, from the values they had, and the rest is a fade.
- **From the viewer to the grid the photo goes back into its thumbnail**, the one tapped to open it
  (for a comic, its cover), in 300 ms: it starts fast, slows down and stops exactly on the
  thumbnail without shrinking further, and only there fades out in three frames. A video brings
  its frame; if the thumbnail is no longer in view, the photo shrinks toward the center. A photo
  smaller than its cell doesn't grow to reach it: it goes back to the grid with a fade.
- **On release the curve goes on**: the transition finishes by itself, slowing down, and canceling
  the gesture goes back from the fraction reached.
- **The arriving screen goes below every screen already there**, even after several gestures in a
  row.
- **An open menu, the pill or the Start menu fold** toward the point they came from, down to 90%
  like the screen in Android's own animation; on release they close, and on cancel they come back
  whole in 100 ms.
- **What is open closes first** (a menu, the pill, the Start menu, a selection), then navigation
  goes back one step at a time; settings are at most two levels deep.

## Glass and blur

AIV's defaults (AIV's `Rules.md`, § 'Sfocatura dietro i pannelli e bordo';
AIV's `docs/Folders.md`, the entry on the main buttons' style and § 'Il gradiente sfocato e
l'effetto movimento'). The values are also in the tokens, family `effetti`. App blurs need Android
12: below it, their settings stay off and grayed out. In AIV they live in `Blur effects` and in
`Style of the main buttons`.

- **Depth of panels**, three answers never together: shadow, blur or none. **The shadow**
  (`ombra-pannelli`) **is the default**: behind menus, dialogs and sheets there is the shadow the
  system casts from the panel's outline, with an elevation of 8 dp, the same for all (the bottom
  sheet only on its two top corners); behind menus there is nothing else (except the long-press one
  in the viewer, which is dimmed), and dialogs and sheets have Android's dimming, 60%, also with
  nothing behind. At 12 dp the halo would read as a stain around the panel.
- **Blur behind panels** (`sfocatura-pannelli`), **off by default**: behind menus, dialogs and
  sheets, `sfocatura-velo` (8 dp) with the `velo` scrim at 30%, black in the light theme and white
  in the dark one, which rises with the panel's movement and goes down in a straight line over
  270 ms, with the blur (behind a bottom sheet it follows its travel). Panels are bare: they stand out by the surface color alone,
  with no border. The system does the blur, and it costs only while a panel is open.
- **A blur that fades needs something leaving the scene**, or it reads as focusing: a menu exits
  with a single 75 ms fade, panel, blur and scrim together.
- **A menu that changes what shows behind it opens with no scrim and no blur**, with any depth:
  whoever picks the style of an element has to see the element while picking.
- **Translucent main buttons** (`traslucido`), **the default style** among `Solid`,
  `Transparent` (color at 80%) and `Translucent`, for the Tondo, the pill and the bottom menu:
  `Radius` 16 dp, `Intensity` 300%, `Opacity` 40%, `Offset` 35, which darkens on light and
  lightens on dark. The color is the accent of the other theme, `#00727B` on light and `#43B59E`
  on dark; the page background sits under the blurred copy, and the glyph has a fixed color
  (`glifo-tondo-traslucido`).
- **Top bar** (`barra-superiore`, `Top bar`), **off by default in AIV GitHub, on in AIV Play**,
  where it is a Fabulous feature: thumbnails and rows scroll under the top bar, blurred by 20 dp
  and tinted at 60% with the page color, from one edge of the window to the other, and the bar ends
  sharp on its edge.
- **Faded top bar** (`barra-superiore-sfumata`, `Faded top bar`), **off by default in
  both variants**, with `Top bar` on: the bar fades toward the bottom. Scrim and blur are full at
  the screen's edge and fall to zero; the scrim has the app's background color.
  - **On the main screen**: scrim at 90% down to zero at 70 dp, 12 dp blur down to zero at 50 dp,
    on the curve that stays full longer (the cosine of the squared position), so the system bar
    icons stay readable.
  - **In a folder, dark theme**: scrim at 95% and 16 dp blur, both down to zero at 160 dp, on the
    cosine curve, soft at both ends.
  - **In a folder, light theme**: full scrim down to zero at 170 dp and 20 dp blur down to zero at
    160 dp, on the same curve: at 95% the photos showed through at the top.
- **Animated header** (`intestazione-animata`, `Animated header`), **off by default**: as it
  closes, the header band blurs from zero at 55% of the closing to 4 dp, with fixed values.
- **Bottom fade** (`sfumatura-inferiore`, `Bottom fade`), **off by default in AIV GitHub, on in
  AIV Play**, where it is a Fabulous feature: the bottom band of
  the grid blurs from zero, 80 dp above the bottom, to full strength on the last pixel, with a
  square curve; the radius goes from 1 to 4 dp and is 2.6 when first turned on; it is off during
  selection.
- **Motion effect** (`effetto-movimento`, `Motion effect`), **AIV GitHub only, off by default**: a
  vertical-only trail while the grid scrolls fast, from zero below 400 dp per second to the slider
  value at 3,000; the slider goes from 1 to 24 dp and is 12 when first turned on.
- **On the web** the glass is the same: the top bar of the design system page blurs by 12 px over
  the background at 88%.

## Components

- **Tondo**: the main command of the apps, round and translucent, in the thumb's corner (see its
  sheet).
- 🚧 **The rule that comes before every measurement**: a panel that opens from the bottom never
  enters the gesture bar or its fade, and an ideal value gives way when it has to.
- **Start menu**: the commands that grow out of the Tondo, in two shapes: 9 keys, three by three,
  and 8 keys, in four rows of 2. A pitch of 68 between icon centers, 28 at the sides to the icon,
  on the ink 22.7 above and 19 below; the ×
  is centered on the Tondo it replaces. These are ideal values, adapted in three cases the owner
  decides (see its sheet, with the spacing diagram and the examples).
- **Card**: in the apps a panel that rises from the bottom, with AIV's movement spring and the trail; on the web one
  object with a name, one line of explanation and a single action.
- **Buttons**: pill-shaped, at least 44 tall; filled (`accento` with `contenuto-su-accento`) for the main
  action, one per screen, outlined for the others.
  The bottom sheet has 28 top corners (`raggio-scheda`), a 24 inset and the close button next to
  the title.
- **Text buttons**, at the bottom of a window or a panel: the word in `testo-accento`, never in the
  accent, and a target of at least 48 that grows inward. The last letter of the button nearest
  the end falls on the margin of the window's text: the button reaches into the edge by its own
  padding (12), in the direction of the language. A button alone at the bottom of a panel takes the
  whole row, with the word in the center. A button can also have a long press, which vibrates and
  is announced like the others.
- **Confirmations**: the title is the question (`Discard changes?`), and there is a body only if it
  adds something to the title. The body says what really happens in that case: 'without going
  through the trash' only when the file really skips it. `Cancel` on the left, the action on the
  right; a tap outside counts as `Cancel`, the safe outcome, because a confirmation isn't modal
  (only windows that collect typed text are). The action that can't be undone has the `errore`
  color.
- **Leaving an editor**: you leave with the arrow at the top or with the Back gesture, which are a
  single door and ask for confirmation only if there are changes to lose (`Discard changes?`, with
  `Cancel` and `Discard`); with no changes you leave at once. Where `Save` sits is up to each
  editor. A panel inside an editor, like the GIF one, has `Cancel` next to its action.
- **Sliders**: a round knob with a halo in the color of the surface below, which sets it apart from
  the rail without a shadow. Where the value has a zero, the zero is in the middle with its tick,
  and a double tap and a long press reset it. In settings the value is on the right, at the end of
  the slider's line. In right-to-left languages the track starts from the right. The rail holds
  3:1 on its background, and the screen reader hears the name and the value.
- **Dropdown menus**: stay attached to their button, the chosen item with its arrow, and never
  come loose from the screen. The menu opens centered on the button, below it and flush with it, or
  above when there is no room below. It has no scrim or blur behind it and no shadow or glow,
  whatever the panel depth: only the color of its surface sets it apart from the background. In the
  light theme it is `superficie` (`#fffefc`), lighter than the other menus (`#f8f7f4`), because a
  dropdown usually opens on `superficie-scheda` (`#f3f1ee`), where the other menus' surface barely
  stands out; in the dark theme it keeps the other menus' surface (`#1e2523`). The other menus do
  not change: on `fondo` (`#fcfbf8`) a `superficie` menu would stand out less.
- **Two buttons that step a value**: `-` on the left and `+` on the right, like a scale growing to
  the right.
- **Thumbnail badges**, in every app: black at 60%, 4 corners, 4 of padding at the sides and 2
  above and below, 4 from the thumbnail's edge; white text in the `labelSmall` size (11 sp) on a
  12-tall line, and 12 marks.
  - At the bottom, on the side where the line ends, a single label: the file's mark (a clip's
    length, the comic, the animation) with the extension before it, 4 apart; `GIF` takes the place
    of the animation mark. On the side where the line starts, `HDR` alone.
  - **Precedence**: the length wins over the extension and over `HDR`, which drop out whole when
    there is no room; the last-seen mark gives way to any label in its corner.
  - Room is measured with the real text, because a narrow thumbnail is narrow at any number of
    columns. The length stays on one line and shrinks down to 8 sp; only below that is it cut.
  - What doesn't fit stays in the thumbnail's description for the screen reader, and everything
    follows the direction of the language.
- **Chips**: a row of chips for a choice fills the full width. In each line the chips are equal
  widths if every label fits its share; if even one doesn't, the leftover space is shared in
  proportion to each chip's text. It is measured with the real text, in the current language and at
  the width of the moment, so the same row can have equal parts on a wide screen and follow the text
  on a narrow one. 8 between two chips and between two lines; no chip wraps before it has to.
- **Icon button tooltips**: every button that shows only an icon, with no visible text, shows its
  name in a tooltip on long press, and on web pages on hover too. The text is the one the button
  gives the screen reader; the tooltip takes away neither the plain tap nor an action the button
  already has on long press. In touch apps the tooltip never repeats the visible label: a button
  with a visible label that has a long-press tooltip has an extended one, which explains what it does
  (AIV's Feed: `Feed view: all photos and videos together, no folders, newest first`); for an
  icon-only button the name is enough (`Adjustments`) or an explanation is needed, decided case by
  case. The screen reader reads the same text as the tooltip. What counts is what the button shows at the current width: a button
  that hides its text on a phone has a tooltip there, and not where its text shows. On web pages it
  is the plain tooltip of Material 3: the text color as background and the background color as text,
  corners of 4, size 12 on a 16 line, 8 of padding at the sides and 4 above and below, 8 from the
  button, above it or below if there is no room above. It shows after half a second, on keyboard
  focus too, and after a long press it stays a second and a half from when the finger lifts.
- **Scrim**: behind every panel, `velo` at 30% with `sfocatura-velo` (behind a bottom sheet it
  follows the sheet's travel); with the blur off, that is with the default shadow or with nothing behind, dialogs and
  sheets have the 60% dimming. The panel stands out by its surface color alone, with no border.
- **Help overlays**: a dark scrim (`velo-aiuto`) with the sentence in white, at most 260 wide; what
  it explains is marked in orange and the key to tap is yellow, and any tap closes it; the owner
  writes the text.
- **Notices**: a single line, above the sheet or next to the Tondo, 12 from the edges, with 14
  corners; with `Undo`, a 3-pt line along the bottom shortens with the time left.
- **Fixed controls on the web**: round, above the content; they
  appear while scrolling and disappear after 3 seconds of stillness. A control that leads nowhere
  at that moment is hidden (there is no 'back to top' at the top), and a hidden control also leaves
  the Tab order. Each button slides out toward its own side, glyphs carry their optical
  correction, and on a phone the tap highlight is off (`-webkit-tap-highlight-color:
  transparent`).
- **Section index on the web**: on a long page, where there is no side index (below 60 rem), a
  round button at the bottom right opens it as a panel, coming in from the right. The button follows the fixed-control rules;
  a link, a tap outside the panel or `Esc` closes it. The panel is glass: `superficie` at 80% with
  a 35 px blur, over a 15% scrim, as tall as the screen with the browser bar hidden; while the
  index is open the page underneath does not scroll.
- **Language and theme on the web**: at the top right, the language button next to the theme
  button, with the `L` and `T` shortcuts without modifiers, which win over everything except a
  text field. The dual theme is always there; the language button only on a bilingual page.
- **Icons in text**: SVG in the text color (`currentColor`), so they follow the theme. They align
  to the center of a capital letter by moving them with `translateY`, never with a margin, and
  their footprint stays the same: a new icon never shifts the text around it. Optical correction
  isn't computed, it is judged by eye.

## The mosaic style

Solid color tiles, side by side with no gaps: it is the style of the presentation page and of
RoccoHub. It suits pages that present or collect; a new page uses it when the owner chooses it, and
the apps follow the rules of this manual that concern them.

- **The grid**: six columns on a computer and two on a phone, with square cells, on the
  presentation page; in RoccoHub one strip per group, with its title. Between tiles there are no
  gaps, borders, rounded corners or shadows. **No row has a hole**: the last tile takes the space
  left, at every width.
- **Colors**: `mosaico-carta`, `mosaico-turchese`, `mosaico-menta`, `mosaico-petrolio`,
  `mosaico-corallo` and `mosaico-rosa`. Two neighboring tiles never share a color, at every number
  of columns. Text takes the color of its background: `mosaico-inchiostro` on paper,
  `mosaico-su-turchese` on turquoise and mint, `mosaico-su-petrolio` on petrol,
  `mosaico-su-corallo` on coral and pink.
- **Copy**: a title and a sentence. The rest goes in the open tile, or on the page the tile links
  to.
- **Images**: photos have two tones, turquoise or coral, and turn to full color under the mouse or
  when open; in the dark theme the two tones are at 80% brightness. App screenshots stay in color,
  cut by the edge of the tile.
- **Controls**:
  - the plus sign at the bottom right, a 44 px square with swapped colors, opens the tile;
  - the arrow at the top right leads to another page, and the whole tile is the link;
  - the pill is the button, with the colors of its tile swapped;
  - the light label at the bottom left names the place in a photo.
- **The open tile** grows from its place until it fills the window, in the same color, and goes back
  there when it closes. The `Close` button and `Esc` close it.
- **Motion**: under the pointer a sheet of color (`mosaico-turchese-attivo` and the other three
  `-attivo`) climbs the tile, and the arrow moves toward its corner. Runs use `mosaico-corsa`,
  arrivals `mosaico-arrivo`; with reduced motion everything stays still. Keyboard focus does the
  same as the pointer.
- **The header** is the name in giant letters (§ 'The icon, the wordmark and the watermark').

## Accessibility

- One choice is one target: the row of a switch is announced once.
- **An off command stays in place**: at `comando-spento` opacity (0.38), never hidden, so the
  others don't move under the thumb.
- **A long press vibrates once** (`HapticFeedbackType.LongPress`) and is announced to the screen
  reader, which says what it does (`onLongClickLabel`).
- A slider says its name and its value; every icon has a spoken description.
- **Two different commands never share a name for those who listen**: the mark that undoes a step
  is called `Undo last change`, because in Italian, and in other languages, a plain 'undo' would
  be the same word as the `Cancel` button next to it.
- **Every gesture has its own action for the screen reader**, named after what it does: a long
  press that resets a slider is reachable from there too.
- **A scrim that takes touches doesn't announce a click that does nothing**: it takes them with no
  click action, or for the screen reader it would become a silent button.
- The Tondo is announced as `Comandi` (Commands), and every Start menu item by its name.
- A gesture the screen reader intercepts always has a visible alternative.
- On the web keyboard focus is recognized by a discreet change, as on mouse hover (color or
  background), with no ring and no skip-to-content link; motion respects `prefers-reduced-motion`.

## Voice and copy

- Copy is written like a copywriter would (concise, elegant, simple, precise), in Italian and in
  American English, with `/microcopy-it` and `/microcopy-en`, and it is validated in the feedback
  round.
- A feature is called by the label of its item, word for word; a notice says what happened
  (`Saved to Downloads`).
- **A command named in a sentence shows in bold, without quotes**: for a real format change
  use **Export and convert**.
- **The reason for an error is written with one of the app's sentences**, translated in every
  language, never with the raw message of the system or the server.
- **A path wraps only after a slash**, and a folder name stays whole: `/storage/emulated/0/DCIM/`
  and below it `Misc & LOL`, never `Misc &` and below it `LOL`. It is done with the word joiner
  (U+2060) inside names and the zero-width space (U+200B) after slashes; whoever copies the path
  gets the real one, without the two characters.
- Straight quotes, real accents, three dots; in app text the ellipsis is the single character. No
  em or en dashes, guillemets or curly quotes.

## Platforms

- **New, right away**: every new graphics framework, design paradigm, UI and UX guideline and
  interface tool is adopted as soon as it is available, even in preview: on Android the latest Material
  Design and Compose, on macOS Liquid Glass and icons that adapt to every system style.
- **As much brand as the system allows**: where the system leaves room for style, as Android does,
  more of the design system's distinctive elements go in; where it is stricter, as macOS is, its
  visual guidelines come first, even if the app feels less personal, and the brand identity still
  goes into everything left open.
- **Shared core, native interface**: an app on several platforms shares as much of its core as
  possible (Swift for Android, iOS and macOS; Rust for apps that run everywhere), and the interface
  is always built with each platform's native language and tools (Swift on macOS, Kotlin on
  Android).
- **The future matters as much as function**: keeping the interface and the experience ready for
  future system versions has the same priority as features and efficiency.

## Principles

- **Content first**: photographs, images and books are the subject; neutral backgrounds and the
  accent only where an action or a sign needs it.
- **No design choice without the owner**: shape, icon, position, visible behavior and copy are
  proposed and asked about, even when a rule seems to be enough.
- **Same shape, two themes**: the light and the dark theme share the same layout and change only
  the colors.
- **Two languages, one shape**: anything new first asks whether it is bilingual and which language
  it opens in, and whether language and theme have a button or a shortcut (by default at the top
  right, one next to the other); the dual theme is always there.
- **The main command lives in the thumb's corner**, and the commands it opens grow around it.
- **As few options as possible**: a setting exists only if it changes a value that applies
  everywhere.
- **Core and interface kept apart**: decisions are made in the core with tests, the interface
  carries them out.
- **Light images on the web**: under 500 KB and at most three times as wide as they show on the
  page, except photo galleries.
