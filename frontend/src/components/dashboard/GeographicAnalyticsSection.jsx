import React, { useMemo, useState } from 'react';
import { ArrowUpDown } from 'lucide-react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import Card from '../ui/Card';
import Badge from '../ui/Badge';
import {
  formatCompactCurrency,
  formatCurrency,
  formatNumber,
} from '../../utils/formatters';

const COUNTRY_COLORS = [
  '#06B6D4',
  '#6366F1',
  '#10B981',
  '#F59E0B',
  '#8B5CF6',
  '#EC4899',
  '#64748B',
];

export default function GeographicAnalyticsSection({
  countryData,
  searchTerm,
}) {
  const [sortConfig, setSortConfig] = useState({ key: 'revenue', dir: 'desc' });

  const countries = countryData?.countries || [];

  const handleSort = (key) => {
    setSortConfig((prev) => ({
      key,
      dir: prev.key === key && prev.dir === 'asc' ? 'desc' : 'asc',
    }));
  };

  const filteredCountries = useMemo(() => {
    const q = searchTerm.trim().toLowerCase();
    const list = q
      ? countries.filter((c) => c.country.toLowerCase().includes(q))
      : countries;

    return [...list].sort((a, b) => {
      const valA = a[sortConfig.key];
      const valB = b[sortConfig.key];
      if (typeof valA === 'string' && typeof valB === 'string') {
        return sortConfig.dir === 'asc'
          ? valA.localeCompare(valB)
          : valB.localeCompare(valA);
      }
      return sortConfig.dir === 'asc' ? valA - valB : valB - valA;
    });
  }, [countries, searchTerm, sortConfig]);

  const distributionSlices = useMemo(() => {
    if (countries.length === 0) return [];
    const top = countries.slice(0, 6).map((c) => ({
      name: c.country,
      value: c.revenue_share_pct,
      revenue: c.revenue,
    }));
    const covered = top.reduce((acc, item) => acc + item.value, 0);
    if (covered < 99.5) {
      top.push({
        name: 'Other Countries',
        value: Number((100 - covered).toFixed(2)),
        revenue: null,
      });
    }
    return top;
  }, [countries]);

  return (
    <section aria-label="Geographic Analytics" className="space-y-6">
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <Card
          title="Country-wise Sales"
          subtitle="Top markets by verified ordinary sales revenue"
          className="lg:col-span-7"
          action={
            <Badge variant="info">
              {countryData?.total_countries ?? 0} Markets
            </Badge>
          }
        >
          {countries.length > 0 ? (
            <div className="h-72 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart
                  data={countries.slice(0, 10)}
                  margin={{ top: 10, right: 16, left: 0, bottom: 0 }}
                >
                  <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                  <XAxis dataKey="country" stroke="#64748B" fontSize={11} />
                  <YAxis
                    stroke="#64748B"
                    fontSize={11}
                    tickFormatter={(v) => formatCompactCurrency(v)}
                  />
                  <Tooltip
                    formatter={(val, name) =>
                      name === 'Revenue'
                        ? [formatCurrency(val), name]
                        : [formatNumber(val), name]
                    }
                  />
                  <Legend wrapperStyle={{ fontSize: '12px' }} />
                  <Bar
                    name="Revenue"
                    dataKey="revenue"
                    fill="#06B6D4"
                    radius={[5, 5, 0, 0]}
                  />
                </BarChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <div className="flex h-72 items-center justify-center rounded-lg border border-dashed border-[#E2E8F0] bg-[#F8FAFC] text-xs text-[#64748B]">
              No geographic sales data matches the active filters.
            </div>
          )}
        </Card>

        <Card
          title="Revenue Distribution by Country"
          subtitle="Geographic share of total revenue"
          className="lg:col-span-5"
          action={<Badge variant="neutral">Share %</Badge>}
        >
          {distributionSlices.length > 0 ? (
            <div className="h-72 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie
                    data={distributionSlices}
                    dataKey="value"
                    nameKey="name"
                    cx="50%"
                    cy="46%"
                    innerRadius={52}
                    outerRadius={82}
                    paddingAngle={2}
                  >
                    {distributionSlices.map((_, idx) => (
                      <Cell
                        key={`geo-slice-${idx}`}
                        fill={COUNTRY_COLORS[idx % COUNTRY_COLORS.length]}
                      />
                    ))}
                  </Pie>
                  <Tooltip
                    formatter={(value, name, props) => {
                      const rev = props?.payload?.revenue;
                      return [
                        rev !== null && rev !== undefined
                          ? `${value}% (${formatCurrency(rev)})`
                          : `${value}%`,
                        name,
                      ];
                    }}
                  />
                  <Legend wrapperStyle={{ fontSize: '11px' }} />
                </PieChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <div className="flex h-72 items-center justify-center rounded-lg border border-dashed border-[#E2E8F0] bg-[#F8FAFC] text-xs text-[#64748B]">
              No country distribution data available.
            </div>
          )}
        </Card>
      </div>

      {/* Country Breakdown Table */}
      {filteredCountries.length > 0 && (
        <Card
          title="Market Breakdown Table"
          subtitle="Sortable geographic performance across orders, units, and revenue"
        >
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-[#E2E8F0] text-left text-xs">
              <thead className="bg-[#F8FAFC] text-[11px] font-semibold uppercase tracking-wider text-[#64748B]">
                <tr>
                  {[
                    { key: 'country', label: 'Country', align: 'left' },
                    { key: 'orders', label: 'Orders', align: 'right' },
                    { key: 'units_sold', label: 'Units Sold', align: 'right' },
                    {
                      key: 'unique_customers',
                      label: 'Customers',
                      align: 'right',
                    },
                    { key: 'revenue', label: 'Revenue', align: 'right' },
                    { key: 'revenue_share_pct', label: 'Share', align: 'right' },
                  ].map((col) => (
                    <th
                      key={col.key}
                      className={`px-3.5 py-2.5 ${
                        col.align === 'right' ? 'text-right' : 'text-left'
                      }`}
                    >
                      <button
                        type="button"
                        onClick={() => handleSort(col.key)}
                        className={`inline-flex items-center gap-1 hover:text-[#111827] ${
                          col.align === 'right' ? 'flex-row-reverse' : ''
                        }`}
                      >
                        <span>{col.label}</span>
                        <ArrowUpDown className="h-3 w-3 text-slate-400" />
                      </button>
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 bg-white">
                {filteredCountries.map((c) => (
                  <tr key={c.country} className="hover:bg-slate-50/70">
                    <td className="px-3.5 py-2.5 font-medium text-[#111827]">
                      {c.country}
                    </td>
                    <td className="px-3.5 py-2.5 text-right font-mono">
                      {formatNumber(c.orders)}
                    </td>
                    <td className="px-3.5 py-2.5 text-right font-mono">
                      {formatNumber(c.units_sold)}
                    </td>
                    <td className="px-3.5 py-2.5 text-right font-mono text-[#64748B]">
                      {formatNumber(c.unique_customers)}
                    </td>
                    <td className="px-3.5 py-2.5 text-right font-mono font-semibold text-[#111827]">
                      {formatCurrency(c.revenue)}
                    </td>
                    <td className="px-3.5 py-2.5 text-right text-[#64748B]">
                      {c.revenue_share_pct}%
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      )}
    </section>
  );
}
