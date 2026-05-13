import { useState } from 'react'
import { ProbabilityGauge } from './ProbabilityGauge'
import { ShapBarChart } from './ShapBarChart'
import { FeatureVectorGrid } from './FeatureVectorGrid'

interface Props {
  probability: number
  shap: Record<string, number>
  featureVector: number[]
}

export function XGBoostPanel({ probability, shap, featureVector }: Props) {
  const [tab, setTab] = useState<'gauge' | 'shap' | 'vector'>('gauge')

  return (
    <div className="bg-surface rounded-card border border-border overflow-hidden">
      {/* Header */}
      <div className="flex items-center justify-between px-4 py-3 border-b border-border bg-white">
        <div className="flex items-center gap-2">
          <span className="text-[11px] font-mono font-semibold bg-[#1A1A1A] text-white px-2 py-0.5 rounded">N-08</span>
          <span className="font-semibold text-[14px]">XGBoost Prediction</span>
          <span className="text-[11px] text-secondary">200 trees · depth 6 · AUC 0.9981</span>
        </div>
        <div className="flex gap-1">
          {(['gauge', 'shap', 'vector'] as const).map((t) => (
            <button
              key={t}
              className={`text-[12px] px-3 py-1 rounded-btn transition-colors ${tab === t ? 'bg-info text-white' : 'text-secondary hover:text-primary'}`}
              onClick={() => setTab(t)}
            >
              {t === 'gauge' ? 'Gauge' : t === 'shap' ? 'SHAP' : 'Features'}
            </button>
          ))}
        </div>
      </div>

      <div className="p-4">
        {tab === 'gauge' && <ProbabilityGauge probability={probability} />}
        {tab === 'shap' && <ShapBarChart shap={shap} featureVector={featureVector} />}
        {tab === 'vector' && <FeatureVectorGrid featureVector={featureVector} shap={shap} />}
      </div>
    </div>
  )
}
