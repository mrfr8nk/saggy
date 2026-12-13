import { Outlet, createRootRoute, createRoute, createRouter } from '@tanstack/react-router'
import { Footer } from '@/components/site/footer'
import { Header } from '@/components/site/header'
import { AboutPage } from '@/pages/about'
import { ContactPage } from '@/pages/contact'
import { HomePage } from '@/pages/home'
import { NotFoundPage } from '@/pages/not-found'

function Layout() {
  return (
    <>
      <a href="#main" className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-50 focus:rounded-full focus:bg-ink focus:px-4 focus:py-2 focus:text-canvas">
        Skip to content
      </a>
      <Header />
      <main id="main">
        <Outlet />
      </main>
      <Footer />
    </>
  )
}

const rootRoute = createRootRoute({ component: Layout, notFoundComponent: NotFoundPage })
const indexRoute = createRoute({ getParentRoute: () => rootRoute, path: '/', component: HomePage })
const aboutRoute = createRoute({ getParentRoute: () => rootRoute, path: 'about', component: AboutPage })
const contactRoute = createRoute({ getParentRoute: () => rootRoute, path: 'contact', component: ContactPage })

const routeTree = rootRoute.addChildren([indexRoute, aboutRoute, contactRoute])
export const router = createRouter({ routeTree, defaultPreload: 'intent', scrollRestoration: true })

declare module '@tanstack/react-router' {
  interface Register {
    router: typeof router
  }
}
