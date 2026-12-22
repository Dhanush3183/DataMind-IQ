import { useCallback, useEffect, useState, type ReactNode } from 'react';
import { CheckCircle2, RefreshCw, WifiOff, X } from 'lucide-react';
import { useLocation, useNavigate } from 'react-router-dom';
import { ClearSessionDialog } from '@/components/common/ClearSessionDialog';
import { AppHeader } from '@/components/layout/AppHeader';
import { AppSidebar } from '@/components/layout/AppSidebar';
import { Button } from '@/components/ui/button';
import { useBackendHealth } from '@/hooks/useBackendHealth';
import { useSession } from '@/hooks/useSession';
import { APP_INFO } from '@/utils/constants';
import { findNavItemByPath } from '@/utils/navigation';

interface MainLayoutProps {
  children: ReactNode;
}

export function MainLayout({ children }: MainLayoutProps) {
  const location = useLocation();
  const navigate = useNavigate();
  const { health, checkHealth } = useBackendHealth();
  const { session, lastClearedAt, clearSession, dismissClearNotice } = useSession();

  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [clearDialogOpen, setClearDialogOpen] = useState(false);

  const activeNav = findNavItemByPath(location.pathname);
  const pageTitle = activeNav?.pageTitle ?? 'Page Not Found';
  const breadcrumb = activeNav?.breadcrumb ?? 'Workspace';

  useEffect(() => {
    document.title = `${pageTitle} · DataMind IQ`;
  }, [pageTitle]);

  useEffect(() => {
    if (!lastClearedAt) return;
    const timer = window.setTimeout(() => dismissClearNotice(), 4500);
    return () => window.clearTimeout(timer);
  }, [lastClearedAt, dismissClearNotice]);

  const handleConfirmClearSession = useCallback(() => {
    clearSession();
    setClearDialogOpen(false);
    navigate('/');
  }, [clearSession, navigate]);

  return (
    <div className="min-h-screen bg-[#FAF9F6] text-[#26332F]">
      <AppSidebar
        mobileOpen={mobileMenuOpen}
        onCloseMobile={() => setMobileMenuOpen(false)}
        onOpenClearSession={() => setClearDialogOpen(true)}
      />

      <div className="flex min-h-screen flex-col lg:pl-64">
        <AppHeader
          breadcrumb={breadcrumb}
          pageTitle={pageTitle}
          activeDatasetName={session.datasetProfile?.dataset.filename ?? null}
          health={health}
          onRetryHealth={() => void checkHealth()}
          onOpenMobileMenu={() => setMobileMenuOpen(true)}
          onOpenClearSession={() => setClearDialogOpen(true)}
        />

        {/* Contextual banners (disconnection or session-cleared feedback) */}
        {(health.state === 'disconnected' || lastClearedAt) && (
          <div className="space-y-2.5 px-4 pt-4 sm:px-6 lg:px-8 animate-fade-in">
            {health.state === 'disconnected' && (
              <div
                role="status"
                aria-live="polite"
                className="flex flex-col gap-3 rounded-xl border border-[#EFCBC9] bg-[#FDF0EF] px-4 py-3 text-sm text-[#7E2D29] sm:flex-row sm:items-center sm:justify-between"
              >
                <div className="flex items-start gap-2.5">
                  <WifiOff className="mt-0.5 h-4 w-4 shrink-0 text-[#B4433E]" aria-hidden="true" />
                  <div className="min-w-0">
                    <p className="font-semibold">Backend API disconnected</p>
                    <p className="mt-0.5 text-xs leading-relaxed text-[#983632]">
                      {health.error ?? 'Unable to reach the FastAPI server.'}{' '}
                      <span className="font-mono text-[11px]">{health.endpointUrl}</span>
                    </p>
                  </div>
                </div>
                <Button
                  variant="destructiveOutline"
                  size="sm"
                  onClick={() => void checkHealth()}
                  className="shrink-0 self-start sm:self-center"
                >
                  <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
                  Retry
                </Button>
              </div>
            )}

            {lastClearedAt && (
              <div
                role="status"
                aria-live="polite"
                className="flex items-center justify-between gap-3 rounded-xl border border-[#C6E2D3] bg-[#EAF5EF] px-4 py-2.5 text-sm text-[#1E533E]"
              >
                <div className="flex items-center gap-2">
                  <CheckCircle2 className="h-4 w-4 shrink-0 text-[#2A7456]" aria-hidden="true" />
                  <span>Session cleared. The workspace has been reset to its empty state.</span>
                </div>
                <button
                  type="button"
                  onClick={dismissClearNotice}
                  aria-label="Dismiss notification"
                  className="rounded-md p-1 text-[#226148] transition-colors hover:bg-[#D4ECDF] cursor-pointer"
                >
                  <X className="h-4 w-4" aria-hidden="true" />
                </button>
              </div>
            )}
          </div>
        )}

        <main
          key={location.pathname}
          className="mx-auto w-full max-w-7xl flex-1 px-4 py-6 sm:px-6 sm:py-8 lg:px-8 animate-fade-in"
        >
          {children}
        </main>

        <footer className="border-t border-[#E9E5DC] bg-[#F8F5EF] px-4 py-4 sm:px-6 lg:px-8">
          <div className="mx-auto flex max-w-7xl flex-col gap-1 text-xs text-[#666F69] sm:flex-row sm:items-center sm:justify-between">
            <p>
              <span className="font-semibold text-[#26332F]">DataMind IQ</span> · Session-based
              workspace (no database, no permanent storage).
            </p>
            <p className="font-mono text-[11px] text-[#666F69]">
              {APP_INFO.phaseLabel} · v{APP_INFO.version}
            </p>
          </div>
        </footer>
      </div>

      <ClearSessionDialog
        open={clearDialogOpen}
        onCancel={() => setClearDialogOpen(false)}
        onConfirm={handleConfirmClearSession}
      />
    </div>
  );
}
