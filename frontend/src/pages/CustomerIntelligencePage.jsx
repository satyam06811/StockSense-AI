import React, { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  AlertCircle,
  BrainCircuit,
  Building2,
  Globe2,
  RefreshCw,
  RotateCcw,
  UploadCloud,
  Users,
} from 'lucide-react';
import PageHeader from '../components/ui/PageHeader';
import Badge from '../components/ui/Badge';
import Button from '../components/ui/Button';
import Card from '../components/ui/Card';
import EmptyState from '../components/ui/EmptyState';
import Select from '../components/ui/Select';
import { CardSkeleton, Skeleton } from '../components/ui/Skeleton';
import RfmOverviewSection from '../components/customers/RfmOverviewSection';
import SegmentDistributionSection from '../components/customers/SegmentDistributionSection';
import CustomerTableSection from '../components/customers/CustomerTableSection';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import { fetchAnalyticsFilters } from '../services/analyticsService';
import {
  downloadCustomerSegmentsCsv,
  fetchCustomerList,
  fetchCustomerOverview,
} from '../services/customerService';

const CLUSTER_OPTIONS = [
  { value: '', label: 'Auto Clusters (Silhouette)' },
  { value: '3', label: '3 Segments' },
  { value: '4', label: '4 Segments' },
  { value: '5', label: '5 Segments' },
  { value: '6', label: '6 Segments' },
];

export default function CustomerIntelligencePage() {
  const {
    businesses,
    selectedBusiness,
    selectedBusinessId,
    setSelectedBusinessId,
  } = useAuth();
  const { addToast } = useToast();

  const [filterOptions, setFilterOptions] = useState(null);
  const [globalFilters, setGlobalFilters] = useState({
    n_clusters: '',
    start_date: '',
    end_date: '',
    country: '',
  });

  const [tableFilters, setTableFilters] = useState({
    segment: '',
    search: '',
    high_value_only: false,
    sort_by: 'monetary',
    sort_dir: 'desc',
  });
  const [offset, setOffset] = useState(0);
  const limit = 20;

  const [overview, setOverview] = useState(null);
  const [listData, setListData] = useState(null);
  const [loadingOverview, setLoadingOverview] = useState(true);
  const [loadingList, setLoadingList] = useState(false);
  const [isExporting, setIsExporting] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    if (!selectedBusinessId) return;
    setGlobalFilters({
      n_clusters: '',
      start_date: '',
      end_date: '',
      country: '',
    });
    setTableFilters({
      segment: '',
      search: '',
      high_value_only: false,
      sort_by: 'monetary',
      sort_dir: 'desc',
    });
    setOffset(0);
    fetchAnalyticsFilters(selectedBusinessId)
      .then((data) => setFilterOptions(data))
      .catch(() => setFilterOptions(null));
  }, [selectedBusinessId]);

  const loadOverview = useCallback(async () => {
    if (!selectedBusinessId) return;
    setLoadingOverview(true);
    setError('');
    try {
      const data = await fetchCustomerOverview(selectedBusinessId, globalFilters);
      setOverview(data);
    } catch (err) {
      const msg =
        err?.response?.data?.detail ||
        'Unable to compute customer RFM & K-Means segmentation.';
      setError(msg);
    } finally {
      setLoadingOverview(false);
    }
  }, [selectedBusinessId, globalFilters]);

  const loadCustomerList = useCallback(async () => {
    if (!selectedBusinessId) return;
    setLoadingList(true);
    try {
      const data = await fetchCustomerList(selectedBusinessId, {
        ...globalFilters,
        ...tableFilters,
        limit,
        offset,
      });
      setListData(data);
    } catch {
      setListData(null);
    } finally {
      setLoadingList(false);
    }
  }, [selectedBusinessId, globalFilters, tableFilters, offset]);

  useEffect(() => {
    loadOverview();
  }, [loadOverview]);

  useEffect(() => {
    loadCustomerList();
  }, [loadCustomerList]);

  const handleGlobalChange = (key, val) => {
    setOffset(0);
    setGlobalFilters((prev) => ({ ...prev, [key]: val }));
  };

  const handleTableFilterChange = (key, val) => {
    setOffset(0);
    setTableFilters((prev) => ({ ...prev, [key]: val }));
  };

  const handleSort = (key) => {
    setOffset(0);
    setTableFilters((prev) => ({
      ...prev,
      sort_by: key,
      sort_dir: prev.sort_by === key && prev.sort_dir === 'desc' ? 'asc' : 'desc',
    }));
  };

  const handleExportCsv = async () => {
    if (!selectedBusinessId) return;
    setIsExporting(true);
    try {
      await downloadCustomerSegmentsCsv(selectedBusinessId, {
        ...globalFilters,
        ...tableFilters,
      });
      addToast({
        title: 'Export ready',
        description: 'Downloaded customer RFM & segmentation CSV.',
        variant: 'success',
      });
    } catch {
      addToast({
        title: 'Export failed',
        description: 'Unable to export customer intelligence CSV.',
        variant: 'error',
      });
    } finally {
      setIsExporting(false);
    }
  };

  const businessOptions = businesses.map((b) => ({
    value: String(b.id),
    label: b.business_name,
  }));

  const countryOptions = [
    { value: '', label: 'All Countries' },
    ...(filterOptions?.countries || []).map((c) => ({ value: c, label: c })),
  ];

  return (
    <div className="space-y-6">
      <PageHeader
        title="Customer Intelligence"
        description={`RFM scoring & K-Means customer segmentation for ${selectedBusiness?.business_name || 'your business'}.`}
        badge={<Badge variant="indigo">Phase 6 ML Active</Badge>}
        actions={
          businesses.length > 0 && (
            <Select
              id="customer-business-select"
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

      {/* Filter & Clustering Controls */}
      <Card>
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-5">
          <Select
            id="cust-cluster-k"
            label="K-Means Clusters"
            icon={BrainCircuit}
            value={globalFilters.n_clusters}
            onChange={(e) => handleGlobalChange('n_clusters', e.target.value)}
            options={CLUSTER_OPTIONS}
          />

          <div>
            <label
              htmlFor="cust-start-date"
              className="mb-1 block text-xs font-medium text-[#64748B]"
            >
              Start Date
            </label>
            <input
              id="cust-start-date"
              type="date"
              value={globalFilters.start_date}
              onChange={(e) => handleGlobalChange('start_date', e.target.value)}
              className="w-full rounded-lg border border-[#E2E8F0] bg-white px-3 py-2 text-xs text-[#111827] focus:border-[#6366F1] focus:outline-none focus:ring-2 focus:ring-[#6366F1]/20 sm:text-sm"
            />
          </div>

          <div>
            <label
              htmlFor="cust-end-date"
              className="mb-1 block text-xs font-medium text-[#64748B]"
            >
              End Date
            </label>
            <input
              id="cust-end-date"
              type="date"
              value={globalFilters.end_date}
              onChange={(e) => handleGlobalChange('end_date', e.target.value)}
              className="w-full rounded-lg border border-[#E2E8F0] bg-white px-3 py-2 text-xs text-[#111827] focus:border-[#6366F1] focus:outline-none focus:ring-2 focus:ring-[#6366F1]/20 sm:text-sm"
            />
          </div>

          <Select
            id="cust-country-filter"
            label="Country"
            icon={Globe2}
            value={globalFilters.country}
            onChange={(e) => handleGlobalChange('country', e.target.value)}
            options={countryOptions}
          />

          <div className="flex items-end gap-2">
            <Button
              variant="secondary"
              size="md"
              className="flex-1"
              onClick={() => {
                setGlobalFilters({
                  n_clusters: '',
                  start_date: '',
                  end_date: '',
                  country: '',
                });
                setTableFilters({
                  segment: '',
                  search: '',
                  high_value_only: false,
                  sort_by: 'monetary',
                  sort_dir: 'desc',
                });
                setOffset(0);
              }}
            >
              <RotateCcw className="h-3.5 w-3.5" />
              <span>Reset</span>
            </Button>
            <Button
              variant="primary"
              size="md"
              loading={loadingOverview}
              onClick={() => {
                loadOverview();
                loadCustomerList();
              }}
            >
              {!loadingOverview && <RefreshCw className="h-3.5 w-3.5" />}
              <span>Run</span>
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

      {loadingOverview ? (
        <div className="space-y-6">
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-5">
            {Array.from({ length: 5 }).map((_, i) => (
              <CardSkeleton key={i} lines={1} />
            ))}
          </div>
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            <Skeleton className="h-72 rounded-xl" />
            <Skeleton className="h-72 rounded-xl" />
          </div>
        </div>
      ) : !overview?.has_identified_customers ? (
        <div className="space-y-6">
          {overview?.anonymous_summary?.anonymous_transactions > 0 && (
            <RfmOverviewSection
              rfmOverview={overview.rfm_overview}
              repeatBehaviour={overview.repeat_behaviour}
              anonymousSummary={overview.anonymous_summary}
            />
          )}
          <EmptyState
            icon={Users}
            badgeText={
              overview?.has_data ? 'Guest-Only Transactions' : 'No Dataset Loaded'
            }
            title={
              overview?.has_data
                ? 'No Identified CustomerIDs Found'
                : 'No Customer Transaction Data Available'
            }
            description={
              overview?.has_data
                ? 'Your uploaded records do not contain identifiable CustomerID values. StockSense AI never fabricates fake customer profiles for missing IDs.'
                : 'Upload and clean a retail dataset with CustomerID records in Data Management to compute RFM scores and K-Means segments.'
            }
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
        </div>
      ) : (
        <div className="space-y-6">
          <RfmOverviewSection
            rfmOverview={overview.rfm_overview}
            repeatBehaviour={overview.repeat_behaviour}
            anonymousSummary={overview.anonymous_summary}
          />

          <SegmentDistributionSection
            segments={overview.segments}
            modelEvaluation={overview.model_evaluation}
            selectedSegment={tableFilters.segment}
            onSelectSegment={(segName) =>
              handleTableFilterChange('segment', segName)
            }
          />

          <CustomerTableSection
            customers={listData?.customers || []}
            totalCount={listData?.total_count || 0}
            availableSegments={listData?.available_segments || []}
            filters={tableFilters}
            onChangeFilter={handleTableFilterChange}
            onSort={handleSort}
            offset={offset}
            limit={limit}
            onPageChange={setOffset}
            onExportCsv={handleExportCsv}
            isExporting={isExporting}
            isLoading={loadingList}
          />
        </div>
      )}
    </div>
  );
}
