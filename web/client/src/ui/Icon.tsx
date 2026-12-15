const P: Record<string, string> = {
  chat: "M21 12a8 8 0 0 1-11.6 7.1L4 20l1-4.4A8 8 0 1 1 21 12z", image: "M3 7a3 3 0 0 1 3-3h12a3 3 0 0 1 3 3v10a3 3 0 0 1-3 3H6a3 3 0 0 1-3-3zM9 10a1.5 1.5 0 1 0 0-.01M21 16l-5-5-9 9",
  project: "M6 3h9l4 4v14H6zM14 3v5h5M9 13h7M9 17h5", notebook: "M5 5a2 2 0 0 1 2-2h12v18H7a2 2 0 0 1-2-2zM9 7h6M9 11h6", mock: "m3 9 9-5 9 5-9 5zM7 11.5V16c3 2.4 7 2.4 10 0v-4.5",
  quiz: "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18zM9.5 9.5a2.5 2.5 0 1 1 3.6 2.2c-.7.4-1.1.9-1.1 1.8M12 17h.01", library: "M4 4h5v16H4zM10 4h5v16h-5zM16 6l4 1-3.5 13-4-1",
  voice: "M9 3h6v11H9zM5 11a7 7 0 0 0 14 0M12 18v3", plans: "m12 3 2.7 5.6 6.1.9-4.4 4.3 1 6.1L12 17l-5.4 2.9 1-6.1L3.2 9.5l6.1-.9z", user: "M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM4 21c0-4 3.6-6 8-6s8 2 8 6",
  home: "m3 11 9-8 9 8v9a1 1 0 0 1-1 1h-5v-6H9v6H4a1 1 0 0 1-1-1z", out: "M10 4H5v16h5M15 8l4 4-4 4M19 12H9", download: "M12 4v11m0 0-4-4m4 4 4-4M5 20h14", upload: "M12 16V5m0 0-4 4m4-4 4 4M5 20h14",
  send: "m4 12 16-8-6 17-3-7z", search: "M11 18a7 7 0 1 0 0-14 7 7 0 0 0 0 14zM21 21l-4.3-4.3", sun: "M12 17a5 5 0 1 0 0-10 5 5 0 0 0 0 10zM12 1v2M12 21v2M4.2 4.2l1.4 1.4M18.4 18.4l1.4 1.4M1 12h2M21 12h2M4.2 19.8l1.4-1.4M18.4 5.6l1.4-1.4",
  moon: "M21 13A9 9 0 1 1 11 3a7 7 0 0 0 10 10z", menu: "M4 7h16M4 12h16M4 17h16", close: "M6 6l12 12M18 6 6 18", check: "m5 12 5 5 9-10", arrow: "M5 12h14m-6-6 6 6-6 6", bolt: "M13 2 4 14h7l-1 8 9-12h-7z",
  shield: "M12 3 4 6v6c0 5 3.4 8 8 9 4.6-1 8-4 8-9V6zM9 12l2 2 4-4", globe: "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18zM3 12h18M12 3c3 3 3 15 0 18M12 3c-3 3-3 15 0 18", code: "m8 8-5 4 5 4M16 8l5 4-5 4M14 5l-4 14",
  calc: "M6 3h12a1 1 0 0 1 1 1v16a1 1 0 0 1-1 1H6a1 1 0 0 1-1-1V4a1 1 0 0 1 1-1zM8 7h8M8 12h.01M12 12h.01M16 12h.01M8 16h.01M12 16h.01M16 16h.01", gift: "M3 8h18v4H3zM5 12v9h14v-9M12 8v13M12 8C10 4 6 5 7 8M12 8c2-4 6-3 5 0",
  users: "M9 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM2 21c0-4 3-6 7-6s7 2 7 6M17 3.5a4 4 0 0 1 0 7M22 21c0-3-1.7-5-4-5.7", file: "M6 3h9l4 4v14H6zM14 3v5h5", whatsapp: "M20 12a8 8 0 0 1-11.9 7L4 20l1.1-4A8 8 0 1 1 20 12zM9 9c.5 3 3 5.5 6 6l1.2-1.3-2-1-1 .7c-.8-.3-1.9-1.4-2.2-2.2l.7-1-1-2z",
  book: "M4 5a2 2 0 0 1 2-2h13v16H6a2 2 0 0 0-2 2zM4 19V5", chevron: "m9 6 6 6-6 6", plus: "M12 5v14M5 12h14", star: "m12 3 2.7 5.6 6.1.9-4.4 4.3 1 6.1L12 17l-5.4 2.9 1-6.1L3.2 9.5l6.1-.9z", cmd: "M9 6a3 3 0 1 0-3 3h12a3 3 0 1 0-3-3v12a3 3 0 1 0 3-3H6a3 3 0 1 0 3 3z",
  clip: "m21 11-9 9a5 5 0 0 1-7-7l9-9a3.5 3.5 0 0 1 5 5l-9 9a2 2 0 0 1-3-3l8-8", copy: "M9 9h11v11H9zM5 15V4h11", refresh: "M20 11a8 8 0 1 0-2.3 6M20 4v7h-7", trash: "M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13M10 11v6M14 11v6",
  stop: "M6 6h12v12H6z", mic: "M12 15a3 3 0 0 0 3-3V6a3 3 0 0 0-6 0v6a3 3 0 0 0 3 3zM5 11a7 7 0 0 0 14 0M12 18v3", music: "M9 18V5l11-2v13M9 18a3 3 0 1 1-6 0 3 3 0 0 1 6 0zM20 16a3 3 0 1 1-6 0 3 3 0 0 1 6 0z",
  sparkle: "M12 3l1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8zM19 16l.8 2.2L22 19l-2.2.8L19 22l-.8-2.2L16 19l2.2-.8z", history: "M3 12a9 9 0 1 0 3-6.7M3 4v5h5M12 8v5l3 2", edit: "M4 20h4L19 9l-4-4L4 16zM13 7l4 4", speaker: "M4 9v6h4l5 4V5L8 9zM17 9a4 4 0 0 1 0 6M19.5 6.5a8 8 0 0 1 0 11", wand: "M5 19 15 9M14 4l1 2 2 1-2 1-1 2-1-2-2-1 2-1zM18 12l.7 1.3L20 14l-1.3.7L18 16l-.7-1.3L16 14l1.3-.7z",
  bell: "M6 9a6 6 0 0 1 12 0c0 6 2 7 2 8H4c0-1 2-2 2-8zM10 21h4", admin: "M12 3 4 6v6c0 5 3.4 8 8 9 4.6-1 8-4 8-9V6z", eye: "M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12zM12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6z", clock: "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18zM12 7v5l3 2",
};
export type IconName = keyof typeof P;
export function Icon({ name, size = 20, className = "", sw = 2 }: { name: string; size?: number; className?: string; sw?: number }) {
  return <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={sw} strokeLinecap="round" strokeLinejoin="round" className={className} aria-hidden="true"><path d={P[name] || ""} /></svg>;
}
