export default function UnitDetailPanel({ unit, onClose }) {
  if (!unit) return null

  const numStr =
    unit.authorized_number != null && unit.authorized_number !== unit.number
      ? `${unit.number}/${unit.authorized_number}`
      : String(unit.number ?? '-')

  return (
    <section className="detail-panel unit-detail-panel">
      <div className="detail-panel-header">
        <h3>单位详情</h3>
        {onClose && (
          <button type="button" className="detail-panel-close" onClick={onClose} aria-label="关闭">
            ×
          </button>
        )}
      </div>
      <dl className="detail-panel-body">
        <div>
          <dt>名称</dt>
          <dd>{unit.name || unit.id || '-'}</dd>
        </div>
        <div>
          <dt>数量</dt>
          <dd>{numStr}</dd>
        </div>
        <div>
          <dt>经验</dt>
          <dd>{unit.experience != null ? Number(unit.experience).toFixed(2) : '-'}</dd>
        </div>
        <div>
          <dt>士气</dt>
          <dd>{unit.morale != null ? Number(unit.morale).toFixed(2) : '-'}</dd>
        </div>
        <div>
          <dt>组织度</dt>
          <dd>{unit.organization_level != null ? Number(unit.organization_level).toFixed(2) : '-'}</dd>
        </div>
        <div>
          <dt>补给量</dt>
          <dd>{unit.supplies != null ? unit.supplies : (unit.supply != null ? unit.supply : '-')}</dd>
        </div>
        {unit.status && (
          <div>
            <dt>状态</dt>
            <dd>{unit.status}</dd>
          </div>
        )}
      </dl>
    </section>
  )
}
