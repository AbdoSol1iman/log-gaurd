function ToneIcon({ tone }) {
  const props = {
    width: 20,
    height: 20,
    viewBox: "0 0 24 24",
    fill: "none",
    stroke: "currentColor",
    strokeWidth: 1.75,
    strokeLinecap: "round",
    strokeLinejoin: "round",
    "aria-hidden": true,
  };

  if (tone === "accent") {
    return (
      <svg {...props}>
        <path d="M12 5v14M5 12h14" />
      </svg>
    );
  }
  if (tone === "warning") {
    return (
      <svg {...props}>
        <circle cx="12" cy="12" r="9" />
        <path d="M9.75 9a2.25 2.25 0 0 1 4.35.75c0 1.5-2.1 2.05-2.1 3.25" />
        <path d="M12 16.5h.01" />
      </svg>
    );
  }
  if (tone === "danger") {
    return (
      <svg {...props}>
        <circle cx="12" cy="12" r="9" />
        <path d="M12 8v5" />
        <path d="M12 16.5h.01" />
      </svg>
    );
  }
  return (
    <svg {...props}>
      <rect x="4" y="6" width="16" height="12" rx="2" />
      <path d="M8 10h8M8 14h5" />
    </svg>
  );
}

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
        {icon ?? <ToneIcon tone={tone} />}
      </span>
      <h3>{title}</h3>
      {children ? <div className="empty-state__body">{children}</div> : null}
      {action ? <div className="empty-state__action">{action}</div> : null}
    </div>
  );
}
