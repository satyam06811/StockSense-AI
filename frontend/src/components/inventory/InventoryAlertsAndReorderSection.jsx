import React from 'react';
import { AlertTriangle, CheckCircle2, PackagePlus, ShieldAlert } from 'lucide-react';
import Card from '../ui/Card';
import Badge from '../ui/Badge';
import { formatNumber } from '../../utils/formatters';

function getPriorityBadge(priority) {
  if (priority === 'critical') return 'danger';
  if (priority === 'high') return 'warning';
  return 'indigo';
}

export default function InventoryAlertsAndReorderSection({
  alerts,
  recommendations,
}) {
  return (
    <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
      {/* Low Stock & Out of Stock Alerts */}
      <Card
        title="Low-Stock & Out-of-Stock Alerts"
        subtitle="SKUs currently at or below safety/reorder thresholds"
        action={
          <Badge variant={alerts.length > 0 ? 'danger' : 'success'}>
            {alerts.length} Active Alert(s)
          </Badge>
        }
      >
        {alerts.length > 0 ? (
          <div className="max-h-80 space-y-2.5 overflow-y-auto pr-1">
            {alerts.map((item) => (
              <div
                key={item.inventory_id}
                className="flex items-start justify-between gap-3 rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] p-3.5"
              >
                <div className="flex items-start gap-2.5">
                  {item.stock_status === 'out_of_stock' ? (
                    <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-rose-600" />
                  ) : (
                    <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" />
                  )}
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-mono text-xs font-semibold text-[#111827]">
                        {item.sku}
                      </span>
                      <span className="text-xs text-[#64748B]">
                        {item.product_name}
                      </span>
                    </div>
                    <p className="mt-1 text-[11px] text-[#64748B]">
                      On Hand:{' '}
                      <strong className="text-[#111827]">
                        {formatNumber(item.current_stock)}
                      </strong>{' '}
                      &middot; ROP:{' '}
                      <strong className="text-[#111827]">
                        {formatNumber(item.reorder_point)}
                      </strong>{' '}
                      &middot; Min:{' '}
                      <strong className="text-[#111827]">
                        {formatNumber(item.minimum_stock)}
                      </strong>
                    </p>
                  </div>
                </div>
                <Badge
                  variant={
                    item.stock_status === 'out_of_stock' ? 'danger' : 'warning'
                  }
                >
                  {item.stock_status === 'out_of_stock'
                    ? 'Out of Stock'
                    : 'Low Stock'}
                </Badge>
              </div>
            ))}
          </div>
        ) : (
          <div className="flex items-center gap-2 rounded-lg border border-dashed border-[#E2E8F0] bg-[#F8FAFC] px-4 py-6 text-xs text-[#64748B]">
            <CheckCircle2 className="h-4 w-4 text-emerald-600" />
            <span>All tracked SKUs are above reorder thresholds.</span>
          </div>
        )}
      </Card>

      {/* Replenishment Recommendations */}
      <Card
        title="Replenishment Recommendations"
        subtitle="Suggested purchase quantities using ROP = Demand × Lead Time + Safety Stock"
        action={
          <Badge variant={recommendations.length > 0 ? 'indigo' : 'neutral'}>
            {recommendations.length} Action(s)
          </Badge>
        }
      >
        {recommendations.length > 0 ? (
          <div className="max-h-80 space-y-2.5 overflow-y-auto pr-1">
            {recommendations.map((item) => (
              <div
                key={`rec-${item.inventory_id}`}
                className="rounded-xl border border-[#E2E8F0] bg-white p-3.5 shadow-card"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <PackagePlus className="h-4 w-4 text-[#6366F1]" />
                    <span className="font-mono text-xs font-semibold text-[#111827]">
                      {item.sku}
                    </span>
                    <Badge variant={getPriorityBadge(item.reorder_priority)}>
                      {item.reorder_priority}
                    </Badge>
                    {item.is_lead_time_assumed && (
                      <Badge variant="warning">Assumed 7d LT</Badge>
                    )}
                  </div>
                  <span className="text-xs font-bold text-[#6366F1]">
                    Order {formatNumber(item.recommended_reorder_qty)} units
                  </span>
                </div>

                <p className="mt-1.5 font-mono text-[11px] text-[#64748B]">
                  ROP Formula: {item.reorder_point_formula}
                </p>

                {item.supplier_name && (
                  <p className="mt-1 text-[11px] text-[#64748B]">
                    Supplier: <strong className="text-[#111827]">{item.supplier_name}</strong>
                    {item.supplier_contact ? ` (${item.supplier_contact})` : ''}
                  </p>
                )}
              </div>
            ))}
          </div>
        ) : (
          <div className="flex items-center gap-2 rounded-lg border border-dashed border-[#E2E8F0] bg-[#F8FAFC] px-4 py-6 text-xs text-[#64748B]">
            <CheckCircle2 className="h-4 w-4 text-emerald-600" />
            <span>No purchase orders needed at current stock levels.</span>
          </div>
        )}
      </Card>
    </div>
  );
}
