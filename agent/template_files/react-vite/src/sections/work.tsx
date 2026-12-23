import { useQuery } from '@tanstack/react-query'
import { ArrowUpRight } from 'lucide-react'
import { Reveal } from '@/components/ui/reveal'
import { Container, Eyebrow, Section } from '@/components/ui/section'
import { projectsQuery } from '@/lib/queries'

export function Work() {
  const { data, isPending, error, refetch } = useQuery(projectsQuery)
  return (
    <Section id="work">
      <Container>
        <Eyebrow>Selected work</Eyebrow>
        <h2 className="mt-3 max-w-2xl text-4xl font-medium md:text-5xl">Recent projects.</h2>
        <div className="mt-12 grid gap-6 sm:grid-cols-2">
          {isPending &&
            [0, 1, 2, 3].map((i) => <div key={i} className="aspect-[4/3] animate-pulse rounded-card bg-surface-2" aria-hidden />)}
          {error && (
            <div className="col-span-full rounded-card border border-line bg-surface p-8" role="alert">
              <p className="font-medium">We couldn't load the projects.</p>
              <p className="mt-1 text-sm text-muted">{error.message}</p>
              <button type="button" onClick={() => refetch()} className="mt-4 rounded-full border border-line px-5 py-2 text-sm hover:bg-surface-2">
                Try again
              </button>
            </div>
          )}
          {data && data.length === 0 && <p className="col-span-full text-muted">Projects will appear here soon.</p>}
          {data?.map((p, i) => (
            <Reveal key={p.id} delay={(i % 2) * 0.08}>
              <article className="group">
                <div
                  className="relative aspect-[4/3] overflow-hidden rounded-card border border-line transition-transform duration-500 group-hover:-translate-y-1"
                  style={{ background: `hsl(${p.hue} 55% 88%)` }}
                >
                  <span className="absolute -bottom-6 -left-2 font-display text-[10rem] leading-none" style={{ color: `hsl(${p.hue} 45% 40% / 0.35)` }} aria-hidden>
                    {p.title[0]}
                  </span>
                  <ArrowUpRight className="absolute right-5 top-5 text-ink/70 transition-transform group-hover:translate-x-1 group-hover:-translate-y-1" aria-hidden />
                </div>
                <div className="mt-4 flex items-baseline justify-between gap-4">
                  <h3 className="text-2xl font-medium">{p.title}</h3>
                  <span className="text-sm tabular-nums text-muted">{p.year}</span>
                </div>
                <p className="mt-1 text-sm text-muted">{p.kind}: {p.blurb}</p>
              </article>
            </Reveal>
          ))}
        </div>
      </Container>
    </Section>
  )
}
