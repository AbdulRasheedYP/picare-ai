import { BrowserRouter, Route, Routes } from 'react-router-dom';
import Layout from './components/Layout';
import { AuthProvider } from './context/AuthContext';
import AppSettingsPage from './pages/AppSettingsPage';
import DeveloperDashboardPage from './pages/DeveloperDashboardPage';
import EcosystemDirectoryPage from './pages/EcosystemDirectoryPage';
import IncidentWorkspacePage from './pages/IncidentWorkspacePage';
import LandingPage from './pages/LandingPage';
import MyReportsPage from './pages/MyReportsPage';
import OnboardingPage from './pages/OnboardingPage';
import PrivacyPage from './pages/PrivacyPage';
import ReportingPortalPage from './pages/ReportingPortalPage';
import SettingsPage from './pages/SettingsPage';
import TrackReportPage from './pages/TrackReportPage';

export function AppRoutes() {
  return (
    <Layout>
      <Routes>
        <Route path="/" element={<LandingPage />} />
        <Route path="/directory" element={<EcosystemDirectoryPage />} />
        <Route path="/onboarding" element={<OnboardingPage />} />
        <Route path="/settings" element={<SettingsPage />} />
        <Route path="/apps/:appId/settings" element={<AppSettingsPage />} />
        <Route path="/apps/:appId/dashboard" element={<DeveloperDashboardPage />} />
        <Route path="/apps/:appId/incidents/:incidentId" element={<IncidentWorkspacePage />} />
        <Route path="/report/:reportingSlug" element={<ReportingPortalPage />} />
        <Route path="/my-reports" element={<MyReportsPage />} />
        <Route path="/track/:trackingRef" element={<TrackReportPage />} />
        <Route path="/privacy" element={<PrivacyPage />} />
      </Routes>
    </Layout>
  );
}

export default function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <AppRoutes />
      </AuthProvider>
    </BrowserRouter>
  );
}
