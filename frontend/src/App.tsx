import { Navigate, Route, Routes } from 'react-router-dom'
import Create from './pages/Create'
import Game from './pages/Game'
import Lobby from './pages/Lobby'

export default function App() {
  return (
    <Routes>
      <Route path="/" element={<Lobby />} />
      <Route path="/create" element={<Create />} />
      <Route path="/create/:characterId" element={<Create />} />
      <Route path="/game/:sessionId" element={<Game />} />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  )
}
