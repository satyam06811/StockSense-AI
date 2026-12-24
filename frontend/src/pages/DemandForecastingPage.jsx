import React, { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  AlertCircle,
  AlertTriangle,
  BrainCircuit,
  Building2,
  UploadCloud,
} from 'lucide-react';
import PageHeader from '../components/ui/PageHeader';
import Badge from '../components/ui/Badge';
import Card from '../components/ui/Card';
import EmptyState from '../components/ui/EmptyState';
import Select from '../components/ui/Select';
import { CardSkeleton, Skeleton } from '../components/ui/Skeleton';
import ForecastControlsBar from '../components/forecasting/ForecastControlsBar';
import ForecastChartSection from '../components/forecasting/ForecastChartSection';
import ModelComparisonSection from '../components/forecasting/ModelComparisonSection';
import ForecastSummarySection from '../components/forecasting/ForecastSummarySection';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import {
  fetchDemandForecast,
  fetchForecastProducts,
} from '../services/forecastingService';

export default function DemandForecastingPage() {
  const {
    businesses,
    selectedBusiness,
    selectedBusinessId,
    setSelectedBusinessId,
  } = useAuth();
  const { addToast } = useToast();

  const [products, setProducts] = useState([]);
  const [selectedStockCode, setSelectedStockCode] = useState('');
  const [horizonDays, setHorizonDays] = useState(30);
  const [modelChoice, setModelChoice] = useState('auto');

  const [forecast, setForecast] = useState(null);
  const [loadingProducts, setLoadingProducts] = useState(true);
  const [runningForecast, setRunningForecast] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    if (!selectedBusinessId) return;
    setLoadingProducts(true);
    setProducts([]);
    setSelectedStockCode('');
    setForecast(null);
    setError('');

    fetchForecastProducts(selectedBusinessId)
      .then((data) => {
        const list = data.products || [];
        setProducts(list);
        const preferred = list.find((p) => p.ml_suitable) || list[0];
        if (preferred) {
          setSelectedStockCode(preferred.stock_code);
        }
      })
      .catch(() => {
        setProducts([]);
      })
      .finally(() => {
        setLoadingProducts(false);
      });
  }, [selectedBusinessId]);

  const runForecast = useCallback(
    async (showToast = false) => {
      if (!selectedBusinessId || !selectedStockCode) return;
      setRunningForecast(true);
      setError('');
      try {
        const data = await fetchDemandForecast(selectedBusinessId, {
          stockCode: selectedStockCode,
          horizonDays,
          modelChoice,
        });
        setForecast(data);
        if (showToast) {
          addToast({
            title: 'Forecast updated',
            description: data.is_sufficient_for_ml
              ? `Generated ${horizonDays}-day demand forecast using ${data.selected_model_name}.`
              : 'Insufficient history for ML evaluation; historical actuals displayed.',
            variant: data.is_sufficient_for_ml ? 'success' : 'info',
          });
        }
      } catch (err) {
        const msg =
          err?.response?.data?.detail ||
          'Unable to generate demand forecast for the selected product.';
        setError(msg);
      } finally {
        setRunningForecast(false);
      }
    },
    [selectedBusinessId, selectedStockCode, horizonDays, modelChoice, addToast]
  );

  useEffect(() => {
    if (selectedStockCode) {
      runForecast(false);
    }
  }, [selectedStockCode, horizonDays, modelChoice, runForecast]);

  const businessOptions = businesses.map((b) => ({
    value: String(b.id),
    label: b.business_name,
  }));

  return (
    <div className="space-y-6">
      <PageHeader
        title="Demand Forecasting"
        description={`Chronological Baseline, Random Forest & XGBoost SKU demand forecasting for ${selectedBusiness?.business_name || 'your business'}.`}
        badge={<Badge variant="indigo">Phase 7 ML Active</Badge>}
        actions={
          businesses.length > 0 && (
            <Select
              id="forecast-business-select"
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

      <ForecastControlsBar
        products={products}
        selectedStockCode={selectedStockCode}
        onSelectProduct={setSelectedStockCode}
        horizonDays={horizonDays}
        onSelectHorizon={setHorizonDays}
        modelChoice={modelChoice}
        onSelectModel={setModelChoice}
        onRunForecast={() => runForecast(true)}
        isRunning={runningForecast}
      />

      {error && (
        <div
          role="alert"
          className="flex items-start gap-2.5 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-xs text-rose-800"
        >
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-rose-600" />
          <span>{error}</span>
        </div>
      )}

      {loadingProducts || runningForecast ? (
        <div className="space-y-6">
          <Skeleton className="h-80 w-full rounded-xl" />
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
            <CardSkeleton lines={2} />
            <CardSkeleton lines={2} />
            <CardSkeleton lines={2} />
          </div>
        </div>
      ) : products.length === 0 ? (
        <EmptyState
          icon={BrainCircuit}
          badgeText="No Dataset Loaded"
          title="No Historical SKU Sales Available"
          description="Upload and clean a retail transaction dataset in Data Management before training chronological demand forecasting models."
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
      ) : forecast && !forecast.is_sufficient_for_ml ? (
        <div className="space-y-6">
          <Card className="border-amber-200 bg-amber-50/60">
            <div className="flex items-start gap-3">
              <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-amber-600" />
              <div>
                <h3 className="text-sm font-semibold text-[#111827]">
                  ML Forecasting Withheld — {forecast.reliability_assessment}
                </h3>
                <ul className="mt-1.5 list-disc space-y-1 pl-4 text-xs text-[#64748B]">
                  {forecast.limitations.map((lim, idx) => (
                    <li key={idx}>{lim}</li>
                  ))}
                </ul>
              </div>
            </div>
          </Card>

          <ForecastChartSection
            series={forecast.series}
            stockCode={forecast.stock_code}
            description={forecast.description}
            selectedModelName="Historical Actuals Only"
            horizonDays={horizonDays}
          />
        </div>
      ) : forecast ? (
        <div className="space-y-6">
          <ForecastChartSection
            series={forecast.series}
            stockCode={forecast.stock_code}
            description={forecast.description}
            selectedModelName={forecast.selected_model_name}
            horizonDays={horizonDays}
          />

          <ForecastSummarySection
            horizonSummaries={forecast.horizon_summaries}
            selectedHorizon={horizonDays}
            reliabilityAssessment={forecast.reliability_assessment}
            limitations={forecast.limitations}
          />

          <ModelComparisonSection
            modelComparison={forecast.model_comparison}
            splitInfo={forecast.split_info}
          />
        </div>
      ) : null}
    </div>
  );
}
