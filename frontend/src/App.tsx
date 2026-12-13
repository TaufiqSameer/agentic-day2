import { Route, Routes } from 'react-router-dom'
import { Footer } from './components/Footer'
import { Navbar } from './components/Navbar'
import { ChallengesPage } from './pages/ChallengesPage'
import { AgentLabPage } from './pages/AgentLabPage'
import { DemonstrationsPage } from './pages/DemonstrationsPage'
import { LandingPage } from './pages/LandingPage'
import { NotFoundPage } from './pages/NotFoundPage'
import { LeaderboardPage, ResourcesPage } from './pages/UpcomingPage'
import { UnavailableDetailPage } from './pages/UnavailableDetailPage'

export default function App() {
  return (
    <div className="app-shell">
      <Navbar />
      <main>
        <Routes>
          <Route path="/" element={<LandingPage />} />
          <Route path="/lab" element={<AgentLabPage />} />
          <Route path="/demonstrations" element={<DemonstrationsPage />} />
          <Route path="/demonstrations/:id" element={<UnavailableDetailPage kind="demonstration" />} />
          <Route path="/challenges" element={<ChallengesPage />} />
          <Route path="/challenges/:id" element={<UnavailableDetailPage kind="challenge" />} />
          <Route path="/resources" element={<ResourcesPage />} />
          <Route path="/leaderboard" element={<LeaderboardPage />} />
          <Route path="*" element={<NotFoundPage />} />
        </Routes>
      </main>
      <Footer />
    </div>
  )
}
