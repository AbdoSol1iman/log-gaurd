import { Link } from "react-router-dom";

import EmptyState from "../components/EmptyState";
import PageHeader from "../components/PageHeader";

export default function NotFoundPage() {
  return (
    <div>
      <PageHeader title="Page not found" />
      <EmptyState
        tone="warning"
        title="That page does not exist"
        action={
          <Link className="button button--primary" to="/">
            Back to dashboard
          </Link>
        }
      >
        Check the address or return to the dashboard.
      </EmptyState>
    </div>
  );
}
