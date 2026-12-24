import React from 'react';
import {
  Activity,
  AlertTriangle,
  Award,
  CalendarCheck2,
  TrendingDown,
  TrendingUp,
} from 'lucide-react';
import Card from '../ui/Card';
import Badge from '../ui/Badge';
import { formatCurrency, formatNumber } from '../../utils/formatters';

function TrendBadge({ direction }) {
  if (direction === 'upward') return <Badge variant="success">Upward Trend</Badge>;
  if (direction === 'downward') return <Badge variant="danger">Downward Trend</Badge>;
  if (direction === 'stable') return <Badge variant="info">Stable</Badge>;
  return <Badge variant="neutral">Insufficient Data</Badge>;
}

export default function BusinessInsightsSection({ insights }) {
  const bestMonth = insights?.best_month;
  const bestDay = insights?.best_day;
  const topRev = insights?.top_revenue_product;
  const topVol = insights?.top_volume_product;
  const trend = insights?.sales_trend;
  const anomalies = insights?.unusual_changes || [];

  return (
    <section aria-label="Business Insights" className="space-y-4">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-base font-semibold text-[#111827]">
            Business Insights
          </h2>
          <p className="text-xs text-[#64748B]">
            Computed from verified SQL aggregations and statistical anomaly
            detection
          </p>
        </div>
        <Badge variant="indigo">Live Backend Insights</Badge>
      </div>

      <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-4">
        {/* 1. Best Sales Period */}
        <Card className="h-full">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wider text-[#64748B]">
              Best Sales Period
            </span>
            <CalendarCheck2 className="h-4 w-4 text-[#6366F1]" />
          </div>

          <div className="mt-3 space-y-3">
            <div>
              <p className="text-[11px] text-[#64748B]">Top Month</p>
              <p className="text-base font-bold text-[#111827]">
                {bestMonth ? bestMonth.period : '--'}
              </p>
              {bestMonth && (
                <p className="text-xs text-[#64748B]">
                  {formatCurrency(bestMonth.revenue)} &middot;{' '}
                  {formatNumber(bestMonth.orders)} orders
                </p>
              )}
            </div>

            <div className="border-t border-slate-100 pt-2.5">
              <p className="text-[11px] text-[#64748B]">Peak Single Day</p>
              <p className="text-sm font-semibold text-[#111827]">
                {bestDay ? bestDay.period : '--'}
              </p>
              {bestDay && (
                <p className="text-xs text-[#64748B]">
                  {formatCurrency(bestDay.revenue)} &middot;{' '}
                  {formatNumber(bestDay.units_sold)} units
                </p>
              )}
            </div>
          </div>
        </Card>

        {/* 2. Best Performing Products */}
        <Card className="h-full">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wider text-[#64748B]">
              Best Performing Products
            </span>
            <Award className="h-4 w-4 text-[#06B6D4]" />
          </div>

          <div className="mt-3 space-y-3">
            <div>
              <p className="text-[11px] text-[#64748B]">Highest Revenue SKU</p>
              <p className="truncate text-sm font-bold text-[#111827]">
                {topRev ? `${topRev.stock_code} — ${topRev.description}` : '--'}
              </p>
              {topRev && (
                <p className="text-xs text-[#64748B]">
                  {formatCurrency(topRev.revenue)} ({topRev.revenue_share_pct}%
                  share)
                </p>
              )}
            </div>

            <div className="border-t border-slate-100 pt-2.5">
              <p className="text-[11px] text-[#64748B]">Highest Volume SKU</p>
              <p className="truncate text-sm font-semibold text-[#111827]">
                {topVol ? `${topVol.stock_code} — ${topVol.description}` : '--'}
              </p>
              {topVol && (
                <p className="text-xs text-[#64748B]">
                  {formatNumber(topVol.units_sold)} units sold
                </p>
              )}
            </div>
          </div>
        </Card>

        {/* 3. Sales Trends */}
        <Card className="h-full">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wider text-[#64748B]">
              Sales Trends
            </span>
            <Activity className="h-4 w-4 text-[#6366F1]" />
          </div>

          <div className="mt-3 space-y-2.5">
            <TrendBadge direction={trend?.direction} />
            <p className="text-xs leading-relaxed text-[#64748B]">
              {trend?.summary || 'No trend data available.'}
            </p>
            <div className="border-t border-slate-100 pt-2.5 text-xs">
              <div className="flex justify-between">
                <span className="text-[#64748B]">Avg Period Revenue</span>
                <span className="font-mono font-semibold text-[#111827]">
                  {formatCurrency(trend?.average_period_revenue)}
                </span>
              </div>
              {trend?.latest_growth_pct !== null &&
                trend?.latest_growth_pct !== undefined && (
                  <div className="mt-1 flex justify-between">
                    <span className="text-[#64748B]">Latest Growth</span>
                    <span
                      className={`font-mono font-semibold ${
                        trend.latest_growth_pct >= 0
                          ? 'text-emerald-600'
                          : 'text-rose-600'
                      }`}
                    >
                      {trend.latest_growth_pct >= 0 ? '+' : ''}
                      {trend.latest_growth_pct}%
                    </span>
                  </div>
                )}
            </div>
          </div>
        </Card>

        {/* 4. Unusual Changes in Sales */}
        <Card className="h-full">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wider text-[#64748B]">
              Unusual Changes
            </span>
            <AlertTriangle className="h-4 w-4 text-amber-500" />
          </div>

          <div className="mt-3">
            {anomalies.length > 0 ? (
              <ul className="space-y-2">
                {anomalies.slice(0, 3).map((item) => (
                  <li
                    key={`${item.granularity}-${item.period}`}
                    className="rounded-lg border border-[#E2E8F0] bg-[#F8FAFC] px-3 py-2 text-xs"
                  >
                    <div className="flex items-center justify-between">
                      <span className="font-semibold text-[#111827]">
                        {item.period}
                      </span>
                      <span
                        className={`inline-flex items-center gap-1 font-medium ${
                          item.direction === 'spike'
                            ? 'text-emerald-700'
                            : 'text-rose-700'
                        }`}
                      >
                        {item.direction === 'spike' ? (
                          <TrendingUp className="h-3 w-3" />
                        ) : (
                          <TrendingDown className="h-3 w-3" />
                        )}
                        {item.direction}
                      </span>
                    </div>
                    <p className="mt-0.5 text-[11px] text-[#64748B]">
                      {formatCurrency(item.revenue)} &middot; {item.reason}
                    </p>
                  </li>
                ))}
              </ul>
            ) : (
              <div className="rounded-lg border border-dashed border-[#E2E8F0] bg-[#F8FAFC] p-3 text-xs leading-relaxed text-[#64748B]">
                No statistically unusual spikes or drops detected across the
                analyzed periods (requires 3+ periods with &ge;1.5&sigma;
                deviation or &ge;50% period swing).
              </div>
            )}
          </div>
        </Card>
      </div>
    </section>
  );
}
