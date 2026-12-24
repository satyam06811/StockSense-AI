import React from 'react';
import {
  Award,
  Clock,
  DollarSign,
  Repeat,
  UserCheck,
  UserX,
  Users,
} from 'lucide-react';
import StatCard from '../ui/StatCard';
import Card from '../ui/Card';
import Badge from '../ui/Badge';
import { formatCurrency, formatNumber } from '../../utils/formatters';

export default function RfmOverviewSection({
  rfmOverview,
  repeatBehaviour,
  anonymousSummary,
}) {
  return (
    <section aria-label="RFM Overview" className="space-y-4">
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-5">
        <StatCard
          label="Identified Customers"
          value={formatNumber(rfmOverview?.identified_customers)}
          hint={`${formatNumber(rfmOverview?.identified_orders)} identified orders`}
          icon={Users}
          accent="indigo"
          tag="RFM Cohort"
        />
        <StatCard
          label="Avg Customer Value"
          value={formatCurrency(rfmOverview?.avg_customer_value)}
          hint={`Median: ${formatCurrency(rfmOverview?.median_customer_value)}`}
          icon={DollarSign}
          accent="cyan"
          tag="LTV Proxy"
        />
        <StatCard
          label="Repeat Purchase Rate"
          value={`${repeatBehaviour?.repeat_purchase_rate_pct ?? 0}%`}
          hint={`${formatNumber(repeatBehaviour?.repeat_buyers)} repeat / ${formatNumber(repeatBehaviour?.one_time_buyers)} one-time`}
          icon={Repeat}
          accent="indigo"
          tag="Retention"
        />
        <StatCard
          label="Avg Recency / Freq"
          value={`${rfmOverview?.avg_recency_days ?? 0}d`}
          hint={`Avg ${rfmOverview?.avg_frequency ?? 0} orders / customer`}
          icon={Clock}
          accent="cyan"
          tag="Cadence"
        />
        <StatCard
          label="High-Value Buyers"
          value={formatNumber(rfmOverview?.high_value_customers_count)}
          hint={`${rfmOverview?.high_value_revenue_share_pct ?? 0}% of identified revenue`}
          icon={Award}
          accent="indigo"
          tag="Top 20% / Champ"
        />
      </div>

      {/* Anonymous Customers Separated Notice */}
      {anonymousSummary && anonymousSummary.anonymous_transactions > 0 && (
        <Card className="border-cyan-200 bg-cyan-50/40">
          <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-center">
            <div className="flex items-start gap-3">
              <div className="mt-0.5 flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-cyan-100 text-cyan-800">
                <UserX className="h-4 w-4" />
              </div>
              <div>
                <div className="flex flex-wrap items-center gap-2">
                  <span className="text-xs font-semibold text-[#111827]">
                    Anonymous / Guest Purchases Handled Separately
                  </span>
                  <Badge variant="info">Excluded from Clustering</Badge>
                </div>
                <p className="mt-1 text-xs text-[#64748B]">
                  {anonymousSummary.note}
                </p>
              </div>
            </div>

            <div className="flex shrink-0 flex-wrap gap-4 border-t border-cyan-200/70 pt-2 text-xs sm:border-t-0 sm:pt-0">
              <div>
                <span className="block text-[11px] text-[#64748B]">
                  Guest Orders
                </span>
                <span className="font-mono font-semibold text-[#111827]">
                  {formatNumber(anonymousSummary.anonymous_orders)}
                </span>
              </div>
              <div>
                <span className="block text-[11px] text-[#64748B]">
                  Guest Revenue
                </span>
                <span className="font-mono font-semibold text-[#111827]">
                  {formatCurrency(anonymousSummary.anonymous_revenue)} (
                  {anonymousSummary.anonymous_revenue_share_pct}%)
                </span>
              </div>
            </div>
          </div>
        </Card>
      )}
    </section>
  );
}
