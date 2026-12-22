import { forwardRef, type ButtonHTMLAttributes } from 'react';
import { cva, type VariantProps } from 'class-variance-authority';
import { cn } from '@/utils/cn';

const buttonVariants = cva(
  'inline-flex items-center justify-center gap-2 whitespace-nowrap rounded-xl text-sm font-medium transition-all duration-150 active:translate-y-[0.5px] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#28685D] disabled:pointer-events-none disabled:opacity-50 cursor-pointer',
  {
    variants: {
      variant: {
        default:
          'bg-[#28685D] text-white shadow-[0_1px_2px_rgba(40,104,93,0.22)] hover:bg-[#20574F] hover:shadow-[0_4px_12px_-3px_rgba(40,104,93,0.35)]',
        analytics:
          'bg-[#2C629C] text-white shadow-[0_1px_2px_rgba(44,98,156,0.22)] hover:bg-[#224E7E] hover:shadow-[0_4px_12px_-3px_rgba(44,98,156,0.35)] focus-visible:outline-[#2C629C]',
        forecast:
          'bg-[#4F46A5] text-white shadow-[0_1px_2px_rgba(79,70,165,0.22)] hover:bg-[#40388C] hover:shadow-[0_4px_12px_-3px_rgba(79,70,165,0.35)] focus-visible:outline-[#4F46A5]',
        ai:
          'bg-[#744180] text-white shadow-[0_1px_2px_rgba(116,65,128,0.22)] hover:bg-[#5E3368] hover:shadow-[0_4px_12px_-3px_rgba(116,65,128,0.35)] focus-visible:outline-[#744180]',
        report:
          'bg-[#C25E3A] text-white shadow-[0_1px_2px_rgba(194,94,58,0.22)] hover:bg-[#A94E2E] hover:shadow-[0_4px_12px_-3px_rgba(194,94,58,0.35)] focus-visible:outline-[#C25E3A]',
        secondary:
          'bg-white text-[#26332F] border border-[#E9E5DC] shadow-card hover:bg-[#F8F5EF] hover:border-[#D8D2C5]',
        ghost: 'text-[#535D57] hover:bg-[#F4F1EA] hover:text-[#26332F]',
        sidebarGhost:
          'text-[#B4433E] bg-white/70 border border-[#E9E5DC] hover:bg-[#FDF0EF] hover:border-[#EFCBC9] hover:text-[#983632] focus-visible:outline-[#B4433E]',
        destructive:
          'bg-[#B4433E] text-white shadow-[0_1px_2px_rgba(180,67,62,0.22)] hover:bg-[#983632] focus-visible:outline-[#B4433E]',
        destructiveOutline:
          'border border-[#EFCBC9] bg-white text-[#B4433E] hover:bg-[#FDF0EF] hover:border-[#E3B2AF] hover:text-[#983632] focus-visible:outline-[#B4433E]',
        outline:
          'border border-[#D8D2C5] bg-transparent text-[#3D4A45] hover:bg-[#F4F1EA] hover:text-[#26332F]',
      },
      size: {
        default: 'h-9.5 px-4 py-2',
        sm: 'h-8.5 rounded-lg px-3 text-xs',
        lg: 'h-11 rounded-xl px-5 text-sm font-semibold',
        icon: 'h-9 w-9 p-0',
      },
    },
    defaultVariants: {
      variant: 'default',
      size: 'default',
    },
  },
);

export interface ButtonProps
  extends ButtonHTMLAttributes<HTMLButtonElement>,
    VariantProps<typeof buttonVariants> {}

const Button = forwardRef<HTMLButtonElement, ButtonProps>(
  ({ className, variant, size, type = 'button', ...props }, ref) => (
    <button
      ref={ref}
      type={type}
      className={cn(buttonVariants({ variant, size }), className)}
      {...props}
    />
  ),
);

Button.displayName = 'Button';

export { Button, buttonVariants };
