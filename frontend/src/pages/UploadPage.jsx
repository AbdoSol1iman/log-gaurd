import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";

import PageHeader from "../components/PageHeader";
import {
  cancelAnalysis,
  createAnalysis,
  formatThreshold,
  getAnalysisStatus,
} from "../api";
import { useModel } from "../model-context";

const MAX_BYTES = 50 * 1024 * 1024;
const TERMINAL_STATUSES = new Set(["done", "failed", "cancelled"]);

function formatBytes(bytes) {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

function buildSteps(analysis) {
  const status = analysis?.status;
  const rank = {
    queued: 0,
    validating: 0,
    scoring: 1,
    saving: 2,
    done: 3,
  }[status] ?? -1;

  const labels = [
    "File validated",
    "Scoring blocks",
    "Saving results",
    "Results ready",
  ];

  return labels.map((label, index) => {
    if (status === "failed" || status === "cancelled") {
      return {
        label,
        status: index === 0 ? "Stopped" : "Waiting",
        state: index === 0 ? "error" : "waiting",
      };
    }
    if (rank > index || status === "done") {
      return { label, status: "Done", state: "done" };
    }
    if (rank === index) {
      return { label, status: "Running", state: "active" };
    }
    return { label, status: "Waiting", state: "waiting" };
  });
}

function ProgressSteps({ steps }) {
  return (
    <ol className="progress-steps">
      {steps.map((step) => (
        <li
          className={`progress-step progress-step--${step.state}`}
          key={step.label}
        >
          <span className="progress-step__dot" aria-hidden="true" />
          <span className="progress-step__label">{step.label}</span>
          <span className="progress-step__status">{step.status}</span>
        </li>
      ))}
    </ol>
  );
}

export default function UploadPage() {
  const navigate = useNavigate();
  const { model } = useModel();
  const inputRef = useRef(null);

  const [file, setFile] = useState(null);
  const [thresholdInput, setThresholdInput] = useState("");
  const [dragging, setDragging] = useState(false);
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [analysisId, setAnalysisId] = useState(null);
  const [analysis, setAnalysis] = useState(null);

  const isRunning =
    Boolean(analysisId) && !TERMINAL_STATUSES.has(analysis?.status);

  useEffect(() => {
    if (!analysisId) return undefined;

    let active = true;
    let timerId = 0;

    async function poll() {
      try {
        const next = await getAnalysisStatus(analysisId);
        if (!active) return;
        setAnalysis(next);

        if (next.status === "done") {
          navigate(`/?analysisId=${encodeURIComponent(analysisId)}`);
          return;
        }
        if (next.status === "failed") {
          setError(next.error?.message || "Analysis failed.");
          return;
        }
        if (next.status === "cancelled") {
          return;
        }
        timerId = window.setTimeout(poll, 1000);
      } catch (err) {
        if (!active) return;
        setError(err.message);
      }
    }

    poll();

    return () => {
      active = false;
      window.clearTimeout(timerId);
    };
  }, [analysisId, navigate]);

  const events = model?.feature_columns ?? [];
  const previewEvents = events.slice(0, 4);
  const header = [
    "block_id",
    ...previewEvents,
    events.length > previewEvents.length ? "..." : null,
  ]
    .filter(Boolean)
    .join(", ");
  const exampleRow = [
    "blk_-1608999687919862906",
    ...previewEvents.map((_, index) =>
      index === 0 ? "3" : index === 1 ? "1" : "0",
    ),
    events.length > previewEvents.length ? "..." : null,
  ]
    .filter(Boolean)
    .join(", ");

  function rejectFile(message) {
    setFile(null);
    setError(message);
    if (inputRef.current) inputRef.current.value = "";
  }

  function acceptFile(nextFile) {
    if (!nextFile) return;

    if (!nextFile.name.toLowerCase().endsWith(".csv")) {
      rejectFile("Only CSV files are supported. Choose a .csv counts file.");
      return;
    }
    if (nextFile.size > MAX_BYTES) {
      rejectFile(
        `The file is ${formatBytes(nextFile.size)}; the upload limit is 50 MB.`,
      );
      return;
    }

    setError("");
    setFile(nextFile);
  }

  function handleDrop(event) {
    event.preventDefault();
    setDragging(false);
    acceptFile(event.dataTransfer.files?.[0]);
  }

  async function handleSubmit(event) {
    event.preventDefault();
    if (!file || submitting || isRunning) return;

    setError("");
    setAnalysis(null);
    setAnalysisId(null);
    setSubmitting(true);

    try {
      const created = await createAnalysis(file, thresholdInput);
      setAnalysis({
        analysis_id: created.analysis_id,
        status: created.status,
        progress: 0,
        step: "Queued for scoring",
      });
      setAnalysisId(created.analysis_id);
    } catch (err) {
      setError(err.message);
    } finally {
      setSubmitting(false);
    }
  }

  async function handleCancel() {
    if (!analysisId) return;
    try {
      const res = await cancelAnalysis(analysisId);
      setAnalysis((prev) =>
        prev ? { ...prev, status: res.status, step: "Cancelled by user" } : prev,
      );
    } catch (err) {
      setError(err.message);
    }
  }

  const steps = buildSteps(analysis);
  const progressPct = analysis?.progress ?? 0;

  return (
    <div className="upload-page">
      <PageHeader
        title="Analyse a dataset"
        subtitle="Upload a UTF-8 CSV of per-block event counts. Traces and sequence files are not supported."
      />

      <div className="upload-grid">
        <form className="upload-main" onSubmit={handleSubmit}>
          <label
            className={`dropzone${dragging ? " is-dragging" : ""}`}
            htmlFor="dataset-file"
            onDragOver={(event) => {
              event.preventDefault();
              setDragging(true);
            }}
            onDragLeave={() => setDragging(false)}
            onDrop={handleDrop}
          >
            <span className="dropzone__plus" aria-hidden="true">
              <svg
                width="20"
                height="20"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                strokeWidth="1.75"
                strokeLinecap="round"
                strokeLinejoin="round"
              >
                <path d="M12 5v14M5 12h14" />
              </svg>
            </span>
            <span className="dropzone__title">Drop a CSV file here</span>
            <span className="dropzone__subtitle">
              or choose from your computer
            </span>
            <span className="button button--primary dropzone__button">
              Choose CSV file
            </span>
            <span className="dropzone__limit">CSV only, up to 50 MB</span>
            <input
              ref={inputRef}
              id="dataset-file"
              className="visually-hidden"
              type="file"
              accept=".csv,text/csv"
              onChange={(event) => acceptFile(event.target.files?.[0])}
            />
          </label>

          {error ? (
            <p className="form-error" role="alert">
              {error}
            </p>
          ) : null}

          {file ? (
            <div className="file-chip">
              <span>
                <strong>{file.name}</strong>{" "}
                <span className="muted">· {formatBytes(file.size)}</span>
              </span>
              <button
                type="button"
                className="link-button"
                disabled={isRunning || submitting}
                onClick={() => {
                  setFile(null);
                  if (inputRef.current) inputRef.current.value = "";
                }}
              >
                Remove
              </button>
            </div>
          ) : null}

          <div className="upload-controls">
            <label className="field">
              <span className="field__label">
                Custom threshold (optional)
              </span>
              <input
                className="text-input"
                type="number"
                step="any"
                placeholder={
                  model?.default_threshold !== undefined
                    ? `Saved model threshold (${formatThreshold(model.default_threshold)})`
                    : "Use saved model threshold"
                }
                value={thresholdInput}
                onChange={(event) => setThresholdInput(event.target.value)}
                disabled={isRunning || submitting}
              />
            </label>

            <button
              type="submit"
              className="button button--primary"
              disabled={!file || submitting || isRunning}
            >
              {submitting
                ? "Uploading…"
                : isRunning
                  ? "Scoring…"
                  : "Run analysis"}
            </button>
          </div>

          <section className="panel format-panel">
            <header className="panel__head">
              <h2>Expected CSV format</h2>
            </header>
            <div className="panel__body">
              <p className="muted">
                One row per block. Column order does not matter; extra columns
                are ignored and listed in the summary.
              </p>
              <pre className="code-block">{`${header}\n${exampleRow}`}</pre>
              <p className="format-note">
                Counts only. Every required event column must be present with
                non-negative integer counts.
              </p>
            </div>
          </section>
        </form>

        <aside className="panel progress-panel">
          <header className="panel__head">
            <h2>Analysis progress</h2>
            <p className="muted">
              {analysis
                ? analysis.step
                : file
                  ? "Ready to upload."
                  : "No analysis running."}
            </p>
          </header>
          <div className="panel__body">
            <ProgressSteps steps={steps} />
            <div className="progress-footer">
              <div
                className="progress-bar"
                role="progressbar"
                aria-valuenow={progressPct}
                aria-valuemin={0}
                aria-valuemax={100}
              >
                <span
                  className="progress-bar__fill"
                  style={{ width: `${progressPct}%` }}
                />
              </div>
              <p className="muted progress-caption">
                {analysis
                  ? `${progressPct}% · ${analysis.status}`
                  : "Select a CSV file and click Run analysis."}
              </p>
              <button
                type="button"
                className="button button--ghost"
                disabled={!isRunning}
                onClick={handleCancel}
              >
                Cancel analysis
              </button>
            </div>
          </div>
        </aside>
      </div>
    </div>
  );
}
