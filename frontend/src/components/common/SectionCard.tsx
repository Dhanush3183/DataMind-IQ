import type { ReactNode } from 'react';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { cn } from '@/utils/cn';

interface SectionCardProps {
  title?: string;
  description?: string;
  headerAction?: ReactNode;
  children: ReactNode;
  className?: string;
  contentClassName?: string;
}

export function SectionCard({
  title,
  description,
  headerAction,
  children,
  className,
  contentClassName,
}: SectionCardProps) {
  const hasHeader = Boolean(title || description || headerAction);

  return (
    <Card className={className}>
      {hasHeader && (
        <CardHeader className="flex-row items-start justify-between gap-4 border-b border-[#F4F1EA] pb-4">
          <div className="min-w-0 space-y-1">
            {title && <CardTitle>{title}</CardTitle>}
            {description && <CardDescription>{description}</CardDescription>}
          </div>
          {headerAction && <div className="shrink-0">{headerAction}</div>}
        </CardHeader>
      )}
      <CardContent className={cn(hasHeader ? 'pt-5 sm:pt-5' : 'pt-5 sm:pt-6', contentClassName)}>
        {children}
      </CardContent>
    </Card>
  );
}
