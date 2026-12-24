import React from 'react';

export function Skeleton({ className = '' }) {
  return (
    <div
      className={`animate-pulse rounded-md bg-slate-200/75 ${className}`}
      aria-hidden="true"
    />
  );
}

export function CardSkeleton({ lines = 3 }) {
  return (
    <div className="rounded-xl border border-[#E2E8F0] bg-white p-5 shadow-card">
      <Skeleton className="h-3.5 w-28" />
      <Skeleton className="mt-3 h-7 w-20" />
      <div className="mt-4 space-y-2 border-t border-slate-100 pt-3">
        {Array.from({ length: lines }).map((_, idx) => (
          <Skeleton key={idx} className="h-2.5 w-full" />
        ))}
      </div>
    </div>
  );
}
