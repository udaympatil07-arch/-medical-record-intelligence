import { useState } from 'react';
import {
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  Eye,
  HelpCircle,
  PlayCircle,
  SearchCheck,
  XCircle,
} from 'lucide-react';
import { useMediTrace } from '@/context/MediTraceContext';
import type { NavRouteId } from '@/components/layout/AppShell';
import { Badge } from '@/components/ui/Badge';
import { Button } from '@/components/ui/Button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/Card';
import { UncertaintyNotice } from '@/components/ui/StatePanels';
import { Tabs, type TabOption } from '@/components/ui/Tabs';
import { cn } from '@/lib/cn';

type ScenarioTab = 'near-miss' | 'detective';

export function ScenariosPage({ onNavigate }: { onNavigate: (route: NavRouteId) => void }) {
  const { snapshot, setActivePatientId, setSelectedDocumentId, setSelectedAlertId } = useMediTrace();
  const [tab, setTab] = useState<ScenarioTab>('near-miss');
  const [stepIdx, setStepIdx] = useState(0);
  const [answers, setAnswers] = useState<Record<string, string>>({});

  const scenario = snapshot.nearMissScenario;
  const activeStep = scenario.steps[stepIdx] ?? scenario.steps[0];

  const tabs: TabOption<ScenarioTab>[] = [
    { id: 'near-miss', label: 'Near-Miss Replay', icon: <PlayCircle className="h-3.5 w-3.5" /> },
    { id: 'detective', label: "Judge's Detective Challenge", count: snapshot.detectiveCases.length, icon: <SearchCheck className="h-3.5 w-3.5" /> },
  ];

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-4 border-b border-[#D9E1DC] pb-4">
        <div>
          <p className="font-mono text-[11px] font-medium uppercase tracking-wider text-[#142B29]">
            Fictional Walkthroughs · Educational Scenarios
          </p>
          <h1 className="mt-1 text-2xl font-bold tracking-tight text-[#142B29]">
            Near-Miss Replay &amp; Detective Challenge
          </h1>
          <p className="mt-1 text-sm text-[#64736F]">
            Explore how fragmented records conceal discrepancies and test spotting planted discrepancies across synthetic cases.
          </p>
        </div>
        <Badge tone="medium">Fictional Scenarios</Badge>
      </div>

      <Tabs tabs={tabs} activeTab={tab} onChange={setTab} />

      {tab === 'near-miss' ? (
        <Card>
          <CardHeader>
            <div>
              <CardTitle>{scenario.title}</CardTitle>
              <CardDescription>{scenario.subtitle}</CardDescription>
            </div>
            <Badge tone="uncertain">{scenario.disclaimer}</Badge>
          </CardHeader>
          <CardContent className="space-y-5">
            {/* Step Progress Pills */}
            <div className="flex flex-wrap gap-2">
              {scenario.steps.map((st, idx) => (
                <button
                  key={st.stepNumber}
                  type="button"
                  onClick={() => setStepIdx(idx)}
                  className={cn(
                    'rounded-lg border px-3 py-1.5 text-xs font-medium transition-colors cursor-pointer',
                    idx === stepIdx
                      ? 'border-[#AFC63E] bg-[#C2D94E] text-[#132321]'
                      : 'border-[#D9E1DC] bg-[#F4F7F4] text-[#142B29] hover:border-[#142B29]'
                  )}
                >
                  Step {st.stepNumber}: {st.title.slice(0, 28)}…
                </button>
              ))}
            </div>

            <div className="rounded-xl border border-[#D9E1DC] bg-[#F9FBF9] p-5 space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <span className="font-mono text-xs font-semibold text-[#142B29]">
                    STEP {activeStep.stepNumber} OF {scenario.steps.length} • {activeStep.setting}
                  </span>
                  <h2 className="mt-0.5 text-lg font-bold text-[#142B29]">{activeStep.title}</h2>
                </div>
                <Button
                  variant="outline-teal"
                  size="sm"
                  onClick={() => {
                    setActivePatientId(scenario.patientId);
                    setSelectedDocumentId(activeStep.evidenceDocId);
                    onNavigate('evidence');
                  }}
                  icon={<Eye className="h-3.5 w-3.5" />}
                >
                  Open Source Page (p.{activeStep.evidencePage})
                </Button>
              </div>

              <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
                <div className="rounded-lg border border-[#F5C2BF] bg-[#FDECEA]/70 p-4">
                  <p className="text-xs font-semibold uppercase tracking-wide text-[#9E1C1C]">
                    How a Discrepancy Could Be Overlooked
                  </p>
                  <p className="mt-1.5 text-xs leading-5 text-[#7F1D1D]">
                    {activeStep.whatHappensWithoutTrace}
                  </p>
                </div>
                <div className="rounded-lg border border-[#C4CFC9] bg-[#F4F7F4] p-4">
                  <p className="text-xs font-semibold uppercase tracking-wide text-[#142B29]">
                    Where MediTrace Surfaces Evidence
                  </p>
                  <p className="mt-1.5 text-xs leading-5 text-[#132321]">
                    {activeStep.howMediTraceSurfacesIt}
                  </p>
                </div>
              </div>

              <div className="rounded-lg border border-[#E6ECE8] bg-white p-3.5">
                <p className="text-[11px] font-semibold uppercase text-[#64736F]">
                  Supporting Source Passage ({activeStep.evidenceDocId}, p.{activeStep.evidencePage})
                </p>
                <p className="mt-1.5 inline-block rounded bg-[#FFF0A6] px-2 py-1 font-mono text-xs text-[#132321]">
                  &ldquo;{activeStep.highlightedExcerpt}&rdquo;
                </p>
              </div>
            </div>

            <div className="flex items-center justify-between">
              <Button
                variant="secondary"
                size="sm"
                disabled={stepIdx === 0}
                onClick={() => setStepIdx((i) => Math.max(0, i - 1))}
                icon={<ChevronLeft className="h-4 w-4" />}
              >
                Previous Step
              </Button>
              <Button
                variant="primary"
                size="sm"
                disabled={stepIdx >= scenario.steps.length - 1}
                onClick={() => setStepIdx((i) => Math.min(scenario.steps.length - 1, i + 1))}
                icon={<ChevronRight className="h-4 w-4" />}
              >
                Next Step
              </Button>
            </div>
          </CardContent>
        </Card>
      ) : (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
          {snapshot.detectiveCases.map((dc) => {
            const chosenId = answers[dc.id];
            const chosenOpt = dc.options.find((o) => o.id === chosenId);
            return (
              <Card key={dc.id}>
                <CardHeader>
                  <div>
                    <CardTitle>{dc.title}</CardTitle>
                    <CardDescription className="mt-1">{dc.briefing}</CardDescription>
                  </div>
                  <HelpCircle className="h-4 w-4 text-[#142B29]" />
                </CardHeader>
                <CardContent className="space-y-3">
                  <p className="text-xs font-semibold text-[#142B29]">{dc.question}</p>
                  <div className="space-y-2">
                    {dc.options.map((opt) => {
                      const isChosen = chosenId === opt.id;
                      return (
                        <button
                          key={opt.id}
                          type="button"
                          onClick={() => setAnswers((prev) => ({ ...prev, [dc.id]: opt.id }))}
                          className={cn(
                            'w-full rounded-lg border p-3 text-left text-xs transition-all cursor-pointer',
                            isChosen
                              ? opt.isTarget
                                ? 'border-[#2E7D32] bg-[#E8F5E9]'
                                : 'border-[#C62828] bg-[#FDECEA]'
                              : 'border-[#D9E1DC] bg-white hover:border-[#142B29]'
                          )}
                        >
                          <div className="flex items-start gap-2">
                            {isChosen ? (
                              opt.isTarget ? (
                                <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-[#2E7D32]" />
                              ) : (
                                <XCircle className="mt-0.5 h-4 w-4 shrink-0 text-[#C62828]" />
                              )
                            ) : null}
                            <span className="font-medium text-[#132321]">{opt.label}</span>
                          </div>
                        </button>
                      );
                    })}
                  </div>

                  {chosenOpt ? (
                    <div
                      className={cn(
                        'rounded-lg border p-3 text-xs',
                        chosenOpt.isTarget
                          ? 'border-[#BBE0BE] bg-[#E8F5E9] text-[#1E5622]'
                          : 'border-[#F5C2BF] bg-[#FDECEA] text-[#9E1C1C]'
                      )}
                    >
                      <p>{chosenOpt.explanation}</p>
                      <div className="mt-2">
                        <Button
                          variant="outline-teal"
                          size="sm"
                          onClick={() => {
                            setActivePatientId(dc.patientId);
                            setSelectedAlertId(dc.relatedAlertId);
                            onNavigate('radar');
                          }}
                        >
                          Inspect Matching Alert in Radar
                        </Button>
                      </div>
                    </div>
                  ) : null}
                </CardContent>
              </Card>
            );
          })}
        </div>
      )}

      <UncertaintyNotice
        title="Fictional Scenario Disclaimer"
        description="Near-Miss Replay and Detective Challenge cases use synthetic fictional records to demonstrate provenance and reconciliation UX. They do not represent real clinical outcomes."
      />
    </div>
  );
}
