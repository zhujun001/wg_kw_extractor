import { useState } from 'react'
import { TERRAIN_NAMES, TERRAIN_COLORS } from '../../constants/terrain'
import { DEFAULT_UNIT_TEMPLATES } from './UnitTemplates'
import { WEATHER_NAMES } from '../../constants/weather'
import { TERRAIN_TYPES, TERRAIN_DEFAULT_HEIGHT, TERRAIN_DEFAULT_LOGISTICS, calcTransportationLevel } from './editorConstants'
import './EditorPanel.css'

const WEATHER_OPTIONS = Object.keys(WEATHER_NAMES)
const WEATHER_NEIGHBORS = {
  clear: ['clear', 'cloudy'],
  cloudy: ['clear', 'cloudy', 'overcast'],
  overcast: ['cloudy', 'overcast', 'light_rain', 'fog'],
  light_rain: ['overcast', 'light_rain', 'heavy_rain'],
  heavy_rain: ['light_rain', 'heavy_rain', 'overcast', 'freezing'],
  fog: ['fog', 'overcast', 'light_rain'],
  light_snow: ['overcast', 'light_snow', 'heavy_snow'],
  heavy_snow: ['light_snow', 'heavy_snow', 'freezing'],
  freezing: ['light_snow', 'heavy_snow', 'freezing'],
}

export default function EditorPanel({
  width,
  height,
  onWidthChange,
  onHeightChange,
  onGenerateGrid,
  gameStart,
  onGameStartChange,
  turnTime,
  onTurnTimeChange,
  totalTurns,
  onTotalTurnsChange,
  attackerWinThreshold,
  onAttackerWinThresholdChange,
  defaultWeather,
  onDefaultWeatherChange,
  defaultWindLevel,
  onDefaultWindLevelChange,
  turnWeather,
  onTurnWeatherChange,
  defaultTerrain,
  onDefaultTerrainChange,
  defaultFortress,
  onDefaultFortressChange,
  defaultLogistics,
  onDefaultLogisticsChange,
  defaultTransport,
  onDefaultTransportChange,
  editMode,
  onEditModeChange,
  currentTerrain,
  onCurrentTerrainChange,
  currentUnitTemplateIndex,
  onCurrentUnitTemplateIndexChange,
  customUnitTemplate,
  onCustomTemplateEdit,
  fillSourceCellId,
  onFill,
  cellClipboard,
  copyPending,
  onCopyClick,
  pasteMode,
  onPasteClick,
}) {
  const [activeTab, setActiveTab] = useState('battlefield')

  const applyDefaultWeather = () => {
    const def = { weather: defaultWeather, wind_level: defaultWindLevel }
    onTurnWeatherChange(Array(totalTurns).fill(null).map(() => ({ ...def })))
  }

  const randomWeather = () => {
    const keys = WEATHER_OPTIONS
    let prev = keys[Math.floor(Math.random() * keys.length)]
    let prevWind = 1 + Math.floor(Math.random() * 5)
    const next = []
    for (let i = 0; i < totalTurns; i++) {
      const neighbors = WEATHER_NEIGHBORS[prev] || [prev]
      const useNeighbor = Math.random() < 0.9
      const candidates = useNeighbor ? neighbors : keys
      prev = candidates[Math.floor(Math.random() * candidates.length)]
      const windDelta = Math.floor(Math.random() * 5) - 2
      prevWind = Math.max(0, Math.min(12, prevWind + windDelta))
      next.push({ weather: prev, wind_level: prevWind })
    }
    onTurnWeatherChange(next)
  }

  const updateDefaultByTerrain = (terrain) => {
    onDefaultTerrainChange(terrain)
    onDefaultLogisticsChange(TERRAIN_DEFAULT_LOGISTICS[terrain] ?? 0.5)
    onDefaultTransportChange(calcTransportationLevel(terrain, null))
  }

  return (
    <div className="editor-panel">
      <div className="editor-panel-tabs">
        {['battlefield', 'quick', 'turns', 'weather'].map((t) => (
          <button
            key={t}
            type="button"
            className={activeTab === t ? 'active' : ''}
            onClick={() => setActiveTab(t)}
          >
            {t === 'battlefield' && '战场'}
            {t === 'quick' && '快速设置'}
            {t === 'turns' && '回合'}
            {t === 'weather' && '天气'}
          </button>
        ))}
      </div>

      {activeTab === 'battlefield' && (
        <div className="editor-panel-content">
          <h3>战场设置</h3>
          <label>宽度 (格)</label>
          <input type="number" min={1} value={width} onChange={(e) => onWidthChange(parseInt(e.target.value, 10) || 10)} />
          <label>高度 (格)</label>
          <input type="number" min={1} value={height} onChange={(e) => onHeightChange(parseInt(e.target.value, 10) || 10)} />
          <h3>默认地形</h3>
          <label>默认地形</label>
          <select value={defaultTerrain} onChange={(e) => updateDefaultByTerrain(e.target.value)}>
            {TERRAIN_TYPES.map((t) => (
              <option key={t} value={t}>{TERRAIN_NAMES[t]}</option>
            ))}
          </select>
          <label>默认高度 (米)</label>
          <input type="number" min={0} value={TERRAIN_DEFAULT_HEIGHT[defaultTerrain] ?? 0} readOnly />
          <label>默认堡垒等级 (0-1)</label>
          <input type="number" min={0} max={1} step={0.1} value={defaultFortress} onChange={(e) => onDefaultFortressChange(parseFloat(e.target.value) || 0)} />
          <label>默认后勤等级 (0-1)</label>
          <input type="number" min={0} max={1} step={0.1} value={defaultLogistics} onChange={(e) => onDefaultLogisticsChange(parseFloat(e.target.value) || 0.5)} />
          <label>默认交通等级 (0-1)</label>
          <input type="number" min={0} max={1} step={0.1} value={defaultTransport} onChange={(e) => onDefaultTransportChange(parseFloat(e.target.value) || 0.5)} />
          <button type="button" className="editor-panel-generate-btn" onClick={onGenerateGrid}>生成战场网格</button>
        </div>
      )}

      {activeTab === 'quick' && (
        <div className="editor-panel-content quick-settings">
          <section className="quick-section">
            <h3 className="quick-section-title">编辑模式</h3>
            <div className="quick-mode-btns">
              <button type="button" className={`quick-mode-btn ${editMode === 'terrain' ? 'active' : ''}`} onClick={() => onEditModeChange(editMode === 'terrain' ? null : 'terrain')} title="T">
                地形
              </button>
              <button type="button" className={`quick-mode-btn ${editMode === 'unit' ? 'active' : ''}`} onClick={() => onEditModeChange(editMode === 'unit' ? null : 'unit')} title="U">
                单位
              </button>
              <button type="button" className={`quick-mode-btn ${editMode === 'fill' ? 'active' : ''}`} onClick={() => onEditModeChange(editMode === 'fill' ? null : 'fill')}>
                填充
              </button>
            </div>
          </section>

          <section className="quick-section">
            <h3 className="quick-section-title">复制粘贴</h3>
            <div className="quick-toolbar">
              <button type="button" className={`quick-toolbar-btn ${copyPending ? 'active' : ''}`} onClick={onCopyClick} title="点击后点选源格">
                {copyPending ? '点选源格...' : '复制'}
              </button>
              <button type="button" className="quick-toolbar-btn" disabled={!cellClipboard} onClick={onPasteClick} title="粘贴到目标格">
                {pasteMode ? '粘贴中' : '粘贴'}
              </button>
            </div>
          </section>

          {(editMode === 'terrain' || editMode === 'fill') && (
            <section className="quick-section">
              <h3 className="quick-section-title">{editMode === 'terrain' ? '选择地形' : '目标地形'}</h3>
              <div className="terrain-palette">
                {TERRAIN_TYPES.map((t) => (
                  <button
                    key={t}
                    type="button"
                    className={`terrain-palette-btn ${currentTerrain === t ? 'active' : ''}`}
                    onClick={() => onCurrentTerrainChange(t)}
                    title={TERRAIN_NAMES[t]}
                  >
                    <span className="terrain-palette-color" style={{ background: TERRAIN_COLORS[t] || '#333' }} />
                    <span className="terrain-palette-name">{TERRAIN_NAMES[t]}</span>
                  </button>
                ))}
              </div>
              {editMode === 'fill' && (
                <div className="quick-fill-actions">
                  <button type="button" className="quick-fill-btn" disabled={!fillSourceCellId} onClick={onFill}>
                    填充连通同地形
                  </button>
                  {fillSourceCellId && <span className="quick-fill-hint">已选 {fillSourceCellId}</span>}
                </div>
              )}
            </section>
          )}

          {editMode === 'unit' && (
            <section className="quick-section">
              <h3 className="quick-section-title">单位模板</h3>
              <select
                className="quick-unit-select"
                value={currentUnitTemplateIndex ?? 0}
                onChange={(e) => {
                  const idx = parseInt(e.target.value, 10)
                  onCurrentUnitTemplateIndexChange(idx)
                  if (idx === -1 && !customUnitTemplate) {
                    onCustomTemplateEdit()
                  }
                }}
              >
                {DEFAULT_UNIT_TEMPLATES.map((t, idx) => (
                  <option key={idx} value={idx}>
                    {t.name} ({t.party === 'red' ? '红' : '蓝'})
                  </option>
                ))}
                <option value={-1}>自定义模板</option>
              </select>
              <div className="quick-unit-actions">
                <button
                  type="button"
                  className="quick-unit-edit-btn"
                  onClick={onCustomTemplateEdit}
                >
                  {currentUnitTemplateIndex === -1 ? '编辑自定义模板' : customUnitTemplate ? '编辑自定义模板' : '创建自定义模板'}
                </button>
                {currentUnitTemplateIndex === -1 && customUnitTemplate && (
                  <span className="quick-unit-custom-hint">使用自定义模板</span>
                )}
              </div>
            </section>
          )}

          <p className="quick-shortcut-hint">T 地形 · U 单位</p>
        </div>
      )}

      {activeTab === 'turns' && (
        <div className="editor-panel-content">
          <h3>开局时间</h3>
          <label>日</label>
          <input type="number" min={1} max={31} value={gameStart.day} onChange={(e) => onGameStartChange({ ...gameStart, day: parseInt(e.target.value, 10) || 1 })} />
          <label>时</label>
          <input type="number" min={0} max={23} value={gameStart.hour} onChange={(e) => onGameStartChange({ ...gameStart, hour: parseInt(e.target.value, 10) || 8 })} />
          <h3>回合配置</h3>
          <label>每回合时间</label>
          <input type="number" min={0} step={0.5} value={turnTime.value} onChange={(e) => onTurnTimeChange({ ...turnTime, value: parseFloat(e.target.value) || 30 })} />
          <select value={turnTime.unit} onChange={(e) => onTurnTimeChange({ ...turnTime, unit: e.target.value })}>
            <option value="minute">分钟</option>
            <option value="hour">小时</option>
          </select>
          <label>总回合数</label>
          <input type="number" min={1} value={totalTurns} onChange={(e) => onTotalTurnsChange(parseInt(e.target.value, 10) || 20)} />
          <label>进攻方获胜阈值</label>
          <input type="number" min={0} value={attackerWinThreshold} onChange={(e) => onAttackerWinThresholdChange(parseInt(e.target.value, 10) || 100)} />
        </div>
      )}

      {activeTab === 'weather' && (
        <div className="editor-panel-content">
          <h3>回合天气</h3>
          <label>默认天气</label>
          <select value={defaultWeather} onChange={(e) => onDefaultWeatherChange(e.target.value)}>
            {WEATHER_OPTIONS.map((w) => (
              <option key={w} value={w}>{WEATHER_NAMES[w]}</option>
            ))}
          </select>
          <label>默认风力 (0-12)</label>
          <input type="number" min={0} max={12} value={defaultWindLevel} onChange={(e) => onDefaultWindLevelChange(parseInt(e.target.value, 10) || 0)} />
          <div className="editor-panel-buttons">
            <button type="button" onClick={applyDefaultWeather}>应用默认到全部</button>
            <button type="button" onClick={randomWeather}>随机生成</button>
          </div>
          <label>各回合天气</label>
          <div className="turn-weather-table-wrap">
            <table className="turn-weather-table">
              <thead>
                <tr>
                  <th>回合</th>
                  <th>天气</th>
                  <th>风力</th>
                </tr>
              </thead>
              <tbody>
                {(turnWeather || []).map((tw, i) => (
                  <tr key={i}>
                    <td className="td-round">{i + 1}</td>
                    <td>
                      <select value={tw?.weather || 'clear'} onChange={(e) => {
                        const next = [...(turnWeather || [])]
                        while (next.length <= i) next.push({ weather: defaultWeather, wind_level: defaultWindLevel })
                        next[i] = { ...next[i], weather: e.target.value }
                        onTurnWeatherChange(next)
                      }}>
                        {WEATHER_OPTIONS.map((w) => (
                          <option key={w} value={w}>{WEATHER_NAMES[w]}</option>
                        ))}
                      </select>
                    </td>
                    <td className="td-wind">
                      <input type="number" min={0} max={12} value={tw?.wind_level ?? 0} onChange={(e) => {
                        const next = [...(turnWeather || [])]
                        while (next.length <= i) next.push({ weather: defaultWeather, wind_level: defaultWindLevel })
                        next[i] = { ...next[i], wind_level: parseInt(e.target.value, 10) || 0 }
                        onTurnWeatherChange(next)
                      }} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

    </div>
  )
}
