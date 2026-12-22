import { ArrowUpRight, CheckCircle2, type LucideIcon } from 'lucide-react';
import { Link } from 'react-router-dom';
import { Badge } from '@/components/ui/badge';
import { Card } from '@/components/ui/card';
import { cn } from '@/utils/cn';

export type FeatureAccent = 'analytics' | 'forecast' | 'copilot' | 'report' | 'brand';

const ACCENT_STYLES: Record<
  FeatureAccent,
  {
    iconBox: string;
    dot: string;
    hoverBorder: string;
    linkText: string;
  }
> = {
  brand: {
    iconBox: 'border-[#C4DDD5] bg-[#E8F3EF] text-[#28685D]',
    dot: 'bg-[#28685D]',
    hoverBorder: 'hover:border-[#A9CDC1]',
    linkText: 'text-[#28685D]',
  },
  analytics: {
    iconBox: 'border-[#C8DCF0] bg-[#EDF4FB] text-[#2C629C]',
    dot: 'bg-[#2C629C]',
    hoverBorder: 'hover:border-[#A6C7E8]',
    linkText: 'text-[#2C629C]',
  },
  forecast: {
    iconBox: 'border-[#D5D2F2] bg-[#F1F0FB] text-[#4F46A5]',
    dot: 'bg-[#4F46A5]',
    hoverBorder: 'hover:border-[#B9B4E9]',
    linkText: 'text-[#4F46A5]',
  },
  copilot: {
    iconBox: 'border-[#E3D0E8] bg-[#F7F0F9] text-[#744180]',
    dot: 'bg-[#744180]',
    hoverBorder: 'hover:border-[#CCAED4]',
    linkText: 'text-[#744180]',
  },
  report: {
    iconBox: 'border-[#F0D0C1] bg-[#FDF2EC] text-[#C25E3A]',
    dot: 'bg-[#C25E3A]',
    hoverBorder: 'hover:border-[#E4B49E]',
    linkText: 'text-[#C25E3A]',
  },
};

interface FeatureCardProps {
  icon: LucideIcon;
  title: string;
  description: string;
  capabilities: string[];
  statusLabel?: string;
  accent?: FeatureAccent;
  to?: string;
  className?: string;
}

export function FeatureCard({
  icon: Icon,
  title,
  description,
  capabilities,
  statusLabel = 'Active',
  accent = 'brand',
  to,
  className,
}: FeatureCardProps) {
  const styles = ACCENT_STYLES[accent];

  const cardBody = (
    <Card
      className={cn(
        'card-interactive flex h-full flex-col p-5 sm:p-6',
        styles.hoverBorder,
        className,
      )}
    >
      <div className="flex items-start justify-between gap-3">
        <div
          className={cn(
            'flex h-11 w-11 shrink-0 items-center justify-center rounded-xl border',
            styles.iconBox,
          )}
        >
          <Icon className="h-5 w-5" aria-hidden="true" />
        </div>
        <Badge variant="success" className="text-[11px]">
          <CheckCircle2 className="h-3 w-3" aria-hidden="true" />
          <span>{statusLabel}</span>
        </Badge>
      </div>

      <div className="mt-4 flex items-center justify-between gap-2">
        <h3 className="text-base font-semibold tracking-tight text-[#26332F]">{title}</h3>
        {to && (
          <ArrowUpRight
            className={cn(
              'h-4 w-4 shrink-0 opacity-60 transition-transform duration-150 group-hover:translate-x-0.5 group-hover:-translate-y-0.5 group-hover:opacity-100',
              styles.linkText,
            )}
            aria-hidden="true"
          />
        )}
      </div>
      <p className="mt-1.5 text-sm leading-relaxed text-[#535D57]">{description}</p>

      <ul className="mt-4 space-y-1.5 border-t border-[#F4F1EA] pt-4 text-xs text-[#535D57]">
        {capabilities.map((item) => (
          <li key={item} className="flex items-start gap-2.5">
            <span
              className={cn('mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full opacity-75', styles.dot)}
              aria-hidden="true"
            />
            <span>{item}</span>
          </li>
        ))}
      </ul>
    </Card>
  );

  if (to) {
    return (
      <Link to={to} className="group block h-full rounded-2xl focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#28685D]">
        {cardBody}
      </Link>
    );
  }

  return cardBody;
}
