import React, { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  AlertCircle,
  Building2,
  RefreshCw,
  UploadCloud,
} from 'lucide-react';
import Badge from '../components/ui/Badge';
import Button from '../components/ui/Button';
import EmptyState from '../components/ui/EmptyState';
import Select from '../components/ui/Select';
import { CardSkeleton, Skeleton } from '../components/ui/Skeleton';
import DashboardFilterBar from '../components/dashboard/DashboardFilterBar';
import OverviewKpisSection from '../components/dashboard/OverviewKpisSection';
import RevenueAnalyticsSection from '../components/dashboard/RevenueAnalyticsSection';
import ProductAnalyticsSection from '../components/dashboard/ProductAnalyticsSection';
import GeographicAnalyticsSection from '../components/dashboard/GeographicAnalyticsSection';
import BusinessInsightsSection from '../components/dashboard/BusinessInsightsSection';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import {
  fetchAnalyticsFilters,
  fetchBusinessInsights,
  fetchCountryAnalytics,
  fetchProductAnalytics,
  fetchSalesSummary,
  fetchSalesTrends,
} from '../services/analyticsService';

const INITIAL_FILTERS = {
  start_date: '',
  end_date: '',
  stock_code: '',
  country: '',
};

export default function DashboardPage() {
  const {
    user,
    businesses,
    selectedBusiness,
    selectedBusinessId,
    setSelectedBusinessId,
  } = useAuth();
  const { addToast } = useToast();

  const [filters, setFilters] = useState(INITIAL_FILTERS);
  const [activePreset, setActivePreset] = useState('all');
  const [searchTerm, setSearchTerm] = useState('');

  const [filterOptions, setFilterOptions] = useState(null);
  const [summary, setSummary] = useState(null);
  const [dailyTrends, setDailyTrends] = useState(null);
  const [weeklyTrends, setWeeklyTrends] = useState(null);
  const [monthlyTrends, setMonthlyTrends] = useState(null);
  const [productsData, setProductsData] = useState(null);
  const [countryData, setCountryData] = useState(null);
  const [insights, setInsights] = useState(null);

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [lastUpdated, setLastUpdated] = useState(null);

  const firstName = user?.full_name?.split(' ')[0] || 'there';

  const loadFilterOptions = useCallback(async () => {
    if (!selectedBusinessId) return;
    try {
      const opts = await fetchAnalyticsFilters(selectedBusinessId);
      setFilterOptions(opts);
    } catch {
      setFilterOptions(null);
    }
  }, [selectedBusinessId]);

  useEffect(() => {
    setFilters(INITIAL_FILTERS);
    setActivePreset('all');
    setSearchTerm('');
    loadFilterOptions();
  }, [selectedBusinessId, loadFilterOptions]);

  const loadDashboardData = useCallback(
    async (showSuccessToast = false) => {
      if (!selectedBusinessId) return;
      setLoading(true);
      setError('');
      try {
        const [
          sumRes,
          dailyRes,
          weeklyRes,
          monthlyRes,
          prodRes,
          geoRes,
          insightsRes,
        ] = await Promise.all([
          fetchSalesSummary(selectedBusinessId, filters),
          fetchSalesTrends(selectedBusinessId, 'daily', filters),
          fetchSalesTrends(selectedBusinessId, 'weekly', filters),
          fetchSalesTrends(selectedBusinessId, 'monthly', filters),
          fetchProductAnalytics(selectedBusinessId, filters, 10),
          fetchCountryAnalytics(selectedBusinessId, filters, 20),
          fetchBusinessInsights(selectedBusinessId, filters),
        ]);

        setSummary(sumRes);
        setDailyTrends(dailyRes);
        setWeeklyTrends(weeklyRes);
        setMonthlyTrends(monthlyRes);
        setProductsData(prodRes);
        setCountryData(geoRes);
        setInsights(insightsRes);
        setLastUpdated(new Date());

        if (showSuccessToast) {
          addToast({
            title: 'Analytics refreshed',
            description: 'Dashboard metrics updated from verified backend SQL queries.',
            variant: 'success',
          });
        }
      } catch (err) {
        const msg =
          err?.response?.data?.detail ||
          'Unable to load dashboard analytics. Please verify filters and backend API.';
        setError(msg);
        addToast({ title: 'Analytics error', description: msg, variant: 'error' });
      } finally {
        setLoading(false);
      }
    },
    [selectedBusinessId, filters, addToast]
  );

  useEffect(() => {
    loadDashboardData(false);
  }, [loadDashboardData]);

  const handleSelectPreset = (presetId, startDate, endDate) => {
    setActivePreset(presetId);
    setFilters((prev) => ({
      ...prev,
      start_date: startDate,
      end_date: endDate,
    }));
  };

  const handleChangeFilter = (key, value) => {
    if (key === 'start_date' || key === 'end_date') {
      setActivePreset('custom');
    }
    setFilters((prev) => ({ ...prev, [key]: value }));
  };

  const handleResetFilters = () => {
    setFilters(INITIAL_FILTERS);
    setActivePreset('all');
    setSearchTerm('');
  };

  const handleRefresh = () => {
    loadFilterOptions();
    loadDashboardData(true);
  };

  const businessOptions =
    businesses.length > 0
      ? businesses.map((biz) => ({
          value: String(biz.id),
          label: biz.business_name,
        }))
      : [{ value: '', label: 'Default Workspace' }];

  const hasAnyUploadedData = filterOptions?.has_data || summary?.has_data;

  return (
    <div className="space-y-6">
      {/* Header: Welcome Message & Business Selector */}
      <div className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
        <div>
          <div className="flex flex-wrap items-center gap-2.5">
            <h1 className="text-xl font-bold tracking-tight text-[#111827] sm:text-2xl">
              Welcome back, {firstName}
            </h1>
            <Badge variant={hasAnyUploadedData ? 'success' : 'indigo'}>
              {hasAnyUploadedData ? 'Live SQL Analytics' : 'Awaiting Dataset'}
            </Badge>
          </div>
          <p className="mt-1 text-sm text-[#64748B]">
            {selectedBusiness
              ? `${selectedBusiness.business_name} (${selectedBusiness.business_type || 'Retail'})`
              : 'Retail demand, revenue, and geographic intelligence.'}
            {lastUpdated && (
              <span className="ml-2 text-xs text-slate-400">
                &middot; Updated {lastUpdated.toLocaleTimeString()}
              </span>
            )}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <Select
            id="dashboard-business-select"
            aria-label="Select business"
            icon={Building2}
            value={selectedBusinessId ? String(selectedBusinessId) : ''}
            onChange={(e) => setSelectedBusinessId(Number(e.target.value))}
            options={businessOptions}
            className="min-w-[190px]"
          />

          <Link
            to="/data-upload"
            className="inline-flex items-center gap-2 rounded-lg bg-[#6366F1] px-4 py-2 text-xs font-medium text-white shadow-card transition-colors hover:bg-indigo-600 sm:text-sm"
          >
            <UploadCloud className="h-4 w-4" />
            <span>Upload Data</span>
          </Link>
        </div>
      </div>

      {/* Interactive Filter Bar */}
      <DashboardFilterBar
        filters={filters}
        activePreset={activePreset}
        onSelectPreset={handleSelectPreset}
        onChangeFilter={handleChangeFilter}
        onResetFilters={handleResetFilters}
        onRefresh={handleRefresh}
        isRefreshing={loading}
        filterOptions={filterOptions}
        searchTerm={searchTerm}
        onChangeSearchTerm={setSearchTerm}
      />

      {/* Error State */}
      {error && (
        <div
          role="alert"
          className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-xs text-rose-800"
        >
          <div className="flex items-start gap-2.5">
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-rose-600" />
            <span>{error}</span>
          </div>
          <Button variant="secondary" size="sm" onClick={handleRefresh}>
            <RefreshCw className="h-3.5 w-3.5" />
            <span>Retry</span>
          </Button>
        </div>
      )}

      {/* Loading Skeletons */}
      {loading ? (
        <div className="space-y-6">
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-5">
            {Array.from({ length: 5 }).map((_, idx) => (
              <CardSkeleton key={idx} lines={1} />
            ))}
          </div>
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
            <Skeleton className="h-80 rounded-xl lg:col-span-7" />
            <Skeleton className="h-80 rounded-xl lg:col-span-5" />
          </div>
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            <Skeleton className="h-72 rounded-xl" />
            <Skeleton className="h-72 rounded-xl" />
          </div>
        </div>
      ) : !hasAnyUploadedData ? (
        /* Empty State when no cleaned retail upload exists for this business */
        <EmptyState
          icon={UploadCloud}
          badgeText="No Retail Dataset Uploaded"
          title={`No Cleaned Sales Data for ${selectedBusiness?.business_name || 'This Business'}`}
          description="All dashboard KPIs, revenue trends, product rankings, geographic breakdowns, and business insights are computed directly from your uploaded retail transactions. Upload and clean a CSV or Excel dataset to unlock live analytics."
          action={
            <Link
              to="/data-upload"
              className="inline-flex items-center gap-2 rounded-lg bg-[#6366F1] px-4 py-2 text-xs font-medium text-white shadow-card hover:bg-indigo-600 sm:text-sm"
            >
              <UploadCloud className="h-4 w-4" />
              <span>Upload &amp; Clean Dataset</span>
            </Link>
          }
        />
      ) : (
        /* Live API-Driven Dashboard Sections */
        <div className="space-y-6">
          {/* 1. Overview KPIs */}
          <OverviewKpisSection kpis={summary?.kpis} />

          {/* 2. Revenue Analytics (Daily / Weekly / Monthly + Growth) */}
          <RevenueAnalyticsSection
            dailySeries={dailyTrends?.series || []}
            weeklySeries={weeklyTrends?.series || []}
            monthlySeries={monthlyTrends?.series || []}
          />

          {/* 3. Product Analytics (Top 10, Lowest, Comparison, Distribution) */}
          <ProductAnalyticsSection
            productsData={productsData}
            searchTerm={searchTerm}
          />

          {/* 4. Geographic Analytics (Country-wise Sales & Revenue Distribution) */}
          <GeographicAnalyticsSection
            countryData={countryData}
            searchTerm={searchTerm}
          />

          {/* 5. Business Insights (Best Period, Best Products, Trends, Unusual Changes) */}
          <BusinessInsightsSection insights={insights} />
        </div>
      )}
    </div>
  );
}
