import { queryOptions } from '@tanstack/react-query'

export type Project = { id: string; title: string; kind: string; year: string; blurb: string; hue: number }

// Example of server state with TanStack Query. Point this at your API when you have one.
export const projectsQuery = queryOptions({
  queryKey: ['projects'],
  queryFn: async (): Promise<Project[]> => {
    const res = await fetch('/data/projects.json')
    if (!res.ok) throw new Error(`Could not load projects (${res.status})`)
    return res.json()
  },
})
