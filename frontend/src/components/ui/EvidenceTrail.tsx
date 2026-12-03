import { AlertTriangle, ArrowRight, CheckCircle2, FileText, Sparkles } from 'lucide-react';
import { cn } from '@/lib/cn';

export interface EvidenceTrailProps {
  sourceLabel: string;
  sourceMeta?: string;
  factLabel: string;
  factMeta?: string;
  issueLabel?: string;
  issueTone?: 'high' | 'medium' | 'low' | 'resolved' | 'neutral';
  reviewLabel: string;
  reviewTone?: 'open' | 'resolved';
  activeStage?: 'source' | 'fact' | 'issue' | 'review';
  onClickSource?: () => void;
  onClickFact?: () => void;
  onClickIssue?: () => void;
  compact?: boolean;
  className?: string;
}

/**
 * Signature MediTrace visual motif:
 * SOURCE DOCUMENT → EXTRACTED FACT → POSSIBLE ISSUE → HUMAN REVIEW
 */
export function EvidenceTrail({
  sourceLabel,
  sourceMeta,
  factLabel,
  factMeta,
  issueLabel,
  issueTone = 'neutral',
  reviewLabel,
  reviewTone = 'open',
  activeStage,
  onClickSource,
  onClickFact,
  onClickIssue,
  compact = false,
  className,
}: EvidenceTrailProps) {
  const issueBorder =
    issueTone === 'high'
      ? 'border-[#F5C2BF] bg-[#FDECEA]/60 text-[#9E1C1C]'
      : issueTone === 'medium'
      ? 'border-[#F3D7A4] bg-[#FFF4E0]/70 text-[#7D4A00]'
      : issueTone === 'low'
      ? 'border-[#BCD7F0] bg-[#E7F1FA]/70 text-[#1F6FB2]'
      : issueTone === 'resolved'
      ? 'border-[#BBE0BE] bg-[#E8F5E9]/70 text-[#2E7D32]'
      : 'border-[#D9E1DC] bg-[#F9FBF9] text-[#132321]';

  const reviewBorder =
    reviewTone === 'resolved'
      ? 'border-[#BBE0BE] bg-[#E8F5E9]/70 text-[#1E5622]'
      : 'border-dashed border-[#B5C2BC] bg-[#EEF2F4] text-[#142B29]';

  const stepBase = compact ? 'px-2.5 py-1.5 text-[11px]' : 'px-3 py-2 text-xs';

  return (
    <div
      className={cn(
        'grid grid-cols-1 items-stretch gap-2 lg:grid-cols-[1fr_auto_1fr_auto_1fr_auto_1fr]',
        className
      )}
      aria-label="Evidence tracing chain"
    >
      {/* 1. Source Document */}
      <button
        type="button"
        onClick={onClickSource}
        disabled={!onClickSource}
        className={cn(
          'flex flex-col justify-between rounded-lg border text-left transition-colors',
          stepBase,
          activeStage === 'source'
            ? 'border-[#142B29] bg-[#FFF0A6]/45 ring-1 ring-[#C2D94E]'
            : 'border-[#D9E1DC] bg-white',
          onClickSource ? 'hover:border-[#142B29] cursor-pointer' : 'cursor-default'
        )}
      >
        <span className="flex items-center gap-1.5 text-[10px] font-semibold uppercase tracking-wider text-[#64736F]">
          <FileText className="h-3 w-3 text-[#142B29]" aria-hidden="true" />
          Source Document
        </span>
        <span className="mt-1 font-semibold text-[#142B29] line-clamp-1">{sourceLabel}</span>
        {sourceMeta ? (
          <span className="mt-0.5 font-mono text-[10px] text-[#64736F]">{sourceMeta}</span>
        ) : null}
      </button>

      <div className="hidden items-center justify-center lg:flex" aria-hidden="true">
        <div className="flex items-center gap-0.5 text-[#879793]">
          <span className="h-px w-3 bg-[#C4CFC9]" />
          <ArrowRight className="h-3.5 w-3.5" />
        </div>
      </div>

      {/* 2. Extracted Fact */}
      <button
        type="button"
        onClick={onClickFact}
        disabled={!onClickFact}
        className={cn(
          'flex flex-col justify-between rounded-lg border text-left transition-colors',
          stepBase,
          activeStage === 'fact'
            ? 'border-[#142B29] bg-[#EFF5D4]/70 ring-1 ring-[#C2D94E]'
            : 'border-[#D9E1DC] bg-white',
          onClickFact ? 'hover:border-[#142B29] cursor-pointer' : 'cursor-default'
        )}
      >
        <span className="flex items-center gap-1.5 text-[10px] font-semibold uppercase tracking-wider text-[#142B29]">
          <Sparkles className="h-3 w-3 text-[#142B29]" aria-hidden="true" />
          Extracted Fact
        </span>
        <span className="mt-1 font-semibold text-[#132321] line-clamp-1">{factLabel}</span>
        {factMeta ? (
          <span className="mt-0.5 font-mono text-[10px] text-[#64736F] line-clamp-1">{factMeta}</span>
        ) : null}
      </button>

      <div className="hidden items-center justify-center lg:flex" aria-hidden="true">
        <div className="flex items-center gap-0.5 text-[#879793]">
          <span className="h-px w-3 bg-[#C4CFC9]" />
          <ArrowRight className="h-3.5 w-3.5" />
        </div>
      </div>

      {/* 3. Possible Issue */}
      <button
        type="button"
        onClick={onClickIssue}
        disabled={!onClickIssue}
        className={cn(
          'flex flex-col justify-between rounded-lg border text-left transition-colors',
          stepBase,
          issueBorder,
          activeStage === 'issue' && 'ring-1 ring-[#142B29]',
          onClickIssue ? 'hover:opacity-90 cursor-pointer' : 'cursor-default'
        )}
      >
        <span className="flex items-center gap-1.5 text-[10px] font-semibold uppercase tracking-wider">
          <AlertTriangle className="h-3 w-3" aria-hidden="true" />
          Possible Issue
        </span>
        <span className="mt-1 font-semibold line-clamp-1">
          {issueLabel ?? 'No active conflict flagged'}
        </span>
      </button>

      <div className="hidden items-center justify-center lg:flex" aria-hidden="true">
        <div className="flex items-center gap-0.5 text-[#879793]">
          <span className="h-px w-3 bg-[#C4CFC9]" />
          <ArrowRight className="h-3.5 w-3.5" />
        </div>
      </div>

      {/* 4. Human Review */}
      <div
        className={cn(
          'flex flex-col justify-between rounded-lg border text-left',
          stepBase,
          reviewBorder
        )}
      >
        <span className="flex items-center gap-1.5 text-[10px] font-semibold uppercase tracking-wider">
          <CheckCircle2 className="h-3 w-3" aria-hidden="true" />
          Human Review
        </span>
        <span className="mt-1 font-semibold line-clamp-1">{reviewLabel}</span>
      </div>
    </div>
  );
}

/**
 * Compact clickable page-provenance marker: e.g. [doc-ev-1 · p.1]
 */
export function SourceMarker({
  docTitle,
  pageNumber,
  onClick,
  highlighted = false,
}: {
  docTitle: string;
  pageNumber: number;
  onClick?: () => void;
  highlighted?: boolean;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      disabled={!onClick}
      className={cn(
        'inline-flex items-center gap-1.5 rounded border px-2 py-0.5 font-mono text-[11px] transition-colors',
        highlighted
          ? 'border-[#D9B43A] bg-[#FFF0A6] text-[#132321] font-medium'
          : 'border-[#D9E1DC] bg-[#F4F7F4] text-[#142B29]',
        onClick ? 'hover:border-[#142B29] hover:bg-[#EFF5D4] cursor-pointer' : 'cursor-default'
      )}
    >
      <FileText className="h-3 w-3 text-[#142B29] shrink-0" aria-hidden="true" />
      <span className="max-w-[170px] truncate">{docTitle}</span>
      <span className="text-[#64736F]">· p.{pageNumber}</span>
    </button>
  );
}
