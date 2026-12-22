import { Loader2 } from 'lucide-react';
import { cn } from '@/utils/cn';

interface LoadingIndicatorProps {
  label?: string;
  className?: string;
}

export function LoadingIndicator({
  label = 'Loading workspace...',
  className,
}: LoadingIndicatorProps) {
  return (
    <div
      role="status"
      aria-live="polite"
      className={cn(
        'flex items-center justify-center gap-2.5 rounded-2xl border border-[#E9E5DC] bg-white/80 py-12 text-sm text-[#535D57]',
        className,
      )}
    >
      <Loader2 className="h-4 w-4 animate-spin text-[#28685D]" aria-hidden="true" />
      <span>{label}</span>
    </div>
  );
}
