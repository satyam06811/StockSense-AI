import React from 'react';

const VARIANT_CLASSES = {
  neutral: 'bg-slate-100 text-[#64748B] border-[#E2E8F0]',
  info: 'bg-cyan-50 text-cyan-700 border-cyan-200',
  success: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  warning: 'bg-amber-50 text-amber-700 border-amber-200',
  danger: 'bg-rose-50 text-rose-700 border-rose-200',
  indigo: 'bg-indigo-50 text-[#6366F1] border-indigo-200',
};

export default function Badge({ children, variant = 'neutral', className = '' }) {
  const variantClass = VARIANT_CLASSES[variant] || VARIANT_CLASSES.neutral;

  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-medium ${variantClass} ${className}`}
    >
      {children}
    </span>
  );
}
