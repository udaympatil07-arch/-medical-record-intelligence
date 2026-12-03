import { CheckCircle2, Clock, FileCheck2, RefreshCw, ShieldAlert } from 'lucide-react';
import { useMediTrace } from '@/context/MediTraceContext';
import { Badge } from '@/components/ui/Badge';
import { Button } from '@/components/ui/Button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/Card';
import { EmptyState, ErrorState, LoadingState, UncertaintyNotice } from '@/components/ui/StatePanels';
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeaderCell,
  TableRow,
  TableContainer,
} from '@/components/ui/Table';
import { cn } from '@/lib/cn';

export function BenchmarksPage() {
  const {
    snapshot,
    isLiveBackend,
    isLoadingBackend,
    backendError,
    isReEvaluating,
    evaluationReport,
    referenceCoverage,
    refreshLiveBenchmarks,
    retryBackendConnection,
  } = useMediTrace();
  const metrics = snapshot.benchmarks;

  const extractionP = metrics.find((m) => m.id === 'bm-ext-p');
  const conflictR = metrics.find((m) => m.id === 'bm-conf-r');
  const evidenceCov = metrics.find((m) => m.id === 'bm-evid');
  const latency = metrics.find((m) => m.id === 'bm-lat');

  if (isLoadingBackend) {
    return (
      <LoadingState
        title="Loading validation benchmarks…"
        description="Fetching isolated ground-truth evaluation metrics from FastAPI."
      />
    );
  }

  if (backendError) {
    return (
      <ErrorState
        title="Unable to Load Evaluation Metrics"
        description={`${backendError} Start the backend server (uvicorn app.main:app --port 8000) and retry.`}
        onRetry={() => void retryBackendConnection()}
        retryLabel="Retry connection"
      />
    );
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-4 border-b border-[#D9E1DC] pb-4">
        <div>
          <p className="font-mono text-[11px] font-medium uppercase tracking-wider text-[#142B29]">
            Isolated Evaluation Suite · /api/v1/evaluation/report
          </p>
          <h1 className="mt-1 text-2xl font-bold tracking-tight text-[#142B29]">
            Validation &amp; Benchmarking
          </h1>
          <p className="mt-1 max-w-3xl text-sm text-[#64736F]">
            {evaluationReport
              ? `Measured live inside an isolated in-memory database across ${evaluationReport.patients_evaluated} synthetic evaluation cases (${evaluationReport.total_planted} planted conflicts). Never modifies your workspace database.`
              : 'No evaluation metrics have been loaded yet. Run the isolated benchmark evaluation against ground_truth.json to populate metrics.'}
          </p>
        </div>
        <div className="flex items-center gap-2">
          {isLiveBackend ? (
            <Button
              variant="outline-teal"
              size="sm"
              disabled={isReEvaluating}
              onClick={() => void refreshLiveBenchmarks(true)}
            >
              <RefreshCw className={cn('h-3.5 w-3.5', isReEvaluating && 'animate-spin')} />
              <span>{isReEvaluating ? 'Running Live Suite…' : 'Re-run Live Evaluation'}</span>
            </Button>
          ) : null}
          <Badge tone={isLiveBackend ? 'low' : 'medium'} showDefaultIcon>
            {isLiveBackend ? 'Isolated Evaluation DB' : 'Offline'}
          </Badge>
        </div>
      </div>

      {/* Persistent non-clinical-claim notice */}
      <div
        role="note"
        className="flex items-start gap-2.5 rounded-xl border border-[#F3D7A4] bg-[#FFF4E0] px-4 py-3 text-xs text-[#7D4A00]"
      >
        <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-[#B26A00]" />
        <span>
          <strong>Benchmark Disclosure:</strong>{' '}
          {evaluationReport
            ? `Isolated evaluation measured F1 ${(evaluationReport.overall_f1_score * 100).toFixed(1)}% across ${evaluationReport.patients_evaluated} synthetic cases (${evaluationReport.normal_variation_results.length} normal-variation controls).${referenceCoverage ? ` Loaded ${referenceCoverage.drugs.count} drugs, ${referenceCoverage.interactions.count} interactions, ${referenceCoverage.labs.count} lab tests.` : ''} Synthetic benchmark records only — not a medical device.`
            : 'Click "Re-run Live Evaluation" to measure conflict engine precision and recall inside an isolated evaluation database.'}
        </span>
      </div>

      {/* Calm Inline Benchmark Summary Strip */}
      <div className="grid grid-cols-2 divide-y divide-[#E6ECE8] rounded-xl border border-[#D9E1DC] bg-white sm:grid-cols-4 sm:divide-x sm:divide-y-0">
        <div className="px-5 py-4">
          <span className="flex items-center gap-1.5 text-xs font-medium text-[#64736F]">
            <FileCheck2 className="h-3.5 w-3.5 text-[#142B29]" />
            {extractionP?.name ?? 'Overall Precision'}
          </span>
          <p className="mt-1 font-mono text-xl font-bold text-[#142B29] tabular-nums">
            {extractionP?.valueLabel ?? '—'}
          </p>
          <p className="text-[11px] text-[#64736F]">
            {extractionP?.datasetScope ?? 'No run loaded'}
          </p>
        </div>
        <div className="px-5 py-4">
          <span className="flex items-center gap-1.5 text-xs font-medium text-[#64736F]">
            <CheckCircle2 className="h-3.5 w-3.5 text-[#2E7D32]" />
            {conflictR?.name ?? 'Conflict Recall'}
          </span>
          <p className="mt-1 font-mono text-xl font-bold text-[#2E7D32] tabular-nums">
            {conflictR?.valueLabel ?? '—'}
          </p>
          <p className="text-[11px] text-[#64736F]">
            {conflictR?.datasetScope ?? 'No run loaded'}
          </p>
        </div>
        <div className="px-5 py-4">
          <span className="text-xs font-medium text-[#64736F]">
            {evidenceCov?.name ?? 'Overall F1 Score'}
          </span>
          <p className="mt-1 font-mono text-xl font-bold text-[#142B29] tabular-nums">
            {evidenceCov?.valueLabel ?? '—'}
          </p>
          <p className="text-[11px] text-[#64736F]">
            {evidenceCov?.datasetScope ?? 'No run loaded'}
          </p>
        </div>
        <div className="px-5 py-4">
          <span className="flex items-center gap-1.5 text-xs font-medium text-[#64736F]">
            <Clock className="h-3.5 w-3.5 text-[#142B29]" />
            {latency?.name ?? 'Normal Controls'}
          </span>
          <p className="mt-1 font-mono text-xl font-bold text-[#142B29] tabular-nums">
            {latency?.valueLabel ?? '—'}
          </p>
          <p className="text-[11px] text-[#64736F]">
            {latency?.datasetScope ?? 'No run loaded'}
          </p>
        </div>
      </div>

      {metrics.length === 0 ? (
        <EmptyState
          title="No evaluation metrics loaded yet"
          description="Click Re-run Live Evaluation above to run ground_truth.json verification in an isolated in-memory database."
          action={
            <Button
              variant="primary"
              size="md"
              disabled={isReEvaluating}
              onClick={() => void refreshLiveBenchmarks(true)}
              icon={<RefreshCw className={cn('h-4 w-4', isReEvaluating && 'animate-spin')} />}
            >
              Run Isolated Evaluation
            </Button>
          }
        />
      ) : (
        <Card>
          <CardHeader>
            <div>
              <CardTitle>Evaluation Breakdown</CardTitle>
              <CardDescription>
                Precision, recall, F1, and normal-variation control checks returned by /api/v1/evaluation/report
              </CardDescription>
            </div>
            <Badge tone="uncertain">Isolated DB Metrics</Badge>
          </CardHeader>
          <CardContent>
            <TableContainer>
              <Table>
                <TableHead>
                  <tr>
                    <TableHeaderCell>Evaluation Metric</TableHeaderCell>
                    <TableHeaderCell>Measured Result</TableHeaderCell>
                    <TableHeaderCell>Visual Gauge</TableHeaderCell>
                    <TableHeaderCell>Counts / Target</TableHeaderCell>
                    <TableHeaderCell>Scope &amp; Notes</TableHeaderCell>
                  </tr>
                </TableHead>
                <TableBody>
                  {metrics.map((m) => {
                    const isPercent = m.unit === '%';
                    const barWidth = isPercent
                      ? Math.min(100, m.numericValue)
                      : Math.min(100, Math.round((m.numericValue / 10) * 100));
                    const isInverse = m.id === 'bm-fp';

                    return (
                      <TableRow key={m.id}>
                        <TableCell className="font-semibold text-[#142B29]">{m.name}</TableCell>
                        <TableCell className="font-mono font-semibold text-[#142B29] whitespace-nowrap">
                          {m.valueLabel}
                        </TableCell>
                        <TableCell className="min-w-[140px]">
                          <div className="h-2.5 w-full overflow-hidden rounded-full bg-[#EEF2F4]">
                            <div
                              className={cn(
                                'h-full rounded-full',
                                isInverse ? 'bg-[#B26A00]' : 'bg-[#142B29]'
                              )}
                              style={{ width: `${barWidth}%` }}
                            />
                          </div>
                        </TableCell>
                        <TableCell className="text-xs text-[#64736F] whitespace-nowrap">
                          {m.targetLabel}
                        </TableCell>
                        <TableCell className="text-xs text-[#64736F]">
                          <p className="font-medium text-[#132321]">{m.datasetScope}</p>
                          <p className="mt-0.5">{m.notes}</p>
                        </TableCell>
                      </TableRow>
                    );
                  })}
                </TableBody>
              </Table>
            </TableContainer>
          </CardContent>
        </Card>
      )}

      <UncertaintyNotice
        title="Isolated Evaluation Architecture"
        description="Evaluations execute inside a dedicated isolated in-memory database seeded from ground_truth.json so your live application database always stays clean."
      />
    </div>
  );
}
