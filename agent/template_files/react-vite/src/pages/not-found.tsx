import { Link } from '@tanstack/react-router'
import { buttonClass } from '@/components/ui/button'
import { Container, Eyebrow, Section } from '@/components/ui/section'

export function NotFoundPage() {
  return (
    <Section>
      <Container className="max-w-xl text-center">
        <Eyebrow>404</Eyebrow>
        <h1 className="mt-3 text-5xl font-medium">That page doesn't exist.</h1>
        <p className="mt-4 text-muted">The link may be broken or the page may have moved.</p>
        <Link to="/" className={buttonClass({ className: 'mt-8' })}>Back to home</Link>
      </Container>
    </Section>
  )
}
