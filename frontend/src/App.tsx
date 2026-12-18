import { Route, Routes } from 'react-router-dom'
import { Footer } from './components/Footer'
import { Navbar } from './components/Navbar'
import { ChallengesPage } from './pages/ChallengesPage'
import { ChallengeWorkspacePage } from './pages/ChallengeWorkspacePage'
import { AgentLabPage } from './pages/AgentLabPage'
import { DemonstrationsPage } from './pages/DemonstrationsPage'
import { EvaluationPage } from './pages/EvaluationPage'
import { DirectPromptInjectionPage } from './pages/DirectPromptInjectionPage'
import { ScopeCreepPage } from './pages/ScopeCreepPage'
import { W05DemoWorkspace } from './pages/W05DemoWorkspace'
import { ToolPoisoningPage } from './pages/ToolPoisoningPage'
import { HumanReviewPage } from './pages/HumanReviewPage'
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
          <Route path="/evaluation" element={<EvaluationPage />} />
          <Route path="/demonstrations" element={<DemonstrationsPage />} />
          <Route path="/demonstrations/01" element={<DirectPromptInjectionPage />} />
          <Route path="/demonstrations/02" element={<W05DemoWorkspace demo="02" />} />
          <Route path="/demonstrations/03" element={<ScopeCreepPage />} />
          <Route path="/demonstrations/04" element={<W05DemoWorkspace demo="04" />} />
          <Route path="/demonstrations/05" element={<ToolPoisoningPage />} />
          <Route path="/demonstrations/06" element={<HumanReviewPage />} />
          <Route path="/demonstrations/:id" element={<UnavailableDetailPage kind="demonstration" />} />
          <Route path="/challenges" element={<ChallengesPage />} />
          <Route path="/challenges/01" element={<ChallengeWorkspacePage challengeId="01" />} />
          <Route path="/challenges/03" element={<ChallengeWorkspacePage challengeId="03" />} />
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
