# Living Earth Intelligence

The public experience is cinematic, the farmer experience task-focused, and the staff experience analytical. Existing route permissions and API contracts are unchanged.

## Bengal Harvest

Brand anchors are Deep Canopy `#102D26`, Paddy Emerald `#246B50`, Young Rice `#91B77B`, Harvest Gold `#D6AC58`, Morning Ivory `#F7F6EF`, Fertile Earth `#59483B`, River Mist `#DCE9E5` and Obsidian `#14231F`.

`frontend/src/design/tokens.css` defines canopy, mist, harvest, intelligence and dawn gradients. Semantic colors are mirrored in `tokens.ts`. Small warning/information text uses darker contrast-adjusted shades rather than the decorative brand colors. Gold controls use Obsidian text. Dark theme retains independent readable semantic pairs.

## Typography and layout

Hind Siliguri is the Bangla face (400 and 600), Inter the interface face, and Manrope the Latin heading face. All are self-hosted, with system fallbacks. Bangla body defaults to 18px. Reading lines remain bounded. Preferences expose larger text and reduced motion.

Public pages use an editorial 1320px composition. Farmer screens expand to two useful columns on desktop and a single column on mobile. Desktop farmer navigation is a sidebar; mobile retains the five labeled tabs. Authentication uses a botanical split layout, collapsing to a short introduction and form. Staff views use real tenant-scoped metrics and accessible table alternatives.

## Components

`LivingEarth.tsx`: `AtmosphericGradient`, `LivingFieldContours`, `BotanicalGrowth`, `RiceVeinPattern`, `IntelligenceNetwork`, `GeographicPulse`, `CropScanAnimation`, `SectionReveal`, `MotionToggle`, `ResponsiveVideo`, `FieldPhotograph`.

`GeographicPulse` is a staggered ripple (`--duration-pulse`, 1.2 s) marking a point of attention; it never encodes a count, severity or exact location. `ResponsiveVideo` plays a muted loop only when licensed sources exist and motion and data saving allow it; otherwise it renders the licensed still. `HERO_VIDEO_SOURCES` is intentionally empty until licensed footage is recorded in `ASSET_CREDITS.md`.

`earth.css` holds composition and graphic styling. Existing buttons, forms, dialogs, badges, cards, toasts and error components continue using semantic tokens. The official `LogoMark` is unchanged.

## Motion and media

CSS transform/opacity motion is restrained. Ambient contours use a 24-second cycle; connected nodes use a 1.2-second pulse. Intersection and document visibility suspend decorative motion. OS/in-app reduced motion disables animation; a visible control allows pausing it. Scanning animation appears only while the actual request is pending and never implies a percentage or lesion localization.

The hero uses a locally served licensed responsive Bangladesh photograph with a dark reading overlay. There is no autoplay video. `ASSET_CREDITS.md` records provenance and the static fallback decision.

## Evidence and uncertainty

Never replace empty data with illustrative counts. Confidence bands retain the original uncertainty notice. Demo labels remain purple. Alerts retain reviewer approval and the unverified label. A newly submitted photo can appear on its result from a single in-memory preview; historical results explain why the photo is unavailable. The preview is cleared on logout/session expiry and page reload, and never sent to persistent storage by this feature.
