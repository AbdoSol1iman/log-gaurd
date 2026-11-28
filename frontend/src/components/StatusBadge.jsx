export default function StatusBadge({ status }) {
  const normal = String(status).toLowerCase() === "normal";
  return (
    <span className={`status-pill ${normal ? "status-pill--normal" : "status-pill--anomaly"}`}>
      {normal ? "Normal" : "Anomalous"}
    </span>
  );
}
