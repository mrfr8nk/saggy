import "katex/dist/katex.min.css";
import "./styles/app.css";
import { createRoot } from "react-dom/client";
import { AppProvider } from "./lib/store";
import App from "./App";
import { bootRouter } from "./lib/router";

bootRouter();

// cursor-following specular glow on glass surfaces
addEventListener("pointermove", e => {
  const t = (e.target as HTMLElement | null)?.closest?.(".glass,.card,.kpi") as HTMLElement | null; if (!t) return;
  const r = t.getBoundingClientRect(); t.style.setProperty("--mx", `${e.clientX - r.left}px`); t.style.setProperty("--my", `${e.clientY - r.top}px`);
}, { passive: true });

createRoot(document.getElementById("root")!).render(<AppProvider><App /></AppProvider>);
