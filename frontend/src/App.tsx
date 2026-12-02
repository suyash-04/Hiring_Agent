import { Navigate, Route, Routes } from 'react-router-dom';
import { getAuthToken } from './lib/api';
import LoginPage from './pages/LoginPage';
import DashboardPage from './pages/DashboardPage';
import JobWorkspacePage from './pages/JobWorkspacePage';
import PublicApplyPage from './pages/PublicApplyPage';
import PublicSchedulePage from './pages/PublicSchedulePage';

function ProtectedRoute({ children }: { children: React.ReactNode }) {
  if (!getAuthToken()) {
    return <Navigate to="/login" replace />;
  }
  return <>{children}</>;
}

export default function App() {
  return (
    <Routes>
      {/* Public Candidate Portal */}
      <Route path="/apply/:slug" element={<PublicApplyPage />} />
      <Route path="/schedule/:token" element={<PublicSchedulePage />} />

      {/* Recruiter Auth */}
      <Route path="/login" element={<LoginPage />} />

      {/* Recruiter Workbench */}
      <Route
        path="/"
        element={
          <ProtectedRoute>
            <DashboardPage />
          </ProtectedRoute>
        }
      />
      <Route
        path="/jobs/:jobId"
        element={
          <ProtectedRoute>
            <JobWorkspacePage />
          </ProtectedRoute>
        }
      />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
