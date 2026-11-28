import { useEffect, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";

import {
  formatThreshold,
  getAnalysisResults,
  getAnalysisStatus,
  listAnalyses,
} from "../api";
import EmptyState from "../components/EmptyState";
import { updateSpotlight } from "../components/MouseEffects";
import NoteCard from "../components/NoteCard";
import PageHeader from "../components/PageHeader";
import ScoreBar from "../components/ScoreBar";
import StatusBadge from "../components/StatusBadge";
import SummaryCard from "../components/SummaryCard";
import { useModel } from "../model-context";

const PAGE_SIZE = 50;

export default function DashboardPage() {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const requestedId = searchParams.get("analysisId");

  const { model, loading: modelLoading, error: modelError } = useModel();

  const [analysisId, setAnalysisId] = useState(requestedId || null);
  const [analysis, setAnalysis] = useState(null);
  const [results, setResults] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const [page, setPage] = useState(1);
  const [sort, setSort] = useState("score_desc");
  const [flaggedOnly, setFlaggedOnly] = useState(false);
  const [query, setQuery] = useState("");

  // Resolve which analysis ID to show (URL param or latest completed run).
  useEffect(() => {
    let active = true;

    async function resolveAnalysis() {
      setError("");
      if (requestedId) {
        setAnalysisId(requestedId);
        setPage(1);
        return;
      }

      setLoading(true);
      try {
        const history = await listAnalyses();
        if (!active) return;
        const latestDone = history.find((item) => item.status === "done");
        if (latestDone) {
          setAnalysisId(latestDone.analysis_id);
          setPage(1);
        } else {
          setAnalysisId(null);
          setAnalysis(null);
          setResults(null);
          setLoading(false);
        }
      } catch (err) {
        if (!active) return;
        setError(err.message);
        setLoading(false);
      }
    }

    resolveAnalysis();
    return () => {
      active = false;
    };
  }, [requestedId]);

  // Fetch analysis metadata and paged results whenever filters/page change.
  useEffect(() => {
    if (!analysisId) return undefined;

    let active = true;
    setLoading(true);
    setError("");

    Promise.all([
      getAnalysisStatus(analysisId),
      getAnalysisResults(analysisId, {
        page,
        pageSize: PAGE_SIZE,
        sort,
        flaggedOnly,
        q: query,
      }),
    ])
      .then(([statusData, resultsData]) => {
        if (!active) return;
        setAnalysis(statusData);
        setResults(resultsData);
      })
      .catch((err) => {
        if (!active) return;
        setError(err.message);
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [analysisId, page, sort, flaggedOnly, query]);

  const total = results?.total ?? 0;
  const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE));
  const items = results?.items ?? [];

  const thresholdValue = analysis
    ? formatThreshold(analysis.threshold_used)
    : model
      ? formatThreshold(model.default_threshold)
      : "--";
  const thresholdHint = analysis
    ? analysis.threshold_source === "custom"
      ? "Custom threshold"
      : "Saved model threshold"
    : "From loaded model";

  const metricsEntries =
    model?.test_metrics && typeof model.test_metrics === "object"
      ? Object.entries(model.test_metrics)
      : [];

  return (
    <div className="dashboard">
      <PageHeader
        title="Anomaly overview"
        subtitle="Review scored HDFS blocks, active threshold, and model information."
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

      <section className="summary-grid" aria-label="Run summary">
        <SummaryCard
          label="Blocks analysed"
          value={analysis?.n_blocks ?? "--"}
          hint={analysis ? analysis.filename : "No analysis loaded"}
        />
        <SummaryCard
          label="Flagged anomalous"
          value={analysis?.n_flagged ?? "--"}
          hint={
            analysis
              ? analysis.n_flagged === 0
                ? "Zero blocks flagged"
                : "Score at or above threshold"
              : "No analysis loaded"
          }
        />
        <SummaryCard
          label="Threshold"
          value={thresholdValue}
          hint={thresholdHint}
        />
        <SummaryCard
          label="Model"
          value={model?.model_name ?? (modelLoading ? "Loading…" : "--")}
          hint={
            analysis?.ignored_columns?.length
              ? `Ignored: ${analysis.ignored_columns.join(", ")}`
              : model?.split || "Model metadata"
          }
        />
      </section>

      <div className="dashboard-grid">
        <section
          className="panel results-panel"
          onMouseMove={updateSpotlight}
        >
          <header className="panel__head">
            <h2>Results</h2>
            <p className="muted">
              {analysis
                ? `${analysis.filename} · ${total} matching block${total === 1 ? "" : "s"}`
                : "Upload a counts CSV to score HDFS blocks."}
            </p>
          </header>

          {!analysisId && !loading ? (
            <EmptyState
              tone="accent"
              title="No completed analysis yet"
              action={
                <Link className="button button--primary" to="/upload">
                  Upload a CSV dataset
                </Link>
              }
            >
              Upload a per-block event counts CSV to score blocks and inspect
              anomaly scores.
            </EmptyState>
          ) : (
            <>
              <div className="results-toolbar">
                <input
                  className="text-input"
                  type="search"
                  placeholder="Search block ID"
                  aria-label="Search block ID"
                  value={query}
                  onChange={(event) => {
                    setQuery(event.target.value);
                    setPage(1);
                  }}
                />

                <div className="results-toolbar__controls">
                  <select
                    className="select-input"
                    aria-label="Sort results"
                    value={sort}
                    onChange={(event) => {
                      setSort(event.target.value);
                      setPage(1);
                    }}
                  >
                    <option value="score_desc">Highest anomaly score</option>
                    <option value="score_asc">Lowest anomaly score</option>
                    <option value="block_id">Block ID (A–Z)</option>
                  </select>

                  <label className="checkbox-label">
                    <input
                      type="checkbox"
                      checked={flaggedOnly}
                      onChange={(event) => {
                        setFlaggedOnly(event.target.checked);
                        setPage(1);
                      }}
                    />
                    <span>Flagged only</span>
                  </label>
                </div>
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
                    {loading ? (
                      <tr>
                        <td colSpan={3} className="table-empty">
                          Loading results…
                        </td>
                      </tr>
                    ) : items.length === 0 ? (
                      <tr>
                        <td colSpan={3} className="table-empty">
                          No blocks match the current filter.
                        </td>
                      </tr>
                    ) : (
                      items.map((item) => (
                        <tr
                          key={item.block_id}
                          className="results-row"
                          onMouseMove={updateSpotlight}
                          onClick={() =>
                            navigate(
                              `/analyses/${encodeURIComponent(analysisId)}/blocks/${encodeURIComponent(item.block_id)}`,
                            )
                          }
                        >
                          <td>
                            <Link
                              className="mono-link"
                              to={`/analyses/${encodeURIComponent(analysisId)}/blocks/${encodeURIComponent(item.block_id)}`}
                              onClick={(event) => event.stopPropagation()}
                            >
                              {item.block_id}
                            </Link>
                          </td>
                          <td>
                            <StatusBadge
                              status={item.flagged ? "anomalous" : "normal"}
                            />
                          </td>
                          <td>
                            <ScoreBar
                              score={item.anomaly_score}
                              flagged={item.flagged}
                            />
                          </td>
                        </tr>
                      ))
                    )}
                  </tbody>
                </table>
              </div>

              {total > 0 ? (
                <div className="pagination-bar">
                  <button
                    type="button"
                    className="button button--ghost"
                    disabled={page <= 1}
                    onClick={() => setPage((p) => Math.max(1, p - 1))}
                  >
                    Previous
                  </button>
                  <span className="muted">
                    Page {page} of {totalPages} ({total} total)
                  </span>
                  <button
                    type="button"
                    className="button button--ghost"
                    disabled={page >= totalPages}
                    onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
                  >
                    Next
                  </button>
                </div>
              ) : null}
            </>
          )}
        </section>

        <aside className="panel detail-panel" onMouseMove={updateSpotlight}>
          <header className="panel__head">
            <h2>Model info</h2>
            <p className="muted">Loaded from GET /api/model</p>
          </header>

          <div className="panel__body">
            {modelError ? (
              <p className="form-error" role="alert">
                {modelError}
              </p>
            ) : modelLoading || !model ? (
              <p className="muted">Loading model details…</p>
            ) : (
              <dl className="kv-list">
                <div className="kv-item">
                  <dt>Model</dt>
                  <dd>{model.model_name}</dd>
                </div>
                <div className="kv-item">
                  <dt>Saved threshold</dt>
                  <dd>{formatThreshold(model.default_threshold)}</dd>
                </div>
                <div className="kv-item">
                  <dt>Score definition</dt>
                  <dd>{model.score_definition}</dd>
                </div>
                {model.split ? (
                  <div className="kv-item">
                    <dt>Split</dt>
                    <dd>{String(model.split)}</dd>
                  </div>
                ) : null}
                {model.seed !== null && model.seed !== undefined ? (
                  <div className="kv-item">
                    <dt>Seed</dt>
                    <dd>{String(model.seed)}</dd>
                  </div>
                ) : null}
                {metricsEntries.length > 0 ? (
                  <div className="kv-item">
                    <dt>Test metrics (as stored)</dt>
                    <dd>
                      <ul className="metrics-raw">
                        {metricsEntries.map(([key, val]) => (
                          <li key={key}>
                            <span>{key}:</span> <code>{String(val)}</code>
                          </li>
                        ))}
                      </ul>
                    </dd>
                  </div>
                ) : null}
              </dl>
            )}

            <NoteCard title="Note">
              The anomaly score is a model output, not a calibrated probability.
              Click any block row to inspect its 29 event counts.
            </NoteCard>
          </div>
        </aside>
      </div>
    </div>
  );
}
