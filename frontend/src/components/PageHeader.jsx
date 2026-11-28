import { Link } from "react-router-dom";

export default function PageHeader({
  title,
  subtitle,
  backTo,
  backLabel = "Back to results",
  actions,
}) {
  return (
    <header className="page-header">
      <div className="page-header__text">
        {backTo ? (
          <Link to={backTo} className="back-link">
            ← {backLabel}
          </Link>
        ) : null}
        <h1>{title}</h1>
        {subtitle ? <p>{subtitle}</p> : null}
      </div>
      {actions ? <div className="page-header__actions">{actions}</div> : null}
    </header>
  );
}
