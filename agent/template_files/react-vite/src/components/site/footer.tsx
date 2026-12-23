import { Link } from '@tanstack/react-router'
import { Container } from '@/components/ui/section'
import { site } from '@/site'

export function Footer() {
  return (
    <footer className="border-t border-line py-14">
      <Container className="grid gap-10 md:grid-cols-12">
        <div className="md:col-span-5">
          <p className="font-display text-2xl font-semibold">{site.name}</p>
          <p className="mt-3 max-w-sm text-sm text-muted">{site.intro}</p>
        </div>
        <div className="text-sm md:col-span-3 md:col-start-8">
          <p className="font-medium">Explore</p>
          <ul className="mt-3 space-y-2 text-muted">
            <li><a className="hover:text-ink" href="/#work">Work</a></li>
            <li><Link className="hover:text-ink" to="/about">About</Link></li>
            <li><Link className="hover:text-ink" to="/contact">Contact</Link></li>
          </ul>
        </div>
        <div className="text-sm md:col-span-2">
          <p className="font-medium">Say hello</p>
          <ul className="mt-3 space-y-2 text-muted">
            <li><a className="hover:text-ink" href={`mailto:${site.email}`}>{site.email}</a></li>
            <li><a className="hover:text-ink" href={`https://wa.me/${site.whatsapp}`}>WhatsApp</a></li>
          </ul>
        </div>
      </Container>
      <Container className="mt-12 text-xs text-muted">© {new Date().getFullYear()} {site.name}. All rights reserved.</Container>
    </footer>
  )
}
