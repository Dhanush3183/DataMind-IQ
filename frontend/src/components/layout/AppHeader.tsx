import { ChevronRight, Database, Menu, RotateCcw } from 'lucide-react';
import { StatusIndicator } from '@/components/common/StatusIndicator';
import { Button } from '@/components/ui/button';
import type { BackendHealthStatus } from '@/types/api';

interface AppHeaderProps {
  breadcrumb: string;
  pageTitle: string;
  activeDatasetName?: string | null;
  health: BackendHealthStatus;
  onRetryHealth: () => void;
  onOpenMobileMenu: () => void;
  onOpenClearSession: () => void;
}

export function AppHeader({
  breadcrumb,
  pageTitle,
  activeDatasetName,
  health,
  onRetryHealth,
  onOpenMobileMenu,
  onOpenClearSession,
}: AppHeaderProps) {
  return (
    <header className="sticky top-0 z-20 flex h-16 shrink-0 items-center justify-between gap-3 border-b border-[#E9E5DC] bg-[#FAF9F6]/90 px-4 backdrop-blur-md sm:px-6 lg:px-8">
      <div className="flex min-w-0 items-center gap-3">
        <Button
          variant="ghost"
          size="icon"
          onClick={onOpenMobileMenu}
          aria-label="Open navigation menu"
          className="shrink-0 lg:hidden"
        >
          <Menu className="h-5 w-5" aria-hidden="true" />
        </Button>

        <div className="min-w-0">
          <nav
            aria-label="Breadcrumb"
            className="hidden items-center gap-1.5 text-xs text-[#666F69] sm:flex"
          >
            <span>{breadcrumb}</span>
            <ChevronRight className="h-3 w-3 text-[#8B928C]" aria-hidden="true" />
            <span className="truncate font-semibold text-[#26332F]">{pageTitle}</span>
          </nav>
          <p className="truncate text-sm font-semibold tracking-tight text-[#26332F] sm:hidden">
            {pageTitle}
          </p>
        </div>
      </div>

      <div className="flex shrink-0 items-center gap-2 sm:gap-2.5">
        {activeDatasetName && (
          <span
            title={`Active dataset: ${activeDatasetName}`}
            className="hidden max-w-[190px] items-center gap-1.5 truncate rounded-full border border-[#E9E5DC] bg-white px-2.5 py-1 text-[11px] font-medium text-[#3D4A45] shadow-2xs md:inline-flex"
          >
            <Database className="h-3 w-3 shrink-0 text-[#28685D]" aria-hidden="true" />
            <span className="truncate">{activeDatasetName}</span>
          </span>
        )}
        <StatusIndicator health={health} onRetry={onRetryHealth} />
        <Button
          variant="destructiveOutline"
          size="sm"
          onClick={onOpenClearSession}
          className="h-8"
          aria-label="Clear Session"
        >
          <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
          <span className="hidden md:inline">Clear Session</span>
        </Button>
      </div>
    </header>
  );
}
