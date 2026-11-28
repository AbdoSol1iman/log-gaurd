import { NavLink } from "react-router-dom";

import { useModel } from "../model-context";

const navClass = ({ isActive }) =>
  `main-nav__link${isActive ? " is-active" : ""}`;

function ModelBadge() {
  const { model, loading, error } = useModel();

  let text = "Checking model…";
  let tone = "muted";
  let title;

  if (error) {
    text = "API offline";
    tone = "danger";
    title = error;
  } else if (loading) {
    text = "Checking model…";
  } else if (model?.demo) {
    text = "Demo data, not real results";
    tone = "accent";
    title = "The loaded artifacts are a synthetic demo model, not trained on HDFS.";
  } else if (model) {
    text = `${model.model_name} · threshold ${Number(model.threshold).toFixed(2)}`;
    tone = "accent";
    title = "Threshold comes from score_config.json.";
  }

  return (
    <span className={`model-badge model-badge--${tone}`} title={title}>
      {text}
    </span>
  );
}

export default function AppShell({ children }) {
  return (
    <div className="app">
      <header className="app-header">
        <div className="app-header__inner">
          <NavLink to="/" className="wordmark">
            HDFS Log Anomaly Detector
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

          <ModelBadge />
        </div>
      </header>

      <main className="page">{children}</main>

      <footer className="app-footer">
        <span>HDFS labels whole blocks, not single events.</span>
        <span>Anomaly scores come from the loaded model artifacts.</span>
      </footer>
    </div>
  );
}
