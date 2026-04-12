import { TERRAIN_COLORS, TERRAIN_NAMES } from '../constants/terrain'

const TERRAIN_ORDER = ['plain', 'hill', 'mountain', 'highland', 'river', 'jungle', 'forest']

export default function TerrainLegend({ className = '' }) {
  return (
    <div className={`terrain-legend ${className}`}>
      <h3 className="terrain-legend-title">地形图例</h3>
      <div className="terrain-legend-list">
        {TERRAIN_ORDER.map((key) => (
          <div key={key} className="terrain-legend-item">
            <span
              className="terrain-legend-color"
              style={{ backgroundColor: TERRAIN_COLORS[key] || '#888' }}
            />
            <span className="terrain-legend-label">{TERRAIN_NAMES[key] || key}</span>
          </div>
        ))}
      </div>
    </div>
  )
}
