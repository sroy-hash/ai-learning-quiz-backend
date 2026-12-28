import { useParams } from 'react-router-dom';
import { Play, ShieldCheck } from 'lucide-react';
import { CourseLayout } from '@/layouts/CourseLayout';
import { useAppData } from '@/context/AppDataContext';

export function AIQualityReport() {
  const { id = 'c1' } = useParams();
  const { orgEvaluationRuns, addEvaluationRun, isReadOnly } = useAppData();
  const runs = orgEvaluationRuns;
  const latest = runs[runs.length - 1];

  return (
    <CourseLayout>
      <div className="meridian-enter max-w-[1400px] mx-auto px-4 sm:px-6 lg:px-8 py-6 flex flex-col gap-6">
        <section className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <span className="inline-flex items-center gap-1.5 font-label text-label-sm text-secondary">
              <ShieldCheck className="w-4 h-4" /> Grounding &amp; Quiz Generation Benchmark
            </span>
            <h2 className="font-headline text-headline-md text-on-surface mt-0.5">AI Quality Report</h2>
            <p className="font-body text-body-sm text-on-surface-variant">
              Track faithfulness, distractor quality, hallucination rate, and response latency across evaluation runs.
            </p>
          </div>
          <button
            type="button"
            disabled={isReadOnly}
            onClick={() => addEvaluationRun(id)}
            className="inline-flex items-center gap-2 px-4 py-2 rounded bg-primary text-on-primary font-label text-label-md hover:bg-on-primary-container cursor-pointer"
          >
            <Play className="w-4 h-4 fill-current" />
            Run Evaluation Suite
          </button>
        </section>

        {latest && (
          <section className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            <div className="bg-surface-container-lowest border border-outline-variant rounded-md p-5">
              <span className="font-label text-label-sm text-on-surface-variant">Composite Score</span>
              <p className="font-display text-headline-lg text-primary tabular-nums mt-1">{latest.compositeScore}%</p>
            </div>
            <div className="bg-surface-container-lowest border border-outline-variant rounded-md p-5">
              <span className="font-label text-label-sm text-on-surface-variant">Faithfulness</span>
              <p className="font-display text-headline-lg text-success tabular-nums mt-1">{latest.faithfulness}%</p>
            </div>
            <div className="bg-surface-container-lowest border border-outline-variant rounded-md p-5">
              <span className="font-label text-label-sm text-on-surface-variant">Hallucination Rate</span>
              <p className="font-display text-headline-lg text-warning tabular-nums mt-1">{latest.hallucinationRate}%</p>
            </div>
            <div className="bg-surface-container-lowest border border-outline-variant rounded-md p-5">
              <span className="font-label text-label-sm text-on-surface-variant">P95 Latency</span>
              <p className="font-display text-headline-lg text-secondary tabular-nums mt-1">{latest.p95Latency}s</p>
            </div>
          </section>
        )}

        <section className="bg-surface-container-lowest border border-outline-variant rounded-md overflow-hidden shadow-sm">
          <div className="px-5 py-4 border-b border-outline-variant">
            <h3 className="font-title text-title-md text-on-surface">Evaluation History</h3>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full min-w-[680px] text-left border-collapse">
              <thead>
                <tr className="bg-surface-container-low border-b border-outline-variant font-label text-label-sm text-on-surface-variant">
                  <th className="px-5 py-3">Run</th>
                  <th className="px-5 py-3">Date</th>
                  <th className="px-5 py-3">Prompts</th>
                  <th className="px-5 py-3">Faithfulness</th>
                  <th className="px-5 py-3">Distractor Quality</th>
                  <th className="px-5 py-3">Hallucination</th>
                  <th className="px-5 py-3">Mean / P95</th>
                  <th className="px-5 py-3">Composite</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-outline-variant">
                {[...runs].reverse().map((r) => (
                  <tr key={r.id} className="hover:bg-surface-container-low/40">
                    <td className="px-5 py-3 font-mono text-mono-sm text-primary">#{r.runNumber}</td>
                    <td className="px-5 py-3 font-body text-body-sm text-on-surface">{r.timestamp}</td>
                    <td className="px-5 py-3 font-body text-body-sm tabular-nums">{r.promptsCount}</td>
                    <td className="px-5 py-3 font-label text-label-md text-success tabular-nums">{r.faithfulness}%</td>
                    <td className="px-5 py-3 font-body text-body-sm tabular-nums">{r.distractorQuality}%</td>
                    <td className="px-5 py-3 font-body text-body-sm tabular-nums">{r.hallucinationRate}%</td>
                    <td className="px-5 py-3 font-mono text-mono-sm text-on-surface-variant">{r.meanLatency}s / {r.p95Latency}s</td>
                    <td className="px-5 py-3 font-display text-title-md text-primary tabular-nums">{r.compositeScore}%</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      </div>
    </CourseLayout>
  );
}
