import { NavLink, useLocation } from "react-router-dom";

import logoUrl from "../assets/ml-logo.jpeg";
import MouseEffects from "./MouseEffects";
import PageTransition from "./PageTransition";
import TerminalBackground from "./TerminalBackground";

const navClass = ({ isActive }) =>
  `main-nav__link${isActive ? " is-active" : ""}`;

export default function AppShell({ children }) {
  const { pathname } = useLocation();
  return (
    <div className="app">
      <TerminalBackground />
      <MouseEffects />
      <header className="app-header">
        <div className="app-header__inner">
          <NavLink to="/" className="wordmark" aria-label="Log Gaurd home">
            <img src={logoUrl} alt="Log Gaurd" className="wordmark__logo" />
          </NavLink>

          <nav className="main-nav" aria-label="Primary">
            <NavLink to="/" end className={navClass}>
              Dashboard
            </NavLink>
            <NavLink to="/upload" className={navClass}>
              Upload
            </NavLink>
            <NavLink to="/history" className={navClass}>
              History
            </NavLink>
          </nav>
        </div>
      </header>

      <main className="page">
        <PageTransition key={pathname}>{children}</PageTransition>
      </main>

      <footer className="app-footer">
        <span>HDFS labels whole blocks, not single events.</span>
        <span>Anomaly scores come from the loaded model artifacts.</span>
      </footer>
    </div>
  );
}
