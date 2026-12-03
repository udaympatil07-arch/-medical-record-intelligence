import type { ReactNode } from 'react';
import {
  AlertOctagon,
  CheckCircle2,
  FolderOpen,
  HelpCircle,
  Loader2,
  RefreshCw,
} from 'lucide-react';
import { Button } from './Button';
import { RecordWeave } from './RecordWeave';
import { cn } from '@/lib/cn';

export function LoadingState({
  title = 'Loading synthetic clinical records…',
  description = 'Retrieving structured observations and evidence links from the local adapter.',
  className,
}: {
  title?: string;
  description?: string;
  className?: string;
}) {
  return (
    <div
      role="status"
      aria-live="polite"
      className={cn('rounded-xl border border-[#D9E1DC] bg-white p-6', className)}
    >
      <div className="flex items-center gap-3">
        <Loader2 className="h-5 w-5 animate-spin text-[#142B29]" aria-hidden="true" />
        <div>
          <p className="text-sm font-semibold text-[#142B29]">{title}</p>
          <p className="text-xs text-[#64736F]">{description}</p>
        </div>
      </div>
      <div className="mt-4 space-y-2.5">
        <div className="h-4 w-3/4 animate-pulse rounded bg-[#E6ECE8]" />
        <div className="h-4 w-1/2 animate-pulse rounded bg-[#E6ECE8]" />
        <div className="h-16 w-full animate-pulse rounded-lg bg-[#F4F7F4]" />
      </div>
    </div>
  );
}

export function ProcessingState({
  title,
  progress,
  stepLabel,
  className,
}: {
  title: string;
  progress: number;
  stepLabel: string;
  className?: string;
}) {
  return (
    <div
      role="status"
      aria-live="polite"
      className={cn('rounded-xl border border-[#D9E1DC] bg-[#F9FBF9] p-4 space-y-3', className)}
    >
      <div className="flex items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Loader2 className="h-4 w-4 animate-spin text-[#142B29]" aria-hidden="true" />
          <span className="text-sm font-semibold text-[#142B29]">{title}</span>
        </div>
        <span className="font-mono text-xs font-medium text-[#142B29] tabular-nums">{progress}%</span>
      </div>
      <p className="text-xs text-[#64736F]">{stepLabel}</p>
      <RecordWeave variant="compact" progress={progress} />
      <div className="h-1.5 w-full overflow-hidden rounded-full bg-[#E2E8E4]">
        <div
          className="h-full rounded-full bg-[#142B29] transition-all duration-300"
          style={{ width: `${Math.min(100, Math.max(0, progress))}%` }}
        />
      </div>
    </div>
  );
}

export function EmptyState({
  title,
  description,
  action,
  icon,
  className,
}: {
  title: string;
  description: string;
  action?: ReactNode;
  icon?: ReactNode;
  className?: string;
}) {
  return (
    <div
      className={cn(
        'flex flex-col items-center justify-center rounded-xl border border-dashed border-[#C4CFC9] bg-white px-6 py-10 text-center',
        className
      )}
    >
      <div className="flex h-10 w-10 items-center justify-center rounded-full bg-[#EEF2F4] text-[#64736F]">
        {icon ?? <FolderOpen className="h-5 w-5" aria-hidden="true" />}
      </div>
      <h3 className="mt-3 text-sm font-semibold text-[#142B29]">{title}</h3>
      <p className="mt-1 max-w-md text-xs text-[#64736F] leading-5">{description}</p>
      {action ? <div className="mt-4">{action}</div> : null}
    </div>
  );
}

export function ErrorState({
  title,
  description,
  onRetry,
  retryLabel = 'Retry operation',
  className,
}: {
  title: string;
  description: string;
  onRetry?: () => void;
  retryLabel?: string;
  className?: string;
}) {
  return (
    <div
      role="alert"
      className={cn('rounded-xl border border-[#F5C2BF] bg-[#FDECEA] p-4', className)}
    >
      <div className="flex items-start gap-3">
        <AlertOctagon className="mt-0.5 h-5 w-5 shrink-0 text-[#C62828]" aria-hidden="true" />
        <div className="min-w-0 flex-1">
          <h3 className="text-sm font-semibold text-[#9E1C1C]">{title}</h3>
          <p className="mt-1 text-xs text-[#7F1D1D] leading-5">{description}</p>
          {onRetry ? (
            <div className="mt-3">
              <Button variant="secondary" size="sm" onClick={onRetry} icon={<RefreshCw className="h-3.5 w-3.5" />}>
                {retryLabel}
              </Button>
            </div>
          ) : null}
        </div>
      </div>
    </div>
  );
}

export function SuccessBanner({
  title,
  description,
  className,
}: {
  title: string;
  description?: string;
  className?: string;
}) {
  return (
    <div
      role="status"
      className={cn('flex items-start gap-2.5 rounded-xl border border-[#BBE0BE] bg-[#E8F5E9] px-4 py-3', className)}
    >
      <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-[#2E7D32]" aria-hidden="true" />
      <div>
        <p className="text-xs font-semibold text-[#1E5622]">{title}</p>
        {description ? <p className="mt-0.5 text-xs text-[#256029]">{description}</p> : null}
      </div>
    </div>
  );
}

export function UncertaintyNotice({
  title = 'Uncertainty & source context',
  description,
  className,
}: {
  title?: string;
  description: string;
  className?: string;
}) {
  return (
    <div
      className={cn(
        'flex items-start gap-2.5 rounded-xl border border-dashed border-[#B5C2BC] bg-[#EEF2F4] px-4 py-3',
        className
      )}
    >
      <HelpCircle className="mt-0.5 h-4 w-4 shrink-0 text-[#64736F]" aria-hidden="true" />
      <div>
        <p className="text-xs font-semibold text-[#142B29]">{title}</p>
        <p className="mt-0.5 text-xs text-[#64736F] leading-5">{description}</p>
      </div>
    </div>
  );
}
