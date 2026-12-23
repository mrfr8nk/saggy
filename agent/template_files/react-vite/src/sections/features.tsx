import { Gauge, Layers, ShieldCheck, Smartphone, Zap } from 'lucide-react'
import type { ReactNode } from 'react'
import { Reveal } from '@/components/ui/reveal'
import { Container, Eyebrow, Section } from '@/components/ui/section'
import { cn } from '@/lib/cn'

function Cell({ className, icon, title, children }: { className?: string; icon: ReactNode; title: string; children: ReactNode }) {
  return (
    <Reveal className={cn('rounded-card border border-line bg-surface p-6 md:p-8', className)}>
      <div className="inline-flex size-10 items-center justify-center rounded-full bg-surface-2 text-brand">{icon}</div>
      <h3 className="mt-5 text-2xl font-medium">{title}</h3>
      <div className="mt-2 text-muted">{children}</div>
    </Reveal>
  )
}

export function Features() {
  return (
    <Section id="features" className="bg-surface-2/60">
      <Container>
        <Eyebrow>Why us</Eyebrow>
        <h2 className="mt-3 max-w-2xl text-4xl font-medium md:text-5xl">Built to be found, trusted and used on a phone.</h2>
        <div className="mt-12 grid gap-4 md:grid-cols-6">
          <Cell className="md:col-span-4 md:row-span-2" icon={<Smartphone size={20} aria-hidden />} title="Mobile first, always">
            <p className="max-w-md">Most of your visitors are on a phone with patchy data. Every page is designed for a small screen first, then enhanced for desktop.</p>
            <ul className="mt-6 grid gap-2 text-sm text-ink sm:grid-cols-2">
              {['Thumb-friendly buttons', 'Tap-to-call and WhatsApp', 'Light pages that load fast', 'Readable in sunlight'].map((t) => (
                <li key={t} className="rounded-xl border border-line bg-canvas px-4 py-3">{t}</li>
              ))}
            </ul>
          </Cell>
          <Cell className="md:col-span-2" icon={<Gauge size={20} aria-hidden />} title="Fast">Lean code, optimised images, no bloat.</Cell>
          <Cell className="md:col-span-2" icon={<ShieldCheck size={20} aria-hidden />} title="Reliable">Accessible, secure defaults, tested before launch.</Cell>
          <Cell className="md:col-span-3" icon={<Layers size={20} aria-hidden />} title="A system, not a template">Your colours, type and components documented so the site grows with you.</Cell>
          <Cell className="md:col-span-3" icon={<Zap size={20} aria-hidden />} title="Clear next step">Every page has one job and one obvious action.</Cell>
        </div>
      </Container>
    </Section>
  )
}
