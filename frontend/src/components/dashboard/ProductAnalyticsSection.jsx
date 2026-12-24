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

const PIE_COLORS = [
  '#6366F1',
  '#06B6D4',
  '#10B981',
  '#F59E0B',
  '#8B5CF6',
  '#EC4899',
  '#64748B',
];

function SortableHeader({ label, sortKey, activeSort, onSort, align = 'left' }) {
  return (
    <th className={`px-3 py-2.5 ${align === 'right' ? 'text-right' : 'text-left'}`}>
      <button
        type="button"
        onClick={() => onSort(sortKey)}
        className={`inline-flex items-center gap-1 font-semibold uppercase tracking-wider text-[#64748B] hover:text-[#111827] ${
          align === 'right' ? 'flex-row-reverse' : ''
        }`}
      >
        <span>{label}</span>
        <ArrowUpDown
          className={`h-3 w-3 ${
            activeSort.key === sortKey ? 'text-[#6366F1]' : 'text-slate-400'
          }`}
        />
      </button>
    </th>
  );
}

export default function ProductAnalyticsSection({ productsData, searchTerm }) {
  const [tableTab, setTableTab] = useState('top'); // 'top' | 'least'
  const [sortConfig, setSortConfig] = useState({ key: 'rank', dir: 'asc' });

  const handleSort = (key) => {
    setSortConfig((prev) => ({
      key,
      dir: prev.key === key && prev.dir === 'asc' ? 'desc' : 'asc',
    }));
  };

  const baseRows =
    tableTab === 'top'
      ? productsData?.top_selling_products || []
      : productsData?.least_selling_products || [];

  const filteredAndSortedRows = useMemo(() => {
    const q = searchTerm.trim().toLowerCase();
    const filtered = q
      ? baseRows.filter(
          (item) =>
            item.stock_code.toLowerCase().includes(q) ||
            item.description.toLowerCase().includes(q)
        )
      : baseRows;

    return [...filtered].sort((a, b) => {
      const valA = a[sortConfig.key];
      const valB = b[sortConfig.key];
      if (typeof valA === 'string' && typeof valB === 'string') {
        return sortConfig.dir === 'asc'
          ? valA.localeCompare(valB)
          : valB.localeCompare(valA);
      }
      return sortConfig.dir === 'asc' ? valA - valB : valB - valA;
    });
  }, [baseRows, searchTerm, sortConfig]);

  const comparisonData = useMemo(() => {
    return (productsData?.product_revenue_breakdown || []).slice(0, 8).map((p) => ({
      name: p.stock_code,
      label: p.description,
      revenue: p.revenue,
      units_sold: p.units_sold,
    }));
  }, [productsData]);

  const distributionData = useMemo(() => {
    const breakdown = productsData?.product_revenue_breakdown || [];
    if (breakdown.length === 0) return [];
    const topSlices = breakdown.slice(0, 6).map((p) => ({
      name: `${p.stock_code}`,
      value: p.revenue_share_pct,
      revenue: p.revenue,
    }));
    const coveredPct = topSlices.reduce((acc, s) => acc + s.value, 0);
    if (coveredPct < 99.5) {
      topSlices.push({
        name: 'Other SKUs',
        value: Number((100 - coveredPct).toFixed(2)),
        revenue: null,
      });
    }
    return topSlices;
  }, [productsData]);

  return (
    <section aria-label="Product Analytics" className="space-y-6">
      {/* Charts Row: Product Revenue Comparison + Product Sales Distribution */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <Card
          title="Product Revenue Comparison"
          subtitle="Top SKUs ranked by ordinary sales revenue"
          className="lg:col-span-7"
          action={<Badge variant="indigo">Top SKUs</Badge>}
        >
          {comparisonData.length > 0 ? (
            <div className="h-72 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart
                  data={comparisonData}
                  margin={{ top: 10, right: 16, left: 0, bottom: 0 }}
                >
                  <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                  <XAxis dataKey="name" stroke="#64748B" fontSize={11} />
                  <YAxis
                    stroke="#64748B"
                    fontSize={11}
                    tickFormatter={(v) => formatCompactCurrency(v)}
                  />
                  <Tooltip
                    formatter={(value, name) =>
                      name === 'Revenue'
                        ? [formatCurrency(value), name]
                        : [formatNumber(value), name]
                    }
                  />
                  <Legend wrapperStyle={{ fontSize: '12px' }} />
                  <Bar
                    name="Revenue"
                    dataKey="revenue"
                    fill="#6366F1"
                    radius={[5, 5, 0, 0]}
                  />
                </BarChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <div className="flex h-72 items-center justify-center rounded-lg border border-dashed border-[#E2E8F0] bg-[#F8FAFC] text-xs text-[#64748B]">
              No product comparison data available.
            </div>
          )}
        </Card>

        <Card
          title="Product Sales Distribution"
          subtitle="Share of total revenue across leading SKUs"
          className="lg:col-span-5"
          action={
            <Badge variant="info">
              {productsData?.total_unique_products ?? 0} SKUs
            </Badge>
          }
        >
          {distributionData.length > 0 ? (
            <div className="h-72 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie
                    data={distributionData}
                    dataKey="value"
                    nameKey="name"
                    cx="50%"
                    cy="46%"
                    innerRadius={52}
                    outerRadius={82}
                    paddingAngle={2}
                  >
                    {distributionData.map((_, idx) => (
                      <Cell
                        key={`prod-slice-${idx}`}
                        fill={PIE_COLORS[idx % PIE_COLORS.length]}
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
              No product distribution data available.
            </div>
          )}
        </Card>
      </div>

      {/* Top 10 & Lowest Performing Products Searchable/Sortable Table */}
      <Card
        title="Product Rankings (Top 10 & Lowest Performing)"
        subtitle="Click any column header to sort or use the search bar to filter SKUs"
        action={
          <div className="flex gap-1 rounded-lg border border-[#E2E8F0] bg-[#F8FAFC] p-1">
            <button
              type="button"
              onClick={() => {
                setTableTab('top');
                setSortConfig({ key: 'rank', dir: 'asc' });
              }}
              className={`rounded-md px-3 py-1 text-xs font-medium transition-colors ${
                tableTab === 'top'
                  ? 'bg-white text-[#111827] shadow-card'
                  : 'text-[#64748B] hover:text-[#111827]'
              }`}
            >
              Top 10 Products
            </button>
            <button
              type="button"
              onClick={() => {
                setTableTab('least');
                setSortConfig({ key: 'rank', dir: 'asc' });
              }}
              className={`rounded-md px-3 py-1 text-xs font-medium transition-colors ${
                tableTab === 'least'
                  ? 'bg-white text-[#111827] shadow-card'
                  : 'text-[#64748B] hover:text-[#111827]'
              }`}
            >
              Lowest Performing
            </button>
          </div>
        }
      >
        {filteredAndSortedRows.length > 0 ? (
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-[#E2E8F0] text-left text-xs">
              <thead className="bg-[#F8FAFC] text-[11px]">
                <tr>
                  <SortableHeader
                    label="Rank"
                    sortKey="rank"
                    activeSort={sortConfig}
                    onSort={handleSort}
                  />
                  <SortableHeader
                    label="SKU"
                    sortKey="stock_code"
                    activeSort={sortConfig}
                    onSort={handleSort}
                  />
                  <SortableHeader
                    label="Product Name"
                    sortKey="description"
                    activeSort={sortConfig}
                    onSort={handleSort}
                  />
                  <SortableHeader
                    label="Units Sold"
                    sortKey="units_sold"
                    activeSort={sortConfig}
                    onSort={handleSort}
                    align="right"
                  />
                  <SortableHeader
                    label="Avg Price"
                    sortKey="avg_unit_price"
                    activeSort={sortConfig}
                    onSort={handleSort}
                    align="right"
                  />
                  <SortableHeader
                    label="Revenue"
                    sortKey="revenue"
                    activeSort={sortConfig}
                    onSort={handleSort}
                    align="right"
                  />
                  <SortableHeader
                    label="Share"
                    sortKey="revenue_share_pct"
                    activeSort={sortConfig}
                    onSort={handleSort}
                    align="right"
                  />
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 bg-white">
                {filteredAndSortedRows.map((p) => (
                  <tr
                    key={`${tableTab}-${p.stock_code}`}
                    className="hover:bg-slate-50/70"
                  >
                    <td className="px-3 py-2.5 font-mono text-[#64748B]">
                      #{p.rank}
                    </td>
                    <td className="px-3 py-2.5 font-mono font-medium text-[#111827]">
                      {p.stock_code}
                    </td>
                    <td className="max-w-[220px] truncate px-3 py-2.5 text-[#111827]">
                      {p.description}
                    </td>
                    <td className="px-3 py-2.5 text-right font-mono text-[#111827]">
                      {formatNumber(p.units_sold)}
                    </td>
                    <td className="px-3 py-2.5 text-right font-mono text-[#64748B]">
                      {formatCurrency(p.avg_unit_price)}
                    </td>
                    <td className="px-3 py-2.5 text-right font-mono font-semibold text-[#111827]">
                      {formatCurrency(p.revenue)}
                    </td>
                    <td className="px-3 py-2.5 text-right text-[#64748B]">
                      {p.revenue_share_pct}%
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <p className="py-8 text-center text-xs text-[#64748B]">
            No products match your search or active filters.
          </p>
        )}
      </Card>
    </section>
  );
}
