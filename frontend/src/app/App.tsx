import { BrowserRouter, Navigate, Route } from 'react-router-dom';
import { ApprovalsPage } from '@/features/approvals/ApprovalsPage';
import { AuthProvider } from '@/features/auth/AuthContext';
import { AppShell } from '@/features/auth/components/AppShell';
import { AuthPage } from '@/features/auth/components/AuthPage';
import { ForgotPasswordPage } from '@/features/auth/components/ForgotPasswordPage';
import { RequireAuth } from '@/features/auth/components/RequireAuth';
import { VerifyEmailPage } from '@/features/auth/components/VerifyEmailPage';
import { SettingsPage } from '@/features/settings/components/SettingsPage';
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
              <Route path="/approvals" element={<ApprovalsPage />} />
              <Route path="/settings" element={<SettingsPage />} />
            </Route>
          </Route>
          <Route path="*" element={<Navigate to="/settings" replace />} />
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
