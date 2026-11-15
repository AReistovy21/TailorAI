import { BrowserRouter, Navigate, Route, Routes, useSearchParams } from 'react-router-dom';
import { SuiteProvider } from '@/app/SuiteProvider';
import { ApiKeysPage } from '@/features/api-keys/components/ApiKeysPage';
import { AuthProvider } from '@/features/auth/AuthContext';
import { LoginPage } from '@/features/auth/components/LoginPage';
import { RequireAuth } from '@/features/auth/components/RequireAuth';
import { SuiteShell } from '@/features/auth/components/SuiteShell';
import { FitAuthProvider } from '@/features/fit-auth/FitAuthContext';
import { FitAuthPage } from '@/features/fit-auth/components/FitAuthPage';
import { FitDashboardPage } from '@/features/fit-auth/components/FitDashboardPage';
import { RequireFitAuth } from '@/features/fit-auth/components/RequireFitAuth';
import { GroupsPage } from '@/features/groups/components/GroupsPage';
import { AcceptInvitePage } from '@/features/invitations/components/AcceptInvitePage';
import { JobProgressTracker } from '@/features/jobs/components/JobProgressTracker';
import { PrivacyPage } from '@/features/privacy/components/PrivacyPage';
import { SecurityPage } from '@/features/security/components/SecurityPage';
import { UsersPage } from '@/features/users/components/UsersPage';

function JobDashboardPage() {
  const [searchParams] = useSearchParams();
  const rawJobId = searchParams.get('jobId');
  const jobId = rawJobId && rawJobId.trim().length > 0 ? rawJobId.trim() : null;

  return (
    <SuiteShell>
      <main className="mx-auto max-w-2xl space-y-6 px-4 py-8 sm:px-6 lg:px-8">
        <header>
          <h1 className="text-balance text-2xl font-semibold tracking-tight text-[#F8FAFC]">
            Stato esecuzione job
          </h1>
          <p className="mt-1 text-sm text-[#94A3B8]">
            Monitoraggio in tempo reale tramite stream Suite.
          </p>
        </header>
        <JobProgressTracker jobId={jobId} />
      </main>
    </SuiteShell>
  );
}

function SuiteSectionRoutes() {
  return (
    <SuiteProvider>
      <AuthProvider>
        <Routes>
          <Route path="/login" element={<LoginPage />} />
          <Route path="/invite" element={<AcceptInvitePage />} />
          <Route element={<RequireAuth />}>
            <Route path="/" element={<JobDashboardPage />} />
            <Route path="/api-keys" element={<ApiKeysPage />} />
            <Route path="/privacy" element={<PrivacyPage />} />
            <Route path="/security" element={<SecurityPage />} />
          </Route>
          <Route element={<RequireAuth requiredPermission="users:manage" />}>
            <Route path="/users" element={<UsersPage />} />
          </Route>
          <Route element={<RequireAuth requiredPermission="groups:manage" />}>
            <Route path="/groups" element={<GroupsPage />} />
          </Route>
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </AuthProvider>
    </SuiteProvider>
  );
}

function FitSectionRoutes() {
  return (
    <FitAuthProvider>
      <Routes>
        <Route path="login" element={<FitAuthPage initialMode="login" />} />
        <Route path="signup" element={<FitAuthPage initialMode="signup" />} />
        <Route element={<RequireFitAuth />}>
          <Route index element={<FitDashboardPage />} />
        </Route>
        <Route path="*" element={<Navigate to="/fit" replace />} />
      </Routes>
    </FitAuthProvider>
  );
}

export function SuiteRoutes() {
  return (
    <Routes>
      <Route path="/fit/*" element={<FitSectionRoutes />} />
      <Route path="/*" element={<SuiteSectionRoutes />} />
    </Routes>
  );
}

export function App() {
  return (
    <BrowserRouter>
      <SuiteRoutes />
    </BrowserRouter>
  );
}
