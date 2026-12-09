import { lazy, Suspense } from 'react';
import { BrowserRouter, Navigate, Route } from 'react-router-dom';
import { ApprovalsPage } from '@/features/approvals/ApprovalsPage';
import { AuthProvider } from '@/features/auth/AuthContext';
import { AppShell } from '@/features/auth/components/AppShell';
import { AuthPage } from '@/features/auth/components/AuthPage';
import { ForgotPasswordPage } from '@/features/auth/components/ForgotPasswordPage';
import { RequireAuth } from '@/features/auth/components/RequireAuth';
import { VerifyEmailPage } from '@/features/auth/components/VerifyEmailPage';
import { ExamDetailPage } from '@/features/exams/components/ExamDetailPage';
import { ExamsListPage } from '@/features/exams/components/ExamsListPage';
import { GraphPage } from '@/features/graph/components/GraphPage';
import { NoteEditorPage } from '@/features/notes/components/NoteEditorPage';
import { NoteImportPage } from '@/features/notes/components/NoteImportPage';
import { NotesListPage } from '@/features/notes/components/NotesListPage';
import { SettingsPage } from '@/features/settings/components/SettingsPage';
import { TransitionRoutes } from '@/features/page-transition/PageTransition';
import { I18nProvider } from '@/lib/i18n';

const TutorPage = lazy(() => import('@/features/tutor/components/TutorPage').then((m) => ({ default: m.TutorPage })));
const DrivePage = lazy(() => import('@/features/drive/components/DrivePage').then((m) => ({ default: m.DrivePage })));
const FilesPage = lazy(() => import('@/features/files/components/FilesPage').then((m) => ({ default: m.FilesPage })));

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
              <Route path="/notes" element={<NotesListPage />} />
              <Route path="/notes/import" element={<NoteImportPage />} />
              <Route path="/notes/:id" element={<NoteEditorPage />} />
              <Route path="/tutor/:chatId?" element={<Suspense fallback={null}><TutorPage /></Suspense>} />
              <Route path="/exams" element={<ExamsListPage />} />
              <Route path="/exams/:id" element={<ExamDetailPage />} />
              <Route path="/files" element={<Suspense fallback={null}><FilesPage /></Suspense>} />
              <Route path="/drive" element={<Suspense fallback={null}><DrivePage /></Suspense>} />
              <Route path="/graph" element={<GraphPage />} />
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
