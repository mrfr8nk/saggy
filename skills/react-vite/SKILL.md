---
name: react-vite
description: Building modern React apps and sites with Vite, TypeScript, Tailwind v4, TanStack (Router/Query/Table/Form), shadcn-style components and motion. Load for any React/Vite/TanStack/Tailwind/Next.js request. Includes the `react-vite` project template.
---

# React + Vite + TanStack playbook

## Pick the stack
- **Default for sites/apps**: `project(action=new, template=react-vite)`: Vite + React 19 + TypeScript + Tailwind v4 + TanStack Router + TanStack Query + lucide + motion + cva/clsx/tailwind-merge, with a designed starter (tokens, Button, Reveal, Header/Footer, Home, About, Contact, 404). Static output -> hosts anywhere.
- Plain static sites with no interactivity: `static` template (lighter). Backends: `fastapi`/`flask`/`express` template alongside.
- Need SSR/SEO-heavy: Next.js (`npx create-next-app@latest <name> --ts --tailwind --app --no-git --use-npm --yes`) or TanStack Start (`npm create @tanstack/start@latest`). Heavier and slower to install: use only when asked or truly needed.
- New project from scratch without template: `npm create vite@latest <name> -- --template react-ts`, then add Tailwind v4: `npm i tailwindcss @tailwindcss/vite`, plugin in `vite.config.ts`, `@import "tailwindcss";` in `src/index.css`.

## Workflow (npm is slow: be deliberate)
1. `project(new, template=react-vite)`; `shell` in `projects/<name>`: `npm install --no-audit --no-fund` with `timeout_seconds=420`. (Needs network; if it fails, say so and fall back to the `static` template.)
2. Replace the tokens in `src/index.css` (`:root` vars) FIRST with the art direction from the `web-design` skill; swap fonts (`npm i @fontsource-variable/<font>` + import in `main.tsx`).
3. Edit/create components; one component per file; keep pages thin, sections in `src/sections/`.
4. `project(check)` = `tsc --noEmit && vite build`. Fix type errors, don't silence them with `any`.
5. `process(start, name=web, command="npm run dev -- --port {PORT} --strictPort")`. For the public link the template already sets `server.allowedHosts: true` (otherwise Vite answers a tunnel Host with 403 "Blocked request").
6. `preview(review)` (design-review skill), iterate, `project(snapshot)`, `preview(link)`, `project(export)`.
For faster, sturdier delivery: `npm run build` then serve `dist` with `npx vite preview --port {PORT} --host 127.0.0.1`.

## TanStack essentials
**Router (code-based, no plugin needed)**
```tsx
const rootRoute = createRootRoute({ component: Layout, notFoundComponent: NotFound })
const indexRoute = createRoute({ getParentRoute: () => rootRoute, path: '/', component: Home })
const postRoute = createRoute({ getParentRoute: () => rootRoute, path: 'blog/$slug', loader: ({ params }) => fetchPost(params.slug), component: Post })
const router = createRouter({ routeTree: rootRoute.addChildren([indexRoute, postRoute]), defaultPreload: 'intent' })
declare module '@tanstack/react-router' { interface Register { router: typeof router } }
// <RouterProvider router={router} />   links: <Link to="/blog/$slug" params={{ slug }} activeProps={{ className: 'text-ink' }}>
```
Search params are typed state: `validateSearch: (s) => ({ q: String(s.q ?? '') })`, read with `useSearch`, write with `navigate({ search: { q } })`. Use `<Outlet />` in layouts; `useParams`, `useNavigate`, `useRouterState`.
**Query**: `const { data, isPending, error } = useQuery({ queryKey: ['projects'], queryFn })`. ALWAYS render skeleton (isPending), error with retry button, and empty state. Mutations: `useMutation` + `queryClient.invalidateQueries`. Set `staleTime` (e.g. 60_000) to avoid refetch flicker.
**Table** (`@tanstack/react-table`): headless: `useReactTable({ data, columns, getCoreRowModel: getCoreRowModel(), getSortedRowModel: getSortedRowModel(), getFilteredRowModel: getFilteredRowModel() })`; you supply markup + styles; add sticky header, zebra or hairlines, right-aligned tabular numbers, empty state, mobile = card list.
**Form** (`@tanstack/react-form`): `useForm({ defaultValues, onSubmit })`, `<form.Field name="email" validators={{ onChange: ({ value }) => !value.includes('@') ? 'Enter a valid email' : undefined }}>`. Validate with zod via `validators: { onChange: schema }` when forms are large.

## Component craft (shadcn-style, no CLI needed)
- `cn()` = `twMerge(clsx(...))`; variants with `cva`. Compose primitives: Button, Card, Badge, Input, Container, Section, Reveal. Radix primitives (`@radix-ui/react-dialog`, `-dropdown-menu`, `-accordion`, `-tabs`) for accessible overlays/menus; icons from `lucide-react` (size 16-20, stroke 1.75).
- States on every interactive element: hover, active, `focus-visible`, disabled, loading. Keep `className` pass-through for reuse.
- Motion: `import { motion } from 'motion/react'`; `<motion.div initial={{opacity:0,y:16}} whileInView={{opacity:1,y:0}} viewport={{once:true,margin:'-80px'}} transition={{duration:.6,ease:[.22,1,.36,1]}}>`; respect reduced motion (`useReducedMotion`). GSAP only for complex timelines/scroll scenes.
- Tailwind v4: tokens in CSS (`@theme inline { --color-brand: var(--brand) }` -> `bg-brand text-brand-ink`), no `tailwind.config.js` needed; arbitrary values sparingly; container queries `@container` + `@md:`; `dark:` via `.dark` class or media; `text-balance` on headings, `text-pretty` on paragraphs; `size-*`, `min-h-dvh`, `aspect-*`, `gap-*` over margins.

## Performance and SEO (Vite SPA)
Code-split routes (`lazy`), `loading="lazy"` + width/height on images, WebP/AVIF, self-hosted variable fonts (`@fontsource-variable/*`, subset), no huge icon packs (import named lucide icons only), `<title>`/meta/OG in `index.html`, `public/robots.txt`, `public/favicon.svg`. SPA hosting needs a fallback to `index.html` (Netlify `_redirects`: `/* /index.html 200`; Vercel rewrites; Cloudflare Pages does it automatically).

## Pitfalls
Missing `key` props; state in the wrong place (lift or use Query/URL); `useEffect` for data fetching (use Query); importing from `src` with long `../../..` (use `@/` alias); default exports mixed with named; forgetting `strictPort`/`$PORT`; Vite env vars need `VITE_` prefix and are PUBLIC (never put secrets in them); package versions: don't guess, run `npm view <pkg> version` when unsure; if install is blocked offline, say so instead of faking a working build.


## Animated components
For premium motion (text effects, backgrounds, spotlight cards, galleries) load skill `react-bits`: components install straight into this project (`components.json` is already set up).
