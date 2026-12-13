import { Check, Mail, MessageCircle } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import { Button } from '@/components/ui/button'
import { Container, Eyebrow, Section } from '@/components/ui/section'
import { site } from '@/site'

type Values = { name: string; email: string; message: string }
const inputClass = 'mt-2 block h-12 w-full rounded-xl border border-line bg-surface px-4 text-base outline-none focus-visible:border-brand'

export function ContactPage() {
  const [values, setValues] = useState<Values>({ name: '', email: '', message: '' })
  const [errors, setErrors] = useState<Partial<Values>>({})
  const [sent, setSent] = useState(false)

  function validate(v: Values): Partial<Values> {
    const e: Partial<Values> = {}
    if (!v.name.trim()) e.name = 'Please enter your name.'
    if (!/^\S+@\S+\.\S+$/.test(v.email)) e.email = 'Enter a valid email address.'
    if (v.message.trim().length < 10) e.message = 'Tell us a little more (at least 10 characters).'
    return e
  }

  function onSubmit(ev: FormEvent) {
    ev.preventDefault()
    const e = validate(values)
    setErrors(e)
    if (Object.keys(e).length === 0) setSent(true) // TODO: send to your API or a form service
  }

  const field = (key: keyof Values, label: string, type = 'text') => (
    <div>
      <label htmlFor={key} className="text-sm font-medium">{label}</label>
      {key === 'message' ? (
        <textarea id={key} rows={5} className={`${inputClass} h-auto py-3`} value={values[key]} aria-invalid={!!errors[key]} aria-describedby={`${key}-err`}
          onChange={(e) => setValues({ ...values, [key]: e.target.value })} />
      ) : (
        <input id={key} type={type} className={inputClass} value={values[key]} aria-invalid={!!errors[key]} aria-describedby={`${key}-err`}
          onChange={(e) => setValues({ ...values, [key]: e.target.value })} />
      )}
      <p id={`${key}-err`} className="mt-1 min-h-5 text-sm text-red-700 dark:text-red-400">{errors[key]}</p>
    </div>
  )

  return (
    <Section>
      <Container className="grid gap-14 lg:grid-cols-12">
        <div className="lg:col-span-5">
          <Eyebrow>Contact</Eyebrow>
          <h1 className="mt-3 text-5xl font-medium">Let's talk.</h1>
          <p className="mt-5 text-lg text-muted">Tell us about your project. We reply within one working day.</p>
          <ul className="mt-8 space-y-4">
            <li><a className="inline-flex items-center gap-3 hover:text-brand" href={`mailto:${site.email}`}><Mail size={18} aria-hidden /> {site.email}</a></li>
            <li><a className="inline-flex items-center gap-3 hover:text-brand" href={`https://wa.me/${site.whatsapp}`}><MessageCircle size={18} aria-hidden /> WhatsApp {site.phone}</a></li>
          </ul>
        </div>
        <div className="lg:col-span-7">
          {sent ? (
            <div role="status" className="rounded-card border border-line bg-surface p-10">
              <span className="inline-flex size-12 items-center justify-center rounded-full bg-brand text-brand-ink"><Check aria-hidden /></span>
              <h2 className="mt-5 text-3xl font-medium">Thank you!</h2>
              <p className="mt-2 text-muted">We'll be in touch shortly.</p>
            </div>
          ) : (
            <form onSubmit={onSubmit} noValidate className="rounded-card border border-line bg-surface p-6 md:p-10">
              {field('name', 'Your name')}
              {field('email', 'Email', 'email')}
              {field('message', 'About your project')}
              <Button type="submit" size="lg" className="mt-2 w-full sm:w-auto">Send message</Button>
            </form>
          )}
        </div>
      </Container>
    </Section>
  )
}
