import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { AuthProvider, useAuth } from './lib/auth';
import { Layout } from './components/Layout';
import { LoginPage } from './pages/LoginPage';
import { RegisterPage } from './pages/RegisterPage';
import { ResumeLabPage } from './portals/resume/ResumeLabPage';
import { JobBoardPage } from './portals/jobs/JobBoardPage';
import { InterviewRoomPage } from './portals/interview/InterviewRoomPage';
import { RoadmapsPage } from './portals/roadmaps/RoadmapsPage';
import { MyProgressPage } from './portals/progress/MyProgressPage';

function ProtectedApp() {
  const { user, loading } = useAuth();
  if (loading) {
    return (
      <div className="min-h-screen notebook-paper flex items-center justify-center text-sm text-[var(--ink-muted)]">
        Loading your notebook...
      </div>
    );
  }
  if (!user) {
    return <Navigate to="/login" replace />;
  }
  return (
    <Layout>
      <Routes>
        <Route path="/" element={<Navigate to="/jobs" replace />} />
        <Route path="/resume" element={<ResumeLabPage />} />
        <Route path="/jobs" element={<JobBoardPage />} />
        <Route path="/interview" element={<InterviewRoomPage />} />
        <Route path="/roadmaps" element={<RoadmapsPage />} />
        <Route path="/progress" element={<MyProgressPage />} />
        <Route path="*" element={<Navigate to="/jobs" replace />} />
      </Routes>
    </Layout>
  );
}

export default function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/login" element={<LoginPage />} />
          <Route path="/register" element={<RegisterPage />} />
          <Route path="/*" element={<ProtectedApp />} />
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  );
}
