---
name: react-bits
description: Use React Bits (reactbits.dev, 200+ free animated React components, backgrounds and text effects) to give React/Vite sites premium motion and interaction. Load for any React site that should feel high-end, animated or interactive.
---
# React Bits: animated components done with taste

Open source (MIT + Commons Clause: free for client and commercial sites, you just can't resell the library). Free library only; "Pro" is separate and cannot be installed. Repo: github.com/DavidHDev/react-bits, site: reactbits.dev.

## Install (inside the project, after `npm install`)
The template already has `components.json`, so the shadcn CLI works:
`npx shadcn@latest add https://reactbits.dev/r/<Name>-TS-TW`  (PascalCase name; TS = TypeScript, TW = Tailwind). Example: `...r/SplitText-TS-TW`.
- Files land in `src/components/` (check with `list_files`); the CLI also installs the npm packages the component needs (gsap, motion, three, ogl, ...). If a build says "Cannot find module", `npm install <that package>`.
- Alternative: `npx jsrepo@latest add https://reactbits.dev/r/<Name>-TS-TW`.
- If npx/network is blocked: `web_fetch https://reactbits.dev/r/<Name>-TS-TW` (JSON; each file has `content`), write the files with `write_file`, then `npm install` the deps. Use `-TS-CSS` only if the project has no Tailwind.
- Never guess component names or props: read the installed file's props (top of the component) before using it.

## Catalog (exact names)
- **Text:** SplitText, BlurText, ShinyText, GradientText, RotatingText, TextType, DecryptedText, ScrambledText, CountUp, ScrollReveal, ScrollFloat, ScrollVelocity, TrueFocus, FuzzyText, GlitchText, TextPressure, VariableProximity, CurvedLoop, FallingText, Shuffle, CircularText, ASCIIText, StrokeText, MaskedHeading, TextCursor, TextLoop, WarpText.
- **Animations:** AnimatedContent, FadeContent, Magnet, ClickSpark, GlareHover, StarBorder, ElectricBorder, LogoLoop, ImageTrail, PixelTransition, ScrollExpand, StickerPeel, GradualBlur, Noise, BlobCursor, TargetCursor, SplashCursor, MetallicPaint, MetaBalls, Ribbons, LaserFlow, OrbitImages, PixelTrail.
- **Components:** SpotlightCard, MagicBento, TiltedCard, ProfileCard, ChromaGrid, BounceCards, CardSwap, ScrollStack, Stack, Carousel, CircularGallery, DomeGallery, Masonry, InfiniteMenu, FlowingMenu, GooeyNav, PillNav, CardNav, StaggeredMenu, BubbleMenu, Dock, Stepper, AnimatedList, GlassSurface, GlassIcons, FluidGlass, Folder, Counter, ElasticSlider, BorderGlow, HoloCard, PixelCard, Lanyard, ModelViewer.
- **Micro:** FlipCard, HoldButton, SpringCheck, SquishSwitch, SwipeToast, WarmTooltip, VoicePill, StatusMark, SlideCommit.
- **Backgrounds (WebGL/canvas):** Aurora, SoftAurora, Silk, Particles, Galaxy, Waves, Threads, Beams, Orb, Iridescence, LiquidChrome, DarkVeil, Dither, Plasma, Prism, LightRays, DotGrid, GridMotion, Ballpit, Hyperspeed, Lightning, Squares-style grids (ShapeGrid, RippleGrid, GridScan), PixelSnow, LiquidEther, Topography, FloatingLines.

## Pairing with the art direction (see web-design)
| Direction | Reach for |
|---|---|
| Editorial / warm | SplitText or BlurText on h1, ScrollReveal body, SpotlightCard, subtle Noise; background none or very quiet (DotGrid) |
| Dark tech / SaaS | Aurora, Beams or LightRays behind hero; ShinyText badge, MagicBento features, CountUp stats, StarBorder CTA |
| Luxury / minimal | Silk or Iridescence (low intensity), TextType/DecryptedText sparingly, GlareHover, Magnet on the CTA |
| Playful / youth | Ballpit, ClickSpark, RotatingText, BounceCards, TiltedCard, GooeyNav |
| Portfolio / creative | CircularGallery, DomeGallery, ImageTrail, FlowingMenu, ScrollStack, MetallicPaint logo |
| Local business / trust | Keep it calm: FadeContent/AnimatedContent, CountUp, Stepper, SpotlightCard. No WebGL |

## Rules that separate pro from gimmicky
1. **Budget:** at most 1 background + 1 hero text effect + 1-2 interactive components per page. Effects support the message; never decorate every section.
2. **Performance:** WebGL/three/ogl backgrounds are heavy. Load them with `React.lazy` + `Suspense`, render only on desktop widths (`matchMedia('(min-width: 768px)')`) and when not `prefers-reduced-motion`; give mobile a static gradient fallback. Prefer ogl-based ones (Aurora, Silk, Iridescence, Threads) over three.js ones. One canvas per page. Check `npm run build` output for chunk sizes.
3. **Readability first:** put a scrim (`bg-gradient-to-b from-canvas/0 to-canvas`) or lower opacity so text over a background keeps WCAG contrast (design review will flag it). Colours must come from the project's tokens (`var(--brand)` etc.), not the component defaults.
4. **Accessibility:** respect reduced motion (render the plain text/static version), keep real text in the DOM for headings (SplitText is fine, ASCIIText/ParticleText are not for h1 of content pages), keep focus styles, no auto-playing motion longer than ~5s that loops without control.
5. **Mobile:** cursor effects (BlobCursor, SplashCursor, TargetCursor, ImageTrail) are desktop-only: guard them.
6. **Restyle, don't paste:** change colours, fonts, radius and spacing to match the tokens; delete props/features you don't use.
7. After adding effects: `project(check)` then `preview(action=review)`; if the score dropped or the page feels slower, remove an effect.
