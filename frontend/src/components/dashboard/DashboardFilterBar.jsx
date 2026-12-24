import React from 'react';
import {
  Globe2,
  Package,
  RefreshCw,
  RotateCcw,
  Search,
} from 'lucide-react';
import Card from '../ui/Card';
import Select from '../ui/Select';
import Button from '../ui/Button';

const DATE_PRESETS = [
  { id: 'all', label: 'All Data' },
  { id: '7d', label: '7D' },
  { id: '30d', label: '30D' },
  { id: '90d', label: '90D' },
  { id: 'ytd', label: 'YTD' },
];

function subtractDaysIso(anchorIso, days) {
  const base = anchorIso ? new Date(`${anchorIso}T00:00:00`) : new Date();
  base.setDate(base.getDate() - days);
  return base.toISOString().slice(0, 10);
}

export default function DashboardFilterBar({
  filters,
  activePreset,
  onSelectPreset,
  onChangeFilter,
  onResetFilters,
  onRefresh,
  isRefreshing,
  filterOptions,
  searchTerm,
  onChangeSearchTerm,
}) {
  const productOptions = [
    { value: '', label: 'All Products' },
    ...(filterOptions?.products || []).map((p) => ({
      value: p.stock_code,
      label: `${p.stock_code} — ${p.description}`,
    })),
  ];

  const countryOptions = [
    { value: '', label: 'All Countries' },
    ...(filterOptions?.countries || []).map((c) => ({
      value: c,
      label: c,
    })),
  ];

  const handlePresetClick = (presetId) => {
    const maxDate =
      filterOptions?.date_bounds?.max_date ||
      new Date().toISOString().slice(0, 10);

    if (presetId === 'all') {
      onSelectPreset('all', '', '');
      return;
    }
    if (presetId === '7d') {
      onSelectPreset('7d', subtractDaysIso(maxDate, 7), maxDate);
      return;
    }
    if (presetId === '30d') {
      onSelectPreset('30d', subtractDaysIso(maxDate, 30), maxDate);
      return;
    }
    if (presetId === '90d') {
      onSelectPreset('90d', subtractDaysIso(maxDate, 90), maxDate);
      return;
    }
    if (presetId === 'ytd') {
      const yearStart = `${maxDate.slice(0, 4)}-01-01`;
      onSelectPreset('ytd', yearStart, maxDate);
    }
  };

  return (
    <Card className="border-[#E2E8F0]">
      <div className="flex flex-col gap-4">
        {/* Top Row: Quick Date Presets + Search + Refresh */}
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-1.5 rounded-lg border border-[#E2E8F0] bg-[#F8FAFC] p-1">
            {DATE_PRESETS.map((preset) => (
              <button
                key={preset.id}
                type="button"
                onClick={() => handlePresetClick(preset.id)}
                className={`rounded-md px-3 py-1 text-xs font-medium transition-colors ${
                  activePreset === preset.id
                    ? 'bg-white text-[#111827] shadow-card'
                    : 'text-[#64748B] hover:text-[#111827]'
                }`}
              >
                {preset.label}
              </button>
            ))}
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <div className="relative min-w-[210px] flex-1 sm:flex-initial">
              <Search className="pointer-events-none absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-[#64748B]" />
              <input
                type="search"
                value={searchTerm}
                onChange={(e) => onChangeSearchTerm(e.target.value)}
                placeholder="Search products or countries..."
                aria-label="Search dashboard tables"
                className="w-full rounded-lg border border-[#E2E8F0] bg-white py-1.5 pl-8 pr-3 text-xs text-[#111827] placeholder-[#64748B] focus:border-[#6366F1] focus:outline-none focus:ring-2 focus:ring-[#6366F1]/20"
              />
            </div>

            <Button
              variant="secondary"
              size="sm"
              onClick={onResetFilters}
              title="Clear all active filters"
            >
              <RotateCcw className="h-3.5 w-3.5" />
              <span>Reset</span>
            </Button>

            <Button
              variant="primary"
              size="sm"
              loading={isRefreshing}
              onClick={onRefresh}
            >
              {!isRefreshing && <RefreshCw className="h-3.5 w-3.5" />}
              <span>Refresh Analytics</span>
            </Button>
          </div>
        </div>

        {/* Bottom Row: Custom Date Range, Product, and Country Filters */}
        <div className="grid grid-cols-1 gap-3 border-t border-slate-100 pt-3.5 sm:grid-cols-2 lg:grid-cols-4">
          <div>
            <label
              htmlFor="dash-start-date"
              className="mb-1 block text-xs font-medium text-[#64748B]"
            >
              Start Date
            </label>
            <input
              id="dash-start-date"
              type="date"
              value={filters.start_date}
              onChange={(e) => onChangeFilter('start_date', e.target.value)}
              className="w-full rounded-lg border border-[#E2E8F0] bg-white px-3 py-2 text-xs text-[#111827] focus:border-[#6366F1] focus:outline-none focus:ring-2 focus:ring-[#6366F1]/20 sm:text-sm"
            />
          </div>

          <div>
            <label
              htmlFor="dash-end-date"
              className="mb-1 block text-xs font-medium text-[#64748B]"
            >
              End Date
            </label>
            <input
              id="dash-end-date"
              type="date"
              value={filters.end_date}
              onChange={(e) => onChangeFilter('end_date', e.target.value)}
              className="w-full rounded-lg border border-[#E2E8F0] bg-white px-3 py-2 text-xs text-[#111827] focus:border-[#6366F1] focus:outline-none focus:ring-2 focus:ring-[#6366F1]/20 sm:text-sm"
            />
          </div>

          <Select
            id="dash-product-filter"
            label="Product Filter"
            icon={Package}
            value={filters.stock_code}
            onChange={(e) => onChangeFilter('stock_code', e.target.value)}
            options={productOptions}
          />

          <Select
            id="dash-country-filter"
            label="Country Filter"
            icon={Globe2}
            value={filters.country}
            onChange={(e) => onChangeFilter('country', e.target.value)}
            options={countryOptions}
          />
        </div>
      </div>
    </Card>
  );
}
