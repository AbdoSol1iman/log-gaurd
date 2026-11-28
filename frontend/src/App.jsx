import { Route, Routes } from "react-router-dom";

import AppShell from "./components/AppShell";
import { ModelProvider } from "./model-context";
import BlockDetailPage from "./pages/BlockDetailPage";
import DashboardPage from "./pages/DashboardPage";
import HistoryPage from "./pages/HistoryPage";
import NotFoundPage from "./pages/NotFoundPage";
import UploadPage from "./pages/UploadPage";

export default function App() {
  return (
    <ModelProvider>
      <AppShell>
        <Routes>
          <Route path="/" element={<DashboardPage />} />
          <Route
            path="/analyses/:analysisId/blocks/:blockId"
            element={<BlockDetailPage />}
          />
          <Route path="/blocks/:blockId" element={<BlockDetailPage />} />
          <Route path="/upload" element={<UploadPage />} />
          <Route path="/history" element={<HistoryPage />} />
          <Route path="*" element={<NotFoundPage />} />
        </Routes>
      </AppShell>
    </ModelProvider>
  );
}
