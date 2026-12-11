import React from 'react';
import { Area, AreaChart, ResponsiveContainer } from 'recharts';
import { Info, Minus, TrendingDown, TrendingUp } from 'lucide-react';

function formatKpiValue(value, format, currency = 'USD') {
  if (value === null || value === undefined || Number.isNaN(value)) return '—';
  if (format === 'currency') {
    try {
      return new Intl.NumberFormat(undefined, {
        style: 'currency',
        currency: currency || 'USD',
        maximumFractionDigits: Math.abs(value) >= 100 ? 0 : 2,
      }).format(value);
    } catch {
      return `${currency} ${Number(value).toLocaleString()}`;
    }
  }
  if (format === 'percent') {
    return `${Number(value).toFixed(1)}%`;
  }
  return Number(value).toLocaleString(undefined, { maximumFractionDigits: 2 });
}

export default function KpiCardsGrid({ bi, currency = 'USD', loading = false }) {
  if (!bi?.kpis || bi.kpis.length === 0) return null;

  const availableKpis = bi.kpis.filter((k) => k.available);
  const unavailableKpis = bi.kpis.filter((k) => !k.available);

  return (
    <section style={{ marginBottom: 24, opacity: loading ? 0.65 : 1, transition: 'opacity 0.15s' }}>
      <div className="kpi-grid">
        {availableKpis.map((kpi) => {
          const hasChange = kpi.change_pct !== null && kpi.change_pct !== undefined;
          const isPositive = hasChange && kpi.change_pct > 0;
          const isNegative = hasChange && kpi.change_pct < 0;
          const sparkData = (kpi.sparkline || []).map((v, i) => ({ i, v }));
          const strokeColor = isNegative ? '#dc2626' : '#4f46e5';

          return (
            <div key={kpi.key} className="card kpi-card">
              <div className="kpi-top">
                <div>
                  <div className="kpi-label">{kpi.label}</div>
                  <div className="kpi-value">{formatKpiValue(kpi.value, kpi.format, currency)}</div>
                </div>
                {sparkData.length >= 2 && (
                  <div style={{ width: 76, height: 38 }}>
                    <ResponsiveContainer width="100%" height="100%">
                      <AreaChart data={sparkData}>
                        <Area
                          type="monotone"
                          dataKey="v"
                          stroke={strokeColor}
                          strokeWidth={1.8}
                          fill={strokeColor}
                          fillOpacity={0.12}
                          isAnimationActive={false}
                        />
                      </AreaChart>
                    </ResponsiveContainer>
                  </div>
                )}
              </div>

              <div className="kpi-footer">
                {hasChange ? (
                  <span
                    className={`kpi-delta ${
                      isPositive ? 'positive' : isNegative ? 'negative' : 'neutral'
                    }`}
                  >
                    {isPositive ? (
                      <TrendingUp size={13} />
                    ) : isNegative ? (
                      <TrendingDown size={13} />
                    ) : (
                      <Minus size={13} />
                    )}
                    {isPositive ? '+' : ''}
                    {kpi.change_pct.toFixed(1)}% vs previous period
                  </span>
                ) : (
                  <span className="kpi-delta neutral">Overall dataset total</span>
                )}
              </div>
            </div>
          );
        })}
      </div>

      {unavailableKpis.length > 0 && (
        <div className="kpi-unavailable-bar">
          <Info size={14} style={{ flexShrink: 0, color: '#64748b' }} />
          <span>
            <strong>Not calculated (missing columns):</strong>{' '}
            {unavailableKpis.map((k) => `${k.label} (${k.unavailable_reason})`).join(' · ')}
          </span>
        </div>
      )}
    </section>
  );
}
