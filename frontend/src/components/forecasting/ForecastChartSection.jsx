import React from 'react';
import {
  Area,
  CartesianGrid,
  ComposedChart,
  Legend,
  Line,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import Card from '../ui/Card';
import Badge from '../ui/Badge';

export default function ForecastChartSection({
  series,
  stockCode,
  description,
  selectedModelName,
  horizonDays,
}) {
  const firstPredictedPoint = series.find((pt) => pt.is_predicted);

  const chartData = series.map((pt) => ({
    ...pt,
    bandRange:
      pt.lower_bound !== null && pt.upper_bound !== null
        ? [pt.lower_bound, pt.upper_bound]
        : null,
  }));

  return (
    <Card
      title={`Historical vs. Predicted Demand: ${stockCode}`}
      subtitle={`${description} • ${selectedModelName || 'Evaluation'} (${horizonDays}-day forward horizon)`}
      action={
        <div className="flex flex-wrap items-center gap-1.5">
          <Badge variant="indigo">Solid = Actual Sales</Badge>
          <Badge variant="info">Dashed = Predicted Demand</Badge>
        </div>
      }
    >
      {chartData.length > 0 ? (
        <div className="h-80 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <ComposedChart
              data={chartData}
              margin={{ top: 12, right: 20, left: 0, bottom: 0 }}
            >
              <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
              <XAxis dataKey="date" stroke="#64748B" fontSize={11} />
              <YAxis stroke="#64748B" fontSize={11} />
              <Tooltip
                formatter={(value, name) => {
                  if (Array.isArray(value)) {
                    return [`${value[0]} – ${value[1]} units`, name];
                  }
                  return [`${value} units`, name];
                }}
              />
              <Legend wrapperStyle={{ fontSize: '12px' }} />

              {firstPredictedPoint && (
                <ReferenceLine
                  x={firstPredictedPoint.date}
                  stroke="#94A3B8"
                  strokeDasharray="4 4"
                  label={{
                    value: 'Forecast Start',
                    position: 'top',
                    fill: '#64748B',
                    fontSize: 10,
                  }}
                />
              )}

              {/* Uncertainty Band for Predicted Horizon */}
              <Area
                name="Uncertainty Band (±1.28×RMSE)"
                type="monotone"
                dataKey="bandRange"
                fill="#06B6D4"
                fillOpacity={0.14}
                stroke="none"
              />

              {/* Actual Historical Sales */}
              <Line
                name="Actual Historical Units"
                type="monotone"
                dataKey="actual_units"
                stroke="#6366F1"
                strokeWidth={2.2}
                dot={false}
                connectNulls={false}
              />

              {/* Held-Out Test Split Backtest Predictions */}
              <Line
                name="Test Backtest Prediction"
                type="monotone"
                dataKey="backtest_predicted_units"
                stroke="#10B981"
                strokeWidth={2}
                strokeDasharray="4 3"
                dot={false}
                connectNulls={false}
              />

              {/* Future Recursive Predictions */}
              <Line
                name="Predicted Future Demand"
                type="monotone"
                dataKey="predicted_units"
                stroke="#06B6D4"
                strokeWidth={2.4}
                strokeDasharray="5 4"
                dot={false}
                connectNulls={false}
              />
            </ComposedChart>
          </ResponsiveContainer>
        </div>
      ) : (
        <div className="flex h-72 items-center justify-center rounded-lg border border-dashed border-[#E2E8F0] bg-[#F8FAFC] text-xs text-[#64748B]">
          No demand series available.
        </div>
      )}
    </Card>
  );
}
