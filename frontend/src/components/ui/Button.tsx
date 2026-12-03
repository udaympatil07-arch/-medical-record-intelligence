import type { ButtonHTMLAttributes, ReactNode } from 'react';
import { Loader2 } from 'lucide-react';
import { cn } from '@/lib/cn';

export type ButtonVariant = 'primary' | 'navy' | 'secondary' | 'ghost' | 'danger' | 'outline-teal';
export type ButtonSize = 'sm' | 'md' | 'lg';

interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: ButtonVariant;
  size?: ButtonSize;
  loading?: boolean;
  icon?: ReactNode;
}

const variantStyles: Record<ButtonVariant, string> = {
  primary:
    'bg-[#C2D94E] text-[#132321] border border-[#AFC63E] hover:bg-[#B6CE40] active:bg-[#A8BF36] focus-visible:ring-[#142B29]',
  navy:
    'bg-[#142B29] text-white border border-[#142B29] hover:bg-[#1D3A37] active:bg-[#0E201E] focus-visible:ring-[#C2D94E]',
  secondary:
    'bg-white text-[#132321] border border-[#D9E1DC] hover:bg-[#F4F7F4] hover:border-[#BCC7C1] active:bg-[#E9EFEA] focus-visible:ring-[#142B29]',
  ghost:
    'bg-transparent text-[#142B29] border border-transparent hover:bg-[#E9EFEA] active:bg-[#DCE5DF] focus-visible:ring-[#142B29]',
  danger:
    'bg-[#C62828] text-white border border-[#C62828] hover:bg-[#A61E1E] active:bg-[#8E1818] focus-visible:ring-[#C62828]',
  'outline-teal':
    'bg-white text-[#142B29] border border-[#142B29] hover:bg-[#F4F7F4] hover:border-[#142B29] active:bg-[#E9EFEA] focus-visible:ring-[#C2D94E]',
};

const sizeStyles: Record<ButtonSize, string> = {
  sm: 'h-8 px-3 text-xs gap-1.5 rounded-md',
  md: 'h-9 px-3.5 text-sm gap-2 rounded-lg',
  lg: 'h-10 px-4 text-sm gap-2 rounded-lg',
};

export function Button({
  variant = 'secondary',
  size = 'md',
  loading = false,
  icon,
  children,
  className,
  disabled,
  type = 'button',
  ...props
}: ButtonProps) {
  return (
    <button
      type={type}
      disabled={disabled || loading}
      className={cn(
        'inline-flex items-center justify-center font-medium transition-colors cursor-pointer',
        'focus:outline-none focus-visible:ring-2 focus-visible:ring-offset-2 focus-visible:ring-offset-white',
        'disabled:opacity-50 disabled:cursor-not-allowed',
        variantStyles[variant],
        sizeStyles[size],
        className
      )}
      {...props}
    >
      {loading ? <Loader2 className="h-4 w-4 animate-spin shrink-0" aria-hidden="true" /> : icon ? <span className="shrink-0">{icon}</span> : null}
      {children}
    </button>
  );
}
