import { useRef, useState } from "react";

import PageHeader from "../components/PageHeader";
import { useModel } from "../model-context";

const MAX_BYTES = 50 * 1024 * 1024;
const ACCEPTED = [".csv", ".json", ".jsonl"];

function formatBytes(bytes) {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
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
  const { model } = useModel();
  const inputRef = useRef(null);
  const [file, setFile] = useState(null);
  const [dragging, setDragging] = useState(false);
  const [error, setError] = useState("");

  const events = model?.feature_columns ?? [];
  const blockIdColumn = model?.block_id_column ?? "BlockId";
  const previewEvents = events.slice(0, 4);
  const header = [
    blockIdColumn,
    ...previewEvents,
    events.length > previewEvents.length ? "..." : null,
  ]
    .filter(Boolean)
    .join(", ");
  const exampleRow = [
    "blk_-1608999687919862906",
    ...previewEvents.map((_, index) => (index === 0 ? "3" : index === 1 ? "1" : "0")),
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

    const lowerName = nextFile.name.toLowerCase();
    if (!ACCEPTED.some((extension) => lowerName.endsWith(extension))) {
      rejectFile("Choose a CSV or JSON file.");
      return;
    }
    if (nextFile.size > MAX_BYTES) {
      rejectFile(
        `The file is ${formatBytes(nextFile.size)}; the placeholder limit is 50 MB.`,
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

  const steps = [
    { label: "File checked", status: "Waiting", state: "waiting" },
    { label: "Blocks grouped", status: "Waiting", state: "waiting" },
    { label: "Scoring blocks", status: "Waiting", state: "waiting" },
    { label: "Results ready", status: "Waiting", state: "waiting" },
  ];

  return (
    <div className="upload-page">
      <PageHeader
        title="Analyse a dataset"
        subtitle="Upload event data that is already grouped by block. Raw log files need parsing first."
      />

      <div className="upload-grid">
        <div className="upload-main">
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
              +
            </span>
            <span className="dropzone__title">Drop a file here</span>
            <span className="dropzone__subtitle">
              or choose from your computer
            </span>
            <span className="button button--primary dropzone__button">
              Choose file
            </span>
            <span className="dropzone__limit">
              CSV or JSON, up to 50 MB (placeholder limit)
            </span>
            <input
              ref={inputRef}
              id="dataset-file"
              className="visually-hidden"
              type="file"
              accept={ACCEPTED.join(",")}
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
                onClick={() => {
                  setFile(null);
                  if (inputRef.current) inputRef.current.value = "";
                }}
              >
                Remove
              </button>
            </div>
          ) : null}

          <section className="panel format-panel">
            <header className="panel__head">
              <h2>Expected format</h2>
            </header>
            <div className="panel__body">
              <p className="muted">
                One row per block. Columns are block ID and the event types seen
                in it.
              </p>
              <pre className="code-block">{`${header}\n${exampleRow}\nblk_7503483334202473044, 3, 0, 4, 0, ...`}</pre>
              <p className="format-note">
                Counts only in this phase. Ordered event sequences are added
                after the checkpoint.
              </p>
            </div>
          </section>
        </div>

        <aside className="panel progress-panel">
          <header className="panel__head">
            <h2>Analysis progress</h2>
            <p className="muted">
              {file ? "Selected file, not uploaded yet." : "No analysis running."}
            </p>
          </header>
          <div className="panel__body">
            <ProgressSteps steps={steps} />
            <div className="progress-footer">
              <div className="progress-bar" aria-hidden="true">
                <span className="progress-bar__fill" style={{ width: "0%" }} />
              </div>
              <p className="muted progress-caption">
                Upload scoring is connected in the next build step.
              </p>
              <button type="button" className="button button--ghost" disabled>
                Cancel analysis
              </button>
            </div>
          </div>
        </aside>
      </div>
    </div>
  );
}
