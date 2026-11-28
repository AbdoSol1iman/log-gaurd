import { Link } from "react-router-dom";

import EmptyState from "../components/EmptyState";
import PageHeader from "../components/PageHeader";

export default function HistoryPage() {
  return (
    <div className="history-page">
      <PageHeader
        title="Past analyses"
        subtitle="Saved runs so you can compare thresholds and datasets."
      />

      <section className="panel history-panel">
        <div className="table-scroll">
          <table className="history-table">
            <thead>
              <tr>
                <th>File</th>
                <th>Date</th>
                <th>Blocks</th>
                <th>Flagged</th>
                <th>Threshold</th>
                <th aria-label="Actions" />
              </tr>
            </thead>
            <tbody>
              <tr>
                <td colSpan={6} className="table-empty">
                  No saved runs yet.
                </td>
              </tr>
            </tbody>
          </table>
        </div>

        <div className="history-empty">
          <EmptyState
            tone="accent"
            icon="+"
            title="Upload a dataset to save your first run"
            action={
              <Link className="button button--primary" to="/upload">
                Upload a dataset
              </Link>
            }
          >
            Every upload will be saved here with its threshold and results.
          </EmptyState>
        </div>
      </section>
    </div>
  );
}
