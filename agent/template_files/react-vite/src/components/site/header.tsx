import { Link } from '@tanstack/react-router'
import { Menu, X } from 'lucide-react'
import { useState } from 'react'
import { buttonClass } from '@/components/ui/button'
import { Container } from '@/components/ui/section'
import { site } from '@/site'

const links = [...site.nav, { label: 'About', href: '/about' }]

export function Header() {
  const [open, setOpen] = useState(false)
  return (
    <header className="sticky top-0 z-40 border-b border-line/70 bg-canvas/85 backdrop-blur">
      <Container className="flex h-16 items-center justify-between">
        <Link to="/" className="font-display text-xl font-semibold tracking-tight" onClick={() => setOpen(false)}>
          {site.name}
        </Link>
        <nav aria-label="Main" className="hidden items-center gap-8 md:flex">
          {links.map((l) => (
            <a key={l.href} href={l.href} className="text-sm text-muted transition-colors hover:text-ink">
              {l.label}
            </a>
          ))}
          <Link to="/contact" className={buttonClass({ size: 'sm' })}>
            Get in touch
          </Link>
        </nav>
        <button
          type="button"
          className="inline-flex size-11 items-center justify-center rounded-full hover:bg-surface-2 md:hidden"
          aria-label={open ? 'Close menu' : 'Open menu'}
          aria-expanded={open}
          onClick={() => setOpen((v) => !v)}
        >
          {open ? <X size={22} /> : <Menu size={22} />}
        </button>
      </Container>
      {open && (
        <nav aria-label="Mobile" className="border-t border-line bg-canvas md:hidden">
          <Container className="flex flex-col py-4">
            {links.map((l) => (
              <a key={l.href} href={l.href} className="py-3 text-lg" onClick={() => setOpen(false)}>
                {l.label}
              </a>
            ))}
            <Link to="/contact" className={buttonClass({ className: 'mt-3' })} onClick={() => setOpen(false)}>
              Get in touch
            </Link>
          </Container>
        </nav>
      )}
    </header>
  )
}
