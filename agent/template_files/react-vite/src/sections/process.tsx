import { Reveal } from '@/components/ui/reveal'
import { Container, Eyebrow, Section } from '@/components/ui/section'

const steps = [
  ['01', 'Listen', 'A short call to understand your customers, your goals and what makes you different.'],
  ['02', 'Design & build', 'You see a working draft within days, not a slide deck. We refine it together.'],
  ['03', 'Launch & grow', 'We test on real phones, launch, and keep improving from what your visitors do.'],
]

export function Process() {
  return (
    <Section id="process">
      <Container>
        <Eyebrow>How it works</Eyebrow>
        <h2 className="mt-3 max-w-2xl text-4xl font-medium md:text-5xl">Three steps from idea to live.</h2>
        <ol className="mt-14 grid gap-10 md:grid-cols-3">
          {steps.map(([n, title, text], i) => (
            <Reveal key={n} delay={i * 0.08}>
              <li className="border-t border-ink pt-6">
                <span className="font-display text-5xl tabular-nums text-brand">{n}</span>
                <h3 className="mt-4 text-2xl font-medium">{title}</h3>
                <p className="mt-2 text-muted">{text}</p>
              </li>
            </Reveal>
          ))}
        </ol>
      </Container>
    </Section>
  )
}
