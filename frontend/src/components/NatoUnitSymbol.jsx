/**
 * 北约军事符号（APP-6 风格）
 * 参考 mapgen 的 unit-indicator-nato 样式
 */
const COLORS = { red: '#c41e3a', blue: '#0066b3' }
const COLORS_DIM = { red: '#8b5a5a', blue: '#4a6b8a' }
const BORDER = '#1a1a1a'
const DESTROYED_FILL = '#6b7280'

export default function NatoUnitSymbol({ unit, size = 10, x = 0, y = 0 }) {
  const party = unit?.party || 'red'
  const type = (unit?.type || 'infantry').toLowerCase()
  const status = (unit?.status || '').toLowerCase()
  const isDestroyed = status === 'destroyed'
  const isCombatIncapable = status === 'combat_incapable'
  const fill = isDestroyed
    ? DESTROYED_FILL
    : isCombatIncapable
      ? (COLORS_DIM[party] || COLORS_DIM.red)
      : (COLORS[party] || COLORS.red)

  const baseProps = {
    fill,
    stroke: BORDER,
    strokeWidth: 1,
  }

  const renderSymbol = () => {
    switch (type) {
      case 'infantry':
        return <rect x={-size * 0.7} y={-size} width={size * 1.4} height={size * 2} rx={0} {...baseProps} />
      case 'mechanized_infantry':
      case 'tank':
        return <ellipse cx={0} cy={0} rx={size * 1.1} ry={size * 0.75} {...baseProps} />
      case 'artillery':
        return <circle cx={0} cy={0} r={size} {...baseProps} />
      case 'special_forces':
        return <polygon points={`0,${-size} ${size},0 0,${size} ${-size},0`} {...baseProps} />
      case 'drone':
        return (
          <polygon
            points={`0,${-size * 1.2} ${-size * 0.8},${size * 0.8} ${size * 0.8},${size * 0.8}`}
            fill={fill}
            stroke={BORDER}
            strokeWidth={1}
          />
        )
      case 'air_defense':
        return <rect x={-size * 0.9} y={-size * 0.75} width={size * 1.8} height={size * 1.5} rx={2} {...baseProps} />
      case 'electronic_warfare':
        return <rect x={-size * 0.9} y={-size * 0.75} width={size * 1.8} height={size * 1.5} rx={4} {...baseProps} />
      default:
        return <rect x={-size * 0.7} y={-size} width={size * 1.4} height={size * 2} {...baseProps} />
    }
  }

  return (
    <g transform={`translate(${x}, ${y})`} style={{ pointerEvents: 'inherit' }}>
      {renderSymbol()}
    </g>
  )
}
