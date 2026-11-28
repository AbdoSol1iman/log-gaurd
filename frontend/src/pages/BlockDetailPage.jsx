import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";

import { formatThreshold, getBlockDetail } from "../api";
import EmptyState from "../components/EmptyState";
import NoteCard from "../components/NoteCard";
import PageHeader from "../components/PageHeader";
import ScoreBar from "../components/ScoreBar";
import StatusBadge from "../components/StatusBadge";

export default function BlockDetailPage() {
  const { analysisId, blockId } = useParams();
  const [detail, setDetail] = useState(null);
  const [loading, setLoading] = useState(Boolean(analysisId && blockId));
  const [error, setError] = useState("");

  useEffect(() => {
    if (!analysisId || !blockId) {
      setLoading(false);
      return undefined;
    }

    let active = true;
    setLoading(true);
    setError("");

    getBlockDetail(analysisId, blockId)
      .then((data) => {
        if (active) setDetail(data);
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
  }, [analysisId, blockId]);

  const backTarget = analysisId
    ? `/?analysisId=${encodeURIComponent(analysisId)}`
    : "/";
  const counts = detail?.counts ? Object.entries(detail.counts) : [];

  return (
    <div className="block-detail-page">
      <PageHeader
        title={blockId || "Block detail"}
        backTo={backTarget}
        subtitle="One HDFS block, scored as a whole from its event counts."
      />

      {!analysisId || !blockId ? (
        <EmptyState
          tone="muted"
          title="No block selected"
          action={
            <Link className="button button--ghost" to="/">
              Back to dashboard
            </Link>
          }
        >
          Open a block from the results table once an analysis is available.
        </EmptyState>
      ) : loading ? (
        <section className="panel">
          <div className="panel__body">
            <p className="muted">Loading block details…</p>
          </div>
        </section>
      ) : error ? (
        <EmptyState
          tone="danger"
          title="Could not load block"
          action={
            <Link className="button button--ghost" to={backTarget}>
              Back to results
            </Link>
          }
        >
          {error}
        </EmptyState>
      ) : detail ? (
        <div className="block-detail-stack">
          <section className="panel">
            <div className="panel__body block-summary-row">
              <div>
                <span className="summary-card__label">Status</span>
                <div style={{ marginTop: 6 }}>
                  <StatusBadge
                    status={detail.flagged ? "anomalous" : "normal"}
                  />
                </div>
              </div>
              <div className="block-score-box">
                <span className="summary-card__label">Anomaly score</span>
                <div style={{ marginTop: 8 }}>
                  <ScoreBar
                    score={detail.anomaly_score}
                    flagged={detail.flagged}
                  />
                </div>
              </div>
              <div>
                <span className="summary-card__label">Threshold used</span>
                <div style={{ marginTop: 6 }}>
                  <code>{formatThreshold(detail.threshold_used)}</code>
                </div>
              </div>
            </div>
          </section>

          <section className="panel">
            <header className="panel__head">
              <h2>Event counts ({counts.length})</h2>
              <p className="muted">
                Counts only (has_sequence: false). No event order or per-event
                explanation exists.
              </p>
            </header>
            <div className="panel__body">
              <div className="counts-grid">
                {counts.map(([eventId, count]) => (
                  <div className="count-cell" key={eventId}>
                    <span className="count-cell__id">{eventId}</span>
                    <span className="count-cell__val">{count}</span>
                  </div>
                ))}
              </div>
            </div>
          </section>
        </div>
      ) : null}

      <div className="block-detail-note">
        <NoteCard title="How to read this">
          HDFS labels whole blocks, not single events. Only event counts are
          used, with no event order and no per-event explanation. The anomaly
          score is a model output, not a calibrated probability.
        </NoteCard>
      </div>
    </div>
  );
}
