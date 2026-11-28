export default function ScoreBar({ score, flagged }) {
  if (score === null || score === undefined || Number.isNaN(Number(score))) {
    return <span className="score-cell__value">--</span>;
  }

  const numeric = Number(score);
  const percent = Math.max(0, Math.min(1, numeric)) * 100;

  return (
    <span className="score-cell">
      <span className="score-cell__value">{numeric.toFixed(2)}</span>
      <span
        className={`score-track ${flagged ? "score-track--danger" : "score-track--normal"}`}
        role="img"
        aria-label={`Anomaly score ${numeric.toFixed(2)}`}
      >
        <span
          className="score-track__fill"
          style={{ width: `${percent}%` }}
        />
      </span>
    </span>
  );
}
