import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { AuthProvider } from '@/features/auth/AuthContext';
import { AppShell } from '@/features/auth/components/AppShell';
import { AuthPage } from '@/features/auth/components/AuthPage';
import { RequireAuth } from '@/features/auth/components/RequireAuth';
import { FirstAnswerPage } from '@/features/chat/components/FirstAnswerPage';
import { MachinesPage } from '@/features/machines/components/MachinesPage';
import { SetupPage } from '@/features/setup/components/SetupPage';

export function AppRoutes() {
  return (
    <AuthProvider>
      <Routes>
        <Route path="/login" element={<AuthPage initialMode="login" />} />
        <Route path="/signup" element={<AuthPage initialMode="signup" />} />
        <Route element={<RequireAuth />}>
          <Route element={<AppShell />}>
            <Route path="/setup" element={<SetupPage />} />
            <Route path="/machines" element={<MachinesPage />} />
            <Route path="/first-answer" element={<FirstAnswerPage />} />
          </Route>
        </Route>
        <Route path="*" element={<Navigate to="/setup" replace />} />
      </Routes>
    </AuthProvider>
  );
}

export function App() {
  return (
    <BrowserRouter>
      <AppRoutes />
    </BrowserRouter>
  );
}
