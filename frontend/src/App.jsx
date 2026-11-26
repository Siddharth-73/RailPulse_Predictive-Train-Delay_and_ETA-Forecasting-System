import TrainSearchPage from './features/train-search/TrainSearchPage.jsx'
import SimulationPage from './features/simulation/SimulationPage.jsx'
import { Navigate, Route, Routes } from 'react-router-dom'

export default function App() {
  return (
    <Routes>
      <Route path="/" element={<TrainSearchPage />} />
      <Route path="/simulation" element={<SimulationPage />} />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  )
}
