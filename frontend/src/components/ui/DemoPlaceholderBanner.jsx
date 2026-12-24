import React from 'react';
import { Info } from 'lucide-react';
import Badge from './Badge';

export default function DemoPlaceholderBanner({
  moduleName,
  description,
  phaseLabel = 'Phase 1 Placeholder',
}) {
  return (
    <div className="flex flex-col gap-3 rounded-xl border border-indigo-200/80 bg-indigo-50/60 px-4 py-3.5 sm:flex-row sm:items-center sm:justify-between">
      <div className="flex items-start gap-3">
        <div className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-indigo-100 text-indigo-700">
          <Info className="h-4 w-4" />
        </div>
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <span className="text-sm font-semibold text-slate-900">
              {moduleName}
            </span>
            <Badge variant="indigo">{phaseLabel}</Badge>
          </div>
          <p className="mt-0.5 text-xs leading-relaxed text-slate-600">
            {description}
          </p>
        </div>
      </div>
    </div>
  );
}
