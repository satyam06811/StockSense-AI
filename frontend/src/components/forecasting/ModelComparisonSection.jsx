import React from 'react';
import { Award, CalendarClock, Cpu } from 'lucide-react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import Card from '../ui/Card';
import Badge from '../ui/Badge';

export default function ModelComparisonSection({
  modelComparison,
  splitInfo,
}) {
  const chartData = modelComparison
    .filter((m) => m.status === 'evaluated' && m.test_metrics)
    .map((m) => ({
      name: m.model_name.replace(' Regressor', '').replace(' Baseline', ''),
      MAE: m.test_metrics.mae,
      RMSE: m.test_metrics.rmse,
    }));

  return (
    <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
      {/* Model Evaluation Table */}
      <Card
        title="Model Evaluation & Comparison"
        subtitle="Chronological out-of-sample evaluation (no random shuffling)"
        className="lg:col-span-7"
        action={<Badge variant="indigo">MAE / RMSE / MAPE</Badge>}
      >
        <div className="overflow-x-auto rounded-lg border border-[#E2E8F0]">
          <table className="min-w-full divide-y divide-[#E2E8F0] text-left text-xs">
            <thead className="bg-[#F8FAFC] text-[11px] font-semibold uppercase text-[#64748B]">
              <tr>
                <th className="px-3 py-2.5">Model</th>
                <th className="px-3 py-2.5">Status</th>
                <th className="px-3 py-2.5 text-right">Val RMSE</th>
                <th className="px-3 py-2.5 text-right">Test MAE</th>
                <th className="px-3 py-2.5 text-right">Test RMSE</th>
                <th className="px-3 py-2.5 text-right">Test MAPE</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 bg-white">
              {modelComparison.map((m) => (
                <tr
                  key={m.model_key}
                  className={
                    m.is_selected_for_forecast ? 'bg-indigo-50/40' : 'hover:bg-slate-50/70'
                  }
                >
                  <td className="px-3 py-2.5">
                    <div className="flex items-center gap-2">
                      <Cpu className="h-3.5 w-3.5 shrink-0 text-[#6366F1]" />
                      <div>
                        <p className="font-semibold text-[#111827]">
                          {m.model_name}
                        </p>
                        {m.skip_reason && (
                          <p className="mt-0.5 text-[11px] text-amber-700">
                            {m.skip_reason}
                          </p>
                        )}
                        {m.test_metrics?.mape_note && (
                          <p className="mt-0.5 text-[10px] text-[#64748B]">
                            {m.test_metrics.mape_note}
                          </p>
                        )}
                      </div>
                    </div>
                  </td>
                  <td className="px-3 py-2.5">
                    {m.status === 'skipped' ? (
                      <Badge variant="warning">Skipped</Badge>
                    ) : m.is_selected_for_forecast ? (
                      <Badge variant="success">
                        <Award className="h-3 w-3" /> Active
                      </Badge>
                    ) : m.is_best_model ? (
                      <Badge variant="indigo">Best RMSE</Badge>
                    ) : (
                      <Badge variant="neutral">Evaluated</Badge>
                    )}
                  </td>
                  <td className="px-3 py-2.5 text-right font-mono text-[#64748B]">
                    {m.validation_metrics?.rmse ?? '--'}
                  </td>
                  <td className="px-3 py-2.5 text-right font-mono text-[#111827]">
                    {m.test_metrics?.mae ?? '--'}
                  </td>
                  <td className="px-3 py-2.5 text-right font-mono font-semibold text-[#111827]">
                    {m.test_metrics?.rmse ?? '--'}
                  </td>
                  <td className="px-3 py-2.5 text-right font-mono text-[#64748B]">
                    {m.test_metrics?.mape_pct !== null &&
                    m.test_metrics?.mape_pct !== undefined
                      ? `${m.test_metrics.mape_pct}%`
                      : 'N/A'}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        {/* Chronological Split Summary */}
        {splitInfo && (
          <div className="mt-4 grid grid-cols-1 gap-2.5 sm:grid-cols-3">
            <div className="rounded-lg border border-[#E2E8F0] bg-[#F8FAFC] p-3 text-xs">
              <div className="flex items-center gap-1.5 font-semibold text-[#111827]">
                <CalendarClock className="h-3.5 w-3.5 text-[#6366F1]" />
                <span>Train Split ({splitInfo.train_rows}d)</span>
              </div>
              <p className="mt-1 font-mono text-[11px] text-[#64748B]">
                {splitInfo.train_start} &rarr; {splitInfo.train_end}
              </p>
            </div>
            <div className="rounded-lg border border-[#E2E8F0] bg-[#F8FAFC] p-3 text-xs">
              <div className="flex items-center gap-1.5 font-semibold text-[#111827]">
                <CalendarClock className="h-3.5 w-3.5 text-[#06B6D4]" />
                <span>Validation Split ({splitInfo.validation_rows}d)</span>
              </div>
              <p className="mt-1 font-mono text-[11px] text-[#64748B]">
                {splitInfo.validation_start} &rarr; {splitInfo.validation_end}
              </p>
            </div>
            <div className="rounded-lg border border-[#E2E8F0] bg-[#F8FAFC] p-3 text-xs">
              <div className="flex items-center gap-1.5 font-semibold text-[#111827]">
                <CalendarClock className="h-3.5 w-3.5 text-emerald-600" />
                <span>Held-Out Test ({splitInfo.test_rows}d)</span>
              </div>
              <p className="mt-1 font-mono text-[11px] text-[#64748B]">
                {splitInfo.test_start} &rarr; {splitInfo.test_end}
              </p>
            </div>
          </div>
        )}
      </Card>

      {/* Visual Error Comparison Chart */}
      <Card
        title="Test Error Comparison (Lower is Better)"
        subtitle="Held-out chronological test set MAE & RMSE"
        className="lg:col-span-5"
      >
        {chartData.length > 0 ? (
          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={chartData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis dataKey="name" stroke="#64748B" fontSize={11} />
                <YAxis stroke="#64748B" fontSize={11} />
                <Tooltip />
                <Legend wrapperStyle={{ fontSize: '12px' }} />
                <Bar dataKey="MAE" fill="#6366F1" radius={[4, 4, 0, 0]} />
                <Bar dataKey="RMSE" fill="#06B6D4" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        ) : (
          <p className="py-8 text-center text-xs text-[#64748B]">
            No evaluated models to compare.
          </p>
        )}
      </Card>
    </div>
  );
}
