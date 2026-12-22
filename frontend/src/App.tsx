import { Component, lazy, Suspense, type ErrorInfo, type ReactNode } from 'react';
import { BrowserRouter, Route, Routes } from 'react-router-dom';
import { ErrorState } from '@/components/common/ErrorState';
import { LoadingIndicator } from '@/components/common/LoadingIndicator';
import { MainLayout } from '@/components/layout/MainLayout';
import { Button } from '@/components/ui/button';
import { SessionProvider } from '@/context/SessionContext';

const OverviewPage = lazy(() => import('@/pages/Overview/OverviewPage'));
const AnalysisPage = lazy(() => import('@/pages/Analysis/AnalysisPage'));
const ForecastingPage = lazy(() => import('@/pages/Forecasting/ForecastingPage'));
const CopilotPage = lazy(() => import('@/pages/Copilot/CopilotPage'));
const ReportsPage = lazy(() => import('@/pages/Reports/ReportsPage'));
const NotFoundPage = lazy(() => import('@/pages/NotFoundPage'));

interface ErrorBoundaryState {
  hasError: boolean;
}

class AppErrorBoundary extends Component<{ children: ReactNode }, ErrorBoundaryState> {
  state: ErrorBoundaryState = { hasError: false };

  static getDerivedStateFromError(): ErrorBoundaryState {
    return { hasError: true };
  }

  componentDidCatch(_error: Error, _info: ErrorInfo) {
    // Avoid logging session data or sensitive payloads.
  }

  render() {
    if (this.state.hasError) {
      return (
        <div className="flex min-h-screen items-center justify-center bg-slate-50 p-6">
          <div className="w-full max-w-lg">
            <ErrorState
              title="Something went wrong"
              description="The application encountered an unexpected interface error. Reload the page to start a fresh in-memory session."
              action={
                <Button onClick={() => window.location.reload()}>Reload workspace</Button>
              }
            />
          </div>
        </div>
      );
    }

    return this.props.children;
  }
}

export function App() {
  return (
    <AppErrorBoundary>
      <SessionProvider>
        <BrowserRouter>
          <MainLayout>
            <Suspense fallback={<LoadingIndicator label="Loading view..." />}>
              <Routes>
                <Route path="/" element={<OverviewPage />} />
                <Route path="/analysis" element={<AnalysisPage />} />
                <Route path="/forecasting" element={<ForecastingPage />} />
                <Route path="/copilot" element={<CopilotPage />} />
                <Route path="/reports" element={<ReportsPage />} />
                <Route path="*" element={<NotFoundPage />} />
              </Routes>
            </Suspense>
          </MainLayout>
        </BrowserRouter>
      </SessionProvider>
    </AppErrorBoundary>
  );
}

export default App;
