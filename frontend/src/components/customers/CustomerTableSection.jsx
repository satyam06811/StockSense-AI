import React from 'react';
import { ArrowUpDown, Award, Download, Search } from 'lucide-react';
import Card from '../ui/Card';
import Badge from '../ui/Badge';
import Button from '../ui/Button';
import Select from '../ui/Select';
import { formatCurrency, formatNumber } from '../../utils/formatters';

function getSegmentBadgeVariant(segmentName) {
  if (segmentName === 'Champions') return 'success';
  if (segmentName === 'Loyal Customers') return 'indigo';
  if (segmentName === 'Potential Loyalists') return 'info';
  if (segmentName === 'At Risk') return 'warning';
  if (segmentName === 'Lost Customers') return 'danger';
  return 'neutral';
}

export default function CustomerTableSection({
  customers,
  totalCount,
  availableSegments,
  filters,
  onChangeFilter,
  onSort,
  offset,
  limit,
  onPageChange,
  onExportCsv,
  isExporting,
  isLoading,
}) {
  const segmentOptions = [
    { value: '', label: 'All Segments' },
    ...availableSegments.map((s) => ({ value: s, label: s })),
  ];

  const renderSortHeader = (label, key, align = 'left') => (
    <th
      className={`px-3 py-2.5 ${align === 'right' ? 'text-right' : 'text-left'}`}
    >
      <button
        type="button"
        onClick={() => onSort(key)}
        className={`inline-flex items-center gap-1 font-semibold uppercase tracking-wider text-[#64748B] hover:text-[#111827] ${
          align === 'right' ? 'flex-row-reverse' : ''
        }`}
      >
        <span>{label}</span>
        <ArrowUpDown
          className={`h-3 w-3 ${
            filters.sort_by === key ? 'text-[#6366F1]' : 'text-slate-400'
          }`}
        />
      </button>
    </th>
  );

  return (
    <Card
      title="Customer RFM & Segment Directory"
      subtitle={`${totalCount.toLocaleString()} identified customers matching active filters`}
      action={
        <Button
          variant="primary"
          size="sm"
          loading={isExporting}
          onClick={onExportCsv}
        >
          {!isExporting && <Download className="h-3.5 w-3.5" />}
          <span>Download CSV</span>
        </Button>
      }
    >
      {/* Search & Filter Controls */}
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-2.5">
          <div className="relative min-w-[220px]">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-[#64748B]" />
            <input
              type="search"
              value={filters.search}
              onChange={(e) => onChangeFilter('search', e.target.value)}
              placeholder="Search CustomerID or country..."
              aria-label="Search customers"
              className="w-full rounded-lg border border-[#E2E8F0] bg-white py-2 pl-8 pr-3 text-xs text-[#111827] placeholder-[#64748B] focus:border-[#6366F1] focus:outline-none focus:ring-2 focus:ring-[#6366F1]/20"
            />
          </div>

          <Select
            id="cust-segment-filter"
            aria-label="Filter by segment"
            value={filters.segment}
            onChange={(e) => onChangeFilter('segment', e.target.value)}
            options={segmentOptions}
            className="min-w-[175px]"
          />

          <label className="inline-flex cursor-pointer items-center gap-2 rounded-lg border border-[#E2E8F0] bg-[#F8FAFC] px-3 py-2 text-xs font-medium text-[#111827]">
            <input
              type="checkbox"
              checked={filters.high_value_only}
              onChange={(e) =>
                onChangeFilter('high_value_only', e.target.checked)
              }
              className="h-3.5 w-3.5 rounded border-[#E2E8F0] text-[#6366F1] focus:ring-[#6366F1]"
            />
            <span>High-Value Only</span>
          </label>
        </div>
      </div>

      {/* Table */}
      {isLoading ? (
        <p className="py-8 text-center text-xs text-[#64748B]">
          Loading customer RFM records...
        </p>
      ) : customers.length === 0 ? (
        <p className="rounded-lg border border-dashed border-[#E2E8F0] bg-[#F8FAFC] py-8 text-center text-xs text-[#64748B]">
          No identified customers match the selected search or segment filters.
        </p>
      ) : (
        <div className="overflow-x-auto rounded-lg border border-[#E2E8F0]">
          <table className="min-w-full divide-y divide-[#E2E8F0] text-left text-xs">
            <thead className="bg-[#F8FAFC] text-[11px]">
              <tr>
                {renderSortHeader('CustomerID', 'customer_id')}
                <th className="px-3 py-2.5 font-semibold uppercase tracking-wider text-[#64748B]">
                  Country
                </th>
                {renderSortHeader('Recency', 'recency_days', 'right')}
                {renderSortHeader('Frequency', 'frequency', 'right')}
                {renderSortHeader('Monetary', 'monetary', 'right')}
                {renderSortHeader('AOV', 'avg_order_value', 'right')}
                {renderSortHeader('RFM Score', 'rfm_total', 'right')}
                {renderSortHeader('Segment', 'segment_name')}
                <th className="px-3 py-2.5 text-center font-semibold uppercase tracking-wider text-[#64748B]">
                  Value Tier
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 bg-white">
              {customers.map((c) => (
                <tr key={c.customer_id} className="hover:bg-slate-50/70">
                  <td className="px-3 py-2.5 font-mono font-semibold text-[#111827]">
                    {c.customer_id}
                  </td>
                  <td className="px-3 py-2.5 text-[#64748B]">
                    {c.country || 'Unspecified'}
                  </td>
                  <td className="px-3 py-2.5 text-right font-mono text-[#111827]">
                    {c.recency_days}d
                  </td>
                  <td className="px-3 py-2.5 text-right font-mono text-[#111827]">
                    {formatNumber(c.frequency)}
                  </td>
                  <td className="px-3 py-2.5 text-right font-mono font-semibold text-[#111827]">
                    {formatCurrency(c.monetary)}
                  </td>
                  <td className="px-3 py-2.5 text-right font-mono text-[#64748B]">
                    {formatCurrency(c.avg_order_value)}
                  </td>
                  <td className="px-3 py-2.5 text-right">
                    <span className="rounded bg-slate-100 px-2 py-0.5 font-mono text-[11px] font-semibold text-[#111827]">
                      {c.rfm_score}
                    </span>
                  </td>
                  <td className="px-3 py-2.5">
                    <Badge variant={getSegmentBadgeVariant(c.segment_name)}>
                      {c.segment_name}
                    </Badge>
                  </td>
                  <td className="px-3 py-2.5 text-center">
                    {c.is_high_value ? (
                      <span className="inline-flex items-center gap-1 rounded-full bg-amber-50 px-2 py-0.5 text-[11px] font-medium text-amber-800 ring-1 ring-amber-200">
                        <Award className="h-3 w-3" /> High Value
                      </span>
                    ) : (
                      <span className="text-[11px] text-[#64748B]">Standard</span>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {/* Pagination */}
      {totalCount > limit && (
        <div className="mt-4 flex items-center justify-between text-xs text-[#64748B]">
          <span>
            Showing {offset + 1}–{Math.min(offset + limit, totalCount)} of{' '}
            {totalCount.toLocaleString()}
          </span>
          <div className="flex gap-2">
            <Button
              variant="secondary"
              size="sm"
              disabled={offset === 0}
              onClick={() => onPageChange(Math.max(0, offset - limit))}
            >
              Previous
            </Button>
            <Button
              variant="secondary"
              size="sm"
              disabled={offset + limit >= totalCount}
              onClick={() => onPageChange(offset + limit)}
            >
              Next
            </Button>
          </div>
        </div>
      )}
    </Card>
  );
}
