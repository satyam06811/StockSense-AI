import React from 'react';
import {
  DollarSign,
  Package,
  ShoppingBag,
  TrendingUp,
  Users,
} from 'lucide-react';
import StatCard from '../ui/StatCard';
import { formatCurrency, formatNumber } from '../../utils/formatters';

export default function OverviewKpisSection({ kpis }) {
  const growthLabel =
    kpis?.overall_revenue_growth_pct !== null &&
    kpis?.overall_revenue_growth_pct !== undefined
      ? `Overall: ${kpis.overall_revenue_growth_pct >= 0 ? '+' : ''}${kpis.overall_revenue_growth_pct}%`
      : 'Verified ordinary sales';

  const latestMomLabel =
    kpis?.latest_period_revenue_growth_pct !== null &&
    kpis?.latest_period_revenue_growth_pct !== undefined
      ? `Latest MoM: ${kpis.latest_period_revenue_growth_pct >= 0 ? '+' : ''}${kpis.latest_period_revenue_growth_pct}%`
      : 'Revenue / Total Orders';

  return (
    <section aria-label="Overview KPIs">
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-5">
        <StatCard
          label="Total Revenue"
          value={formatCurrency(kpis?.total_revenue)}
          hint={growthLabel}
          icon={DollarSign}
          accent="indigo"
          tag="Ordinary Sales"
        />
        <StatCard
          label="Total Orders"
          value={formatNumber(kpis?.total_orders)}
          hint={`${formatNumber(kpis?.total_units_sold)} units sold`}
          icon={ShoppingBag}
          accent="cyan"
          tag="Invoices"
        />
        <StatCard
          label="Average Order Value"
          value={formatCurrency(kpis?.average_order_value)}
          hint={latestMomLabel}
          icon={TrendingUp}
          accent="indigo"
          tag="AOV"
        />
        <StatCard
          label="Total Customers"
          value={formatNumber(kpis?.unique_customers)}
          hint={`+${formatNumber(kpis?.guest_orders)} guest orders`}
          icon={Users}
          accent="cyan"
          tag="Identified"
        />
        <StatCard
          label="Total Products"
          value={formatNumber(kpis?.unique_products)}
          hint="Distinct active SKUs"
          icon={Package}
          accent="indigo"
          tag="Catalog"
        />
      </div>
    </section>
  );
}
