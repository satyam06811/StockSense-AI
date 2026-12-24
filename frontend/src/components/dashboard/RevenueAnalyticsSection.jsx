import React, { useState } from 'react';
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import Card from '../ui/Card';
import Badge from '../ui/Badge';
import { formatCompactCurrency, formatCurrency } from '../../utils/formatters';

const SERIES_TABS = [
  { id: 'daily', label: 'Daily' },
  { id: 'weekly', label: 'Weekly' },
  { id: 'monthly', label: 'Monthly' },
];

export default function RevenueAnalyticsSection({
  dailySeries,
  weeklySeries,
  monthlySeries,
}) {
  const [activeTab, setActiveTab] = useState('daily');
  const [growthTab, setGrowthTab] = useState('monthly');

  const activeSeries =
    activeTab === 'daily'
      ? dailySeries
      : activeTab === 'weekly'
        ? weeklySeries
        : monthlySeries;

  const growthSource =
    growthTab === 'monthly'
      ? monthlySeries
      : growthTab === 'weekly'
        ? weeklySeries
        : dailySeries;

  const growthData = (growthSource || []).filter(
    (item) => item.revenue_growth_pct !== null && item.revenue_growth_pct !== undefined
  );

  return (
    <section aria-label="Revenue Analytics" className="grid grid-cols-1 gap-6 lg:grid-cols-12">
      {/* Daily / Weekly / Monthly Revenue Trajectory */}
      <Card
        title="Revenue Trajectory"
        subtitle="Daily, weekly, and monthly ordinary sales revenue & order count"
        className="lg:col-span-7"
        action={
          <div className="flex gap-1 rounded-lg border border-[#E2E8F0] bg-[#F8FAFC] p-1">
            {SERIES_TABS.map((tab) => (
              <button
                key={tab.id}
                type="button"
                onClick={() => setActiveTab(tab.id)}
                className={`rounded-md px-2.5 py-1 text-xs font-medium transition-colors ${
                  activeTab === tab.id
                    ? 'bg-white text-[#111827] shadow-card'
                    : 'text-[#64748B] hover:text-[#111827]'
                }`}
              >
                {tab.label}
              </button>
            ))}
          </div>
        }
      >
        {activeSeries && activeSeries.length > 0 ? (
          <div className="h-72 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart
                data={activeSeries}
                margin={{ top: 10, right: 16, left: 0, bottom: 0 }}
              >
                <defs>
                  <linearGradient id="dashRevArea" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#6366F1" stopOpacity={0.28} />
                    <stop offset="95%" stopColor="#6366F1" stopOpacity={0} />
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis dataKey="period" stroke="#64748B" fontSize={11} />
                <YAxis
                  stroke="#64748B"
                  fontSize={11}
                  tickFormatter={(v) => formatCompactCurrency(v)}
                />
                <Tooltip
                  formatter={(value, name) =>
                    name === 'Revenue'
                      ? [formatCurrency(value), name]
                      : [value, name]
                  }
                />
                <Legend wrapperStyle={{ fontSize: '12px' }} />
                <Area
                  name="Revenue"
                  type="monotone"
                  dataKey="revenue"
                  stroke="#6366F1"
                  strokeWidth={2}
                  fillOpacity={1}
                  fill="url(#dashRevArea)"
                />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        ) : (
          <div className="flex h-72 items-center justify-center rounded-lg border border-dashed border-[#E2E8F0] bg-[#F8FAFC] text-xs text-[#64748B]">
            No {activeTab} revenue records for the selected filters.
          </div>
        )}
      </Card>

      {/* Period-over-Period Revenue Growth Chart */}
      <Card
        title="Revenue Growth (%)"
        subtitle="Period-over-period growth computed via SQL LAG()"
        className="lg:col-span-5"
        action={
          <div className="flex items-center gap-2">
            <div className="flex gap-1 rounded-lg border border-[#E2E8F0] bg-[#F8FAFC] p-1">
              {SERIES_TABS.map((tab) => (
                <button
                  key={tab.id}
                  type="button"
                  onClick={() => setGrowthTab(tab.id)}
                  className={`rounded-md px-2 py-1 text-[11px] font-medium transition-colors ${
                    growthTab === tab.id
                      ? 'bg-white text-[#111827] shadow-card'
                      : 'text-[#64748B] hover:text-[#111827]'
                  }`}
                >
                  {tab.label}
                </button>
              ))}
            </div>
          </div>
        }
      >
        {growthData.length > 0 ? (
          <div className="h-72 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart
                data={growthData}
                margin={{ top: 10, right: 12, left: 0, bottom: 0 }}
              >
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis dataKey="period" stroke="#64748B" fontSize={11} />
                <YAxis
                  stroke="#64748B"
                  fontSize={11}
                  tickFormatter={(v) => `${v}%`}
                />
                <ReferenceLine y={0} stroke="#94A3B8" strokeDasharray="3 3" />
                <Tooltip formatter={(val) => [`${val}%`, 'Revenue Growth']} />
                <Legend wrapperStyle={{ fontSize: '12px' }} />
                <Bar
                  name="Growth %"
                  dataKey="revenue_growth_pct"
                  radius={[4, 4, 0, 0]}
                >
                  {growthData.map((entry, idx) => (
                    <Cell
                      key={`growth-${idx}`}
                      fill={
                        entry.revenue_growth_pct >= 0 ? '#10B981' : '#F43F5E'
                      }
                    />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        ) : (
          <div className="flex h-72 flex-col items-center justify-center rounded-lg border border-dashed border-[#E2E8F0] bg-[#F8FAFC] px-4 text-center">
            <Badge variant="neutral" className="mb-2">
              Need 2+ Periods
            </Badge>
            <p className="text-xs text-[#64748B]">
              At least two {growthTab} periods are required to plot revenue
              growth percentage.
            </p>
          </div>
        )}
      </Card>
    </section>
  );
}
