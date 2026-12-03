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
  ShieldAlert,
  Sparkles,
} from 'lucide-react';
import type { NavRouteId } from '@/components/layout/AppShell';
import { Button } from '@/components/ui/Button';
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
            <span className="text-base font-bold tracking-tight text-white">
              Medical Record Intelligence
            </span>
            <span className="hidden items-center gap-1.5 rounded border border-[#F3D7A4] bg-[#FFF4E0] px-2 py-0.5 text-[11px] font-semibold text-[#7D4A00] sm:inline-flex">
              <AlertTriangle className="h-3 w-3 text-[#B26A00]" aria-hidden="true" />
              Synthetic &amp; de-identified records only
            </span>
          </div>

          <nav aria-label="Landing navigation" className="flex items-center gap-4 text-xs">
            <a
              href="#how-it-works"
              className="hidden text-[#D3DDD9] hover:text-white focus:outline-none focus-visible:ring-2 focus-visible:ring-[#C2D94E] rounded px-1.5 py-1 md:inline-block"
            >
              How it works
            </a>
            <button
              type="button"
              onClick={() => onOpenApp('benchmarks')}
              className="hidden text-[#D3DDD9] hover:text-white focus:outline-none focus-visible:ring-2 focus-visible:ring-[#C2D94E] rounded px-1.5 py-1 md:inline-block cursor-pointer"
            >
              Benchmarks
            </button>
            <Button
              variant="primary"
              size="sm"
              onClick={() => onOpenApp('dashboard')}
              icon={<ArrowRight className="h-3.5 w-3.5" />}
            >
              Open Workspace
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
              Medical Record Intelligence organises fragmented multi-facility medical records into chronological, source-linked, reviewable patient timelines—surfacing possible contradictions and missing follow-ups alongside the exact document excerpts behind them.
            </p>

            <div className="flex flex-wrap items-center gap-3 pt-1">
              <Button
                variant="primary"
                size="lg"
                onClick={() => onOpenApp('dashboard')}
                icon={<ArrowRight className="h-4 w-4" />}
              >
                Open Workspace
              </Button>
              <Button
                variant="outline-teal"
                size="lg"
                onClick={() => onOpenApp('upload')}
                icon={<FolderUp className="h-4 w-4" />}
              >
                Upload &amp; Extract Records
              </Button>
            </div>

            <p className="text-xs text-[#64736F]">
              Starts clean with zero pre-loaded patient data. Add a patient or upload a document to run extraction, normalization, and conflict checks.
            </p>
          </div>

          <div className="lg:col-span-6">
            <RecordWeave variant="hero" />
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
              <h3 className="text-base font-semibold text-[#142B29]">Create &amp; Upload</h3>
              <p className="text-xs leading-5 text-[#64736F]">
                Create a patient chart from scratch and ingest clinical notes, prescriptions, or lab reports directly into the FastAPI backend pipeline.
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
                Normalize medications and lab units, build a dated clinical timeline, and detect allergy overlaps, drug interactions, duplicates, and missing follow-ups.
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
                Verify highlighted source excerpts side by side in Error Radar and Evidence Viewer, track audit provenance, and inspect isolated evaluation metrics.
              </p>
            </div>
          </div>
        </section>

        {/* Feature Highlights */}
        <section aria-labelledby="highlights-heading" className="space-y-5">
          <div className="border-b border-[#D9E1DC] pb-3">
            <p className="font-mono text-[11px] font-semibold uppercase tracking-wider text-[#64736F]">
              Core Capabilities
            </p>
            <h2 id="highlights-heading" className="mt-1 text-2xl font-bold text-[#142B29]">
              Focused on traceability and verification
            </h2>
          </div>

          <div className="grid grid-cols-1 divide-y divide-[#E6ECE8] rounded-xl border border-[#D9E1DC] bg-white md:grid-cols-2 md:divide-x md:divide-y">
            <div className="p-5 space-y-2">
              <div className="flex items-center gap-2 text-sm font-semibold text-[#142B29]">
                <CalendarClock className="h-4 w-4 text-[#142B29]" aria-hidden="true" />
                Timeline Reconstruction
              </div>
              <p className="text-xs leading-5 text-[#64736F]">
                Combines events across facilities chronologically with structured facts, evolution history, and full document provenance.
              </p>
            </div>

            <div className="p-5 space-y-2">
              <div className="flex items-center gap-2 text-sm font-semibold text-[#142B29]">
                <AlertTriangle className="h-4 w-4 text-[#B26A00]" aria-hidden="true" />
                Deterministic Conflict Detection
              </div>
              <p className="text-xs leading-5 text-[#64736F]">
                Flags allergy conflicts, drug–drug interactions, duplicate prescriptions, contradictory diagnoses, and standardized lab anomalies.
              </p>
            </div>

            <div className="p-5 space-y-2">
              <div className="flex items-center gap-2 text-sm font-semibold text-[#142B29]">
                <HelpCircle className="h-4 w-4 text-[#64736F]" aria-hidden="true" />
                Missing Information &amp; Follow-Up Checks
              </div>
              <p className="text-xs leading-5 text-[#64736F]">
                Surfaces missing allergy histories, incomplete medication orders, and absent baseline renal labs on renally cleared drugs.
              </p>
            </div>

            <div className="p-5 space-y-2">
              <div className="flex items-center gap-2 text-sm font-semibold text-[#142B29]">
                <FileSearch className="h-4 w-4 text-[#142B29]" aria-hidden="true" />
                Evidence-Linked Explanations
              </div>
              <p className="text-xs leading-5 text-[#64736F]">
                Links every alert through Document → Fact → Issue → Decision, with highlighted source excerpts, Knowledge Graph, and audit trail.
              </p>
            </div>
          </div>
        </section>

        {/* Clear Safety Boundary Note */}
        <section aria-label="Safety notice">
          <div className="flex items-start gap-3 rounded-xl border border-dashed border-[#B5C2BC] bg-[#EEF2F4] p-5 text-xs text-[#132321]">
            <ShieldAlert className="mt-0.5 h-5 w-5 shrink-0 text-[#142B29]" aria-hidden="true" />
            <div className="space-y-1">
              <p className="font-semibold text-[#142B29]">
                Synthetic &amp; de-identified records only · Non-diagnostic clinical decision support boundary
              </p>
              <p className="leading-5 text-[#64736F]">
                Medical Record Intelligence surfaces possible record inconsistencies for review and does not diagnose, prescribe, or make clinical decisions; qualified healthcare professionals retain responsibility for all clinical judgments.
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
              <strong>Medical Record Intelligence</strong> — Evidence-First Clinical Record Review
            </span>
          </div>
          <div className="flex flex-wrap items-center gap-4">
            <button
              type="button"
              onClick={() => onOpenApp('benchmarks')}
              className="text-[#142B29] hover:underline cursor-pointer"
            >
              Validation &amp; Benchmarks
            </button>
            <Button
              variant="primary"
              size="sm"
              onClick={() => onOpenApp('dashboard')}
              icon={<ArrowRight className="h-3.5 w-3.5" />}
            >
              Open Workspace
            </Button>
          </div>
        </div>
      </footer>
    </div>
  );
}
