import { useState } from 'react';
import {
  AlertOctagon,
  Ambulance,
  Building2,
  CheckCircle2,
  Clock,
  HeartPulse,
  Hospital,
  Radio,
  ShieldAlert,
  Siren,
} from 'lucide-react';
import { useMediTrace } from '@/context/MediTraceContext';
import type { NavRouteId } from '@/components/layout/AppShell';
import { Badge } from '@/components/ui/Badge';
import { Button } from '@/components/ui/Button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/Card';
import { Checkbox } from '@/components/ui/FormControls';
import { useToast } from '@/components/ui/Toast';
import { cn } from '@/lib/cn';

export function GoldenBayPage({ onNavigate }: { onNavigate: (route: NavRouteId) => void }) {
  const { snapshot, setActivePatientId, setSelectedDocumentId } = useMediTrace();
  const { pushToast } = useToast();

  const scenario = snapshot.goldenBayScenario;
  const patient = snapshot.patients.find((p) => p.id === scenario.patientId) ?? snapshot.patients[0];

  const [sosActive, setSosActive] = useState(false);
  const [selectedHospitalId, setSelectedHospitalId] = useState(scenario.mockHospitals[0].id);
  const [ambulanceStepIndex, setAmbulanceStepIndex] = useState(0);
  const [prepChecks, setPrepChecks] = useState<Record<string, boolean>>({
    allergyBanner: true,
    anticoagCheck: true,
    renalUnits: false,
    quarantineNotice: false,
  });

  const selectedHospital =
    scenario.mockHospitals.find((h) => h.id === selectedHospitalId) ?? scenario.mockHospitals[0];
  const currentUpdate = scenario.ambulanceUpdates[ambulanceStepIndex] ?? scenario.ambulanceUpdates[0];

  return (
    <div className="space-y-6">
      {/* Persistent Golden Bay Simulation Warning */}
      <div
        role="alert"
        className="rounded-xl border-2 border-[#C62828] bg-[#FDECEA] px-4 py-3.5 text-[#9E1C1C]"
      >
        <div className="flex flex-wrap items-center gap-2.5">
          <AlertOctagon className="h-5 w-5 shrink-0 text-[#C62828]" />
          <p className="text-sm font-bold">
            Simulation only — no live emergency call, dispatch, GPS, hospital matching, or ambulance monitoring.
          </p>
        </div>
      </div>

      <div className="flex flex-wrap items-end justify-between gap-4 border-b border-[#D9E1DC] pb-4">
        <div>
          <p className="font-mono text-[11px] font-medium uppercase tracking-wider text-[#C62828]">
            Fictional Emergency Continuity Simulation
          </p>
          <h1 className="mt-1 text-2xl font-bold tracking-tight text-[#142B29]">
            Golden Bay Emergency Continuity
          </h1>
          <p className="mt-1 text-sm text-[#64736F]">
            Demonstrates how MediTrace&apos;s source-linked allergies, medications, and open record flags can be surfaced in a fictional emergency handover workflow.
          </p>
        </div>

        <div className="flex flex-wrap gap-2">
          <Button
            variant={sosActive ? 'secondary' : 'danger'}
            size="md"
            onClick={() => {
              setSosActive((v) => !v);
              setAmbulanceStepIndex(0);
              pushToast({
                tone: sosActive ? 'info' : 'warning',
                title: sosActive ? 'Simulated SOS reset' : 'Simulated SOS Scenario Triggered',
                description: 'Simulation only — no real emergency services were contacted.',
              });
            }}
            icon={<Siren className="h-4 w-4" />}
          >
            {sosActive ? 'Reset Simulated SOS' : 'Trigger Simulated SOS'}
          </Button>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        {/* Emergency Patient Profile */}
        <Card className="lg:col-span-5">
          <CardHeader>
            <div>
              <div className="flex items-center gap-2">
                <HeartPulse className="h-4 w-4 text-[#C62828]" />
                <CardTitle>Emergency Patient Profile (Fictional)</CardTitle>
              </div>
              <CardDescription>
                {patient.name} • {patient.mrn} • DOB {patient.dob} • Blood {patient.bloodGroup}
              </CardDescription>
            </div>
          </CardHeader>
          <CardContent className="space-y-4 text-xs">
            <div className="rounded-lg border border-[#D9E1DC] bg-[#F4F7F4] p-3">
              <p className="font-semibold text-[#142B29]">{scenario.incidentLabel}</p>
              <p className="mt-0.5 text-[#64736F]">{scenario.locationLabel}</p>
              <p className="mt-1.5 leading-5 text-[#132321]">{scenario.emergencySummary}</p>
            </div>

            <div className="rounded-lg border border-[#F5C2BF] bg-[#FDECEA] p-3">
              <p className="font-semibold text-[#9E1C1C]">Documented Allergies (Source-Linked)</p>
              <ul className="mt-1 list-disc space-y-1 pl-4 text-[#7F1D1D]">
                {scenario.criticalAllergies.map((item) => (
                  <li key={item}>{item}</li>
                ))}
              </ul>
            </div>

            <div className="rounded-lg border border-[#F3D7A4] bg-[#FFF4E0] p-3">
              <p className="font-semibold text-[#7D4A00]">Active High-Risk Medications &amp; Interactions</p>
              <ul className="mt-1 list-disc space-y-1 pl-4 text-[#7D4A00]">
                {scenario.activeHighRiskMeds.map((item) => (
                  <li key={item}>{item}</li>
                ))}
              </ul>
            </div>

            <div>
              <p className="font-semibold text-[#142B29]">Open Record Discrepancies to Flag on Arrival</p>
              <ul className="mt-1 list-disc space-y-1 pl-4 text-[#64736F]">
                {scenario.openRecordFlags.map((flag) => (
                  <li key={flag}>{flag}</li>
                ))}
              </ul>
            </div>

            <Button
              variant="outline-teal"
              size="sm"
              onClick={() => {
                setActivePatientId(patient.id);
                setSelectedDocumentId('doc-ev-1');
                onNavigate('evidence');
              }}
            >
              Inspect Source Pages for {patient.name}
            </Button>
          </CardContent>
        </Card>

        {/* Mock Hospital Matching + Ambulance Status + Pre-Arrival Prep */}
        <div className="space-y-6 lg:col-span-7">
          <Card>
            <CardHeader>
              <div className="flex items-center gap-2">
                <Hospital className="h-4 w-4 text-[#142B29]" />
                <div>
                  <CardTitle>Mock Hospital Options (Simulated Matching)</CardTitle>
                  <CardDescription>Static fictional facilities for demonstration only</CardDescription>
                </div>
              </div>
              <Badge tone="uncertain">Mock Data</Badge>
            </CardHeader>
            <CardContent className="grid grid-cols-1 gap-3 md:grid-cols-3">
              {scenario.mockHospitals.map((hosp) => {
                const selected = hosp.id === selectedHospitalId;
                return (
                  <button
                    key={hosp.id}
                    type="button"
                    onClick={() => setSelectedHospitalId(hosp.id)}
                    className={cn(
                      'rounded-xl border p-3.5 text-left transition-all cursor-pointer',
                      selected
                        ? 'border-[#142B29] bg-[#EFF5D4]/45 ring-2 ring-[#C2D94E]'
                        : 'border-[#D9E1DC] bg-white hover:border-[#BCC7C1]'
                    )}
                  >
                    <div className="flex items-center justify-between gap-1">
                      <Building2 className="h-4 w-4 text-[#142B29]" />
                      <span className="font-mono text-xs font-semibold text-[#142B29]">
                        ~{hosp.simulatedEtaMinutes} min (Mock)
                      </span>
                    </div>
                    <p className="mt-2 text-xs font-semibold text-[#142B29]">{hosp.name}</p>
                    <p className="mt-0.5 font-mono text-[11px] text-[#64736F]">
                      {hosp.distanceKm} km (Fictional)
                    </p>
                    <p className="mt-1.5 text-[11px] font-medium text-[#132321]">{hosp.simulatedBedStatus}</p>
                  </button>
                );
              })}
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <div className="flex items-center gap-2">
                <Ambulance className="h-4 w-4 text-[#142B29]" />
                <div>
                  <CardTitle>Mock Incoming Ambulance Status Updates</CardTitle>
                  <CardDescription>
                    Destination (Mock): {selectedHospital.name}
                  </CardDescription>
                </div>
              </div>
              <Badge tone={sosActive ? 'high' : 'neutral'} icon={<Radio className="h-3 w-3" />}>
                {sosActive ? 'Simulation Running' : 'Standby Simulation'}
              </Badge>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-[#D9E1DC] bg-[#F4F7F4] p-3.5">
                <div>
                  <p className="font-mono text-xs text-[#64736F]">{currentUpdate.timestampLabel}</p>
                  <p className="mt-0.5 text-sm font-semibold text-[#142B29]">
                    {currentUpdate.statusLabel}
                  </p>
                  <p className="mt-1 text-xs text-[#132321]">{currentUpdate.simulatedVitalsNote}</p>
                </div>
                <div className="text-right">
                  <span className="inline-flex items-center gap-1 font-mono text-lg font-bold text-[#142B29] tabular-nums">
                    <Clock className="h-4 w-4" />
                    {currentUpdate.etaMinutes} min
                  </span>
                  <p className="text-[11px] text-[#64736F]">Simulated ETA</p>
                </div>
              </div>

              <div className="flex flex-wrap items-center gap-2">
                {scenario.ambulanceUpdates.map((upd, idx) => (
                  <Button
                    key={upd.step}
                    variant={idx === ambulanceStepIndex ? 'primary' : 'secondary'}
                    size="sm"
                    onClick={() => {
                      setSosActive(true);
                      setAmbulanceStepIndex(idx);
                    }}
                  >
                    Stage {upd.step} ({upd.etaMinutes}m)
                  </Button>
                ))}
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <div>
                <CardTitle>Source-Linked Pre-Arrival Preparation &amp; Handover</CardTitle>
                <CardDescription>
                  Checklist linking receiving-team prep items directly to MediTrace document provenance
                </CardDescription>
              </div>
              <CheckCircle2 className="h-4 w-4 text-[#2E7D32]" />
            </CardHeader>
            <CardContent className="space-y-2.5">
              <Checkbox
                checked={prepChecks.allergyBanner}
                onChange={(e) => setPrepChecks((p) => ({ ...p, allergyBanner: e.target.checked }))}
                label="Confirm non-penicillin antibiotic policy (Penicillin urticaria documented in doc-ev-1, p.1)"
              />
              <Checkbox
                checked={prepChecks.anticoagCheck}
                onChange={(e) => setPrepChecks((p) => ({ ...p, anticoagCheck: e.target.checked }))}
                label="Order stat INR & check Clarithromycin overlap (Warfarin doc-ev-1 p.2; Clarithromycin doc-ev-3 p.2)"
              />
              <Checkbox
                checked={prepChecks.renalUnits}
                onChange={(e) => setPrepChecks((p) => ({ ...p, renalUnits: e.target.checked }))}
                label="Review creatinine shift 1.1 → 1.61 mg/dL (142 µmol/L in Spanish lab doc-ev-5, p.1)"
              />
              <Checkbox
                checked={prepChecks.quarantineNotice}
                onChange={(e) => setPrepChecks((p) => ({ ...p, quarantineNotice: e.target.checked }))}
                label="Exclude quarantined referral doc-ev-7 until demographic DOB discrepancy is resolved"
              />
            </CardContent>
          </Card>
        </div>
      </div>

      <div className="flex items-center gap-2 rounded-xl border border-[#F5C2BF] bg-[#FDECEA] px-4 py-3 text-xs font-medium text-[#9E1C1C]">
        <ShieldAlert className="h-4 w-4 shrink-0" />
        <span>
          Simulation only — no live emergency call, dispatch, GPS, hospital matching, or ambulance monitoring.
        </span>
      </div>
    </div>
  );
}
