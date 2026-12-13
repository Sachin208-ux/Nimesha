import { Route, Routes, Link } from 'react-router-dom'
import { DemoBanner, Nav } from './components/ui'
import CommandDeck from './pages/CommandDeck'
import Mission from './pages/Mission'
import Candidates from './pages/Candidates'
import Drishti, { DrishtiEmpty } from './pages/Drishti'
import Pramana from './pages/Pramana'

export default function App() {
  return (
    <div className="app">
      <DemoBanner />
      <div className="wrap">
        <Nav />
        <Routes>
          <Route path="/" element={<CommandDeck />} />
          <Route path="/mission" element={<Mission />} />
          <Route path="/candidates" element={<Candidates />} />
          <Route path="/drishti" element={<DrishtiEmpty />} />
          <Route path="/drishti/:id" element={<Drishti />} />
          <Route path="/pramana" element={<Pramana />} />
          <Route path="*" element={<div className="page"><p>Page not found. <Link to="/">Back to the command deck</Link></p></div>} />
        </Routes>
      </div>
    </div>
  )
}
