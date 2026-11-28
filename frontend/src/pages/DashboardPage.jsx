import { Link } from "react-router-dom";

import NoteCard from "../components/NoteCard";
import SummaryCard from "../components/SummaryCard";
import { useModel } from "../model-context";

function metricValue(metrics, key) {
  const test = metrics?.test;
  const value = test?.[key];
  return Number.isFinite(value) ? value.toFixed(2) : "--";
}

export default function DashboardPage() {
  const { model } = useModel();

  const threshold = model ? Number(model.threshold).toFixed(2) : "--";
  const metrics = model?.metrics ?? {};
  const precision = metricValue(metrics, "precision");
  const recall = metricValue(metrics, "recall");
  const metricsHint = model?.demo
    ? "Demo artifacts, no real metrics"
    : "Filled in after the test split is measured";

  return (
    <div className="dashboard">
      <section className="summary-grid" aria-label="Run summary">
        <SummaryCard
          label="Blocks analysed"
          value="--"
          hint="No analysis loaded"
        />
        <SummaryCard
          label="Flagged anomalous"
          value="--"
          hint="No analysis loaded"
        />
        <SummaryCard
          label="Threshold"
          value={threshold}
          hint={
            model
              ? "Score at or above = anomalous"
              : "Waiting for model artifacts"
          }
        />
        <SummaryCard
          label="Test-set metrics"
          value={
            <span className="metric-pair">
              Precision {precision}
              <span className="metric-pair__sep">·</span>
              Recall {recall}
            </span>
          }
          hint={metricsHint}
        />
      </section>

      <div className="dashboard-grid">
        <section className="panel results-panel">
          <header className="panel__head">
            <h2>Results</h2>
          </header>

          <div className="results-toolbar">
            <input
              className="text-input"
              type="search"
              placeholder="Search block ID"
              aria-label="Search block ID"
              disabled
            />
          </div>

          <div className="table-scroll">
            <table className="results-table">
              <thead>
                <tr>
                  <th>Block ID</th>
                  <th>Status</th>
                  <th>Anomaly score</th>
                </tr>
              </thead>
              <tbody>
                <tr>
                  <td colSpan={3} className="table-empty">
                    No analysis loaded.{" "}
                    <Link to="/upload">Upload a dataset</Link> to score blocks.
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        </section>

        <aside className="panel detail-panel">
          <header className="panel__head">
            <h2>Block detail</h2>
          </header>

          <div className="panel__body">
            <p className="muted">
              Select a block from the results table to inspect its score and
              event counts.
            </p>
            <NoteCard title="Note">
              The score is a model output, not a probability. Listed events are
              observed, not a proven cause.
            </NoteCard>
          </div>
        </aside>
      </div>
    </div>
  );
}
