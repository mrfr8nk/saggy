import { type ReactNode } from "react";
import { usePath, navigate } from "./lib/router";
import { tokens } from "./lib/api";
import { useApp } from "./lib/store";
import { PageSkeleton, Toasts } from "./ui/kit";
import { useEffect } from "react";
import { About, Features, Help, Landing, PlansPage, Privacy, Terms } from "./pages/Public";
import { Login, Reset, Signup } from "./pages/Auth";
import { AdminLogin, AdminPage } from "./pages/Admin";
import { Shell } from "./app/Shell";
import { MockPage, NotebookPage, ProjectPage, QuizPage } from "./app/Tools";
import { ChatPage } from "./app/Chat";
import { AudioPage, ImagePage } from "./app/Media";
import { LibraryPage } from "./app/Library";
import { AccountPage, Dashboard, PlansApp } from "./app/Account";

const APP: Record<string, () => ReactNode> = {
  "/app": Dashboard, "/app/chat": ChatPage, "/app/image": ImagePage, "/app/project": ProjectPage, "/app/notebook": NotebookPage, "/app/mock": MockPage, "/app/quiz": QuizPage,
  "/app/voice": AudioPage, "/app/library": LibraryPage, "/app/plans": PlansApp, "/app/account": AccountPage,
};
const PUBLIC: Record<string, () => ReactNode> = { "/": Landing, "/features": Features, "/plans": PlansPage, "/about": About, "/help": Help, "/privacy": Privacy, "/terms": Terms, "/login": Login, "/signup": Signup, "/reset": Reset, "/admin": AdminLogin };

const TITLES: Record<string, [string, string]> = {
  "/": ["Fundo AI | AI study tutor for ZIMSEC & Cambridge students", "Notes, mock exams from real ZIMSEC & Cambridge past papers, school projects and a study library, on the web and WhatsApp."],
  "/features": ["Features | Fundo AI", "AI tutor chat, revision notes, mock exams, project PDFs, quizzes, library, images and code help."],
  "/plans": ["Plans & pricing | Fundo AI", "Start free, upgrade from $1 a month with EcoCash."], "/about": ["About Fundo AI", "Built in Harare by Darrell Mucheri and Synapex Developers."],
  "/help": ["Help & contact | Fundo AI", "FAQ and WhatsApp support."], "/privacy": ["Privacy policy | Fundo AI", ""], "/terms": ["Terms of use | Fundo AI", ""],
  "/login": ["Log in | Fundo AI", ""], "/signup": ["Create a free account | Fundo AI", ""], "/reset": ["Reset password | Fundo AI", ""],
};
export default function App() {
  const { ready, user } = useApp(); const path = usePath();
  useEffect(() => { // keep <title>/description right while navigating (server renders the first load)
    const m = TITLES[path] ?? (path.startsWith("/app") ? ["Dashboard | Fundo AI", ""] : null); if (!m) return;
    document.title = m[0]; if (m[1]) document.querySelector('meta[name="description"]')?.setAttribute("content", m[1]);
    const can = document.querySelector('link[rel="canonical"]'); if (can && TITLES[path]) can.setAttribute("href", "https://fundoai.cv" + (path === "/" ? "/" : path));
  }, [path]);
  let page: ReactNode;
  if (path.startsWith("/app")) {
    if (!tokens.user) { queueMicrotask(() => navigate("/login")); page = null; }
    else if (!ready || !user) page = <PageSkeleton />;
    else { const C = APP[path] ?? Dashboard; page = <Shell key="shell"><C /></Shell>; }
  } else if (path.startsWith("/admin/")) page = <AdminPage tab={path.split("/")[2]} />;
  else { const C = PUBLIC[path] ?? Landing; page = <C />; }
  return <><div className="aurora" aria-hidden="true"><i /><i /><i /><i /></div>{page}<Toasts /></>;
}
