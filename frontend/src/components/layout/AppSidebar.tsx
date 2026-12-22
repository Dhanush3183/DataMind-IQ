import {
  BarChart3,
  FileText,
  LayoutDashboard,
  RotateCcw,
  ShieldCheck,
  Sparkles,
  TrendingUp,
  X,
  type LucideIcon,
} from 'lucide-react';
import { NavLink } from 'react-router-dom';
import { BrandLogo } from '@/components/common/BrandLogo';
import { Button } from '@/components/ui/button';
import type { NavItemConfig } from '@/types/navigation';
import { cn } from '@/utils/cn';
import { APP_INFO } from '@/utils/constants';
import { NAVIGATION_ITEMS } from '@/utils/navigation';

const NAV_ICONS: Record<NavItemConfig['id'], LucideIcon> = {
  overview: LayoutDashboard,
  analysis: BarChart3,
  forecasting: TrendingUp,
  copilot: Sparkles,
  reports: FileText,
};

const NAV_ACCENTS: Record<
  NavItemConfig['id'],
  { bar: string; activeBg: string; activeText: string; activeIcon: string; border: string }
> = {
  overview: {
    bar: 'bg-[#28685D]',
    activeBg: 'bg-white',
    activeText: 'text-[#20574F]',
    activeIcon: 'text-[#28685D]',
    border: 'border-[#C4DDD5]',
  },
  analysis: {
    bar: 'bg-[#2C629C]',
    activeBg: 'bg-white',
    activeText: 'text-[#224E7E]',
    activeIcon: 'text-[#2C629C]',
    border: 'border-[#C8DCF0]',
  },
  forecasting: {
    bar: 'bg-[#4F46A5]',
    activeBg: 'bg-white',
    activeText: 'text-[#40388C]',
    activeIcon: 'text-[#4F46A5]',
    border: 'border-[#D5D2F2]',
  },
  copilot: {
    bar: 'bg-[#744180]',
    activeBg: 'bg-white',
    activeText: 'text-[#5E3368]',
    activeIcon: 'text-[#744180]',
    border: 'border-[#E3D0E8]',
  },
  reports: {
    bar: 'bg-[#C25E3A]',
    activeBg: 'bg-white',
    activeText: 'text-[#A94E2E]',
    activeIcon: 'text-[#C25E3A]',
    border: 'border-[#F0D0C1]',
  },
};

interface AppSidebarProps {
  mobileOpen: boolean;
  onCloseMobile: () => void;
  onOpenClearSession: () => void;
}

export function AppSidebar({
  mobileOpen,
  onCloseMobile,
  onOpenClearSession,
}: AppSidebarProps) {
  const sidebarContent = (
    <div className="flex h-full flex-col bg-[#F4F1EA] text-[#26332F]">
      {/* Brand header */}
      <div className="flex h-16 shrink-0 items-center justify-between border-b border-[#E9E5DC] px-5">
        <BrandLogo tone="light" />
        <button
          type="button"
          onClick={onCloseMobile}
          aria-label="Close navigation menu"
          className="rounded-lg p-1.5 text-[#666F69] transition-colors hover:bg-[#E9E5DC]/70 hover:text-[#26332F] lg:hidden cursor-pointer"
        >
          <X className="h-5 w-5" aria-hidden="true" />
        </button>
      </div>

      {/* Primary navigation */}
      <nav aria-label="Primary navigation" className="flex-1 overflow-y-auto px-3 py-5">
        <p className="mb-2.5 px-3 text-[10.5px] font-semibold tracking-[0.1em] text-[#666F69] uppercase">
          Workspace
        </p>
        <ul className="space-y-1">
          {NAVIGATION_ITEMS.map((item) => {
            const Icon = NAV_ICONS[item.id];
            const accent = NAV_ACCENTS[item.id];
            return (
              <li key={item.id}>
                <NavLink
                  to={item.path}
                  end={item.path === '/'}
                  onClick={onCloseMobile}
                  className={({ isActive }) =>
                    cn(
                      'group relative flex items-center gap-3 rounded-xl border px-3 py-2.5 text-sm font-medium transition-all duration-150',
                      isActive
                        ? cn(accent.activeBg, accent.activeText, accent.border, 'shadow-card font-semibold')
                        : 'border-transparent text-[#535D57] hover:bg-[#EAE5DA]/80 hover:text-[#26332F]',
                    )
                  }
                >
                  {({ isActive }) => (
                    <>
                      {isActive && (
                        <span
                          className={cn(
                            'absolute top-2 bottom-2 left-0 w-[3px] rounded-r-full',
                            accent.bar,
                          )}
                          aria-hidden="true"
                        />
                      )}
                      <Icon
                        className={cn(
                          'h-[17px] w-[17px] shrink-0 transition-colors duration-150',
                          isActive
                            ? accent.activeIcon
                            : 'text-[#727B74] group-hover:text-[#26332F]',
                        )}
                        aria-hidden="true"
                      />
                      <span className="truncate">{item.label}</span>
                    </>
                  )}
                </NavLink>
              </li>
            );
          })}
        </ul>
      </nav>

      {/* Footer metadata & session control */}
      <div className="shrink-0 space-y-3 border-t border-[#E9E5DC] p-4">
        <div className="rounded-xl border border-[#E9E5DC] bg-[#FAF9F6] p-3">
          <div className="flex items-center gap-2 text-xs font-semibold text-[#26332F]">
            <ShieldCheck className="h-3.5 w-3.5 shrink-0 text-[#28685D]" aria-hidden="true" />
            <span>Temporary session</span>
          </div>
          <p className="mt-1 text-[11px] leading-relaxed text-[#535D57]">
            No database or permanent file storage. Workspace state stays in browser memory.
          </p>
        </div>

        <Button
          variant="sidebarGhost"
          size="sm"
          onClick={() => {
            onCloseMobile();
            onOpenClearSession();
          }}
          className="w-full justify-start"
        >
          <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
          Clear Session
        </Button>

        <div className="flex items-center justify-between px-1 pt-0.5 text-[11px] text-[#666F69]">
          <span className="font-semibold text-[#3D4A45]">{APP_INFO.name}</span>
          <span className="font-mono text-[10.5px]">v{APP_INFO.version}</span>
        </div>
      </div>
    </div>
  );

  return (
    <>
      {/* Desktop persistent sidebar */}
      <aside className="hidden lg:fixed lg:inset-y-0 lg:left-0 lg:z-30 lg:block lg:w-64 lg:border-r lg:border-[#E9E5DC]">
        {sidebarContent}
      </aside>

      {/* Mobile / tablet slide-over drawer */}
      {mobileOpen && (
        <div
          className="fixed inset-0 z-50 animate-fade-in lg:hidden"
          role="dialog"
          aria-modal="true"
          aria-label="Navigation menu"
        >
          <div
            className="fixed inset-0 bg-[#18221F]/35 backdrop-blur-[2px]"
            onClick={onCloseMobile}
            aria-hidden="true"
          />
          <aside className="relative z-10 h-full w-64 max-w-[82vw] border-r border-[#E9E5DC] shadow-elevated">
            {sidebarContent}
          </aside>
        </div>
      )}
    </>
  );
}
