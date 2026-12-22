import type { HTMLAttributes } from 'react';
import { cva, type VariantProps } from 'class-variance-authority';
import { cn } from '@/utils/cn';

const badgeVariants = cva(
  'inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-medium whitespace-nowrap transition-colors',
  {
    variants: {
      variant: {
        default: 'border-[#E9E5DC] bg-[#F4F1EA] text-[#535D57]',
        brand: 'border-[#C4DDD5] bg-[#E8F3EF] text-[#20574F]',
        analytics: 'border-[#C8DCF0] bg-[#EDF4FB] text-[#224E7E]',
        forecast: 'border-[#D5D2F2] bg-[#F1F0FB] text-[#40388C]',
        ai: 'border-[#E3D0E8] bg-[#F7F0F9] text-[#5E3368]',
        report: 'border-[#F0D0C1] bg-[#FDF2EC] text-[#A94E2E]',
        success: 'border-[#C6E2D3] bg-[#EAF5EF] text-[#226148]',
        warning: 'border-[#EDD7A8] bg-[#FCF4E3] text-[#8A5610]',
        danger: 'border-[#EFCBC9] bg-[#FDF0EF] text-[#983632]',
        dark: 'border-[#2E3B36] bg-[#26332F] text-[#FAF9F6]',
      },
    },
    defaultVariants: {
      variant: 'default',
    },
  },
);

export interface BadgeProps
  extends HTMLAttributes<HTMLSpanElement>,
    VariantProps<typeof badgeVariants> {}

export function Badge({ className, variant, ...props }: BadgeProps) {
  return <span className={cn(badgeVariants({ variant }), className)} {...props} />;
}
