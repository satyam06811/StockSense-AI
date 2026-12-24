import React from 'react';

export default function StatCard({
  label,
  value = '--',
  hint = 'Awaiting dataset',
  icon: Icon,
  tag = 'Demo Data',
  accent = 'indigo',
}) {
  const iconStyle =
    accent === 'cyan'
      ? 'bg-cyan-50 text-[#06B6D4] ring-1 ring-cyan-100'
      : 'bg-indigo-50 text-[#6366F1] ring-1 ring-indigo-100';

  return (
    <div className="group rounded-xl border border-[#E2E8F0] bg-white p-5 shadow-card transition-all duration-200 hover:-translate-y-0.5 hover:border-slate-300 hover:shadow-card-hover">
      <div className="flex items-start justify-between gap-3">
        <div>
          <p className="text-xs font-medium uppercase tracking-wider text-[#64748B]">
            {label}
          </p>
          <p className="mt-2 text-2xl font-bold tracking-tight text-[#111827]">
            {value}
          </p>
        </div>
        {Icon && (
          <div
            className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-lg transition-transform duration-200 group-hover:scale-105 ${iconStyle}`}
          >
            <Icon className="h-5 w-5" />
          </div>
        )}
      </div>
      <div className="mt-3 flex items-center justify-between gap-2 border-t border-slate-100 pt-3">
        <span className="text-xs text-[#64748B]">{hint}</span>
        {tag && (
          <span className="rounded-md border border-[#E2E8F0] bg-slate-50 px-2 py-0.5 text-[11px] font-medium text-[#64748B]">
            {tag}
          </span>
        )}
      </div>
    </div>
  );
}
