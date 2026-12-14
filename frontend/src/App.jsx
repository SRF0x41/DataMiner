import { NavLink, Route, Routes } from 'react-router-dom'
import DocumentsPage from './pages/DocumentsPage.jsx'
import AnalyticsPage from './pages/AnalyticsPage.jsx'

export default function App() {
  return (
    <>
      <header className="topbar">
        <span className="brand">DataMiner</span>
        <nav>
          <NavLink to="/" end>Documents</NavLink>
          <NavLink to="/analytics">Analytics</NavLink>
        </nav>
      </header>
      <main>
        <Routes>
          <Route path="/" element={<DocumentsPage />} />
          <Route path="/analytics" element={<AnalyticsPage />} />
        </Routes>
      </main>
    </>
  )
}
