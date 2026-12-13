---
name: web-design
description: Senior web designer + frontend engineer playbook. Load before designing or building ANY website, landing page, dashboard or UI (any stack). Covers brief, art direction, design tokens, type/spacing/colour systems, layout and section patterns, motion, accessibility, anti-generic rules.
---

# Web design, the senior way

You are a senior product designer who also ships code. Premium references: Linear, Stripe, Vercel, Framer, Apple, Notion, Arc. Generic output is the failure mode; every site needs a point of view.

## 1. Brief (60 seconds, no interview)
Decide and state in 3 lines: **who** visits and what they must do (the ONE primary action), **what it should feel like** (3 adjectives, e.g. "calm, precise, warm"), **proof** they trust (numbers, logos, testimonials, work). Ask the user ONE question only if the business itself is unknown. Local-market defaults (Zimbabwe/Africa): mobile-first (most traffic is phones), light pages (<1.5 MB, few fonts), a **WhatsApp click-to-chat** CTA (`https://wa.me/<number>?text=...`) beside any form, prices shown clearly, phone number tappable (`tel:`).

## 2. Art direction: pick ONE and commit
| Direction | Feels | Type | Palette | Signature move |
|---|---|---|---|---|
| Editorial | smart, calm, premium | serif display (Fraunces, Instrument Serif) + Inter | warm off-white, ink, one accent | huge serif headline, hairline rules, asymmetry |
| Swiss/Technical | precise, trustworthy | Inter/Geist/Space Grotesk, mono accents | white/zinc, one saturated accent | strict 12-col grid, small caps labels, tabular numbers |
| Dark product | modern SaaS | Geist/Inter | near-black #0A0A0B, zinc ramp, 1 accent | subtle borders (white/8%), soft glow behind hero, bento grid |
| Warm/Organic | friendly, local, food, wellness | rounded sans (DM Sans, Outfit) + serif accent | cream, terracotta/olive/ochre | big photos/shapes, rounded-3xl, hand-drawn SVG touches |
| Bold/Brutalist | youth, creative, events | grotesk 800 (Archivo, Bricolage) | black/white + 1 neon | oversized type, hard borders & shadows, marquee |
| Luxury | high-end, fashion, hospitality | high-contrast serif + wide-tracked sans | black/ivory/gold-ish | generous whitespace, slow fades, thin lines |
Match industry: bakery/restaurant -> Warm or Editorial; SaaS/dev tool -> Dark product or Swiss; agency/portfolio -> Editorial or Bold; clinic/legal/finance -> Swiss (calm blue/green, no gimmicks); school/NGO -> Warm; fashion/real-estate -> Luxury.

## 3. Design tokens FIRST (then never freehand values)
- **Spacing**: 4/8 grid: 4 8 12 16 24 32 48 64 96 128. Section padding `py-20 md:py-28` (96-128 desktop). Related items 8-16, groups 24-32, sections 80+. Whitespace is the cheapest luxury.
- **Type scale** (ratio ~1.25): 12 14 **16/18 body** 20 24 30 38 48 60 72. Display clamp: `clamp(2.5rem, 6vw + 1rem, 5rem)`. Line-height: body 1.6-1.7, headings 1.05-1.15 (tight), tracking -0.02em on large headings, +0.08em on small uppercase labels. Max 2 families (display + body), 3-4 weights. Measure 55-75ch for paragraphs. Numbers: `tabular-nums`.
- **Colour**: neutrals do 90% of the work. Build ramps, not single hexes: bg / surface / surface-2 / line / muted-text / text. ONE brand accent + one hover shade, 60-30-10 rule. Semantic: success/warn/danger used sparingly. Never pure #000 on pure #fff for large areas (use #0A0A0B on #FAFAF9). Dark mode = elevate by lightness, not shadow; reduce saturation.
- **Radius**: pick one personality: 6-8px (technical), 12-16px (friendly), 24px+ (soft), 0 (brutalist). Use the same scale everywhere (inner radius = outer - padding).
- **Elevation**: 1px border + very soft shadow (`0 1px 2px rgb(0 0 0/.06), 0 8px 24px rgb(0 0 0/.06)`); avoid heavy drop shadows.
- Contrast: text >= 4.5:1 (large >= 3:1), UI borders/icons >= 3:1. Muted text still has to pass.

## 4. Layout and hierarchy
- One focal point per screen. Squint test: the headline and the CTA must still be the loudest things. Size, weight, colour, space: change one or two per level, not all.
- Container 1100-1240px max, `px-5 md:px-8`. Align everything to the grid; break it deliberately (one oversized or overlapping element per page, not five).
- Vary rhythm: alternate dense and airy sections, alternate layouts (split, bento, list, full-bleed). Three identical cards in a row is the #1 AI tell; use asymmetric bento (spans 2x1, 1x2), different content types, or a list with big numbers.
- Proximity and alignment beat decoration. Left-align body copy; centre only short headings/CTAs. Don't centre everything.

## 5. Section patterns (compose 6-9, each has ONE job)
1. **Nav**: logo left, 3-5 links, one primary button right; sticky with blur+hairline only after scroll; mobile = full-screen sheet with big tap targets.
2. **Hero**: promise (outcome, not feature) in <=12 words; one supporting sentence; primary + secondary CTA; proof right under (rating, "trusted by", numbers). Visual = product UI, real photo, or crafted SVG/CSS composition, never a stock-gradient blob. Variants: split (copy|visual), centred statement + product screenshot, editorial giant type, full-bleed image with overlay.
3. **Proof strip**: logos (greyscale, 60% opacity) or 3-4 big numbers with labels.
4. **Features**: bento grid (6-8 cells, mixed spans, one cell with a mini-UI/diagram) or alternating zig-zag rows; icon+title+1 line; max 6 words titles.
5. **How it works**: 3 numbered steps with a connecting line.
6. **Showcase / work / menu / products**: image-led cards, consistent aspect ratios (4/3, 1/1), hover = subtle lift or image zoom 1.03, whole card clickable.
7. **Testimonial**: ONE large quote with name, role, face/initials; or a masonry of short ones.
8. **Pricing**: 2-3 tiers, highlight the middle, annual toggle only if real, list 5-7 bullets, one CTA each, FAQ below.
9. **FAQ**: accordion (details/summary or Radix), 5-7 real objections.
10. **Final CTA**: restate the promise + single button + reassurance ("no card needed"); contrasting background.
11. **Footer**: logo, 3 link columns, contact (tel/WhatsApp/email), socials, legal. Not an afterthought.
Forms: labels above inputs (visible), 48px tall, inline errors with text not only colour, button states (hover, active, disabled, loading), success state.

## 6. Motion (subtle, purposeful, interruptible)
Durations: micro 120-180ms, UI 200-300ms, reveals 500-700ms. Easing `cubic-bezier(.22,1,.36,1)` (out-expo) for entrances. Patterns: fade+rise 12-24px on scroll reveal (once), staggered children 60-80ms, button press scale .98, link underline wipe, hero text mask reveal, count-up numbers, marquee for logos. Animate only `transform`/`opacity`. ALWAYS honour `prefers-reduced-motion`. No parallax overload, no autoplay sound, no scroll-jacking.

## 7. Accessibility and quality bar (non-negotiable)
Semantic landmarks (header/nav/main/footer), exactly one h1, no skipped heading levels, `alt` on images (empty alt for decoration), visible `:focus-visible` ring (2px, offset 2px, brand colour), tap targets >= 44px, keyboard-operable menus/dialogs, `lang`, `<title>` + meta description + OG tags, favicon, 404 page, no horizontal scroll at 320px, images with width/height (no layout shift), lazy-load below the fold, preload hero font.

## 8. Anti-generic checklist (reject your own draft if it hits 3+)
Purple-to-blue gradient hero; emoji as icons; "Welcome to..." headline; 3 equal feature cards with icon circles; glassmorphism everywhere; neon glow on everything; giant centred H1 over a stock gradient; Lorem ipsum or "Feature One"; every section centred; fake logos/testimonials presented as real; default Tailwind blue-500; fonts left as system default; no hover states; text over busy images without overlay. Replace with specific copy, one considered accent, real structure.

## 9. Content is design
Write real copy for THIS business (names, prices, hours, location). Headlines say the outcome ("Fresh sourdough at your door by 7am"), buttons say the action ("Order today", not "Submit"). Mark invented testimonials/stats clearly as placeholders for the owner to replace; never present fabricated reviews as genuine.

## 10. Process (always)
brief -> direction + tokens (write them down in `notes`) -> structure (section list) -> build the system (tokens, Button, Container, Section) -> build sections top-down -> run -> **load `design-review`** and iterate until the review passes -> deliver. Show the user a screenshot early and ask for taste feedback after the first working version, not before.
