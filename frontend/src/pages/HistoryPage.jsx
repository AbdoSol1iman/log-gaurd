import { useEffect, useState } from "react";
import { Link } from "react-router-dom";

import { formatThreshold, listAnalyses } from "../api";
import EmptyState from "../components/EmptyState";
import PageHeader from "../components/PageHeader";

function formatDate(isoString) {
  if (!isoString) return "--";
  const date = new Date(isoString);
  if (Number.isNaN(date.getTime())) return isoString;
  return date.toLocaleString();
}

export default function HistoryPage() {
  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    listAnalyses()
      .then((data) => {
        if (active) setItems(data);
      })
      .catch((err) => {
        if (active) setError(err.message);
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, []);

  return (
    <div className="history-page">
      <PageHeader
        title="Past analyses"
        subtitle="Saved runs stored in SQLite, newest first."
        actions={
          <Link className="button button--primary" to="/upload">
            Upload dataset
          </Link>
        }
      />

      {error ? (
        <p className="form-error" role="alert" style={{ marginBottom: 16 }}>
          {error}
        </p>
      ) : null}

      <section className="panel history-panel">
        {loading ? (
          <div className="panel__body">
            <p className="muted">Loading saved runs…</p>
          </div>
        ) : items.length === 0 ? (
          <div className="history-empty">
            <EmptyState
              tone="accent"
              title="No saved runs yet"
              action={
                <Link className="button button--primary" to="/upload">
                  Upload a dataset
                </Link>
              }
            >
              Every upload will be saved here with its threshold and results.
            </EmptyState>
          </div>
        ) : (
          <div className="table-scroll">
            <table className="history-table">
              <thead>
                <tr>
                  <th>File</th>
                  <th>Date</th>
                  <th>Status</th>
                  <th>Blocks</th>
                  <th>Flagged</th>
                  <th>Threshold</th>
                  <th aria-label="Actions" />
                </tr>
              </thead>
              <tbody>
                {items.map((item) => (
                  <tr key={item.analysis_id}>
                    <td>{item.filename}</td>
                    <td>{formatDate(item.created_at)}</td>
                    <td>{item.status}</td>
                    <td>{item.n_blocks ?? "--"}</td>
                    <td>{item.n_flagged ?? "--"}</td>
                    <td>
                      {formatThreshold(item.threshold_used)}{" "}
                      <span className="muted">({item.threshold_source})</span>
                    </td>
                    <td>
                      {item.status === "done" ? (
                        <Link
                          to={`/?analysisId=${encodeURIComponent(item.analysis_id)}`}
                        >
                          View results
                        </Link>
                      ) : (
                        <span className="muted">--</span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
}
