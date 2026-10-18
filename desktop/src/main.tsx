import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import App from "./App";
import { ShellBoundary } from "./desktop/ShellBoundary";
import { installIsolation } from "./desktop/isolation";
import { ConnectionProvider } from "./api/connection";
import { initPrefs } from "./utils/prefs";
import "./styles/theme.css";
import "./styles/global.css";
import "./components/ui/ui.css";

initPrefs();
installIsolation();

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <ShellBoundary><ConnectionProvider><App /></ConnectionProvider></ShellBoundary>
  </StrictMode>
);
