import type { ReactNode } from 'react';
import {
  AlertOctagon,
  AlertTriangle,
  CheckCircle2,
  HelpCircle,
  Info,
  Sparkles,
} from 'lucide-react';
import { cn } from '@/lib/cn';

export type BadgeTone =
  | 'high'
  | 'medium'
  | 'low'
  | 'resolved'
  | 'uncertain'
  | 'teal'
  | 'navy'
  | 'neutral'
  | 'evidence';

interface BadgeProps {
  tone?: BadgeTone;
  icon?: ReactNode;
  showDefaultIcon?: boolean;
  children: ReactNode;
  className?: string;
}

const toneClasses: Record<BadgeTone, string> = {
  high: 'bg-[#FDECEA] text-[#C62828] border-[#F5C2BF]',
  medium: 'bg-[#FFF4E0] text-[#9A5B00] border-[#F3D7A4]',
  low: 'bg-[#E7F1FA] text-[#1F6FB2] border-[#BCD7F0]',
  resolved: 'bg-[#E8F5E9] text-[#2E7D32] border-[#BBE0BE]',
  uncertain: 'bg-[#EEF2F4] text-[#64736F] border-dashed border-[#B5C2BC]',
  teal: 'bg-[#EFF5D4] text-[#142B29] border-[#C2D94E]',
  navy: 'bg-[#E9EFEA] text-[#142B29] border-[#C4CFC9]',
  neutral: 'bg-[#F4F7F4] text-[#64736F] border-[#D9E1DC]',
  evidence: 'bg-[#FFF0A6] text-[#132321] border-[#E5CE6B]',
};

const defaultIcons: Partial<Record<BadgeTone, ReactNode>> = {
  high: <AlertOctagon className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />,
  medium: <AlertTriangle className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />,
  low: <Info className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />,
  resolved: <CheckCircle2 className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />,
  uncertain: <HelpCircle className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />,
  evidence: <Sparkles className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />,
};

export function Badge({
  tone = 'neutral',
  icon,
  showDefaultIcon = false,
  children,
  className,
}: BadgeProps) {
  const renderedIcon = icon ?? (showDefaultIcon ? defaultIcons[tone] : null);
  return (
    <span
      className={cn(
        'inline-flex items-center gap-1 rounded-md border px-2 py-0.5 text-xs font-medium leading-4 whitespace-nowrap',
        toneClasses[tone],
        className
      )}
    >
      {renderedIcon}
      <span>{children}</span>
    </span>
  );
}
