import { Link } from '@tanstack/react-router'
import { buttonClass } from '@/components/ui/button'
import { Container, Eyebrow, Section } from '@/components/ui/section'
import { site } from '@/site'

export function AboutPage() {
  return (
    <Section>
      <Container className="max-w-3xl">
        <Eyebrow>About</Eyebrow>
        <h1 className="mt-3 text-5xl font-medium md:text-6xl">Small team, careful work.</h1>
        <div className="mt-8 space-y-5 text-lg text-muted">
          <p>{site.name} is a small studio that believes good design is clarity: knowing who a page is for and what they should do next.</p>
          <p>Replace this text with your real story: who you are, why you started, who you help and what you stand for.</p>
        </div>
        <Link to="/contact" className={buttonClass({ className: 'mt-10' })}>Work with us</Link>
      </Container>
    </Section>
  )
}
