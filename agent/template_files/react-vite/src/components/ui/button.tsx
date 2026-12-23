import { cva, type VariantProps } from 'class-variance-authority'
import type { ButtonHTMLAttributes } from 'react'
import { cn } from '@/lib/cn'

const button = cva(
  'inline-flex items-center justify-center gap-2 rounded-full font-medium whitespace-nowrap transition-[background-color,transform,box-shadow] duration-200 active:scale-[0.98] disabled:pointer-events-none disabled:opacity-50',
  {
    variants: {
      variant: {
        primary: 'bg-brand text-brand-ink shadow-sm hover:bg-brand-hover',
        secondary: 'border border-line bg-surface text-ink hover:bg-surface-2',
        ghost: 'text-ink hover:bg-surface-2',
      },
      size: { sm: 'h-10 px-4 text-sm', md: 'h-12 px-6 text-base', lg: 'h-14 px-8 text-lg' },
    },
    defaultVariants: { variant: 'primary', size: 'md' },
  },
)

type Variants = VariantProps<typeof button>

/** Class string for links styled as buttons: <Link className={buttonClass({ variant: 'secondary' })}>. */
export function buttonClass({ variant, size, className }: Variants & { className?: string } = {}) {
  return cn(button({ variant, size }), className)
}

export function Button({ className, variant, size, ...props }: ButtonHTMLAttributes<HTMLButtonElement> & Variants) {
  return <button className={buttonClass({ variant, size, className })} {...props} />
}
