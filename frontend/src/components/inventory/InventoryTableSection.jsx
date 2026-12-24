import React from 'react';
import {
  ArrowUpDown,
  Download,
  Pencil,
  Search,
  Trash2,
} from 'lucide-react';
import Card from '../ui/Card';
import Badge from '../ui/Badge';
import Button from '../ui/Button';
import Select from '../ui/Select';
import { formatCurrency, formatNumber } from '../../utils/formatters';

const STATUS_OPTIONS = [
  { value: '', label: 'All Stock Statuses' },
  { value: 'out_of_stock', label: 'Out of Stock' },
  { value: 'low_stock', label: 'Low Stock' },
  { value: 'excess_stock', label: 'Excess Stock' },
  { value: 'healthy', label: 'Healthy' },
  { value: 'slow_moving', label: 'Slow Moving' },
  { value: 'dead_stock', label: 'Dead Stock' },
  { value: 'needs_reorder', label: 'Needs Reorder' },
];

function getStockBadgeVariant(status) {
  if (status === 'out_of_stock') return 'danger';
  if (status === 'low_stock') return 'warning';
  if (status === 'excess_stock') return 'info';
  return 'success';
}

function getMovementBadgeVariant(status) {
  if (status === 'dead_stock') return 'danger';
  if (status === 'slow_moving') return 'warning';
  if (status === 'insufficient_history') return 'neutral';
  return 'success';
}

export default function InventoryTableSection({
  items,
  search,
  onSearchChange,
  statusFilter,
  onStatusFilterChange,
  sortBy,
  onSort,
  onEditItem,
  onDeleteItem,
  onExportCsv,
  isExporting,
}) {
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
            sortBy === key ? 'text-[#6366F1]' : 'text-slate-400'
          }`}
        />
      </button>
    </th>
  );

  return (
    <Card
      title="Inventory Status & Reorder Matrix"
      subtitle={`${items.length} tracked SKU(s) matching filters`}
      action={
        <Button
          variant="primary"
          size="sm"
          loading={isExporting}
          onClick={onExportCsv}
        >
          {!isExporting && <Download className="h-3.5 w-3.5" />}
          <span>Export Inventory Report</span>
        </Button>
      }
    >
      <div className="mb-4 flex flex-wrap items-center gap-3">
        <div className="relative min-w-[230px] flex-1 sm:max-w-xs">
          <Search className="pointer-events-none absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-[#64748B]" />
          <input
            type="search"
            value={search}
            onChange={(e) => onSearchChange(e.target.value)}
            placeholder="Search SKU, product, or supplier..."
            aria-label="Search inventory products"
            className="w-full rounded-lg border border-[#E2E8F0] bg-white py-2 pl-8 pr-3 text-xs text-[#111827] placeholder-[#64748B] focus:border-[#6366F1] focus:outline-none focus:ring-2 focus:ring-[#6366F1]/20"
          />
        </div>

        <Select
          id="inv-status-filter"
          aria-label="Filter inventory status"
          value={statusFilter}
          onChange={(e) => onStatusFilterChange(e.target.value)}
          options={STATUS_OPTIONS}
          className="min-w-[180px]"
        />
      </div>

      {items.length === 0 ? (
        <p className="rounded-lg border border-dashed border-[#E2E8F0] bg-[#F8FAFC] py-8 text-center text-xs text-[#64748B]">
          No inventory items match the current search or filter.
        </p>
      ) : (
        <div className="overflow-x-auto rounded-lg border border-[#E2E8F0]">
          <table className="min-w-full divide-y divide-[#E2E8F0] text-left text-xs">
            <thead className="bg-[#F8FAFC] text-[11px]">
              <tr>
                {renderSortHeader('SKU', 'sku')}
                {renderSortHeader('Product', 'product_name')}
                {renderSortHeader('Stock', 'current_stock', 'right')}
                {renderSortHeader('Avg/Day', 'avg_daily_demand', 'right')}
                <th className="px-3 py-2.5 text-right font-semibold uppercase tracking-wider text-[#64748B]">
                  Lead Time
                </th>
                <th className="px-3 py-2.5 text-right font-semibold uppercase tracking-wider text-[#64748B]">
                  Safety
                </th>
                {renderSortHeader('ROP', 'reorder_point', 'right')}
                {renderSortHeader('Turnover', 'inventory_turnover', 'right')}
                <th className="px-3 py-2.5 font-semibold uppercase tracking-wider text-[#64748B]">
                  Stock Status
                </th>
                <th className="px-3 py-2.5 font-semibold uppercase tracking-wider text-[#64748B]">
                  Movement
                </th>
                <th className="px-3 py-2.5 text-right font-semibold uppercase tracking-wider text-[#64748B]">
                  Actions
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 bg-white">
              {items.map((item) => (
                <tr key={item.inventory_id} className="hover:bg-slate-50/70">
                  <td className="px-3 py-2.5 font-mono font-semibold text-[#111827]">
                    {item.sku}
                  </td>
                  <td className="max-w-[170px] truncate px-3 py-2.5 text-[#111827]">
                    <div>{item.product_name}</div>
                    {item.supplier_name && (
                      <div className="text-[10px] text-[#64748B]">
                        {item.supplier_name}
                      </div>
                    )}
                  </td>
                  <td className="px-3 py-2.5 text-right font-mono font-semibold text-[#111827]">
                    {formatNumber(item.current_stock)}
                    <div className="text-[10px] font-normal text-[#64748B]">
                      {item.days_of_supply !== null
                        ? `${item.days_of_supply}d supply`
                        : '0 demand'}
                    </div>
                  </td>
                  <td className="px-3 py-2.5 text-right font-mono text-[#64748B]">
                    {item.avg_daily_demand.toFixed(2)}
                  </td>
                  <td className="px-3 py-2.5 text-right font-mono">
                    <span>{item.effective_lead_time_days}d</span>
                    {item.is_lead_time_assumed && (
                      <div className="text-[10px] font-medium text-amber-700">
                        Assumed
                      </div>
                    )}
                  </td>
                  <td className="px-3 py-2.5 text-right font-mono text-[#64748B]">
                    {formatNumber(item.safety_stock)}
                  </td>
                  <td
                    className="px-3 py-2.5 text-right font-mono font-semibold text-[#111827]"
                    title={item.reorder_point_formula}
                  >
                    {formatNumber(item.reorder_point)}
                  </td>
                  <td
                    className="px-3 py-2.5 text-right font-mono text-[#64748B]"
                    title={item.turnover_note}
                  >
                    {item.inventory_turnover !== null
                      ? `${item.inventory_turnover}x`
                      : '--'}
                    {item.inventory_value !== null && (
                      <div className="text-[10px] text-slate-400">
                        {formatCurrency(item.inventory_value)}
                      </div>
                    )}
                  </td>
                  <td className="px-3 py-2.5">
                    <Badge variant={getStockBadgeVariant(item.stock_status)}>
                      {item.stock_status.replace('_', ' ')}
                    </Badge>
                  </td>
                  <td className="px-3 py-2.5" title={item.movement_note}>
                    <Badge variant={getMovementBadgeVariant(item.movement_status)}>
                      {item.movement_status.replace('_', ' ')}
                    </Badge>
                  </td>
                  <td className="px-3 py-2.5 text-right">
                    <div className="inline-flex items-center gap-1">
                      <button
                        type="button"
                        onClick={() => onEditItem(item)}
                        className="rounded p-1.5 text-[#64748B] hover:bg-slate-100 hover:text-[#6366F1]"
                        title="Edit stock"
                        aria-label={`Edit ${item.sku}`}
                      >
                        <Pencil className="h-3.5 w-3.5" />
                      </button>
                      <button
                        type="button"
                        onClick={() => onDeleteItem(item.inventory_id, item.sku)}
                        className="rounded p-1.5 text-[#64748B] hover:bg-rose-50 hover:text-rose-600"
                        title="Delete inventory record"
                        aria-label={`Delete ${item.sku}`}
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </Card>
  );
}
