import React from 'react';
import { BrainCircuit, Calendar, Package, RefreshCw } from 'lucide-react';
import Card from '../ui/Card';
import Select from '../ui/Select';
import Button from '../ui/Button';

const HORIZON_OPTIONS = [
  { value: '7', label: '7-Day Forecast' },
  { value: '30', label: '30-Day Forecast' },
  { value: '60', label: '60-Day Forecast' },
];

const MODEL_OPTIONS = [
  { value: 'auto', label: 'Auto (Best Test RMSE)' },
  { value: 'xgboost', label: 'XGBoost Regressor' },
  { value: 'random_forest', label: 'Random Forest Regressor' },
  { value: 'baseline', label: '7-Day Moving Avg Baseline' },
];

export default function ForecastControlsBar({
  products,
  selectedStockCode,
  onSelectProduct,
  horizonDays,
  onSelectHorizon,
  modelChoice,
  onSelectModel,
  onRunForecast,
  isRunning,
}) {
  const productOptions =
    products.length > 0
      ? products.map((p) => ({
          value: p.stock_code,
          label: `${p.stock_code} — ${p.description} (${p.calendar_span_days}d history, ${p.total_units_sold} units)`,
        }))
      : [{ value: '', label: 'No products available' }];

  return (
    <Card>
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-12">
        <div className="lg:col-span-5">
          <Select
            id="forecast-product-select"
            label="Product (SKU)"
            icon={Package}
            value={selectedStockCode}
            onChange={(e) => onSelectProduct(e.target.value)}
            options={productOptions}
            disabled={products.length === 0}
          />
        </div>

        <div className="lg:col-span-3">
          <Select
            id="forecast-horizon-select"
            label="Forecast Horizon"
            icon={Calendar}
            value={String(horizonDays)}
            onChange={(e) => onSelectHorizon(Number(e.target.value))}
            options={HORIZON_OPTIONS}
          />
        </div>

        <div className="lg:col-span-3">
          <Select
            id="forecast-model-select"
            label="Forecasting Model"
            icon={BrainCircuit}
            value={modelChoice}
            onChange={(e) => onSelectModel(e.target.value)}
            options={MODEL_OPTIONS}
          />
        </div>

        <div className="flex items-end lg:col-span-1">
          <Button
            variant="primary"
            size="md"
            className="w-full"
            disabled={!selectedStockCode}
            loading={isRunning}
            onClick={onRunForecast}
          >
            {!isRunning && <RefreshCw className="h-4 w-4" />}
            <span className="lg:hidden">Run Forecast</span>
          </Button>
        </div>
      </div>
    </Card>
  );
}
