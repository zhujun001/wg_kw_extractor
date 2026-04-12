import { useState, useEffect } from 'react'
import { useNavigate } from 'react-router-dom'
import { createGame, listGames, loadGame, deleteGame, renameGame, listBattlefields, getBattlefield, deleteBattlefield } from '../api'
import './Home.css'

const PAGE_SIZE = 10
const BF_PAGE_SIZE = 10

export default function Home() {
  const navigate = useNavigate()
  const [activeTab, setActiveTab] = useState('history')
  const [battlefield, setBattlefield] = useState(null)
  const [createdGameId, setCreatedGameId] = useState(null)
  const [loadedGameId, setLoadedGameId] = useState(null)
  const [redMode, setRedMode] = useState('human')
  const [blueMode, setBlueMode] = useState('ai')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)
  const [savedGames, setSavedGames] = useState([])
  const [loadingGames, setLoadingGames] = useState(false)
  const [battlefields, setBattlefields] = useState([])
  const [loadingBattlefields, setLoadingBattlefields] = useState(false)
  const [page, setPage] = useState(1)
  const [bfPage, setBfPage] = useState(1)
  const [bfSearch, setBfSearch] = useState('')
  const [loadedBattlefieldName, setLoadedBattlefieldName] = useState('')

  useEffect(() => {
    let cancelled = false
    async function fetch() {
      setLoadingGames(true)
      try {
        const games = await listGames()
        if (!cancelled) setSavedGames(games)
      } catch {
        if (!cancelled) setSavedGames([])
      } finally {
        if (!cancelled) setLoadingGames(false)
      }
    }
    fetch()
    return () => { cancelled = true }
  }, [createdGameId, loadedGameId])

  useEffect(() => {
    if (activeTab !== 'new' && activeTab !== 'map') return
    let cancelled = false
    async function fetch() {
      setLoadingBattlefields(true)
      try {
        const list = await listBattlefields()
        if (!cancelled) setBattlefields(list)
      } catch {
        if (!cancelled) setBattlefields([])
      } finally {
        if (!cancelled) setLoadingBattlefields(false)
      }
    }
    fetch()
    return () => { cancelled = true }
  }, [activeTab, createdGameId])

  const handleFileChange = (e) => {
    const file = e.target.files?.[0]
    if (!file) return
    const reader = new FileReader()
    reader.onload = (ev) => {
      try {
        const data = JSON.parse(ev.target?.result || '{}')
        setBattlefield(data)
        setLoadedBattlefieldName(file.name)
        setError('')
      } catch {
        setError('无效的 JSON 文件')
        setBattlefield(null)
        setLoadedBattlefieldName('')
      }
    }
    reader.readAsText(file)
  }

  const handleLoad = async (gameId) => {
    setError('')
    try {
      const res = await loadGame(gameId)
      setLoadedGameId(res.game_id)
    } catch (err) {
      setError(err.message || '载入失败')
    }
  }

  const handleRename = async (gameId, currentName) => {
    const newName = window.prompt('输入新名称', currentName || '')
    if (newName === null) return
    setError('')
    try {
      await renameGame(gameId, newName)
      const games = await listGames()
      setSavedGames(games)
    } catch (err) {
      setError(err.message || '重命名失败')
    }
  }

  const handleDelete = async (gameId) => {
    setError('')
    try {
      await deleteGame(gameId)
      setSavedGames((prev) => prev.filter((g) => g.game_id !== gameId))
    } catch (err) {
      setError(err.message || '删除失败')
    }
  }

  const handleSelectBattlefield = async (battlefieldId) => {
    setError('')
    try {
      const b = await getBattlefield(battlefieldId)
      setBattlefield(b)
      const bf = battlefields.find((x) => x.battlefield_id === battlefieldId)
      setLoadedBattlefieldName(bf?.name || bf?.battlefield_id?.slice(0, 8) || '')
    } catch (err) {
      setError(err.message || '加载战场失败')
    }
  }

  const handleEditBattlefield = (battlefieldId) => {
    getBattlefield(battlefieldId).then((b) => {
      navigate('/editor', { state: { battlefield: b } })
    }).catch((err) => {
      setError(err.message || '加载战场失败')
    })
  }

  const handleNewBattlefield = () => {
    navigate('/editor')
  }

  const handleDeleteBattlefield = async (battlefieldId) => {
    if (!window.confirm('确定要删除该战场吗？')) return
    setError('')
    try {
      await deleteBattlefield(battlefieldId)
      setBattlefields((prev) => prev.filter((b) => b.battlefield_id !== battlefieldId))
    } catch (err) {
      setError(err.message || '删除失败')
    }
  }

  const handleStart = async () => {
    if (!battlefield) {
      setError('请先载入战场 JSON 文件')
      return
    }
    setLoading(true)
    setError('')
    try {
      const res = await createGame(battlefield, redMode, blueMode)
      setCreatedGameId(res.game_id)
    } catch (err) {
      setError(err.message || '创建游戏失败')
    } finally {
      setLoading(false)
    }
  }

  const totalPages = Math.max(1, Math.ceil(savedGames.length / PAGE_SIZE))
  const paginatedGames = savedGames.slice((page - 1) * PAGE_SIZE, page * PAGE_SIZE)

  const filteredBattlefields = battlefields
    .filter((b) => !bfSearch.trim() || (b.name || '').toLowerCase().includes(bfSearch.trim().toLowerCase()))
    .sort((a, b) => ((a.name || '').localeCompare(b.name || '', 'zh-CN')))
  const bfTotalPages = Math.max(1, Math.ceil(filteredBattlefields.length / BF_PAGE_SIZE))
  const paginatedBattlefields = filteredBattlefields.slice((bfPage - 1) * BF_PAGE_SIZE, bfPage * BF_PAGE_SIZE)

  useEffect(() => {
    if (page > totalPages && totalPages > 0) setPage(totalPages)
  }, [page, totalPages])

  useEffect(() => {
    if (bfPage > bfTotalPages && bfTotalPages > 0) setBfPage(bfTotalPages)
  }, [bfPage, bfTotalPages])

  const RoleLinks = ({ gameId, label }) => (
    <div className="links">
      <p className="links-label">{label}</p>
      <div className="links-buttons">
        <a href={`/player/${gameId}?side=red`} target="_blank" rel="noopener noreferrer">红方玩家</a>
        <a href={`/player/${gameId}?side=blue`} target="_blank" rel="noopener noreferrer">蓝方玩家</a>
        <a href={`/referee/${gameId}`} target="_blank" rel="noopener noreferrer">裁判视角</a>
      </div>
    </div>
  )

  return (
    <div className="home">
      <header className="home-header">
        <h1>兵棋推演</h1>
      </header>
      <div className="home-tabs">
        <button
          type="button"
          className={`home-tab ${activeTab === 'history' ? 'active' : ''}`}
          onClick={() => setActiveTab('history')}
        >
          历史推演
        </button>
        <button
          type="button"
          className={`home-tab ${activeTab === 'new' ? 'active' : ''}`}
          onClick={() => setActiveTab('new')}
        >
          新的推演
        </button>
        <button
          type="button"
          className={`home-tab ${activeTab === 'map' ? 'active' : ''}`}
          onClick={() => setActiveTab('map')}
        >
          战场库
        </button>
      </div>

      {activeTab === 'history' && (
        <div className="home-tab-panel">
          <section className="card">
            <h2>历史推演</h2>
            {loadingGames ? (
              <p>加载中...</p>
            ) : savedGames.length === 0 ? (
              <p className="hint">暂无历史推演</p>
            ) : (
              <>
                <table className="saved-games-table">
                  <thead>
                    <tr>
                      <th className="col-name">名称</th>
                      <th className="col-round">回合数</th>
                      <th className="col-mode">对战双方</th>
                      <th className="col-actions">操作</th>
                    </tr>
                  </thead>
                  <tbody>
                    {paginatedGames.map((g) => (
                      <tr key={g.game_id}>
                        <td className="col-name">
                          <span
                            className="game-name"
                            title={g.display_name || g.game_id || '-'}
                          >
                            {g.display_name || g.game_id?.slice(0, 8) || '-'}
                          </span>
                        </td>
                        <td className="col-round">
                          {g.current_round ?? 1}
                        </td>
                        <td className="col-mode">
                          {g.red_mode || 'ai'}/{g.blue_mode || 'ai'}
                        </td>
                        <td className="col-actions">
                          <button type="button" onClick={() => handleLoad(g.game_id)}>载入</button>
                          <button type="button" onClick={() => handleRename(g.game_id, g.name || g.display_name)}>重命名</button>
                          <button type="button" onClick={() => handleDelete(g.game_id)}>删除</button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
                <div className="home-pagination">
                  <button
                    type="button"
                    disabled={page <= 1}
                    onClick={() => setPage((p) => Math.max(1, p - 1))}
                  >
                    上一页
                  </button>
                  <span className="page-info">第 {page} / {totalPages} 页</span>
                  <button
                    type="button"
                    disabled={page >= totalPages}
                    onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
                  >
                    下一页
                  </button>
                </div>
              </>
            )}
          </section>
          {error && <p className="error">{error}</p>}
          {loadedGameId && <RoleLinks gameId={loadedGameId} label="已载入推演，可打开以下界面：" />}
        </div>
      )}

      {activeTab === 'new' && (
        <div className="home-tab-panel">
          <section className="card">
            <h2>载入战场</h2>
            <div className="battlefield-source-row">
              <div className="file-input-wrap">
                <input
                  id="battlefield-file"
                  type="file"
                  accept=".json"
                  onChange={handleFileChange}
                  className="file-input-hidden"
                />
                <label htmlFor="battlefield-file" className="file-input-label">
                  选择文件
                </label>
                <span className={`file-input-hint ${battlefield ? 'loaded' : ''}`}>
                  {battlefield ? `已载入战场数据${loadedBattlefieldName ? `：${loadedBattlefieldName}` : ''}` : '未选择文件'}
                </span>
              </div>
              <div className="saved-battlefields-wrap">
                <label>或选择已保存战场</label>
                {loadingBattlefields ? (
                  <span className="hint">加载中...</span>
                ) : battlefields.length === 0 ? (
                  <span className="hint">暂无已保存战场</span>
                ) : (
                  <select
                    value=""
                    onChange={(e) => {
                      const id = e.target.value
                      if (id) handleSelectBattlefield(id)
                      e.target.value = ''
                    }}
                  >
                    <option value="">-- 选择 --</option>
                    {battlefields.map((b) => (
                      <option key={b.battlefield_id} value={b.battlefield_id}>
                        {b.name || b.battlefield_id?.slice(0, 8)} ({b.width || '?'}×{b.height || '?'})
                      </option>
                    ))}
                  </select>
                )}
              </div>
            </div>
          </section>
          <section className="card">
            <h2>对战模式</h2>
            <div className="mode-row">
              <label>
                红方：<select value={redMode} onChange={(e) => setRedMode(e.target.value)}>
                  <option value="human">人类</option>
                  <option value="ai">智能体</option>
                </select>
              </label>
            </div>
            <div className="mode-row">
              <label>
                蓝方：<select value={blueMode} onChange={(e) => setBlueMode(e.target.value)}>
                  <option value="human">人类</option>
                  <option value="ai">智能体</option>
                </select>
              </label>
            </div>
          </section>
          <section className="card">
            <button className="btn-start" onClick={handleStart} disabled={loading || !battlefield}>
              {loading ? '创建中...' : '开始游戏'}
            </button>
            {error && <p className="error">{error}</p>}
            {createdGameId && <RoleLinks gameId={createdGameId} label="游戏已创建，可打开以下界面：" />}
          </section>
          <p className="hint">
            人类 vs 人类时，红方和蓝方可在两个浏览器标签页分别打开玩家界面
          </p>
        </div>
      )}

      {activeTab === 'map' && (
        <div className="home-tab-panel">
          <section className="card">
            <div className="battlefield-library-header">
              <h2>战场库</h2>
              <button type="button" className="btn-new-battlefield" onClick={handleNewBattlefield}>
                新的战场
              </button>
            </div>
            <div className="battlefield-library-search">
              <input
                type="text"
                placeholder="按名字检索..."
                value={bfSearch}
                onChange={(e) => {
                  setBfSearch(e.target.value)
                  setBfPage(1)
                }}
              />
            </div>
            {loadingBattlefields ? (
              <p>加载中...</p>
            ) : paginatedBattlefields.length === 0 ? (
              <p className="hint">暂无战场数据</p>
            ) : (
              <>
                <table className="saved-games-table battlefield-table">
                  <thead>
                    <tr>
                      <th className="col-name">名称</th>
                      <th className="col-size">尺寸</th>
                      <th className="col-created">创建时间</th>
                      <th className="col-actions">操作</th>
                    </tr>
                  </thead>
                  <tbody>
                    {paginatedBattlefields.map((b) => (
                      <tr key={b.battlefield_id}>
                        <td className="col-name">
                          <span className="game-name" title={b.name || b.battlefield_id}>
                            {b.name || b.battlefield_id?.slice(0, 8) || '-'}
                          </span>
                        </td>
                        <td className="col-size">{b.width || '?'}×{b.height || '?'}</td>
                        <td className="col-created">{b.created_at ? b.created_at.slice(0, 10) : '-'}</td>
                        <td className="col-actions">
                          <button type="button" onClick={() => handleEditBattlefield(b.battlefield_id)}>载入编辑</button>
                          <button type="button" onClick={() => handleDeleteBattlefield(b.battlefield_id)}>删除</button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
                <div className="home-pagination">
                  <button
                    type="button"
                    disabled={bfPage <= 1}
                    onClick={() => setBfPage((p) => Math.max(1, p - 1))}
                  >
                    上一页
                  </button>
                  <span className="page-info">第 {bfPage} / {bfTotalPages} 页</span>
                  <button
                    type="button"
                    disabled={bfPage >= bfTotalPages}
                    onClick={() => setBfPage((p) => Math.min(bfTotalPages, p + 1))}
                  >
                    下一页
                  </button>
                </div>
              </>
            )}
          </section>
          {error && <p className="error">{error}</p>}
        </div>
      )}
    </div>
  )
}
