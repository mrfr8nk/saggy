import { type ReactNode } from "react";
import { usePath, navigate } from "./lib/router";
import { tokens } from "./lib/api";
import { useApp } from "./lib/store";
import { Spinner, Toasts } from "./ui/kit";
import { About, Features, Help, Landing, PlansPage, Privacy, Terms } from "./pages/Public";
import { Login, Reset, Signup } from "./pages/Auth";
import { AdminLogin, AdminPage } from "./pages/Admin";
import { Shell } from "./app/Shell";
import { ChatPage, ImagePage, MockPage, NotebookPage, ProjectPage, QuizPage, VoicePage } from "./app/Tools";
import { LibraryPage } from "./app/Library";
import { AccountPage, Dashboard, PlansApp } from "./app/Account";

const APP: Record<string, () => ReactNode> = {
  "/app": Dashboard, "/app/chat": ChatPage, "/app/image": ImagePage, "/app/project": ProjectPage, "/app/notebook": NotebookPage, "/app/mock": MockPage, "/app/quiz": QuizPage,
  "/app/voice": VoicePage, "/app/library": LibraryPage, "/app/plans": PlansApp, "/app/account": AccountPage,
};
const PUBLIC: Record<string, () => ReactNode> = { "/": Landing, "/features": Features, "/plans": PlansPage, "/about": About, "/help": Help, "/privacy": Privacy, "/terms": Terms, "/login": Login, "/signup": Signup, "/reset": Reset, "/admin": AdminLogin };

export default function App() {
  const { ready, user } = useApp(); const path = usePath();
  let page: ReactNode;
  if (path.startsWith("/app")) {
    if (!tokens.user) { queueMicrotask(() => navigate("/login")); page = null; }
    else if (!ready || !user) page = <div style={{ display: "grid", placeItems: "center", height: "60vh" }}><Spinner /></div>;
    else { const C = APP[path] ?? Dashboard; page = <Shell key="shell"><C /></Shell>; }
  } else if (path.startsWith("/admin/")) page = <AdminPage tab={path.split("/")[2]} />;
  else { const C = PUBLIC[path] ?? Landing; page = <C />; }
  return <><div className="bgfx" aria-hidden><div className="orb a" /><div className="orb b" /><div className="orb c" /></div>{page}<Toasts /></>;
}
