import { useMemo } from 'react'
import { hexToPixel, parseCellId } from '../utils/hex'

const COLORS = {
  march: '#4ade80',
  attack: '#f87171',
  retreat: '#fbbf24',
}
const PARTY_COLORS = {
  red: { march: '#22c55e', attack: '#ef4444', retreat: '#f59e0b' },
  blue: { march: '#38bdf8', attack: '#f472b6', retreat: '#fbbf24' },
}

export default function ActionArrows({ arrows = [], cells = {}, hexSize = 22 }) {
  const lines = useMemo(() => {
    return arrows
      .filter((a) => a.from && a.to)
      .map((arrow) => {
        const fromP = parseCellId(arrow.from);
        const toP = parseCellId(arrow.to);
        if (!fromP || !toP) return null;
        const p1 = hexToPixel(fromP.row, fromP.col, hexSize);
        const p2 = hexToPixel(toP.row, toP.col, hexSize);
        const dx = p2.x - p1.x;
        const dy = p2.y - p1.y;
        const len = Math.sqrt(dx * dx + dy * dy) || 1;
        const nx = dx / len;
        const ny = dy / len;
        const arrowLen = 10;
        const tipX = p2.x - nx * arrowLen;
        const tipY = p2.y - ny * arrowLen;
        const perpX = -ny;
        const perpY = nx;
        const arrowW = 5;
        const leftX = tipX - nx * arrowLen + perpX * arrowW;
        const leftY = tipY - ny * arrowLen + perpY * arrowW;
        const rightX = tipX - nx * arrowLen - perpX * arrowW;
        const rightY = tipY - ny * arrowLen - perpY * arrowW;
        const lineD = `M ${p1.x} ${p1.y} L ${tipX} ${tipY}`;
        const headD = `M ${tipX} ${tipY} L ${leftX} ${leftY} L ${rightX} ${rightY} Z`;
        const partyColors = arrow.party && PARTY_COLORS[arrow.party]
        const color = partyColors ? (partyColors[arrow.type] || COLORS[arrow.type]) : (COLORS[arrow.type] || '#94a3b8')
        return {
          key: `${arrow.from}-${arrow.to}-${arrow.type}-${arrow.party || ''}`,
          lineD,
          headD,
          color,
        };
      })
      .filter(Boolean);
  }, [arrows, hexSize]);

  if (lines.length === 0) return null;

  return (
    <g>
      {lines.map(({ key, lineD, headD, color }) => (
        <g key={key}>
          <path d={lineD} stroke={color} strokeWidth={3} fill="none" opacity={0.9} />
          <path d={headD} fill={color} stroke={color} strokeWidth={1} opacity={0.9} />
        </g>
      ))}
    </g>
  );
}
