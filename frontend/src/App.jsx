import { Routes, Route } from 'react-router-dom'
import Home from './pages/Home'
import Player from './pages/Player'
import Referee from './pages/Referee'
import MapEditor from './pages/MapEditor'

function App() {
  return (
    <Routes>
      <Route path="/" element={<Home />} />
      <Route path="/editor" element={<MapEditor />} />
      <Route path="/player/:gameId" element={<Player />} />
      <Route path="/referee/:gameId" element={<Referee />} />
    </Routes>
  )
}

export default App
