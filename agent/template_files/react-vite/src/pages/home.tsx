import { Cta } from '@/sections/cta'
import { Features } from '@/sections/features'
import { Hero } from '@/sections/hero'
import { Process } from '@/sections/process'
import { Work } from '@/sections/work'

export function HomePage() {
  return (
    <>
      <Hero />
      <Features />
      <Work />
      <Process />
      <Cta />
    </>
  )
}
