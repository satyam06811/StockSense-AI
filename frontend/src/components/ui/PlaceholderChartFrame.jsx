import React from 'react';
import {
  CartesianGrid,
  ResponsiveContainer,
  XAxis,
  YAxis,
  AreaChart,
} from 'recharts';
import Badge from './Badge';

export default function PlaceholderChartFrame({
  icon: Icon,
  title,
  description,
  heightClass = 'h-64',
}) {
  return (
    <div className={`relative w-full ${heightClass}`}>
      <ResponsiveContainer width="100%" height="100%">
        <AreaChart data={[]} margin={{ top: 12, right: 16, left: 0, bottom: 8 }}>
          <CartesianGrid strokeDasharray="4 4" stroke="#e2e8f0" />
          <XAxis
            dataKey="label"
            stroke="#94a3b8"
            fontSize={11}
            tickLine={false}
          />
          <YAxis stroke="#94a3b8" fontSize={11} tickLine={false} />
        </AreaChart>
      </ResponsiveContainer>

      <div className="absolute inset-0 flex flex-col items-center justify-center rounded-lg bg-white/75 px-4 text-center backdrop-blur-[1px]">
        {Icon && (
          <div className="mb-2.5 flex h-10 w-10 items-center justify-center rounded-xl bg-slate-100 text-slate-500">
            <Icon className="h-5 w-5" />
          </div>
        )}
        <Badge variant="neutral" className="mb-2">
          Demo Chart Placeholder
        </Badge>
        <p className="text-sm font-semibold text-slate-800">{title}</p>
        <p className="mt-1 max-w-sm text-xs text-slate-500">{description}</p>
      </div>
    </div>
  );
}
