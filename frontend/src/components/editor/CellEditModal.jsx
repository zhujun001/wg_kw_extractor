import { useState, useEffect } from 'react'
import { TERRAIN_NAMES, TRANSPORT_NAMES } from '../../constants/terrain'
import { UNIT_TYPE_NAMES, STATUS_NAMES } from '../../constants/status'
import { TERRAIN_TYPES, TERRAIN_DEFAULT_HEIGHT, TERRAIN_DEFAULT_LOGISTICS, calcTransportationLevel } from './editorConstants'
import UnitEditModal from './UnitEditModal'
import './CellEditModal.css'

const TRANSPORT_OPTIONS = ['', 'bridge', 'road', 'railway']

export default function CellEditModal({ open, cellId, cellData, onSave, onClose }) {
  const [row, col] = cellId ? cellId.split(',').map(Number) : [0, 0]
  const [form, setForm] = useState({
    height: 0,
    terrain: 'plain',
    fortress_level: 0,
    logistics_level: 0.5,
    transportation_level: 0.5,
    transportation: null,
    score_point: false,
    score_value: 0,
    description: '',
    units: [],
  })
  const [unitModalOpen, setUnitModalOpen] = useState(false)
  const [editingUnitIndex, setEditingUnitIndex] = useState(null)

  useEffect(() => {
    if (cellData) {
      setForm({
        height: cellData.height ?? 0,
        terrain: cellData.terrain ?? 'plain',
        fortress_level: cellData.fortress_level ?? 0,
        logistics_level: cellData.logistics_level ?? 0.5,
        transportation_level: cellData.transportation_level ?? 0.5,
        transportation: cellData.transportation || null,
        score_point: !!cellData.score_point,
        score_value: cellData.score_value ?? 0,
        description: cellData.description ?? '',
        units: Array.isArray(cellData.units) ? [...cellData.units] : [],
      })
    }
  }, [cellData, open])

  const updateTerrainDefaults = (terrain, trans) => {
    setForm((f) => ({
      ...f,
      height: TERRAIN_DEFAULT_HEIGHT[terrain] ?? 0,
      logistics_level: TERRAIN_DEFAULT_LOGISTICS[terrain] ?? 0.5,
      transportation_level: calcTransportationLevel(terrain, trans || null),
    }))
  }

  const handleTerrainChange = (v) => {
    const trans = form.transportation
    if (v !== 'river' && trans === 'bridge') {
      setForm((f) => ({ ...f, terrain: v, transportation: null }))
      updateTerrainDefaults(v, null)
    } else {
      setForm((f) => ({ ...f, terrain: v }))
      updateTerrainDefaults(v, trans)
    }
  }

  const handleTransportChange = (v) => {
    const t = v || null
    if (t === 'bridge' && form.terrain !== 'river') return
    setForm((f) => ({
      ...f,
      transportation: t,
      transportation_level: calcTransportationLevel(form.terrain, t),
    }))
  }

  const handleSave = () => {
    const out = {
      ...form,
      transportation: form.transportation || null,
      score_value: Math.max(0, parseInt(form.score_value, 10) || 0),
    }
    onSave(out)
    onClose()
  }

  const handleAddUnit = () => {
    setEditingUnitIndex(null)
    setUnitModalOpen(true)
  }

  const handleEditUnit = (idx) => {
    setEditingUnitIndex(idx)
    setUnitModalOpen(true)
  }

  const handleDeleteUnit = (idx) => {
    if (window.confirm('确定删除该单位？')) {
      setForm((f) => ({ ...f, units: f.units.filter((_, i) => i !== idx) }))
    }
  }

  const handleUnitSave = (unit) => {
    if (editingUnitIndex != null && editingUnitIndex >= 0) {
      setForm((f) => {
        const u = [...f.units]
        u[editingUnitIndex] = unit
        return { ...f, units: u }
      })
    } else {
      setForm((f) => ({ ...f, units: [...f.units, unit] }))
    }
    setUnitModalOpen(false)
  }

  if (!open) return null

  return (
    <>
      <div className="cell-edit-modal-overlay" onClick={onClose}>
        <div className="cell-edit-modal" onClick={(e) => e.stopPropagation()}>
          <h2>编辑格子 ({row}, {col})</h2>

          <label>高度 (米)</label>
          <input type="number" min={0} value={form.height} onChange={(e) => setForm({ ...form, height: parseFloat(e.target.value) || 0 })} />

          <label>地形</label>
          <select value={form.terrain} onChange={(e) => handleTerrainChange(e.target.value)}>
            {TERRAIN_TYPES.map((t) => (
              <option key={t} value={t}>{TERRAIN_NAMES[t]}</option>
            ))}
          </select>

          <label>堡垒等级 (0-1)</label>
          <input type="number" min={0} max={1} step={0.1} value={form.fortress_level} onChange={(e) => setForm({ ...form, fortress_level: parseFloat(e.target.value) || 0 })} />

          <label>后勤等级 (0-1)</label>
          <input type="number" min={0} max={1} step={0.1} value={form.logistics_level} onChange={(e) => setForm({ ...form, logistics_level: parseFloat(e.target.value) || 0.5 })} />

          <label>交通设施</label>
          <select value={form.transportation || ''} onChange={(e) => handleTransportChange(e.target.value)}>
            {TRANSPORT_OPTIONS.map((t) => (
              <option key={t} value={t}>{t ? TRANSPORT_NAMES[t] : '无'}</option>
            ))}
          </select>
          {form.transportation === 'bridge' && form.terrain !== 'river' && (
            <small className="cell-edit-hint">桥梁只能在河流地形上设置</small>
          )}

          <h3>得分点</h3>
          <label className="checkbox-label">
            <input type="checkbox" checked={form.score_point} onChange={(e) => setForm({ ...form, score_point: e.target.checked })} />
            设为得分点
          </label>
          <label>攻占得分</label>
          <input type="number" min={0} value={form.score_value} onChange={(e) => setForm({ ...form, score_value: e.target.value })} />

          <label>描述</label>
          <textarea rows={2} value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} />

          <h3>部署单位</h3>
          <div className="cell-edit-units">
            {form.units.map((u, idx) => (
              <div key={idx} className="cell-edit-unit-item">
                <span>{u.name} ({u.party}) - {UNIT_TYPE_NAMES[u.type] || u.type} {u.number}{u.authorized_number != null ? `/${u.authorized_number}` : ''} · {STATUS_NAMES[u.status] || u.status}</span>
                <div>
                  <button type="button" onClick={() => handleEditUnit(idx)}>编辑</button>
                  <button type="button" onClick={() => handleDeleteUnit(idx)}>删除</button>
                </div>
              </div>
            ))}
          </div>
          <button type="button" onClick={handleAddUnit}>添加单位</button>

          <div className="cell-edit-modal-actions">
            <button type="button" onClick={onClose}>取消</button>
            <button type="button" onClick={handleSave}>保存</button>
          </div>
        </div>
      </div>

      <UnitEditModal
        open={unitModalOpen}
        unit={editingUnitIndex != null && editingUnitIndex >= 0 ? form.units[editingUnitIndex] : null}
        onSave={handleUnitSave}
        onClose={() => setUnitModalOpen(false)}
      />
    </>
  )
}
