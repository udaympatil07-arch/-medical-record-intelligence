import {
  Activity,
  AlertTriangle,
  ArrowRight,
  CalendarClock,
  CheckCircle2,
  FileSearch,
  FileText,
  FolderUp,
  HelpCircle,
  PlayCircle,
  ShieldAlert,
  Sparkles,
} from 'lucide-react';
import type { NavRouteId } from '@/components/layout/AppShell';
import { Badge } from '@/components/ui/Badge';
import { Button } from '@/components/ui/Button';
import { EvidenceTrail, SourceMarker } from '@/components/ui/EvidenceTrail';
import { RecordWeave } from '@/components/ui/RecordWeave';

interface LandingPageProps {
  onOpenApp: (targetRoute?: NavRouteId) => void;
}

export function LandingPage({ onOpenApp }: LandingPageProps) {
  return (
    <div className="min-h-screen bg-[#F4F7F4] text-[#132321]">
      {/* Top Forest Charcoal Navigation */}
      <header className="sticky top-0 z-30 border-b border-[#284A47] bg-[#142B29] text-white">
        <div className="mx-auto flex h-14 max-w-[1240px] items-center justify-between gap-4 px-4 sm:px-6 lg:px-8">
          <div className="flex items-center gap-3">
            <div className="flex h-7 w-7 items-center justify-center rounded-md bg-[#C2D94E] text-[#132321]">
              <Activity className="h-4 w-4" aria-hidden="true" />
            </div>
            <span className="text-base font-bold tracking-tight text-white">MediTrace</span>
            <span className="hidden items-center gap-1.5 rounded border border-[#F3D7A4] bg-[#FFF4E0] px-2 py-0.5 text-[11px] font-semibold text-[#7D4A00] sm:inline-flex">
              <AlertTriangle className="h-3 w-3 text-[#B26A00]" aria-hidden="true" />
              Prototype — synthetic data only
            </span>
          </div>

          <nav aria-label="Landing navigation" className="flex items-center gap-4 text-xs">
            <a
              href="#product-preview"
              className="hidden text-[#D3DDD9] hover:text-white focus:outline-none focus-visible:ring-2 focus-visible:ring-[#C2D94E] rounded px-1.5 py-1 md:inline-block"
            >
              Preview
            </a>
            <a
              href="#how-it-works"
              className="hidden text-[#D3DDD9] hover:text-white focus:outline-none focus-visible:ring-2 focus-visible:ring-[#C2D94E] rounded px-1.5 py-1 md:inline-block"
            >
              How it works
            </a>
            <a
              href="#near-miss-preview"
              className="hidden text-[#D3DDD9] hover:text-white focus:outline-none focus-visible:ring-2 focus-visible:ring-[#C2D94E] rounded px-1.5 py-1 md:inline-block"
            >
              Near-Miss Replay
            </a>
            <Button
              variant="primary"
              size="sm"
              onClick={() => onOpenApp('dashboard')}
              icon={<ArrowRight className="h-3.5 w-3.5" />}
            >
              Open prototype
            </Button>
          </nav>
        </div>
      </header>

      <main className="mx-auto max-w-[1240px] space-y-16 px-4 py-10 sm:px-6 sm:py-14 lg:px-8">
        {/* Hero Section + Record Weave Signature */}
        <section className="grid grid-cols-1 items-center gap-10 lg:grid-cols-12">
          <div className="space-y-5 lg:col-span-6">
            <div className="inline-flex items-center gap-2 rounded-md border border-[#D9E1DC] bg-white px-2.5 py-1 text-xs font-medium text-[#142B29]">
              <span className="h-2 w-2 rounded-full bg-[#C2D94E] border border-[#142B29]" aria-hidden="true" />
              Evidence-first clinical record workspace
            </div>

            <h1 className="text-3xl font-bold tracking-tight text-[#142B29] sm:text-4xl lg:text-[42px] lg:leading-[1.15]">
              Medical records, connected to their evidence.
            </h1>

            <p className="max-w-[58ch] text-base leading-7 text-[#64736F]">
              MediTrace organises fragmented multi-facility medical records into chronological, source-linked, reviewable patient timelines—surfacing possible contradictions and missing follow-ups alongside the exact document page behind them.
            </p>

            <div className="flex flex-wrap items-center gap-3 pt-1">
              <Button
                variant="primary"
                size="lg"
                onClick={() => onOpenApp('dashboard')}
                icon={<ArrowRight className="h-4 w-4" />}
              >
                Open prototype
              </Button>
              <Button
                variant="outline-teal"
                size="lg"
                onClick={() => onOpenApp('patient')}
              >
                Inspect Patient Workspace
              </Button>
              <Button
                variant="ghost"
                size="lg"
                onClick={() => onOpenApp('scenarios')}
                icon={<PlayCircle className="h-4 w-4" />}
              >
                Near-Miss Replay
              </Button>
            </div>

            <p className="text-xs text-[#64736F]">
              Runs locally on fictional synthetic charts. Surfaces possible record issues for qualified human review—never automated diagnoses.
            </p>
          </div>

          <div className="lg:col-span-6">
            <RecordWeave variant="hero" />
          </div>
        </section>

        {/* Synthetic Product Preview */}
        <section id="product-preview" aria-labelledby="preview-heading" className="space-y-5">
          <div className="flex flex-wrap items-end justify-between gap-4 border-b border-[#D9E1DC] pb-3">
            <div>
              <p className="font-mono text-[11px] font-semibold uppercase tracking-wider text-[#64736F]">
                Synthetic Product Preview · Fictional Chart (Eleanor Vance)
              </p>
              <h2 id="preview-heading" className="mt-1 text-2xl font-bold text-[#142B29]">
                From document page to reviewable observation
              </h2>
            </div>
            <button
              type="button"
              onClick={() => onOpenApp('evidence')}
              className="text-xs font-semibold text-[#142B29] underline decoration-[#C2D94E] decoration-2 underline-offset-4 hover:bg-[#EFF5D4]/60 rounded px-1.5 py-1 cursor-pointer"
            >
              Open in Evidence Viewer →
            </button>
          </div>

          <div className="rounded-xl border border-[#D9E1DC] bg-white p-5 space-y-5">
            {/* Connected 4-node Evidence Trail */}
            <EvidenceTrail
              activeStage="source"
              sourceLabel="Primary Care Intake & Urgent Care Discharge"
              sourceMeta="doc-ev-1 p.1 · doc-ev-3 p.2"
              factLabel="Penicillin urticaria vs. Amoxicillin-clavulanate"
              factMeta="2019-05-10 / 2026-09-03"
              issueLabel="Possible Penicillin Allergy Conflict"
              issueTone="high"
              reviewLabel="Open for clinician review"
              reviewTone="open"
              onClickSource={() => onOpenApp('evidence')}
              onClickFact={() => onOpenApp('patient')}
              onClickIssue={() => onOpenApp('radar')}
            />

            {/* Side-by-side Document Page + Alert / Timeline Summary */}
            <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
              {/* Scanned Document Surface (White) */}
              <div className="rounded-lg border border-[#D9E1DC] bg-white lg:col-span-7">
                <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#E6ECE8] bg-[#F9FBF9] px-4 py-2.5 text-xs">
                  <span className="font-semibold text-[#142B29]">
                    Synthetic Source Preview · Primary Care Annual Intake (p.1)
                  </span>
                  <SourceMarker
                    docTitle="doc-ev-1"
                    pageNumber={1}
                    highlighted
                    onClick={() => onOpenApp('evidence')}
                  />
                </div>
                <div className="p-4 font-mono text-xs leading-6 text-[#132321]">
                  Patient: Eleanor Vance | MRN: SYN-MRN-2041 | DOB: 1958-04-12.
                  <br />
                  Allergies:{' '}
                  <mark className="evidence-mark">
                    Penicillin — severe generalized hives / urticaria documented in 2019.
                  </mark>
                  <br />
                  Medical History: Persistent atrial fibrillation (confirmed, 2021). Family history of type 2 diabetes (mother).
                </div>
              </div>

              {/* Timeline Fact & Possible Alert */}
              <div className="flex flex-col justify-between rounded-lg border border-[#D9E1DC] bg-[#F9FBF9] p-4 space-y-3 lg:col-span-5">
                <div className="space-y-2">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <Badge tone="high" showDefaultIcon>
                      HIGH review priority
                    </Badge>
                    <Badge tone="uncertain">Open for review</Badge>
                  </div>
                  <h3 className="text-sm font-semibold text-[#142B29]">
                    Possible Penicillin Allergy vs. Amoxicillin-Clavulanate Entry
                  </h3>
                  <p className="text-xs leading-5 text-[#64736F]">
                    Revised Urgent Care Discharge (doc-ev-3, p.2) lists Amoxicillin-clavulanate 875/125 mg BID despite the 2019 Penicillin allergy recorded on doc-ev-1, p.1.
                  </p>
                </div>

                <div className="flex flex-wrap items-center justify-between gap-2 border-t border-[#E6ECE8] pt-3">
                  <span className="font-mono text-[11px] text-[#64736F]">
                    Evidence conf. 96% · 2 sources linked
                  </span>
                  <Button variant="primary" size="sm" onClick={() => onOpenApp('radar')}>
                    Inspect in Error Radar
                  </Button>
                </div>
              </div>
            </div>
          </div>
        </section>

        {/* How It Works: Upload -> Reconcile -> Review */}
        <section id="how-it-works" aria-labelledby="how-heading" className="space-y-5">
          <div className="border-b border-[#D9E1DC] pb-3">
            <p className="font-mono text-[11px] font-semibold uppercase tracking-wider text-[#64736F]">
              Workflow Architecture
            </p>
            <h2 id="how-heading" className="mt-1 text-2xl font-bold text-[#142B29]">
              How it works
            </h2>
          </div>

          <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
            <div className="rounded-xl border border-[#D9E1DC] bg-white p-5 space-y-2">
              <div className="flex items-center justify-between">
                <span className="inline-flex h-7 w-7 items-center justify-center rounded-md bg-[#C2D94E] font-mono text-xs font-bold text-[#132321]">
                  01
                </span>
                <FolderUp className="h-4 w-4 text-[#142B29]" aria-hidden="true" />
              </div>
              <h3 className="text-base font-semibold text-[#142B29]">Upload</h3>
              <p className="text-xs leading-5 text-[#64736F]">
                Stage multi-facility PDFs, scans, and multilingual notes. Track OCR quality, language, version status, and failure recovery.
              </p>
            </div>

            <div className="rounded-xl border border-[#D9E1DC] bg-white p-5 space-y-2">
              <div className="flex items-center justify-between">
                <span className="inline-flex h-7 w-7 items-center justify-center rounded-md bg-[#C2D94E] font-mono text-xs font-bold text-[#132321]">
                  02
                </span>
                <Sparkles className="h-4 w-4 text-[#142B29]" aria-hidden="true" />
              </div>
              <h3 className="text-base font-semibold text-[#142B29]">Reconcile</h3>
              <p className="text-xs leading-5 text-[#64736F]">
                Weave dated facts onto a single chronological timeline, normalise compatible lab units, preserve negation/family context, and flag possible discrepancies.
              </p>
            </div>

            <div className="rounded-xl border border-[#D9E1DC] bg-white p-5 space-y-2">
              <div className="flex items-center justify-between">
                <span className="inline-flex h-7 w-7 items-center justify-center rounded-md bg-[#C2D94E] font-mono text-xs font-bold text-[#132321]">
                  03
                </span>
                <CheckCircle2 className="h-4 w-4 text-[#142B29]" aria-hidden="true" />
              </div>
              <h3 className="text-base font-semibold text-[#142B29]">Review</h3>
              <p className="text-xs leading-5 text-[#64736F]">
                Verify highlighted source excerpts side by side, confirm or resolve alerts, record mock fact corrections, and generate source-linked clinical handovers.
              </p>
            </div>
          </div>
        </section>

        {/* Feature Highlights */}
        <section aria-labelledby="highlights-heading" className="space-y-5">
          <div className="border-b border-[#D9E1DC] pb-3">
            <p className="font-mono text-[11px] font-semibold uppercase tracking-wider text-[#64736F]">
              Core Capabilities in the Prototype
            </p>
            <h2 id="highlights-heading" className="mt-1 text-2xl font-bold text-[#142B29]">
              Focused on traceability and verification
            </h2>
          </div>

          <div className="grid grid-cols-1 divide-y divide-[#E6ECE8] rounded-xl border border-[#D9E1DC] bg-white md:grid-cols-2 md:divide-x md:divide-y">
            <div className="p-5 space-y-2">
              <div className="flex items-center gap-2 text-sm font-semibold text-[#142B29]">
                <CalendarClock className="h-4 w-4 text-[#142B29]" aria-hidden="true" />
                Timeline Reconstruction &amp; Time Machine
              </div>
              <p className="text-xs leading-5 text-[#64736F]">
                Combines events across facilities chronologically with &ldquo;What Changed?&rdquo; evolution diffs, date-cutoff scrubbing, and quarantined identity-mismatch warnings.
              </p>
            </div>

            <div className="p-5 space-y-2">
              <div className="flex items-center gap-2 text-sm font-semibold text-[#142B29]">
                <AlertTriangle className="h-4 w-4 text-[#B26A00]" aria-hidden="true" />
                Possible Contradictions &amp; Error Radar
              </div>
              <p className="text-xs leading-5 text-[#64736F]">
                Flags allergy conflicts, potential drug overlaps, outdated prescriptions, duplicate scans, and SI-to-conventional lab unit shifts without dropping original wording.
              </p>
            </div>

            <div className="p-5 space-y-2">
              <div className="flex items-center gap-2 text-sm font-semibold text-[#142B29]">
                <HelpCircle className="h-4 w-4 text-[#64736F]" aria-hidden="true" />
                Missing Follow-Up Finder
              </div>
              <p className="text-xs leading-5 text-[#64736F]">
                Surfaces recommended repeat imaging or lab orders where &ldquo;No result found in the records reviewed&rdquo; rather than assuming non-completion.
              </p>
            </div>

            <div className="p-5 space-y-2">
              <div className="flex items-center gap-2 text-sm font-semibold text-[#142B29]">
                <FileSearch className="h-4 w-4 text-[#142B29]" aria-hidden="true" />
                Evidence-Linked Explanations &amp; Duel
              </div>
              <p className="text-xs leading-5 text-[#64736F]">
                Links every alert through Document → Fact → Issue → Decision, with yellow `#FFF0A6` passage highlights, side-by-side Evidence Duel, Knowledge Graph, and audit trail.
              </p>
            </div>
          </div>
        </section>

        {/* Near-Miss Replay Preview (existing feature) */}
        <section id="near-miss-preview" aria-labelledby="nearmiss-heading" className="space-y-4">
          <div className="rounded-xl border border-[#D9E1DC] bg-white p-6">
            <div className="flex flex-wrap items-start justify-between gap-4">
              <div className="space-y-1.5 max-w-2xl">
                <div className="flex flex-wrap items-center gap-2">
                  <Badge tone="medium">Fictional Interactive Scenario</Badge>
                  <span className="font-mono text-[11px] text-[#64736F]">Existing Prototype Module</span>
                </div>
                <h2 id="nearmiss-heading" className="text-xl font-bold text-[#142B29]">
                  Near-Miss Replay: Cross-Facility Penicillin Allergy &amp; Macrolide Overlap
                </h2>
                <p className="text-xs leading-5 text-[#64736F]">
                  Step through a 4-stage fictional walkthrough showing how buried PDF allergies, revised discharge addenda, and foreign-unit lab panels can be overlooked—and where MediTrace surfaces source-linked evidence for review.
                </p>
              </div>
              <Button
                variant="navy"
                size="md"
                onClick={() => onOpenApp('scenarios')}
                icon={<PlayCircle className="h-4 w-4" />}
              >
                Launch Near-Miss Replay
              </Button>
            </div>

            <div className="mt-5 grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
              {[
                { step: 'Step 1', title: 'June Intake PDF', desc: 'Penicillin hives recorded on p.1' },
                { step: 'Step 2', title: 'Sept Revised Discharge', desc: 'Amoxicillin-clavulanate on p.2' },
                { step: 'Step 3', title: 'Oct Spanish Lab & ENT', desc: 'Clarithromycin + 142 µmol/L Cr' },
                { step: 'Step 4', title: 'Clinician Verification', desc: '6-wk CT gap & audit trail logged' },
              ].map((s) => (
                <div key={s.step} className="rounded-lg border border-[#D9E1DC] bg-[#F9FBF9] p-3 text-xs">
                  <span className="font-mono text-[10px] font-semibold text-[#64736F]">{s.step}</span>
                  <p className="mt-0.5 font-semibold text-[#142B29]">{s.title}</p>
                  <p className="mt-0.5 text-[#64736F]">{s.desc}</p>
                </div>
              ))}
            </div>
          </div>
        </section>

        {/* Clear Safety & Prototype Boundary Note */}
        <section aria-label="Safety notice">
          <div className="flex items-start gap-3 rounded-xl border border-dashed border-[#B5C2BC] bg-[#EEF2F4] p-5 text-xs text-[#132321]">
            <ShieldAlert className="mt-0.5 h-5 w-5 shrink-0 text-[#142B29]" aria-hidden="true" />
            <div className="space-y-1">
              <p className="font-semibold text-[#142B29]">
                Prototype — synthetic data only · Non-diagnostic clinical decision support boundary
              </p>
              <p className="leading-5 text-[#64736F]">
                All patient charts, source previews, alerts, Golden Bay emergency simulations, and test-set benchmarks in this prototype use fictional synthetic fixtures. MediTrace surfaces possible record inconsistencies for review and does not diagnose, prescribe, or make clinical decisions; qualified healthcare professionals retain responsibility for all clinical judgments. Real OCR, extraction, clinical rules, sharing, and authentication require backend integration.
              </p>
            </div>
          </div>
        </section>
      </main>

      {/* Footer with Link Back to Workspace */}
      <footer className="border-t border-[#D9E1DC] bg-white px-4 py-5 text-xs text-[#64736F] sm:px-6 lg:px-8">
        <div className="mx-auto flex max-w-[1240px] flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-2">
            <FileText className="h-4 w-4 text-[#142B29]" aria-hidden="true" />
            <span>
              <strong>MediTrace</strong> — Evidence-First Clinical Record Intelligence Prototype
            </span>
          </div>
          <div className="flex flex-wrap items-center gap-4">
            <button
              type="button"
              onClick={() => onOpenApp('golden-bay')}
              className="text-[#142B29] hover:underline cursor-pointer"
            >
              Golden Bay Simulation
            </button>
            <button
              type="button"
              onClick={() => onOpenApp('benchmarks')}
              className="text-[#142B29] hover:underline cursor-pointer"
            >
              Synthetic Benchmarks
            </button>
            <Button
              variant="primary"
              size="sm"
              onClick={() => onOpenApp('dashboard')}
              icon={<ArrowRight className="h-3.5 w-3.5" />}
            >
              Open prototype
            </Button>
          </div>
        </div>
      </footer>
    </div>
  );
}
