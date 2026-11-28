import { updateSpotlight } from "./MouseEffects";

export default function SummaryCard({ label, value, hint }) {
  return (
    <article className="summary-card" onMouseMove={updateSpotlight}>
      <span className="summary-card__label">{label}</span>
      <span className="summary-card__value">{value}</span>
      {hint ? <span className="summary-card__hint">{hint}</span> : null}
    </article>
  );
}
