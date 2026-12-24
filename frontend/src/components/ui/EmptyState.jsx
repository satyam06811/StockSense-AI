import React from 'react';

export default function EmptyState({
  icon: Icon,
  title,
  description,
  action,
  badgeText = 'Demo Placeholder',
}) {
  return (
    <div className="flex flex-col items-center justify-center rounded-xl border border-dashed border-slate-300 bg-slate-50/70 px-6 py-10 text-center">
      {Icon && (
        <div className="mb-3 flex h-11 w-11 items-center justify-center rounded-xl bg-white text-slate-500 shadow-sm ring-1 ring-slate-200">
          <Icon className="h-5 w-5" />
        </div>
      )}
      {badgeText && (
        <span className="mb-2 inline-flex items-center rounded-full bg-slate-200/70 px-2.5 py-0.5 text-[11px] font-medium text-slate-700">
          {badgeText}
        </span>
      )}
      <h4 className="text-sm font-semibold text-slate-900">{title}</h4>
      <p className="mt-1 max-w-md text-xs leading-relaxed text-slate-500">
        {description}
      </p>
      {action && <div className="mt-4">{action}</div>}
    </div>
  );
}
