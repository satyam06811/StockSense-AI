import React from 'react';
import {
  AlertTriangle,
  Archive,
  Boxes,
  DollarSign,
  Info,
  PackageX,
  TrendingDown,
} from 'lucide-react';
import StatCard from '../ui/StatCard';
import Card from '../ui/Card';
import Badge from '../ui/Badge';
import { formatCurrency, formatNumber } from '../../utils/formatters';

export default function InventorySummarySection({
  summary,
  assumptionsNotice,
}) {
  return (
    <section aria-label="Stock Summary" className="space-y-4">
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6">
        <StatCard
          label="Tracked SKUs"
          value={formatNumber(summary?.total_tracked_skus)}
          hint={`${formatNumber(summary?.total_units_on_hand)} total units on hand`}
          icon={Boxes}
          accent="indigo"
          tag="MySQL"
        />
        <StatCard
          label="Out of Stock"
          value={formatNumber(summary?.out_of_stock_count)}
          hint="Zero on-hand balance"
          icon={PackageX}
          accent="cyan"
          tag="Critical"
        />
        <StatCard
          label="Low Stock / ROP"
          value={formatNumber(summary?.low_stock_count)}
          hint={`${formatNumber(summary?.reorder_needed_count)} total needing reorder`}
          icon={AlertTriangle}
          accent="indigo"
          tag="Alert"
        />
        <StatCard
          label="Excess Stock"
          value={formatNumber(summary?.excess_stock_count)}
          hint="> 90 days of supply"
          icon={Archive}
          accent="cyan"
          tag="Overstock"
        />
        <StatCard
          label="Slow / Dead Stock"
          value={`${formatNumber(summary?.slow_moving_count)} / ${formatNumber(summary?.dead_stock_count)}`}
          hint="Slow velocity / 30d+ idle"
          icon={TrendingDown}
          accent="indigo"
          tag="Movement"
        />
        <StatCard
          label="Stock Cost Value"
          value={
            summary?.total_inventory_cost_value !== null &&
            summary?.total_inventory_cost_value !== undefined
              ? formatCurrency(summary.total_inventory_cost_value)
              : '--'
          }
          hint={`${formatNumber(summary?.skus_with_cost_data)} SKUs with cost`}
          icon={DollarSign}
          accent="cyan"
          tag="Cost Basis"
        />
      </div>

      {/* Formula & Assumed Value Disclosures */}
      <Card className="border-indigo-200 bg-indigo-50/40">
        <div className="flex items-start gap-3">
          <Info className="mt-0.5 h-4 w-4 shrink-0 text-[#6366F1]" />
          <div className="space-y-1 text-xs text-[#64748B]">
            <div className="flex flex-wrap items-center gap-2">
              <span className="font-semibold text-[#111827]">
                Reorder Point = Average Daily Demand &times; Lead Time + Safety
                Stock
              </span>
              <Badge variant="indigo">Transparent Formula</Badge>
            </div>
            {assumptionsNotice && assumptionsNotice.length > 0 && (
              <ul className="list-disc space-y-0.5 pl-4">
                {assumptionsNotice.map((note, idx) => (
                  <li key={idx}>{note}</li>
                ))}
              </ul>
            )}
          </div>
        </div>
      </Card>
    </section>
  );
}
