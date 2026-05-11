import { useEffect } from 'react'
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom'
import { useAuthStore } from './store/authStore'
import client from './api/client'
import Layout from './components/layout/Layout'
import Login from './pages/Login'
import Dashboard from './pages/Dashboard'
import WeeklySchedule from './pages/WeeklySchedule'
import RecommendationApproval from './pages/RecommendationApproval'
import SyllabusTracker from './pages/SyllabusTracker'
import ExamDashboard from './pages/ExamDashboard'
import Configuration from './pages/Configuration'

function RequireAuth({ children }: { children: React.ReactNode }) {
  const { token } = useAuthStore()
  if (!token) return <Navigate to="/login" replace />
  return <>{children}</>
}

function AuthLoader({ children }: { children: React.ReactNode }) {
  const { token, setUser } = useAuthStore()

  useEffect(() => {
    if (token) {
      client.get('/users/me').then((r) => setUser(r.data)).catch(() => {})
    }
  }, [token])

  return <>{children}</>
}

export default function App() {
  return (
    <BrowserRouter>
      <AuthLoader>
        <Routes>
          <Route path="/login" element={<Login />} />
          <Route path="/" element={<RequireAuth><Layout /></RequireAuth>}>
            <Route index element={<Dashboard />} />
            <Route path="schedule" element={<WeeklySchedule />} />
            <Route path="recommendations" element={<RecommendationApproval />} />
            <Route path="syllabus" element={<SyllabusTracker />} />
            <Route path="exams" element={<ExamDashboard />} />
            <Route path="config" element={<Configuration />} />
          </Route>
        </Routes>
      </AuthLoader>
    </BrowserRouter>
  )
}
