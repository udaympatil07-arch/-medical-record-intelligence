import { useEffect, useState } from 'react';
import { CheckCircle2, FileText, RotateCcw } from 'lucide-react';
import { cn } from '@/lib/cn';

type WeavePhase = 'reading' | 'organising' | 'ready';

interface WeaveCardData {
  id: string;
  date: string;
  docRef: string;
  facility: string;
  title: string;
  factSummary: string;
  scatterOffsetClass: string;
  highlightSnippet?: string;
}

const SAMPLE_WEAVE_CARDS: WeaveCardData[] = [
  {
    id: 'w1',
    date: '2026-06-15',
    docRef: 'doc-ev-1 · p.1',
    facility: 'Harborview General',
    title: 'Primary Care Intake & Allergy Summary',
    factSummary: 'Penicillin allergy (urticaria) · Warfarin 5 mg daily',
    scatterOffsetClass: 'translate-x-4 -translate-y-1 -rotate-1',
    highlightSnippet: 'Penicillin — severe generalized hives',
  },
  {
    id: 'w2',
    date: '2026-09-03',
    docRef: 'doc-ev-3 · p.2',
    facility: 'Bayfront Urgent Care',
    title: 'Urgent Care Discharge (Revised v2)',
    factSummary: 'Amoxicillin-clavulanate 875/125 mg BID listed',
    scatterOffsetClass: '-translate-x-3 translate-y-1 rotate-1',
    highlightSnippet: 'Amoxicillin-clavulanate 875/125 mg',
  },
  {
    id: 'w3',
    date: '2026-09-14',
    docRef: 'doc-ev-4 · p.1',
    facility: 'Harborview Imaging',
    title: 'Diagnostic Chest CT Report',
    factSummary: '6-week repeat CT recommended (no result found)',
    scatterOffsetClass: 'translate-x-3 translate-y-1 -rotate-1',
  },
  {
    id: 'w4',
    date: '2026-10-18',
    docRef: 'doc-ev-5 · p.1',
    facility: 'Clínica del Puerto (ES)',
    title: 'Spanish Travel Clinic Lab Panel',
    factSummary: 'Creatinine 142 µmol/L → 1.61 mg/dL (normalised)',
    scatterOffsetClass: '-translate-x-2 -translate-y-1 rotate-1',
  },
];

const PHASE_LABELS: { id: WeavePhase; label: string }[] = [
  { id: 'reading', label: 'Reading' },
  { id: 'organising', label: 'Organising' },
  { id: 'ready', label: 'Ready for review' },
];

export function RecordWeave({
  variant = 'hero',
  progress,
  className,
}: {
  variant?: 'hero' | 'compact';
  progress?: number;
  className?: string;
}) {
  const [phase, setPhase] = useState<WeavePhase>(() => {
    if (typeof window !== 'undefined' && window.matchMedia?.('(prefers-reduced-motion: reduce)').matches) {
      return 'ready';
    }
    return 'reading';
  });
  const [cycle, setCycle] = useState(0);

  // Sync compact mode directly to progress prop if provided
  const effectivePhase: WeavePhase =
    variant === 'compact' && typeof progress === 'number'
      ? progress < 40
        ? 'reading'
        : progress < 90
        ? 'organising'
        : 'ready'
      : phase;

  useEffect(() => {
    if (variant !== 'hero') return;
    const prefersReduced =
      typeof window !== 'undefined' &&
      window.matchMedia?.('(prefers-reduced-motion: reduce)').matches;
    if (prefersReduced) {
      setPhase('ready');
      return;
    }

    setPhase('reading');
    const t1 = window.setTimeout(() => setPhase('organising'), 1100);
    const t2 = window.setTimeout(() => setPhase('ready'), 2300);
    return () => {
      window.clearTimeout(t1);
      window.clearTimeout(t2);
    };
  }, [variant, cycle]);

  if (variant === 'compact') {
    return (
      <div className={cn('space-y-2', className)}>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-1.5" aria-label="Record processing stages">
            {PHASE_LABELS.map((item, idx) => {
              const isCurrent = effectivePhase === item.id;
              const isPast =
                (effectivePhase === 'organising' && idx === 0) ||
                (effectivePhase === 'ready' && idx < 2);
              return (
                <div key={item.id} className="flex items-center gap-1.5">
                  <span
                    className={cn(
                      'inline-flex items-center gap-1 rounded px-2 py-0.5 text-[11px] font-medium transition-colors duration-200',
                      isCurrent
                        ? 'bg-[#C2D94E] text-[#132321] font-semibold'
                        : isPast
                        ? 'bg-[#E8F5E9] text-[#2E7D32]'
                        : 'bg-[#EEF2F4] text-[#64736F]'
                    )}
                  >
                    {item.label}
                  </span>
                  {idx < PHASE_LABELS.length - 1 ? (
                    <span className="h-px w-3 bg-[#C4CFC9]" aria-hidden="true" />
                  ) : null}
                </div>
              );
            })}
          </div>
        </div>

        {/* Mini document tiles weaving onto timeline */}
        <div className="grid grid-cols-3 gap-2 pt-0.5">
          {['doc-1 · Reading', 'doc-2 · Date sort', 'Timeline · Ready'].map((label, i) => {
            const aligned = effectivePhase === 'ready' || (effectivePhase === 'organising' && i < 2);
            return (
              <div
                key={label}
                className={cn(
                  'flex items-center gap-1.5 rounded border bg-white px-2 py-1 font-mono text-[10px] transition-all duration-300',
                  aligned
                    ? 'border-[#142B29] text-[#142B29] translate-y-0'
                    : 'border-dashed border-[#B5C2BC] text-[#64736F] translate-y-0.5'
                )}
              >
                <FileText className="h-3 w-3 shrink-0 text-[#142B29]" aria-hidden="true" />
                <span className="truncate">{label}</span>
              </div>
            );
          })}
        </div>
      </div>
    );
  }

  const isScattered = effectivePhase === 'reading';
  const isOrganising = effectivePhase === 'organising';
  const isReady = effectivePhase === 'ready';

  return (
    <div
      className={cn(
        'rounded-xl border border-[#D9E1DC] bg-white p-4 sm:p-5 shadow-[0_1px_3px_rgba(20,43,41,0.05)]',
        className
      )}
    >
      {/* Header: Record Weave State Pills */}
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#E6ECE8] pb-3">
        <div>
          <p className="font-mono text-[10px] font-semibold uppercase tracking-wider text-[#64736F]">
            Record Weave · Synthetic Demo Sequence
          </p>
          <p className="mt-0.5 text-xs font-semibold text-[#142B29]">
            Fragmented documents arranged chronologically with source markers
          </p>
        </div>

        <div className="flex items-center gap-2">
          <div className="flex items-center gap-1 rounded-lg border border-[#D9E1DC] bg-[#F4F7F4] p-1">
            {PHASE_LABELS.map((p) => {
              const active = effectivePhase === p.id;
              return (
                <button
                  key={p.id}
                  type="button"
                  onClick={() => setPhase(p.id)}
                  className={cn(
                    'rounded px-2 py-0.5 text-[11px] font-medium transition-colors cursor-pointer',
                    active
                      ? 'bg-[#C2D94E] text-[#132321] font-semibold'
                      : 'text-[#64736F] hover:text-[#142B29]'
                  )}
                >
                  {p.label}
                </button>
              );
            })}
          </div>
          <button
            type="button"
            onClick={() => setCycle((c) => c + 1)}
            aria-label="Replay Record Weave sequence"
            title="Replay Record Weave"
            className="rounded-md border border-[#D9E1DC] bg-white p-1.5 text-[#64736F] hover:border-[#142B29] hover:text-[#142B29] focus:outline-none focus-visible:ring-2 focus-visible:ring-[#142B29] cursor-pointer"
          >
            <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
          </button>
        </div>
      </div>

      {/* Chronological Spine & Weaving Document Cards */}
      <div className="relative mt-4 space-y-2.5">
        {/* Vertical timeline spine (appears cleanly as records organise) */}
        <div
          aria-hidden="true"
          className={cn(
            'absolute left-[15px] top-3 bottom-3 w-px transition-opacity duration-500 sm:left-[103px]',
            isScattered ? 'opacity-20 bg-[#C4CFC9]' : 'opacity-100 bg-[#142B29]/25'
          )}
        />

        {SAMPLE_WEAVE_CARDS.map((card, idx) => (
          <div
            key={card.id}
            style={{ transitionDelay: `${idx * 70}ms` }}
            className={cn(
              'relative flex flex-col gap-2 rounded-lg border bg-white p-3 transition-all duration-500 ease-out sm:flex-row sm:items-center sm:gap-4',
              isScattered
                ? `${card.scatterOffsetClass} border-dashed border-[#B5C2BC] bg-[#F9FBF9]`
                : isOrganising
                ? 'translate-x-0 translate-y-0 rotate-0 border-[#C4CFC9]'
                : 'translate-x-0 translate-y-0 rotate-0 border-[#D9E1DC]'
            )}
          >
            {/* Date & Spine Node */}
            <div className="flex shrink-0 items-center gap-2.5 sm:w-28">
              <span
                aria-hidden="true"
                className={cn(
                  'relative z-10 h-2.5 w-2.5 rounded-full border-2 border-white transition-colors duration-300',
                  isReady
                    ? idx <= 1
                      ? 'bg-[#C62828]'
                      : 'bg-[#142B29]'
                    : 'bg-[#64736F]'
                )}
              />
              <span className="font-mono text-xs font-semibold text-[#142B29]">
                {card.date}
              </span>
            </div>

            {/* Card Content */}
            <div className="min-w-0 flex-1">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <p className="text-xs font-semibold text-[#142B29]">{card.title}</p>
                <span className="inline-flex items-center gap-1 rounded border border-[#D9E1DC] bg-[#F4F7F4] px-1.5 py-0.5 font-mono text-[10px] text-[#142B29]">
                  <FileText className="h-2.5 w-2.5" aria-hidden="true" />
                  {card.docRef}
                </span>
              </div>
              <p className="mt-0.5 text-[11px] text-[#64736F]">
                {card.facility} ·{' '}
                {isReady && card.highlightSnippet ? (
                  <span className="rounded bg-[#FFF0A6] px-1 text-[#132321] font-medium">
                    {card.factSummary}
                  </span>
                ) : (
                  <span>{card.factSummary}</span>
                )}
              </p>
            </div>
          </div>
        ))}
      </div>

      {/* Footer status strip */}
      <div className="mt-3 flex flex-wrap items-center justify-between gap-2 border-t border-[#E6ECE8] pt-2.5 text-[11px] text-[#64736F]">
        <span className="flex items-center gap-1.5">
          <CheckCircle2
            className={cn('h-3.5 w-3.5', isReady ? 'text-[#2E7D32]' : 'text-[#64736F]')}
            aria-hidden="true"
          />
          {isScattered
            ? 'Reading scattered synthetic documents…'
            : isOrganising
            ? 'Organising events by date and preserving page markers…'
            : 'Ready for review — 2 linked passages flagged for clinician verification.'}
        </span>
        <span className="font-mono text-[10px]">Fictional patient example</span>
      </div>
    </div>
  );
}
