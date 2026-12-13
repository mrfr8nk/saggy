# __TITLE__

Vite + React 19 + TypeScript + Tailwind v4 + TanStack Router/Query.

```bash
npm install
npm run dev      # http://127.0.0.1:5173 (or $PORT)
npm run check    # type-check + production build
```

- `src/site.ts`: name, contact and copy basics. Change these first.
- `src/index.css`: design tokens (colours, fonts, radius). Restyle the whole site here.
- `src/sections/*`: page sections. `src/components/ui/*`: Button, Reveal, Section primitives.
- `src/router.tsx`: routes (TanStack Router, code-based). `src/lib/queries.ts`: data fetching (TanStack Query).
- Deploy: `npm run build` and host `dist/` (Netlify/Vercel/Cloudflare Pages). SPA fallback: Netlify `public/_redirects` = `/* /index.html 200`.
