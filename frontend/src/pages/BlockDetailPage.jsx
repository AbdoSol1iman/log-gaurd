import { useParams } from "react-router-dom";

import EmptyState from "../components/EmptyState";
import NoteCard from "../components/NoteCard";
import PageHeader from "../components/PageHeader";

export default function BlockDetailPage() {
  const { blockId } = useParams();

  return (
    <div className="block-detail-page">
      <PageHeader
        title={blockId || "Block detail"}
        backTo="/"
        subtitle="One block, scored as a whole."
      />

      <EmptyState
        tone="muted"
        title="No block loaded"
        action={
          <a className="button button--ghost" href="/">
            Back to dashboard
          </a>
        }
      >
        Open a block from the results table once an analysis is available.
      </EmptyState>

      <div className="block-detail-note">
        <NoteCard title="How to read this">
          HDFS labels whole blocks, not single events. The score is for the block
          as a whole. Events are counted for review, not a cause.
        </NoteCard>
      </div>
    </div>
  );
}
