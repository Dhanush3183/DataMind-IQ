import { useEffect, useRef, useState } from 'react';
import { RefreshCw, Server } from 'lucide-react';
import type { BackendHealthStatus, ConnectionState } from '@/types/api';
import { cn } from '@/utils/cn';
import { Button } from '@/components/ui/button';

interface StatusIndicatorProps {
  health: BackendHealthStatus;
  onRetry: () => void;
}

const STATUS_META: Record<
  ConnectionState,
  {
    label: string;
    dotClass: string;
    pillClass: string;
  }
> = {
  connected: {
    label: 'Connected',
    dotClass: 'bg-[#2A7456]',
    pillClass: 'border-[#C6E2D3] bg-[#EAF5EF] text-[#226148] hover:bg-[#DCEFE4]',
  },
  connecting: {
    label: 'Connecting',
    dotClass: 'bg-[#C48221] animate-pulse',
    pillClass: 'border-[#EDD7A8] bg-[#FCF4E3] text-[#8A5610] hover:bg-[#F7EACD]',
  },
  disconnected: {
    label: 'Disconnected',
    dotClass: 'bg-[#B4433E]',
    pillClass: 'border-[#EFCBC9] bg-[#FDF0EF] text-[#983632] hover:bg-[#F9E0DF]',
  },
};

export function StatusIndicator({ health, onRetry }: StatusIndicatorProps) {
  const [isOpen, setIsOpen] = useState(false);
  const containerRef = useRef<HTMLDivElement>(null);
  const meta = STATUS_META[health.state];

  useEffect(() => {
    if (!isOpen) return;

    const handleClickOutside = (event: MouseEvent) => {
      if (containerRef.current && !containerRef.current.contains(event.target as Node)) {
        setIsOpen(false);
      }
    };
    const handleEscape = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        setIsOpen(false);
      }
    };

    document.addEventListener('mousedown', handleClickOutside);
    document.addEventListener('keydown', handleEscape);
    return () => {
      document.removeEventListener('mousedown', handleClickOutside);
      document.removeEventListener('keydown', handleEscape);
    };
  }, [isOpen]);

  return (
    <div ref={containerRef} className="relative">
      <button
        type="button"
        onClick={() => setIsOpen((open) => !open)}
        aria-expanded={isOpen}
        aria-haspopup="dialog"
        aria-label={`Backend API status: ${meta.label}. Click for details.`}
        className={cn(
          'inline-flex h-8 items-center gap-2 rounded-full border px-3 text-xs font-medium transition-colors cursor-pointer',
          meta.pillClass,
        )}
      >
        <span className={cn('h-2 w-2 rounded-full', meta.dotClass)} aria-hidden="true" />
        <span className="hidden sm:inline">API:</span>
        <span>{meta.label}</span>
      </button>

      {isOpen && (
        <div
          role="dialog"
          aria-label="Backend connection details"
          className="shadow-elevated animate-fade-in absolute right-0 z-40 mt-2 w-72 rounded-2xl border border-[#E9E5DC] bg-white p-4 text-left sm:w-80"
        >
          <div className="flex items-start justify-between gap-3">
            <div className="flex items-center gap-2">
              <div className="flex h-8 w-8 items-center justify-center rounded-lg border border-slate-200 bg-slate-50 text-slate-600">
                <Server className="h-4 w-4" aria-hidden="true" />
              </div>
              <div>
                <p className="text-sm font-semibold text-slate-900">Backend Service</p>
                <p className="text-xs text-slate-500">Live health check</p>
              </div>
            </div>
            <span
              className={cn(
                'inline-flex items-center gap-1.5 rounded-full border px-2 py-0.5 text-[11px] font-medium',
                meta.pillClass,
              )}
            >
              <span className={cn('h-1.5 w-1.5 rounded-full', meta.dotClass)} aria-hidden="true" />
              {meta.label}
            </span>
          </div>

          <dl className="mt-4 space-y-2 border-t border-slate-100 pt-3 text-xs">
            <div className="flex items-start justify-between gap-3">
              <dt className="text-slate-500">Endpoint</dt>
              <dd className="break-all text-right font-mono text-[11px] text-slate-700">
                {health.endpointUrl}
              </dd>
            </div>
            {health.data && (
              <>
                <div className="flex items-center justify-between gap-3">
                  <dt className="text-slate-500">Service</dt>
                  <dd className="font-mono text-[11px] text-slate-700">{health.data.service}</dd>
                </div>
                <div className="flex items-center justify-between gap-3">
                  <dt className="text-slate-500">Version</dt>
                  <dd className="font-mono text-[11px] text-slate-700">v{health.data.version}</dd>
                </div>
              </>
            )}
            {health.latencyMs !== null && (
              <div className="flex items-center justify-between gap-3">
                <dt className="text-slate-500">Latency</dt>
                <dd className="font-mono text-[11px] text-slate-700">{health.latencyMs} ms</dd>
              </div>
            )}
            {health.lastCheckedAt && (
              <div className="flex items-center justify-between gap-3">
                <dt className="text-slate-500">Last checked</dt>
                <dd className="text-slate-700">{health.lastCheckedAt.toLocaleTimeString()}</dd>
              </div>
            )}
          </dl>

          {health.error && (
            <p className="mt-3 rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs leading-relaxed text-rose-700">
              {health.error}
            </p>
          )}

          <div className="mt-4 flex justify-end">
            <Button
              variant="secondary"
              size="sm"
              onClick={onRetry}
              disabled={health.state === 'connecting'}
            >
              <RefreshCw
                className={cn('h-3.5 w-3.5', health.state === 'connecting' && 'animate-spin')}
                aria-hidden="true"
              />
              Check again
            </Button>
          </div>
        </div>
      )}
    </div>
  );
}
