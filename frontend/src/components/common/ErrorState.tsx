import { AlertCircle } from 'lucide-react';
import type { ReactNode } from 'react';
import { cn } from '@/utils/cn';

interface ErrorStateProps {
  title: string;
  description: string;
  action?: ReactNode;
  className?: string;
}

export function ErrorState({ title, description, action, className }: ErrorStateProps) {
  return (
    <div
      role="alert"
      className={cn(
        'flex flex-col items-center justify-center rounded-2xl border border-[#EFCBC9] bg-[#FDF0EF]/70 px-6 py-10 text-center',
        className,
      )}
    >
      <div className="mb-3 flex h-11 w-11 items-center justify-center rounded-full border border-[#EFCBC9] bg-white text-[#B4433E]">
        <AlertCircle className="h-5 w-5" aria-hidden="true" />
      </div>
      <h3 className="text-base font-semibold text-[#26332F]">{title}</h3>
      <p className="mt-1.5 max-w-md text-sm leading-relaxed text-[#535D57]">{description}</p>
      {action && <div className="mt-5">{action}</div>}
    </div>
  );
}
