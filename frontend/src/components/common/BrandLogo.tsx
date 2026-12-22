import { APP_INFO } from '@/utils/constants';
import { cn } from '@/utils/cn';

interface BrandLogoProps {
  compact?: boolean;
  tone?: 'dark' | 'light';
  className?: string;
}

export function BrandLogo({ compact = false, tone = 'light', className }: BrandLogoProps) {
  const isDark = tone === 'dark';

  return (
    <div className={cn('flex items-center gap-3', className)}>
      <div
        className={cn(
          'flex h-9 w-9 shrink-0 items-center justify-center rounded-xl border shadow-[0_2px_8px_-2px_rgba(40,104,93,0.35)]',
          isDark
            ? 'border-[#3D8275] bg-[#28685D]'
            : 'border-[#20574F]/20 bg-[#28685D]',
        )}
        aria-hidden="true"
      >
        <svg viewBox="0 0 32 32" className="h-5.5 w-5.5" fill="none">
          <rect x="5" y="17" width="4.5" height="9" rx="1.25" fill="#9ED4C6" />
          <rect x="13.75" y="11" width="4.5" height="15" rx="1.25" fill="#CDEBE2" />
          <rect x="22.5" y="6" width="4.5" height="20" rx="1.25" fill="#FFFFFF" />
          <circle cx="7.25" cy="10.5" r="2.2" fill="#E8F3EF" />
        </svg>
      </div>

      {!compact && (
        <div className="min-w-0 leading-tight">
          <div className="flex items-center gap-1.5">
            <span
              className={cn(
                'truncate text-[15px] font-bold tracking-tight',
                isDark ? 'text-white' : 'text-[#26332F]',
              )}
            >
              DataMind
            </span>
            <span
              className={cn(
                'rounded-md px-1.5 py-0.5 text-[10px] font-bold tracking-wider',
                isDark
                  ? 'bg-white/15 text-[#CDEBE2]'
                  : 'border border-[#C4DDD5] bg-[#E8F3EF] text-[#20574F]',
              )}
            >
              IQ
            </span>
          </div>
          <p
            className={cn(
              'truncate text-[11px] font-medium',
              isDark ? 'text-[#B5C8C2]' : 'text-[#666F69]',
            )}
          >
            {APP_INFO.shortTagline}
          </p>
        </div>
      )}
    </div>
  );
}
