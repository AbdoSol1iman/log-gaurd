const ICONS = {
  muted: "…",
  accent: "i",
  warning: "?",
  danger: "!",
};

export default function EmptyState({
  tone = "muted",
  icon,
  title,
  children,
  action,
}) {
  return (
    <div className={`empty-state empty-state--${tone}`}>
      <span className="empty-state__icon" aria-hidden="true">
        {icon ?? ICONS[tone] ?? ICONS.muted}
      </span>
      <h3>{title}</h3>
      {children ? <div className="empty-state__body">{children}</div> : null}
      {action ? <div className="empty-state__action">{action}</div> : null}
    </div>
  );
}
