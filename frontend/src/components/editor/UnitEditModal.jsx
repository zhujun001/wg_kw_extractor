import { useState, useEffect } from 'react'
import { UNIT_TYPE_NAMES, STATUS_NAMES } from '../../constants/status'
import './UnitEditModal.css'

const UNIT_TYPES = Object.keys(UNIT_TYPE_NAMES)
const UNIT_LEVELS = { company: '连', battalion: '营' }
const STATUS_OPTIONS = ['ready_for_combat', 'defending', 'constructing_fortifications', 'marching', 'attacking', 'reorganizing', 'retreating', 'advance_scouting', 'destroyed', 'combat_incapable']

const defaultUnit = () => ({
  name: '',
  party: 'red',
  type: 'infantry',
  level: 'company',
  number: 100,
  authorized_number: undefined,
  experience: 0.5,
  morale: 0.8,
  organization_level: 0.8,
  supplies: 1000,
  status: 'ready_for_combat',
  description: '',
})

export default function UnitEditModal({ open, unit, onSave, onClose }) {
  const [form, setForm] = useState(defaultUnit())

  useEffect(() => {
    if (unit) {
      setForm({
        name: unit.name ?? '',
        party: unit.party ?? 'red',
        type: unit.type ?? 'infantry',
        level: unit.level ?? 'company',
        number: unit.number ?? 100,
        authorized_number: unit.authorized_number,
        experience: unit.experience ?? 0.5,
        morale: unit.morale ?? 0.8,
        organization_level: unit.organization_level ?? 0.8,
        supplies: unit.supplies ?? 1000,
        status: unit.status ?? 'ready_for_combat',
        description: unit.description ?? '',
      })
    } else {
      setForm(defaultUnit())
    }
  }, [unit, open])

  const handleSubmit = (e) => {
    e.preventDefault()
    const out = { ...form }
    if (out.authorized_number == null || out.authorized_number === '') {
      delete out.authorized_number
    } else {
      out.authorized_number = parseInt(out.authorized_number, 10)
    }
    out.number = parseInt(out.number, 10) || 100
    onSave(out)
    onClose()
  }

  if (!open) return null

  return (
    <div className="unit-edit-modal-overlay" onClick={onClose}>
      <div className="unit-edit-modal" onClick={(e) => e.stopPropagation()}>
        <h2>{unit ? (unit.id ? '编辑单位' : '编辑单位模板') : '添加单位'}</h2>
        <form onSubmit={handleSubmit}>
          <label>名称</label>
          <input value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} required />

          <label>阵营</label>
          <select value={form.party} onChange={(e) => setForm({ ...form, party: e.target.value })}>
            <option value="red">红方</option>
            <option value="blue">蓝方</option>
          </select>

          <label>类型</label>
          <select value={form.type} onChange={(e) => setForm({ ...form, type: e.target.value })}>
            {UNIT_TYPES.map((t) => (
              <option key={t} value={t}>{UNIT_TYPE_NAMES[t]}</option>
            ))}
          </select>

          <label>级别</label>
          <select value={form.level} onChange={(e) => setForm({ ...form, level: e.target.value })}>
            {Object.entries(UNIT_LEVELS).map(([v, l]) => (
              <option key={v} value={v}>{l}</option>
            ))}
          </select>

          <label>当前数量</label>
          <input type="number" min={1} value={form.number} onChange={(e) => setForm({ ...form, number: e.target.value })} required />

          <label>编制数量（可选）</label>
          <input type="number" min={1} placeholder="缺省同当前数量" value={form.authorized_number ?? ''} onChange={(e) => setForm({ ...form, authorized_number: e.target.value || undefined })} />

          <label>经验 (0-1)</label>
          <input type="number" min={0} max={1} step={0.1} value={form.experience} onChange={(e) => setForm({ ...form, experience: e.target.value })} required />

          <label>士气 (0-1)</label>
          <input type="number" min={0} max={1} step={0.01} value={form.morale} onChange={(e) => setForm({ ...form, morale: e.target.value })} required />

          <label>组织度 (0-1)</label>
          <input type="number" min={0} max={1} step={0.1} value={form.organization_level} onChange={(e) => setForm({ ...form, organization_level: e.target.value })} required />

          <label>补给</label>
          <input type="number" value={form.supplies} onChange={(e) => setForm({ ...form, supplies: e.target.value })} required />

          <label>状态</label>
          <select value={form.status} onChange={(e) => setForm({ ...form, status: e.target.value })}>
            {STATUS_OPTIONS.map((s) => (
              <option key={s} value={s}>{STATUS_NAMES[s] ?? s}</option>
            ))}
          </select>

          <label>描述</label>
          <textarea rows={2} value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} />

          <div className="unit-edit-modal-actions">
            <button type="button" onClick={onClose}>取消</button>
            <button type="submit">保存</button>
          </div>
        </form>
      </div>
    </div>
  )
}
