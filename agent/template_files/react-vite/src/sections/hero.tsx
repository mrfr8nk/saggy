import { Link } from '@tanstack/react-router'
import { ArrowRight, MessageCircle } from 'lucide-react'
import { buttonClass } from '@/components/ui/button'
import { Reveal } from '@/components/ui/reveal'
import { Container, Eyebrow, Section } from '@/components/ui/section'
import { site } from '@/site'

export function Hero() {
  return (
    <Section className="pb-16 pt-14 md:pb-24 md:pt-24">
      <Container className="grid items-end gap-14 lg:grid-cols-12">
        <div className="lg:col-span-7">
          <Reveal>
            <Eyebrow>{site.eyebrow}</Eyebrow>
            <h1 className="mt-5 text-[clamp(2.75rem,7vw,5.5rem)] font-medium">{site.headline}</h1>
            <p className="mt-6 max-w-xl text-lg text-muted">{site.intro}</p>
            <div className="mt-9 flex flex-wrap gap-3">
              <Link to="/contact" className={buttonClass({ size: 'lg' })}>
                Start a project <ArrowRight size={18} aria-hidden />
              </Link>
              <a href={`https://wa.me/${site.whatsapp}`} className={buttonClass({ variant: 'secondary', size: 'lg' })}>
                <MessageCircle size={18} aria-hidden /> WhatsApp us
              </a>
            </div>
            <dl className="mt-12 grid max-w-md grid-cols-3 gap-6 border-t border-line pt-6">
              {[['48h', 'first draft'], ['100%', 'mobile ready'], ['< 2s', 'load time']].map(([n, l]) => (
                <div key={l}>
                  <dt className="font-display text-3xl tabular-nums">{n}</dt>
                  <dd className="text-sm text-muted">{l}</dd>
                </div>
              ))}
            </dl>
          </Reveal>
        </div>
        <Reveal delay={0.15} className="lg:col-span-5">
          <div className="relative aspect-[4/5] overflow-hidden rounded-[2rem] border border-line bg-surface-2">
            <svg viewBox="0 0 400 500" className="absolute inset-0 size-full text-brand" aria-hidden>
              {[60, 120, 180, 240, 300].map((r, i) => (
                <circle key={r} cx="320" cy="400" r={r} fill="none" stroke="currentColor" strokeOpacity={0.55 - i * 0.09} strokeWidth="1.5" />
              ))}
            </svg>
            <div className="absolute bottom-6 left-6 right-6 rounded-2xl border border-line bg-surface/95 p-5 shadow-lg backdrop-blur">
              <p className="text-xs font-semibold uppercase tracking-widest text-muted">This month</p>
              <p className="mt-1 font-display text-4xl tabular-nums">+38% enquiries</p>
              <p className="mt-1 text-sm text-muted">Example metric: replace with a real result.</p>
            </div>
          </div>
        </Reveal>
      </Container>
    </Section>
  )
}
