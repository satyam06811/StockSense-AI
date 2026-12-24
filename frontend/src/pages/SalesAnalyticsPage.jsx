import React, { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  AlertCircle,
  Ban,
  Boxes,
  Building2,
  CalendarRange,
  DollarSign,
  Globe2,
  Package,
  ShoppingBag,
  TrendingUp,
  UploadCloud,
  Users,
} from 'lucide-react';
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import PageHeader from '../components/ui/PageHeader';
import Badge from '../components/ui/Badge';
import Button from '../components/ui/Button';
import Card from '../components/ui/Card';
import EmptyState from '../components/ui/EmptyState';
import Select from '../components/ui/Select';
import StatCard from '../components/ui/StatCard';
import { CardSkeleton, Skeleton } from '../components/ui/Skeleton';
import { useAuth } from '../context/AuthContext';
import {
  fetchAnalyticsFilters,
  fetchCancellationAnalytics,
  fetchCountryAnalytics,
  fetchProductAnalytics,
  fetchSalesSummary,
  fetchSalesTrends,
  fetchSeasonalityAnalytics,
} from '../services/analyticsService';

const GRANULARITY_OPTIONS = [
  { value: 'daily', label: 'Daily' },
  { value: 'weekly', label: 'Weekly' },
  { value: 'monthly', label: 'Monthly' },
  { value: 'yearly', label: 'Yearly' },
];

function formatCurrency(val) {
  return new Intl.NumberFormat('en-US', {
    style: 'currency',
    currency: 'USD',
    maximumFractionDigits: 2,
  }).format(val || 0);
}

export default function SalesAnalyticsPage() {
  const {
    businesses,
    selectedBusiness,
    selectedBusinessId,
    setSelectedBusinessId,
  } = useAuth();

  const [filterOptions, setFilterOptions] = useState(null);
  const [filters, setFilters] = useState({
    start_date: '',
    end_date: '',
    stock_code: '',
    country: '',
  });
  const [granularity, setGranularity] = useState('monthly');
  const [productTab, setProductTab] = useState('top'); // 'top' | 'least' | 'revenue'
  const [seasonalityTab, setSeasonalityTab] = useState('month'); // 'month' | 'weekday'

  const [summary, setSummary] = useState(null);
  const [trends, setTrends] = useState(null);
  const [products, setProducts] = useState(null);
  const [countries, setCountries] = useState(null);
  const [seasonality, setSeasonality] = useState(null);
  const [cancellations, setCancellations] = useState(null);

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    if (!selectedBusinessId) return;
    setFilters({ start_date: '', end_date: '', stock_code: '', country: '' });
    fetchAnalyticsFilters(selectedBusinessId)
      .then((data) => setFilterOptions(data))
      .catch(() => setFilterOptions(null));
  }, [selectedBusinessId]);

  const loadAnalytics = useCallback(async () => {
    if (!selectedBusinessId) return;
    setLoading(true);
    setError('');
    try {
      const [sumData, trendData, prodData, countryData, seasData, cancelData] =
        await Promise.all([
          fetchSalesSummary(selectedBusinessId, filters),
          fetchSalesTrends(selectedBusinessId, granularity, filters),
          fetchProductAnalytics(selectedBusinessId, filters, 10),
          fetchCountryAnalytics(selectedBusinessId, filters, 15),
          fetchSeasonalityAnalytics(selectedBusinessId, filters),
          fetchCancellationAnalytics(selectedBusinessId, filters, 10),
        ]);
      setSummary(sumData);
      setTrends(trendData);
      setProducts(prodData);
      setCountries(countryData);
      setSeasonality(seasData);
      setCancellations(cancelData);
    } catch (err) {
      setError(
        err?.response?.data?.detail ||
          'Unable to load sales analytics. Verify date filters and backend API.'
      );
    } finally {
      setLoading(false);
    }
  }, [selectedBusinessId, filters, granularity]);

  useEffect(() => {
    loadAnalytics();
  }, [loadAnalytics]);

  const businessOptions = businesses.map((b) => ({
    value: String(b.id),
    label: b.business_name,
  }));

  const productSelectOptions = [
    { value: '', label: 'All Products' },
    ...(filterOptions?.products || []).map((p) => ({
      value: p.stock_code,
      label: `${p.stock_code} — ${p.description}`,
    })),
  ];

  const countrySelectOptions = [
    { value: '', label: 'All Countries' },
    ...(filterOptions?.countries || []).map((c) => ({
      value: c,
      label: c,
    })),
  ];

  const kpis = summary?.kpis;
  const hasAnyUploadedData = filterOptions?.has_data || summary?.has_data;

  const activeProductRows =
    productTab === 'top'
      ? products?.top_selling_products || []
      : productTab === 'least'
        ? products?.least_selling_products || []
        : products?.product_revenue_breakdown || [];

  const activeSeasonalityRows =
    seasonalityTab === 'month'
      ? seasonality?.by_month || []
      : seasonality?.by_day_of_week || [];

  return (
    <div className="space-y-6">
      <PageHeader
        title="Sales Analytics"
        description={`SQL-powered retail performance insights for ${selectedBusiness?.business_name || 'your business'}.`}
        badge={<Badge variant="indigo">Phase 4 SQL Engine</Badge>}
        actions={
          businesses.length > 0 && (
            <Select
              id="analytics-business-select"
              aria-label="Select business"
              icon={Building2}
              value={selectedBusinessId ? String(selectedBusinessId) : ''}
              onChange={(e) => setSelectedBusinessId(Number(e.target.value))}
              options={businessOptions}
              className="min-w-[190px]"
            />
          )
        }
      />

      {/* Date Range & Product/Country Filter Bar */}
      <Card>
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-5">
          <div>
            <label
              htmlFor="filter-start-date"
              className="mb-1 block text-xs font-medium text-[#64748B]"
            >
              Start Date
            </label>
            <input
              id="filter-start-date"
              type="date"
              value={filters.start_date}
              onChange={(e) =>
                setFilters((prev) => ({ ...prev, start_date: e.target.value }))
              }
              className="w-full rounded-lg border border-[#E2E8F0] bg-white px-3 py-2 text-xs text-[#111827] focus:border-[#6366F1] focus:outline-none focus:ring-2 focus:ring-[#6366F1]/20 sm:text-sm"
            />
          </div>

          <div>
            <label
              htmlFor="filter-end-date"
              className="mb-1 block text-xs font-medium text-[#64748B]"
            >
              End Date
            </label>
            <input
              id="filter-end-date"
              type="date"
              value={filters.end_date}
              onChange={(e) =>
                setFilters((prev) => ({ ...prev, end_date: e.target.value }))
              }
              className="w-full rounded-lg border border-[#E2E8F0] bg-white px-3 py-2 text-xs text-[#111827] focus:border-[#6366F1] focus:outline-none focus:ring-2 focus:ring-[#6366F1]/20 sm:text-sm"
            />
          </div>

          <Select
            id="filter-product"
            label="Product (SKU)"
            icon={Package}
            value={filters.stock_code}
            onChange={(e) =>
              setFilters((prev) => ({ ...prev, stock_code: e.target.value }))
            }
            options={productSelectOptions}
          />

          <Select
            id="filter-country"
            label="Country"
            icon={Globe2}
            value={filters.country}
            onChange={(e) =>
              setFilters((prev) => ({ ...prev, country: e.target.value }))
            }
            options={countrySelectOptions}
          />

          <div className="flex items-end">
            <Button
              variant="secondary"
              size="md"
              className="w-full"
              onClick={() =>
                setFilters({
                  start_date: '',
                  end_date: '',
                  stock_code: '',
                  country: '',
                })
              }
            >
              <CalendarRange className="h-4 w-4" />
              <span>Reset Filters</span>
            </Button>
          </div>
        </div>
      </Card>

      {error && (
        <div
          role="alert"
          className="flex items-start gap-2.5 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-xs text-rose-800"
        >
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-rose-600" />
          <span>{error}</span>
        </div>
      )}

      {loading ? (
        <div className="space-y-6">
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6">
            {Array.from({ length: 6 }).map((_, i) => (
              <CardSkeleton key={i} lines={1} />
            ))}
          </div>
          <Skeleton className="h-72 w-full rounded-xl" />
        </div>
      ) : !hasAnyUploadedData ? (
        <EmptyState
          icon={UploadCloud}
          badgeText="No Cleaned Dataset"
          title="No Verified Sales Data Available Yet"
          description="Upload and clean a retail CSV or Excel file in Data Management to compute revenue, order growth, product rankings, seasonality, and cancellation analytics."
          action={
            <Link
              to="/data-upload"
              className="inline-flex items-center gap-2 rounded-lg bg-[#6366F1] px-4 py-2 text-xs font-medium text-white shadow-card hover:bg-indigo-600"
            >
              <UploadCloud className="h-4 w-4" />
              <span>Go to Data Management</span>
            </Link>
          }
        />
      ) : (
        <>
          {/* Revenue & Cancellation Policy Banner */}
          <div className="flex flex-col justify-between gap-2 rounded-xl border border-[#E2E8F0] bg-white px-4 py-3 text-xs text-[#64748B] shadow-card sm:flex-row sm:items-center">
            <span>
              <strong className="text-[#111827]">Revenue Formula:</strong>{' '}
              {summary?.revenue_definition}
            </span>
            <Badge variant="success" className="shrink-0">
              Cancellations Excluded
            </Badge>
          </div>

          {/* Core KPI Cards */}
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6">
            <StatCard
              label="Total Revenue"
              value={formatCurrency(kpis?.total_revenue)}
              hint={
                kpis?.overall_revenue_growth_pct !== null &&
                kpis?.overall_revenue_growth_pct !== undefined
                  ? `Overall growth: ${kpis.overall_revenue_growth_pct}%`
                  : 'Verified ordinary sales'
              }
              icon={DollarSign}
              accent="indigo"
              tag="SQL Verified"
            />
            <StatCard
              label="Total Orders"
              value={(kpis?.total_orders ?? 0).toLocaleString()}
              hint="Distinct ordinary invoices"
              icon={ShoppingBag}
              accent="cyan"
              tag="Actuals"
            />
            <StatCard
              label="Total Units Sold"
              value={(kpis?.total_units_sold ?? 0).toLocaleString()}
              hint="Sum of ordinary quantities"
              icon={Boxes}
              accent="indigo"
              tag="Actuals"
            />
            <StatCard
              label="Unique Products"
              value={(kpis?.unique_products ?? 0).toLocaleString()}
              hint="Active SKUs sold"
              icon={Package}
              accent="cyan"
              tag="Actuals"
            />
            <StatCard
              label="Unique Customers"
              value={(kpis?.unique_customers ?? 0).toLocaleString()}
              hint={`+${kpis?.guest_orders ?? 0} guest orders`}
              icon={Users}
              accent="indigo"
              tag="Actuals"
            />
            <StatCard
              label="Avg Order Value"
              value={formatCurrency(kpis?.average_order_value)}
              hint={
                kpis?.latest_period_revenue_growth_pct !== null &&
                kpis?.latest_period_revenue_growth_pct !== undefined
                  ? `Latest MoM: ${kpis.latest_period_revenue_growth_pct}%`
                  : 'Revenue / Total Orders'
              }
              icon={TrendingUp}
              accent="cyan"
              tag="AOV"
            />
          </div>

          {/* Time-Series Trends & Revenue Growth */}
          <Card
            title="Sales & Revenue Trajectory"
            subtitle="Daily, weekly, monthly, and yearly aggregations with SQL LAG() growth rate"
            action={
              <div className="flex flex-wrap gap-1 rounded-lg border border-[#E2E8F0] bg-[#F8FAFC] p-1">
                {GRANULARITY_OPTIONS.map((opt) => (
                  <button
                    key={opt.value}
                    type="button"
                    onClick={() => setGranularity(opt.value)}
                    className={`rounded-md px-2.5 py-1 text-xs font-medium transition-colors ${
                      granularity === opt.value
                        ? 'bg-white text-[#111827] shadow-card'
                        : 'text-[#64748B] hover:text-[#111827]'
                    }`}
                  >
                    {opt.label}
                  </button>
                ))}
              </div>
            }
          >
            {trends?.series?.length > 0 ? (
              <div className="h-72 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <AreaChart
                    data={trends.series}
                    margin={{ top: 10, right: 16, left: 0, bottom: 0 }}
                  >
                    <defs>
                      <linearGradient id="salesRevGrad" x1="0" y1="0" x2="0" y2="1">
                        <stop offset="5%" stopColor="#6366F1" stopOpacity={0.28} />
                        <stop offset="95%" stopColor="#6366F1" stopOpacity={0} />
                      </linearGradient>
                    </defs>
                    <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                    <XAxis dataKey="period" stroke="#64748B" fontSize={11} />
                    <YAxis stroke="#64748B" fontSize={11} />
                    <Tooltip
                      formatter={(value, name) =>
                        name === 'revenue'
                          ? [formatCurrency(value), 'Revenue']
                          : [value, name]
                      }
                    />
                    <Area
                      type="monotone"
                      dataKey="revenue"
                      stroke="#6366F1"
                      strokeWidth={2}
                      fillOpacity={1}
                      fill="url(#salesRevGrad)"
                    />
                  </AreaChart>
                </ResponsiveContainer>
              </div>
            ) : (
              <p className="py-8 text-center text-xs text-[#64748B]">
                No ordinary sales match the selected filters.
              </p>
            )}
          </Card>

          {/* Product Performance + Country-wise Revenue */}
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            <Card
              title="Product Performance & Revenue"
              subtitle={`${products?.total_unique_products ?? 0} unique SKUs ranked via SQL Window Functions`}
              action={
                <div className="flex gap-1 rounded-lg border border-[#E2E8F0] bg-[#F8FAFC] p-1">
                  {[
                    { id: 'top', label: 'Top Selling' },
                    { id: 'least', label: 'Least Selling' },
                    { id: 'revenue', label: 'By Revenue' },
                  ].map((t) => (
                    <button
                      key={t.id}
                      type="button"
                      onClick={() => setProductTab(t.id)}
                      className={`rounded-md px-2.5 py-1 text-xs font-medium transition-colors ${
                        productTab === t.id
                          ? 'bg-white text-[#111827] shadow-card'
                          : 'text-[#64748B] hover:text-[#111827]'
                      }`}
                    >
                      {t.label}
                    </button>
                  ))}
                </div>
              }
            >
              {activeProductRows.length > 0 ? (
                <div className="overflow-x-auto">
                  <table className="min-w-full divide-y divide-[#E2E8F0] text-left text-xs">
                    <thead className="bg-[#F8FAFC] text-[11px] font-semibold uppercase text-[#64748B]">
                      <tr>
                        <th className="px-3 py-2">#</th>
                        <th className="px-3 py-2">SKU</th>
                        <th className="px-3 py-2">Product</th>
                        <th className="px-3 py-2 text-right">Units</th>
                        <th className="px-3 py-2 text-right">Revenue</th>
                        <th className="px-3 py-2 text-right">Share</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100 bg-white">
                      {activeProductRows.map((p) => (
                        <tr key={`${productTab}-${p.stock_code}`} className="hover:bg-slate-50/70">
                          <td className="px-3 py-2 font-mono text-[#64748B]">
                            {p.rank}
                          </td>
                          <td className="px-3 py-2 font-mono text-[#111827]">
                            {p.stock_code}
                          </td>
                          <td className="max-w-[160px] truncate px-3 py-2 text-[#111827]">
                            {p.description}
                          </td>
                          <td className="px-3 py-2 text-right font-mono text-[#111827]">
                            {p.units_sold.toLocaleString()}
                          </td>
                          <td className="px-3 py-2 text-right font-mono font-medium text-[#111827]">
                            {formatCurrency(p.revenue)}
                          </td>
                          <td className="px-3 py-2 text-right text-[#64748B]">
                            {p.revenue_share_pct}%
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ) : (
                <p className="py-6 text-center text-xs text-[#64748B]">
                  No matching product records.
                </p>
              )}
            </Card>

            <Card
              title="Country-wise Revenue"
              subtitle={`${countries?.total_countries ?? 0} markets ranked by ordinary sales`}
              action={<Badge variant="info">Geographic</Badge>}
            >
              {countries?.countries?.length > 0 ? (
                <div className="space-y-4">
                  <div className="h-52 w-full">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={countries.countries.slice(0, 8)}>
                        <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                        <XAxis dataKey="country" stroke="#64748B" fontSize={11} />
                        <YAxis stroke="#64748B" fontSize={11} />
                        <Tooltip formatter={(val) => formatCurrency(val)} />
                        <Bar
                          dataKey="revenue"
                          fill="#06B6D4"
                          radius={[6, 6, 0, 0]}
                        />
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                  <div className="overflow-x-auto">
                    <table className="min-w-full divide-y divide-[#E2E8F0] text-left text-xs">
                      <thead className="bg-[#F8FAFC] text-[11px] font-semibold uppercase text-[#64748B]">
                        <tr>
                          <th className="px-3 py-2">Country</th>
                          <th className="px-3 py-2 text-right">Orders</th>
                          <th className="px-3 py-2 text-right">Units</th>
                          <th className="px-3 py-2 text-right">Revenue</th>
                          <th className="px-3 py-2 text-right">Share</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-100 bg-white">
                        {countries.countries.slice(0, 6).map((c) => (
                          <tr key={c.country}>
                            <td className="px-3 py-2 font-medium text-[#111827]">
                              {c.country}
                            </td>
                            <td className="px-3 py-2 text-right font-mono">
                              {c.orders}
                            </td>
                            <td className="px-3 py-2 text-right font-mono">
                              {c.units_sold}
                            </td>
                            <td className="px-3 py-2 text-right font-mono font-medium">
                              {formatCurrency(c.revenue)}
                            </td>
                            <td className="px-3 py-2 text-right text-[#64748B]">
                              {c.revenue_share_pct}%
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              ) : (
                <p className="py-6 text-center text-xs text-[#64748B]">
                  No country data matches the selected filters.
                </p>
              )}
            </Card>
          </div>

          {/* Seasonality + Cancellation Analysis */}
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            <Card
              title="Sales Seasonality"
              subtitle={`Peak month: ${seasonality?.peak_month || '--'} • Peak day: ${seasonality?.peak_weekday || '--'}`}
              action={
                <div className="flex gap-1 rounded-lg border border-[#E2E8F0] bg-[#F8FAFC] p-1">
                  <button
                    type="button"
                    onClick={() => setSeasonalityTab('month')}
                    className={`rounded-md px-2.5 py-1 text-xs font-medium ${
                      seasonalityTab === 'month'
                        ? 'bg-white text-[#111827] shadow-card'
                        : 'text-[#64748B]'
                    }`}
                  >
                    By Month
                  </button>
                  <button
                    type="button"
                    onClick={() => setSeasonalityTab('weekday')}
                    className={`rounded-md px-2.5 py-1 text-xs font-medium ${
                      seasonalityTab === 'weekday'
                        ? 'bg-white text-[#111827] shadow-card'
                        : 'text-[#64748B]'
                    }`}
                  >
                    By Weekday
                  </button>
                </div>
              }
            >
              {activeSeasonalityRows.length > 0 ? (
                <div className="h-64 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={activeSeasonalityRows}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                      <XAxis dataKey="label" stroke="#64748B" fontSize={11} />
                      <YAxis stroke="#64748B" fontSize={11} />
                      <Tooltip
                        formatter={(value, name) =>
                          name === 'revenue'
                            ? [formatCurrency(value), 'Revenue']
                            : [value, name]
                        }
                      />
                      <Bar
                        dataKey="revenue"
                        fill="#6366F1"
                        radius={[6, 6, 0, 0]}
                      />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              ) : (
                <p className="py-6 text-center text-xs text-[#64748B]">
                  No seasonality records available.
                </p>
              )}
            </Card>

            <Card
              title="Cancellation Analysis (Isolated)"
              subtitle="C-prefixed cancellation invoices excluded from normal revenue"
              action={
                <Badge variant="warning">
                  <Ban className="h-3 w-3" />
                  <span>{cancellations?.cancellation_rate_pct ?? 0}% Rate</span>
                </Badge>
              }
            >
              <div className="grid grid-cols-3 gap-3">
                <div className="rounded-lg border border-amber-200 bg-amber-50/60 p-3">
                  <p className="text-[11px] font-medium text-amber-800">
                    Cancelled Invoices
                  </p>
                  <p className="mt-1 text-lg font-bold text-amber-950">
                    {cancellations?.total_cancellation_invoices ?? 0}
                  </p>
                </div>
                <div className="rounded-lg border border-amber-200 bg-amber-50/60 p-3">
                  <p className="text-[11px] font-medium text-amber-800">
                    Cancelled Units
                  </p>
                  <p className="mt-1 text-lg font-bold text-amber-950">
                    {cancellations?.cancelled_units ?? 0}
                  </p>
                </div>
                <div className="rounded-lg border border-rose-200 bg-rose-50/60 p-3">
                  <p className="text-[11px] font-medium text-rose-800">
                    Revenue Impact
                  </p>
                  <p className="mt-1 text-lg font-bold text-rose-950">
                    {formatCurrency(cancellations?.cancelled_revenue_impact)}
                  </p>
                </div>
              </div>

              <div className="mt-4">
                <p className="mb-2 text-[11px] font-semibold uppercase tracking-wider text-[#64748B]">
                  Top Cancelled SKUs
                </p>
                {cancellations?.top_cancelled_products?.length > 0 ? (
                  <div className="overflow-x-auto">
                    <table className="min-w-full divide-y divide-[#E2E8F0] text-left text-xs">
                      <thead className="bg-[#F8FAFC] text-[11px] font-semibold uppercase text-[#64748B]">
                        <tr>
                          <th className="px-3 py-2">SKU</th>
                          <th className="px-3 py-2">Product</th>
                          <th className="px-3 py-2 text-right">Cancellations</th>
                          <th className="px-3 py-2 text-right">Units</th>
                          <th className="px-3 py-2 text-right">Impact</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-100 bg-white">
                        {cancellations.top_cancelled_products.map((item) => (
                          <tr key={item.stock_code}>
                            <td className="px-3 py-2 font-mono text-[#111827]">
                              {item.stock_code}
                            </td>
                            <td className="max-w-[150px] truncate px-3 py-2 text-[#64748B]">
                              {item.description}
                            </td>
                            <td className="px-3 py-2 text-right font-mono">
                              {item.cancellation_count}
                            </td>
                            <td className="px-3 py-2 text-right font-mono">
                              {item.cancelled_units}
                            </td>
                            <td className="px-3 py-2 text-right font-mono text-rose-700">
                              {formatCurrency(item.cancelled_revenue_impact)}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                ) : (
                  <p className="rounded-lg border border-dashed border-[#E2E8F0] bg-[#F8FAFC] px-4 py-4 text-center text-xs text-[#64748B]">
                    No cancellation transactions recorded for the selected filters.
                  </p>
                )}
              </div>
            </Card>
          </div>
        </>
      )}
    </div>
  );
}
