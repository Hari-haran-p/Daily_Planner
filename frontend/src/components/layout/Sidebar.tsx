import { useEffect } from 'react'
import { NavLink } from 'react-router-dom'
import { useNotificationStore } from '../../store/notificationStore'
import { useAuthStore } from '../../store/authStore'
import client from '../../api/client'
import clsx from 'clsx'

const links = [
  { to: '/',               label: 'Dashboard',         icon: '📊' },
  { to: '/schedule',       label: 'Weekly Schedule',   icon: '📅' },
  { to: '/recommendations',label: 'AI Recommendations',icon: '🤖', badgeKey: 'recs'  as const },  
  // { to: '/syllabus',       label: 'Syllabus',          icon: '📚' },
  { to: '/exams',          label: 'Exams',             icon: '📝', badgeKey: 'exams' as const },
  { to: '/config',         label: 'Configuration',     icon: '⚙️' },
]

export default function Sidebar() {
  const { pendingRecsCount, pendingExamsCount, setPendingExamsCount } = useNotificationStore()
  const { user } = useAuthStore()

  useEffect(() => {
    if (!user) return
    client.get('/exams/pending/count').then((r) => setPendingExamsCount(r.data.count)).catch(() => {})
  }, [user])

  const badgeCount = (key?: 'recs' | 'exams') => {
    if (key === 'recs')  return pendingRecsCount
    if (key === 'exams') return pendingExamsCount
    return 0
  }

  return (
    <aside className="w-64 min-h-screen bg-white border-r border-gray-200 flex flex-col">
      <div className="p-6 border-b border-gray-100">
        <h1 className="text-xl font-bold text-gray-900">AI Planner</h1>
        <p className="text-xs text-gray-500 mt-0.5">Smart Study Assistant</p>
      </div>

      <nav className="flex-1 p-4 space-y-1">
        {links.map(({ to, label, icon, badgeKey }) => (
          <NavLink
            key={to}
            to={to}
            end={to === '/'}
            className={({ isActive }) =>
              clsx(
                'flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition-colors',
                isActive
                  ? 'bg-primary-50 text-primary-700'
                  : 'text-gray-600 hover:bg-gray-50 hover:text-gray-900'
              )
            }
          >
            <span className="text-base">{icon}</span>
            <span className="flex-1">{label}</span>
            {badgeKey && badgeCount(badgeKey) > 0 && (
              <span className={clsx('badge', badgeKey === 'exams' ? 'bg-orange-100 text-orange-700' : 'bg-red-100 text-red-700')}>
                {badgeCount(badgeKey)}
              </span>
            )}
          </NavLink>
        ))}
      </nav>
    </aside>
  )
}
