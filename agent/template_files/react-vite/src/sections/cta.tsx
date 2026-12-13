import { Link } from '@tanstack/react-router'
import { buttonClass } from '@/components/ui/button'
import { Container, Section } from '@/components/ui/section'

export function Cta() {
  return (
    <Section className="pb-24 pt-0 md:pb-32">
      <Container>
        <div className="rounded-[2rem] bg-ink px-8 py-16 text-center text-canvas md:px-16 md:py-24">
          <h2 className="mx-auto max-w-2xl text-4xl font-medium md:text-5xl">Ready to make your business easy to choose?</h2>
          <p className="mx-auto mt-4 max-w-md opacity-80">Tell us what you need. You'll get a clear plan and price within one working day.</p>
          <Link to="/contact" className={buttonClass({ size: 'lg', className: 'mt-8' })}>
            Start a project
          </Link>
        </div>
      </Container>
    </Section>
  )
}
