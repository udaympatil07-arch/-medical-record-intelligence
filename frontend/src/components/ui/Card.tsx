import type { HTMLAttributes, ReactNode } from 'react';
import { cn } from '@/lib/cn';

export function Card({ className, children, ...props }: HTMLAttributes<HTMLDivElement>) {
  return (
    <div
      className={cn(
        'rounded-xl border border-[#D9E1DC] bg-white shadow-[0_1px_2px_rgba(20,43,41,0.04)]',
        className
      )}
      {...props}
    >
      {children}
    </div>
  );
}

export function CardHeader({ className, children, ...props }: HTMLAttributes<HTMLDivElement>) {
  return (
    <div
      className={cn('flex flex-wrap items-start justify-between gap-3 border-b border-[#E6ECE8] px-5 py-4', className)}
      {...props}
    >
      {children}
    </div>
  );
}

export function CardTitle({ className, children, ...props }: HTMLAttributes<HTMLHeadingElement>) {
  return (
    <h2 className={cn('text-base font-semibold text-[#142B29] leading-6', className)} {...props}>
      {children}
    </h2>
  );
}

export function CardDescription({ className, children, ...props }: HTMLAttributes<HTMLParagraphElement>) {
  return (
    <p className={cn('text-xs text-[#64736F] leading-5', className)} {...props}>
      {children}
    </p>
  );
}

export function CardContent({ className, children, ...props }: HTMLAttributes<HTMLDivElement>) {
  return (
    <div className={cn('p-5', className)} {...props}>
      {children}
    </div>
  );
}

export function CardFooter({ className, children, ...props }: HTMLAttributes<HTMLDivElement>) {
  return (
    <div
      className={cn('flex flex-wrap items-center justify-between gap-3 border-t border-[#E6ECE8] bg-[#F9FBF9] px-5 py-3 rounded-b-xl', className)}
      {...props}
    >
      {children}
    </div>
  );
}

interface StatCardProps {
  label: string;
  value: string | number;
  detail?: string;
  icon?: ReactNode;
  tone?: 'default' | 'teal' | 'high' | 'medium' | 'resolved';
  className?: string;
}

const statToneAccents: Record<NonNullable<StatCardProps['tone']>, string> = {
  default: 'text-[#142B29]',
  teal: 'text-[#142B29]',
  high: 'text-[#C62828]',
  medium: 'text-[#B26A00]',
  resolved: 'text-[#2E7D32]',
};

export function StatCard({ label, value, detail, icon, tone = 'default', className }: StatCardProps) {
  return (
    <Card className={cn('p-4', className)}>
      <div className="flex items-start justify-between gap-2">
        <span className="text-xs font-medium text-[#64736F]">{label}</span>
        {icon ? <span className="text-[#64736F]">{icon}</span> : null}
      </div>
      <div className={cn('mt-2 text-2xl font-semibold tracking-tight tabular-nums', statToneAccents[tone])}>
        {value}
      </div>
      {detail ? <p className="mt-1 text-xs text-[#64736F]">{detail}</p> : null}
    </Card>
  );
}
