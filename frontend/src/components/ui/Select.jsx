import React from 'react';
import { ChevronDown } from 'lucide-react';

export default function Select({
  id,
  label,
  options = [],
  value,
  onChange,
  icon: Icon,
  className = '',
  ...props
}) {
  const selectId = id || props.name;

  return (
    <div className={className}>
      {label && (
        <label
          htmlFor={selectId}
          className="mb-1 block text-xs font-medium text-[#64748B]"
        >
          {label}
        </label>
      )}
      <div className="relative">
        {Icon && (
          <Icon className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-[#64748B]" />
        )}
        <select
          id={selectId}
          value={value}
          onChange={onChange}
          className={`w-full appearance-none rounded-lg border border-[#E2E8F0] bg-white py-2 pr-8 text-xs font-medium text-[#111827] shadow-card transition-colors hover:border-slate-300 focus:border-[#6366F1] focus:outline-none focus:ring-2 focus:ring-[#6366F1]/20 sm:text-sm ${
            Icon ? 'pl-9' : 'pl-3'
          }`}
          {...props}
        >
          {options.map((opt) => (
            <option key={opt.value} value={opt.value}>
              {opt.label}
            </option>
          ))}
        </select>
        <ChevronDown className="pointer-events-none absolute right-2.5 top-1/2 h-4 w-4 -translate-y-1/2 text-[#64748B]" />
      </div>
    </div>
  );
}
