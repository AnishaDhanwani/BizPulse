import React from 'react';
import { Navigate, Route, Routes } from 'react-router-dom';
import ProtectedRoute from './components/ProtectedRoute.jsx';
import WorkspaceGate from './components/WorkspaceGate.jsx';
import DashboardPage from './pages/DashboardPage.jsx';
import DatasetLibraryPage from './pages/DatasetLibraryPage.jsx';
import AnalysisHistoryPage from './pages/AnalysisHistoryPage.jsx';
import OnboardingPage from './pages/OnboardingPage.jsx';
import WorkspaceSettingsPage from './pages/WorkspaceSettingsPage.jsx';
import LoginPage from './pages/LoginPage.jsx';
import RegisterPage from './pages/RegisterPage.jsx';
import ForgotPasswordPage from './pages/ForgotPasswordPage.jsx';
import ResetPasswordPage from './pages/ResetPasswordPage.jsx';

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route path="/register" element={<RegisterPage />} />
      <Route path="/forgot-password" element={<ForgotPasswordPage />} />
      <Route path="/reset-password" element={<ResetPasswordPage />} />
      <Route
        path="/onboarding"
        element={
          <ProtectedRoute>
            <OnboardingPage />
          </ProtectedRoute>
        }
      />
      <Route
        path="/settings/workspace"
        element={
          <ProtectedRoute>
            <WorkspaceGate>
              <WorkspaceSettingsPage />
            </WorkspaceGate>
          </ProtectedRoute>
        }
      />
      <Route
        path="/datasets"
        element={
          <ProtectedRoute>
            <WorkspaceGate>
              <DatasetLibraryPage />
            </WorkspaceGate>
          </ProtectedRoute>
        }
      />
      <Route
        path="/history"
        element={
          <ProtectedRoute>
            <WorkspaceGate>
              <AnalysisHistoryPage />
            </WorkspaceGate>
          </ProtectedRoute>
        }
      />
      <Route
        path="/"
        element={
          <ProtectedRoute>
            <WorkspaceGate>
              <DashboardPage />
            </WorkspaceGate>
          </ProtectedRoute>
        }
      />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
