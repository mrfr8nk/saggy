import "katex/dist/katex.min.css";
import "./styles/app.css";
import { createRoot } from "react-dom/client";
import { AppProvider } from "./lib/store";
import App from "./App";

createRoot(document.getElementById("root")!).render(<AppProvider><App /></AppProvider>);
