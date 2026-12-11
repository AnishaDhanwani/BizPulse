import React from 'react';
import { ShieldCheck, ShieldAlert, TrendingUp, TrendingDown, AlertTriangle } from 'lucide-react';
import FindingsChart from './FindingsChart.jsx';

export default function InsightCard({ insight }) {
  const { finding, validation } = insight;

  const impactClass =
    insight.impact === 'high'
      ? 'badge-red'
      : insight.impact === 'medium'
      ? 'badge-amber'
      : 'badge-blue';

  const isNegative = (finding.change_pct || 0) < 0;

  return (
    <div className="card insight-card">
      <div>
        <div className="insight-badges">
          <span className={`badge ${impactClass}`}>{insight.impact.toUpperCase()} IMPACT</span>
          <span className="badge">
            {finding.kind === 'anomaly' ? (
              <AlertTriangle size={12} color="#d97706" />
            ) : isNegative ? (
              <TrendingDown size={12} color="#dc2626" />
            ) : (
              <TrendingUp size={12} color="#059669" />
            )}
            {finding.kind.replace('_', ' ')}
          </span>
          <span className="badge">Confidence: {Math.round(insight.confidence * 100)}%</span>
          <span
            className={`badge ${validation.passed ? 'badge-green' : 'badge-amber'}`}
            title={validation.notes}
          >
            {validation.passed ? <ShieldCheck size={13} /> : <ShieldAlert size={13} />}
            {validation.passed
              ? `Verified (${validation.checked_numbers.length} nums)`
              : `Flagged (${validation.unverified_numbers.length})`}
          </span>
        </div>

        <h3 className="insight-headline">{insight.headline}</h3>

        <div className="insight-section">
          <strong>Why it happened:</strong> {insight.explanation}
        </div>

        <div className="insight-section">
          <strong>Evidence:</strong> {insight.evidence}
        </div>

        <div className="action-box">
          <strong>Recommended Action:</strong> {insight.recommended_action}
        </div>
      </div>

      <div>
        <div style={{ fontSize: '0.78rem', color: '#94a3b8', marginBottom: 4, fontWeight: 600 }}>
          {finding.metric} ({finding.period})
        </div>
        <FindingsChart series={finding.series} metric={finding.metric} />

        {finding.top_drivers && finding.top_drivers.length > 0 && (
          <table className="drivers-table">
            <thead>
              <tr>
                <th>Top Driver</th>
                <th>Delta</th>
                <th>Share</th>
              </tr>
            </thead>
            <tbody>
              {finding.top_drivers.map((d, idx) => (
                <tr key={idx}>
                  <td>
                    {d.dimension}: <strong>{d.value}</strong>
                  </td>
                  <td>{d.delta >= 0 ? `+${d.delta.toLocaleString()}` : d.delta.toLocaleString()}</td>
                  <td>{d.contribution_pct}%</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
}
