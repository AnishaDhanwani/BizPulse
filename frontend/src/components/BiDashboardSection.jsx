import React, { useMemo, useState } from 'react';
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { Filter, RotateCcw } from 'lucide-react';

const SERIES_COLORS = ['#4f46e5', '#059669', '#d97706', '#0284c7'];

export default function BiDashboardSection({
  bi,
  filters,
  onFilterChange,
  onResetFilters,
  filtering = false,
  canFilter = true,
}) {
  const [selectedDimTab, setSelectedDimTab] = useState(0);
  const [hiddenSeries, setHiddenSeries] = useState({});

  const breakdowns = bi?.dimension_breakdowns || [];
  const activeBreakdown = breakdowns[selectedDimTab] || breakdowns[0] || null;
  const availableDims = bi?.available_filters?.dimensions || {};
  const hasDateCol = Boolean(bi?.available_filters?.date_column);
  const tsMetrics = bi?.time_series_metrics || [];

  const activeFilterCount = useMemo(() => {
    let count = 0;
    if (filters.dateFrom) count += 1;
    if (filters.dateTo) count += 1;
    for (const vals of Object.values(filters.dimensionFilters || {})) {
      if (vals && vals.length > 0) count += 1;
    }
    return count;
  }, [filters]);

  if (!bi) return null;

  const handleDimSelect = (dim, value) => {
    if (!canFilter) return;
    const nextDims = { ...(filters.dimensionFilters || {}) };
    if (!value) {
      delete nextDims[dim];
    } else {
      nextDims[dim] = [value];
    }
    onFilterChange({ ...filters, dimensionFilters: nextDims });
  };

  const toggleBarDrilldown = (dim, value) => {
    if (!canFilter) return;
    const current = filters.dimensionFilters?.[dim]?.[0] || '';
    handleDimSelect(dim, current === value ? '' : value);
  };

  return (
    <section style={{ marginBottom: 24 }}>
      {/* Dynamic Filter Bar */}
      <div className="card" style={{ marginBottom: 16 }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 10, marginBottom: 12 }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 8, fontWeight: 700, fontSize: '0.95rem' }}>
            <Filter size={16} style={{ color: '#4f46e5' }} />
            <span>Interactive BI Filters</span>
            <span className="badge">{bi.row_count_filtered?.toLocaleString() || 0} rows</span>
          </div>
          {activeFilterCount > 0 && (
            <button
              type="button"
              className="btn btn-secondary"
              style={{ padding: '5px 10px', fontSize: '0.8rem' }}
              onClick={onResetFilters}
              disabled={filtering}
            >
              <RotateCcw size={13} />
              Reset filters ({activeFilterCount})
            </button>
          )}
        </div>

        <div className="controls-row">
          {hasDateCol && (
            <>
              <input
                type="date"
                className="input"
                style={{ flex: 'unset', minWidth: 145 }}
                value={filters.dateFrom || ''}
                disabled={!canFilter || filtering}
                onChange={(e) => onFilterChange({ ...filters, dateFrom: e.target.value })}
                aria-label="Filter start date"
              />
              <input
                type="date"
                className="input"
                style={{ flex: 'unset', minWidth: 145 }}
                value={filters.dateTo || ''}
                disabled={!canFilter || filtering}
                onChange={(e) => onFilterChange({ ...filters, dateTo: e.target.value })}
                aria-label="Filter end date"
              />
            </>
          )}

          {Object.entries(availableDims).map(([dim, values]) => (
            <select
              key={dim}
              className="input"
              style={{ flex: 'unset', minWidth: 155 }}
              value={filters.dimensionFilters?.[dim]?.[0] || ''}
              disabled={!canFilter || filtering}
              onChange={(e) => handleDimSelect(dim, e.target.value)}
              aria-label={`Filter by ${dim}`}
            >
              <option value="">All {dim}</option>
              {values.map((v) => (
                <option key={v} value={v}>
                  {v}
                </option>
              ))}
            </select>
          ))}
        </div>
      </div>

      {/* Charts Grid */}
      <div className="bi-charts-grid">
        {/* Time Series Chart */}
        <div className="card">
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 8, marginBottom: 12 }}>
            <h3 style={{ margin: 0, fontSize: '1rem' }}>Performance Over Time</h3>
            <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
              {tsMetrics.map((m, idx) => {
                const isHidden = Boolean(hiddenSeries[m]);
                return (
                  <button
                    key={m}
                    type="button"
                    className={`badge ${isHidden ? '' : 'badge-blue'}`}
                    style={{ cursor: 'pointer', opacity: isHidden ? 0.55 : 1 }}
                    onClick={() => setHiddenSeries((prev) => ({ ...prev, [m]: !prev[m] }))}
                  >
                    <span
                      style={{
                        width: 8,
                        height: 8,
                        borderRadius: '50%',
                        background: SERIES_COLORS[idx % SERIES_COLORS.length],
                      }}
                    />
                    {m}
                  </button>
                );
              })}
            </div>
          </div>

          {bi.time_series?.length > 0 ? (
            <div style={{ width: '100%', height: 260 }}>
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={bi.time_series} margin={{ top: 8, right: 12, left: 0, bottom: 0 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="period" tick={{ fill: '#64748b', fontSize: 11 }} minTickGap={20} />
                  <YAxis
                    tick={{ fill: '#64748b', fontSize: 11 }}
                    width={54}
                    tickFormatter={(v) => (Math.abs(v) >= 1000 ? `${(v / 1000).toFixed(1)}k` : v)}
                  />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: '#ffffff',
                      borderColor: '#e2e8f0',
                      borderRadius: 8,
                      fontSize: 12,
                    }}
                  />
                  <Legend />
                  {tsMetrics.map((m, idx) =>
                    hiddenSeries[m] ? null : (
                      <Area
                        key={m}
                        type="monotone"
                        dataKey={m}
                        stroke={SERIES_COLORS[idx % SERIES_COLORS.length]}
                        fill={SERIES_COLORS[idx % SERIES_COLORS.length]}
                        fillOpacity={0.12}
                        strokeWidth={2}
                      />
                    )
                  )}
                </AreaChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <div style={{ padding: '48px 0', textAlign: 'center', color: '#64748b', fontSize: '0.88rem' }}>
              No time-series periods available for the current selection.
            </div>
          )}
        </div>

        {/* Dimension Breakdown & Drill-down */}
        <div className="card">
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 8, marginBottom: 12 }}>
            <h3 style={{ margin: 0, fontSize: '1rem' }}>Segment Breakdown &amp; Drill-Down</h3>
            <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
              {breakdowns.map((b, idx) => (
                <button
                  key={b.dimension}
                  type="button"
                  className={`badge ${idx === selectedDimTab ? 'badge-blue' : ''}`}
                  style={{ cursor: 'pointer' }}
                  onClick={() => setSelectedDimTab(idx)}
                >
                  {b.dimension}
                </button>
              ))}
            </div>
          </div>

          {activeBreakdown ? (
            <>
              <div style={{ width: '100%', height: 190 }}>
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={activeBreakdown.items} margin={{ top: 4, right: 8, left: 0, bottom: 0 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis dataKey="value" tick={{ fill: '#64748b', fontSize: 11 }} />
                    <YAxis
                      tick={{ fill: '#64748b', fontSize: 11 }}
                      width={52}
                      tickFormatter={(v) => (Math.abs(v) >= 1000 ? `${(v / 1000).toFixed(1)}k` : v)}
                    />
                    <Tooltip
                      contentStyle={{
                        backgroundColor: '#ffffff',
                        borderColor: '#e2e8f0',
                        borderRadius: 8,
                        fontSize: 12,
                      }}
                    />
                    <Bar
                      dataKey="primary_value"
                      name={activeBreakdown.primary_metric}
                      radius={[6, 6, 0, 0]}
                      cursor={canFilter ? 'pointer' : 'default'}
                      onClick={(entry) => {
                        if (entry?.value) {
                          toggleBarDrilldown(activeBreakdown.dimension, entry.value);
                        }
                      }}
                    >
                      {activeBreakdown.items.map((item) => {
                        const isSelected =
                          filters.dimensionFilters?.[activeBreakdown.dimension]?.[0] === item.value;
                        return (
                          <Cell
                            key={item.value}
                            fill={isSelected ? '#7c3aed' : '#4f46e5'}
                          />
                        );
                      })}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              </div>

              <table className="drivers-table" style={{ marginTop: 10 }}>
                <thead>
                  <tr>
                    <th>{activeBreakdown.dimension}</th>
                    <th>{activeBreakdown.primary_metric}</th>
                    <th>Share</th>
                  </tr>
                </thead>
                <tbody>
                  {activeBreakdown.items.slice(0, 5).map((item) => {
                    const isSelected =
                      filters.dimensionFilters?.[activeBreakdown.dimension]?.[0] === item.value;
                    return (
                      <tr
                        key={item.value}
                        onClick={() => toggleBarDrilldown(activeBreakdown.dimension, item.value)}
                        style={{
                          cursor: canFilter ? 'pointer' : 'default',
                          background: isSelected ? '#eef2ff' : undefined,
                        }}
                      >
                        <td style={{ fontWeight: isSelected ? 700 : 500 }}>{item.value}</td>
                        <td>{item.primary_value.toLocaleString()}</td>
                        <td>{item.share_pct}%</td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </>
          ) : (
            <div style={{ padding: '48px 0', textAlign: 'center', color: '#64748b', fontSize: '0.88rem' }}>
              No categorical dimensions detected for breakdown.
            </div>
          )}
        </div>
      </div>
    </section>
  );
}
