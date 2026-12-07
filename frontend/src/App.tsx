import React from 'react';
import { BrowserRouter, Navigate, Route, Routes, useLocation } from 'react-router-dom';
import { Loader2 } from 'lucide-react';
import { AppShell } from './components/AppShell';
import { AuthProvider, useAuth } from './contexts/AuthContext';
import { useSystemHealth } from './hooks/useSystemHealth';

// Public marketplace & customer pages
import { LandingPage } from './pages/LandingPage';
import { PublicPropertiesPage } from './pages/PublicPropertiesPage';
import { PublicPropertyDetailPage } from './pages/PublicPropertyDetailPage';
import { PostPropertyPage } from './pages/PostPropertyPage';
import { PublicAIDiscoveryPage } from './pages/PublicAIDiscoveryPage';
import { LoginPage } from './pages/LoginPage';
import { AdminLoginPage } from './pages/AdminLoginPage';
import { SignupPage } from './pages/SignupPage';

// User Portal pages
import { BuyerPortalPage } from './pages/BuyerPortalPage';

// Private Agency Admin workspace pages
import { AIWorkspacePage } from './pages/AIWorkspacePage';
import { AnalyticsPage } from './pages/AnalyticsPage';
import { AppointmentsPage } from './pages/AppointmentsPage';
import { CallSummariesPage } from './pages/CallSummariesPage';
import { CommunicationsPage } from './pages/CommunicationsPage';
import { ConversationsPage } from './pages/ConversationsPage';
import { FollowupsPage } from './pages/FollowupsPage';
import { HandoffPage } from './pages/HandoffPage';
import { IntegrationsPage } from './pages/IntegrationsPage';
import { KnowledgeBasePage } from './pages/KnowledgeBasePage';
import { LeadDetailsPage } from './pages/LeadDetailsPage';
import { LeadIntelligencePage } from './pages/LeadIntelligencePage';
import { LeadsPage } from './pages/LeadsPage';
import { OverviewPage } from './pages/OverviewPage';
import { PropertiesPage } from './pages/PropertiesPage';
import { RegisteredUsersPage } from './pages/RegisteredUsersPage';
import { SettingsPage } from './pages/SettingsPage';
import { TeamPage } from './pages/TeamPage';

const SessionLoadingScreen: React.FC = () => (
  <div className="flex min-h-screen items-center justify-center bg-canvas">
    <div className="flex items-center gap-2.5 text-sm font-medium text-slate-600">
      <Loader2 className="h-5 w-5 animate-spin text-propnexa-600" />
      <span>Verifying PropNexa session...</span>
    </div>
  </div>
);

const UserRoute: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const { isAuthenticated, initializing, user, justLoggedOut } = useAuth();
  const location = useLocation();

  if (initializing) return <SessionLoadingScreen />;
  if (!isAuthenticated) {
    if (justLoggedOut) return <Navigate to="/" replace />;
    return <Navigate to="/login" state={{ from: location.pathname }} replace />;
  }
  if (user?.role !== 'buyer') {
    return <Navigate to="/admin/overview" replace />;
  }
  return <>{children}</>;
};

const AdminRoute: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const { isAuthenticated, initializing, user, justLoggedOut } = useAuth();
  const location = useLocation();

  if (initializing) return <SessionLoadingScreen />;
  if (!isAuthenticated) {
    if (justLoggedOut) return <Navigate to="/" replace />;
    return <Navigate to="/admin/login" state={{ from: location.pathname }} replace />;
  }
  if (user?.role === 'buyer') {
    return <Navigate to="/user/overview" replace />;
  }
  return <>{children}</>;
};

const RoleDashboardRedirect: React.FC = () => {
  const { isAuthenticated, initializing, user } = useAuth();
  if (initializing) return <SessionLoadingScreen />;
  if (!isAuthenticated) return <Navigate to="/login" replace />;
  return <Navigate to={user?.role === 'buyer' ? '/user/overview' : '/admin/overview'} replace />;
};

const AppInner: React.FC = () => {
  const { isAuthenticated, user } = useAuth();
  const { health, checking, refresh } = useSystemHealth();

  const authRedirectPath = user?.role === 'buyer' ? '/user/overview' : '/admin/overview';

  const wrapAdminShell = (node: React.ReactNode) => (
    <AdminRoute>
      <AppShell
        health={health}
        checkingHealth={checking}
        onRefreshHealth={() => void refresh()}
      >
        {node}
      </AppShell>
    </AdminRoute>
  );

  return (
    <Routes>
      {/* Public Real Estate Marketplace (Always accessible without login) */}
      <Route path="/" element={<LandingPage />} />
      <Route path="/properties" element={<PublicPropertiesPage />} />
      <Route path="/buy" element={<PublicPropertiesPage presetPurpose="buy" pageHeading="Buy Properties" />} />
      <Route path="/rent" element={<PublicPropertiesPage presetPurpose="rent" pageHeading="Rent Properties" />} />
      <Route path="/commercial" element={<PublicPropertiesPage presetCategory="commercial" pageHeading="Commercial Properties" />} />
      <Route path="/plots" element={<PublicPropertiesPage presetCategory="plots_land" pageHeading="Plots & Land" />} />
      <Route path="/new-projects" element={<PublicPropertiesPage presetPossession="New Launch" pageHeading="New Projects" />} />
      <Route path="/properties/:id" element={<PublicPropertyDetailPage />} />
      <Route path="/sell" element={<PostPropertyPage />} />
      <Route path="/post-property" element={<PostPropertyPage />} />
      <Route path="/ai-discovery" element={<PublicAIDiscoveryPage />} />
      <Route path="/assistant" element={<PublicAIDiscoveryPage />} />

      {/* Separated Authentication Routes */}
      <Route
        path="/login"
        element={isAuthenticated ? <Navigate to={authRedirectPath} replace /> : <LoginPage />}
      />
      <Route
        path="/admin/login"
        element={isAuthenticated ? <Navigate to={authRedirectPath} replace /> : <AdminLoginPage />}
      />
      <Route
        path="/signup"
        element={isAuthenticated ? <Navigate to={authRedirectPath} replace /> : <SignupPage />}
      />

      {/* Smart role dashboard redirect */}
      <Route path="/dashboard" element={<RoleDashboardRedirect />} />

      {/* User Portal (/user/*) — strictly locked to role === 'buyer' */}
      <Route path="/user" element={<Navigate to="/user/overview" replace />} />
      <Route path="/user/overview" element={<UserRoute><BuyerPortalPage tab="overview" /></UserRoute>} />
      <Route path="/user/properties" element={<UserRoute><BuyerPortalPage tab="properties" /></UserRoute>} />
      <Route path="/user/saved" element={<UserRoute><BuyerPortalPage tab="saved" /></UserRoute>} />
      <Route path="/user/enquiries" element={<UserRoute><BuyerPortalPage tab="enquiries" /></UserRoute>} />
      <Route path="/user/bookings" element={<UserRoute><BuyerPortalPage tab="bookings" /></UserRoute>} />
      <Route path="/user/appointments" element={<UserRoute><BuyerPortalPage tab="bookings" /></UserRoute>} />
      <Route path="/user/searches" element={<UserRoute><BuyerPortalPage tab="searches" /></UserRoute>} />
      <Route path="/user/sell" element={<UserRoute><BuyerPortalPage tab="sell" /></UserRoute>} />
      <Route path="/user/rent" element={<UserRoute><BuyerPortalPage tab="rent" /></UserRoute>} />
      <Route path="/user/submissions" element={<UserRoute><BuyerPortalPage tab="submissions" /></UserRoute>} />
      <Route path="/user/ai-assistant" element={<UserRoute><BuyerPortalPage tab="ai-assistant" /></UserRoute>} />
      <Route path="/user/voice-agent" element={<UserRoute><BuyerPortalPage tab="voice-agent" /></UserRoute>} />
      <Route path="/user/profile" element={<UserRoute><BuyerPortalPage tab="profile" /></UserRoute>} />
      <Route path="/user/settings" element={<UserRoute><BuyerPortalPage tab="settings" /></UserRoute>} />

      {/* Legacy /buyer/* aliases cleanly forwarded to /user/* */}
      <Route path="/buyer" element={<Navigate to="/user/overview" replace />} />
      <Route path="/buyer/overview" element={<Navigate to="/user/overview" replace />} />
      <Route path="/buyer/profile" element={<Navigate to="/user/profile" replace />} />
      <Route path="/buyer/saved" element={<Navigate to="/user/saved" replace />} />
      <Route path="/buyer/enquiries" element={<Navigate to="/user/enquiries" replace />} />
      <Route path="/buyer/appointments" element={<Navigate to="/user/bookings" replace />} />
      <Route path="/buyer/searches" element={<Navigate to="/user/searches" replace />} />
      <Route path="/buyer/submissions" element={<Navigate to="/user/submissions" replace />} />
      <Route path="/buyer/ai-assistant" element={<Navigate to="/user/ai-assistant" replace />} />
      <Route path="/buyer/voice-agent" element={<Navigate to="/user/voice-agent" replace />} />
      <Route path="/buyer/settings" element={<Navigate to="/user/settings" replace />} />

      {/* Private Agency Admin Workspace (/admin/*) — strictly blocked for buyers */}
      <Route path="/admin" element={<Navigate to="/admin/overview" replace />} />
      <Route path="/admin/overview" element={wrapAdminShell(<OverviewPage />)} />
      <Route path="/admin/dashboard" element={wrapAdminShell(<OverviewPage />)} />
      <Route path="/admin/properties" element={wrapAdminShell(<PropertiesPage initialTab="inventory" />)} />
      <Route path="/admin/approvals" element={wrapAdminShell(<PropertiesPage initialTab="approvals" />)} />
      <Route path="/admin/users" element={wrapAdminShell(<RegisteredUsersPage />)} />
      <Route path="/admin/leads" element={wrapAdminShell(<LeadsPage />)} />
      <Route path="/admin/lead-intelligence" element={wrapAdminShell(<LeadIntelligencePage />)} />
      <Route path="/admin/lead-details" element={wrapAdminShell(<LeadDetailsPage />)} />
      <Route path="/admin/lead-details/:leadId" element={wrapAdminShell(<LeadDetailsPage />)} />
      <Route path="/admin/ai-workspace" element={wrapAdminShell(<AIWorkspacePage />)} />
      <Route path="/admin/ai-assistant" element={wrapAdminShell(<AIWorkspacePage initialMode="chat" />)} />
      <Route path="/admin/voice-agent" element={wrapAdminShell(<AIWorkspacePage initialMode="voice" />)} />
      <Route path="/admin/conversations" element={wrapAdminShell(<ConversationsPage />)} />
      <Route path="/admin/communications" element={wrapAdminShell(<CommunicationsPage />)} />
      <Route path="/admin/followups" element={wrapAdminShell(<FollowupsPage />)} />
      <Route path="/admin/bookings" element={wrapAdminShell(<AppointmentsPage />)} />
      <Route path="/admin/site-visits" element={wrapAdminShell(<AppointmentsPage />)} />
      <Route path="/admin/appointments" element={wrapAdminShell(<AppointmentsPage />)} />
      <Route path="/admin/handoff" element={wrapAdminShell(<HandoffPage />)} />
      <Route path="/admin/summaries" element={wrapAdminShell(<CallSummariesPage />)} />
      <Route path="/admin/knowledge-base" element={wrapAdminShell(<KnowledgeBasePage />)} />
      <Route path="/admin/analytics" element={wrapAdminShell(<AnalyticsPage />)} />
      <Route path="/admin/integrations" element={wrapAdminShell(<IntegrationsPage />)} />
      <Route path="/admin/team" element={wrapAdminShell(<TeamPage />)} />
      <Route
        path="/admin/settings"
        element={wrapAdminShell(
          <SettingsPage health={health} onRefreshHealth={() => void refresh()} />
        )}
      />

      {/* Legacy CRM bookmarks protected under AdminRoute */}
      <Route path="/leads" element={wrapAdminShell(<LeadsPage />)} />
      <Route path="/lead-intelligence" element={wrapAdminShell(<LeadIntelligencePage />)} />
      <Route path="/lead-details" element={wrapAdminShell(<LeadDetailsPage />)} />
      <Route path="/lead-details/:leadId" element={wrapAdminShell(<LeadDetailsPage />)} />
      <Route path="/ai-assistant" element={wrapAdminShell(<AIWorkspacePage initialMode="chat" />)} />
      <Route path="/voice-agent" element={wrapAdminShell(<AIWorkspacePage initialMode="voice" />)} />
      <Route path="/conversations" element={wrapAdminShell(<ConversationsPage />)} />
      <Route path="/communications" element={wrapAdminShell(<CommunicationsPage />)} />
      <Route path="/followups" element={wrapAdminShell(<FollowupsPage />)} />
      <Route path="/site-visits" element={wrapAdminShell(<AppointmentsPage />)} />
      <Route path="/appointments" element={wrapAdminShell(<AppointmentsPage />)} />
      <Route path="/handoff" element={wrapAdminShell(<HandoffPage />)} />
      <Route path="/summaries" element={wrapAdminShell(<CallSummariesPage />)} />
      <Route path="/knowledge-base" element={wrapAdminShell(<KnowledgeBasePage />)} />
      <Route path="/analytics" element={wrapAdminShell(<AnalyticsPage />)} />
      <Route path="/integrations" element={wrapAdminShell(<IntegrationsPage />)} />
      <Route path="/team" element={wrapAdminShell(<TeamPage />)} />
      <Route
        path="/settings"
        element={wrapAdminShell(
          <SettingsPage health={health} onRefreshHealth={() => void refresh()} />
        )}
      />

      {/* Catch-all redirects safely to Public Marketplace */}
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
};

export const App: React.FC = () => (
  <BrowserRouter>
    <AuthProvider>
      <AppInner />
    </AuthProvider>
  </BrowserRouter>
);

export default App;
