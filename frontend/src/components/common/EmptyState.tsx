import type { LucideIcon } from 'lucide-react';
import type { ReactNode } from 'react';
import { Badge } from '@/components/ui/badge';
import { cn } from '@/utils/cn';

interface EmptyStateProps {
  icon: LucideIcon;
  title: string;
  description: string;
  badgeLabel?: string;
  meta?: ReactNode;
  action?: ReactNode;
  className?: string;
}

export function EmptyState({
  icon: Icon,
  title,
  description,
  badgeLabel,
  meta,
  action,
  className,
}: EmptyStateProps) {
  return (
    <div
      className={cn(
        'flex flex-col items-center justify-center rounded-2xl border border-dashed border-[#D8D2C5] bg-white px-6 py-12 text-center shadow-card sm:px-10 sm:py-16',
        className,
      )}
    >
      <div className="mb-4 flex h-13 w-13 items-center justify-center rounded-2xl border border-[#E9E5DC] bg-[#F8F5EF] text-[#535D57]">
        <Icon className="h-6 w-6" aria-hidden="true" />
      </div>

      {badgeLabel && (
        <Badge variant="default" className="mb-3">
          {badgeLabel}
        </Badge>
      )}

      <h3 className="text-base font-semibold tracking-tight text-[#26332F] sm:text-lg">
        {title}
      </h3>
      <p className="mt-2 max-w-lg text-sm leading-relaxed text-[#535D57]">{description}</p>

      {meta && <div className="mt-5 flex flex-wrap items-center justify-center gap-2">{meta}</div>}
      {action && <div className="mt-6">{action}</div>}
    </div>
  );
}
