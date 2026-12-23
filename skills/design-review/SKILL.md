---
name: design-review
description: Visual QA loop for any website you built or were asked to improve: screenshots at mobile/tablet/desktop, automated contrast/overflow/tap-target/focus checks, vision critique, fix, repeat. Load after the first working version of a site and before delivering.
---

# Design review loop (never ship unseen)

1. Make sure the app is running (`process`), then `preview(action=review)`. It returns: `screenshots` (mobile 390, tablet 820, desktop 1440), `checks` per viewport, an `automated_score` and a `critique_prompt`.
2. **Fix every automated failure first** (they are objective): horizontal overflow, text contrast < 4.5:1 (3:1 large), tap targets < 44px on mobile, text < 14px, missing alt / broken images, not exactly one h1, skipped heading levels, no visible focus style, console errors, > 3 font families.
3. **Look at it**: call `analyze_file` on the desktop and the mobile screenshot with the returned `critique_prompt`. Treat the critique as a senior designer's notes: list the top 5 fixes by impact.
4. Typical high-impact fixes, in order: (a) hierarchy: make the hero headline bigger and tighter, shrink everything competing with it; (b) spacing: double section padding, group related items; (c) type: fewer sizes/weights, tracking on headings, measure <= 70ch; (d) colour: reduce to neutrals + one accent, fix muted text contrast; (e) alignment to the grid; (f) replace generic cards with varied layout; (g) add real hover/focus/active states; (h) polish: radii consistency, borders, shadows, icons same stroke.
5. Apply fixes with small `edit_file` edits, then `preview(review)` again. Stop when automated_score >= 90, no objective failures remain, and the visual critique's top issues are minor. Max 3 review rounds per request (cost/time); mention what you'd refine next.
6. Also open key interactions with `browser` (menu on mobile, form validation, a hover/click) and check the console is clean.
7. Deliver: send the desktop + mobile screenshots (`preview(review, send=true)`), the link/zip, and a 3-line design rationale (direction, type, palette) so the user can brief changes ("make it warmer", "more minimal").

Honest limits: the automated score catches objective problems only; taste still needs your eyes on the screenshots. Scroll-triggered animations are forced visible during review (reduced-motion emulation).
