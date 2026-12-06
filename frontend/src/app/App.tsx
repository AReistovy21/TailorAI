import { BrowserRouter, Navigate, Route } from 'react-router-dom';
import { ApprovalsPage } from '@/features/approvals/ApprovalsPage';
import { AuthProvider } from '@/features/auth/AuthContext';
import { AppShell } from '@/features/auth/components/AppShell';
import { AuthPage } from '@/features/auth/components/AuthPage';
import { ForgotPasswordPage } from '@/features/auth/components/ForgotPasswordPage';
import { RequireAuth } from '@/features/auth/components/RequireAuth';
import { VerifyEmailPage } from '@/features/auth/components/VerifyEmailPage';
import { EvaluationPage } from '@/features/evaluation/components/EvaluationPage';
import { HarnessPage } from '@/features/harness/HarnessPage';
import { StudioHubPage } from '@/features/harness-studio/components/StudioHubPage';
import { StudioWorkspacePage } from '@/features/harness-studio/components/StudioWorkspacePage';
import { MachinesPage } from '@/features/machines/components/MachinesPage';
import { QuantizationPage } from '@/features/quantization/components/QuantizationPage';
import { SettingsPage } from '@/features/settings/components/SettingsPage';
import { ModelDetailPage } from '@/features/setup/components/ModelDetailPage';
import { SetupPage } from '@/features/setup/components/SetupPage';
import { TrainingPage } from '@/features/training/components/TrainingPage';
import { TransitionRoutes } from '@/features/page-transition/PageTransition';
import { I18nProvider } from '@/lib/i18n';

export function AppRoutes() {
  return (
    <I18nProvider>
      <AuthProvider>
        <TransitionRoutes>
          <Route path="/login" element={<AuthPage initialMode="login" />} />
          <Route path="/signup" element={<AuthPage initialMode="signup" />} />
          <Route path="/forgot-password" element={<ForgotPasswordPage />} />
          <Route path="/verify-email" element={<VerifyEmailPage />} />
          <Route element={<RequireAuth />}>
            <Route element={<AppShell />}>
              <Route path="/setup" element={<SetupPage />} />
              <Route path="/setup/:org/:name" element={<ModelDetailPage />} />
              <Route path="/machines" element={<MachinesPage />} />
              <Route path="/quantization" element={<QuantizationPage />} />
              <Route path="/training" element={<TrainingPage />} />
              <Route path="/layers" element={<Navigate to="/quantization?tab=layers" replace />} />
              <Route path="/evaluation" element={<EvaluationPage />} />
              <Route path="/harness" element={<HarnessPage />} />
              <Route path="/harness/studio" element={<StudioHubPage />} />
              <Route path="/harness/studio/:projectId" element={<StudioWorkspacePage />} />
              <Route
                path="/first-answer"
                element={<Navigate to="/harness?tab=prova" replace />}
              />
              <Route
                path="/verification"
                element={<Navigate to="/harness?tab=verifica" replace />}
              />
              <Route
                path="/inference-profiles"
                element={<Navigate to="/settings?section=inference-profiles" replace />}
              />
              <Route path="/approvals" element={<ApprovalsPage />} />
              <Route path="/settings" element={<SettingsPage />} />
            </Route>
          </Route>
          <Route path="*" element={<Navigate to="/setup" replace />} />
        </TransitionRoutes>
      </AuthProvider>
    </I18nProvider>
  );
}

export function App() {
  return (
    <BrowserRouter>
      <AppRoutes />
    </BrowserRouter>
  );
}
