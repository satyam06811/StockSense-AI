import React from 'react';
import { AlertTriangle, Calendar, ShieldAlert, TrendingUp } from 'lucide-react';
import Card from '../ui/Card';
import Badge from '../ui/Badge';

export default function ForecastSummarySection({
  horizonSummaries,
  selectedHorizon,
  reliabilityAssessment,
  limitations,
}) {
  return (
    <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
      {/* 7 / 30 / 60 Day Forecast Summary Cards */}
      <Card
        title="Multi-Horizon Forecast Summary"
        subtitle={reliabilityAssessment}
        className="lg:col-span-7"
        action={<Badge variant="info">7d / 30d / 60d</Badge>}
      >
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
          {horizonSummaries.map((h) => {
            const isActive = h.horizon_days === selectedHorizon;
            return (
              <div
                key={h.horizon_days}
                className={`rounded-xl border p-4 transition-colors ${
                  isActive
                    ? 'border-[#6366F1] bg-indigo-50/40'
                    : 'border-[#E2E8F0] bg-[#F8FAFC]'
                }`}
              >
                <div className="flex items-center justify-between">
                  <span className="text-xs font-semibold text-[#64748B]">
                    {h.horizon_days}-Day Outlook
                  </span>
                  <Calendar className="h-3.5 w-3.5 text-[#6366F1]" />
                </div>
                <p className="mt-2 text-2xl font-bold text-[#111827]">
                  {h.total_predicted_units.toLocaleString()}
                </p>
                <p className="text-[11px] text-[#64748B]">
                  projected units total
                </p>
                <div className="mt-3 space-y-1 border-t border-slate-200/70 pt-2.5 text-[11px] text-[#64748B]">
                  <div className="flex justify-between">
                    <span>Avg / Day</span>
                    <span className="font-mono font-semibold text-[#111827]">
                      {h.avg_daily_units}
                    </span>
                  </div>
                  <div className="flex justify-between">
                    <span>Peak Day</span>
                    <span className="font-mono text-[#111827]">
                      {h.peak_day} ({h.peak_day_units})
                    </span>
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      </Card>

      {/* Model Limitations & Assumptions */}
      <Card
        title="Model Limitations & Evaluation Notes"
        subtitle="Transparent uncertainty disclosures (forecasts are probabilistic estimates)"
        className="lg:col-span-5"
        action={
          <Badge variant="warning">
            <AlertTriangle className="h-3 w-3" />
            <span>Disclosures</span>
          </Badge>
        }
      >
        <ul className="space-y-2.5">
          {limitations.map((note, idx) => (
            <li
              key={idx}
              className="flex items-start gap-2.5 rounded-lg border border-amber-200/80 bg-amber-50/40 px-3 py-2.5 text-xs leading-relaxed text-[#64748B]"
            >
              {idx === 0 ? (
                <ShieldAlert className="mt-0.5 h-3.5 w-3.5 shrink-0 text-amber-600" />
              ) : (
                <TrendingUp className="mt-0.5 h-3.5 w-3.5 shrink-0 text-amber-600" />
              )}
              <span>{note}</span>
            </li>
          ))}
        </ul>
      </Card>
    </div>
  );
}
