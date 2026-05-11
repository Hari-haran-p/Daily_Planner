import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import toast from 'react-hot-toast'
import client from '../api/client'

interface SubjectProb {
  subject_id: string
  subject_name: string
  pass_probability: number
  percentage: number | null
  predicted_label: string
  exams_taken: number
}

interface DashboardData {
  study_hours_this_week: number
  planned_hours_this_week: number
  efficiency_percent: number
  today_done: number
  task_stats: { total: number; completed: number; pending: number; skipped: number }
  subject_pass_probabilities: SubjectProb[]
}

function MetricCard({ label, value, sub, color = 'text-indigo-600' }: {
  label: string; value: string | number; sub?: string; color?: string
}) {
  return (
    <div className="card">
      <p className="text-sm text-gray-500 mb-1">{label}</p>
      <p className={`text-2xl font-bold ${color}`}>{value}</p>
      {sub && <p className="text-xs text-gray-400 mt-0.5">{sub}</p>}
    </div>
  )
}

function TriggerButton({ event, label }: { event: string; label: string }) {
  const [loading, setLoading] = useState(false)
  const run = async () => {
    setLoading(true)
    try {
      await client.post('/recommendations/trigger', { trigger_event: event })
      toast.success('AI agents started! Check Recommendations when complete.')
    } catch {
      toast.error('Failed to trigger agents')
    } finally {
      setLoading(false)
    }
  }
  return (
    <button className="btn-secondary text-sm" onClick={run} disabled={loading}>
      {loading ? 'Running…' : label}
    </button>
  )
}

export default function Dashboard() {
  const { data, isLoading } = useQuery<DashboardData>({
    queryKey: ['dashboard'],
    queryFn: () => client.get('/analytics/dashboard').then((r) => r.data),
    refetchInterval: 30000,
  })

  const { data: weakTopics = [] } = useQuery({
    queryKey: ['weak-topics'],
    queryFn: () => client.get('/analytics/weak-topics').then((r) => r.data),
  })

  if (isLoading) return <div className="flex items-center justify-center h-64 text-gray-400">Loading…</div>

  const taskCompletion = data?.task_stats
    ? Math.round((data.task_stats.completed / Math.max(1, data.task_stats.total)) * 100)
    : 0

  const probData = (data?.subject_pass_probabilities || []).map((p) => ({
    name: p.subject_name,
    probability: p.percentage ?? 0,
    label: p.predicted_label,
    exams: p.exams_taken,
    noExam: p.exams_taken === 0,
  }))

  const effColor = (data?.efficiency_percent ?? 0) >= 80
    ? 'text-green-600'
    : (data?.efficiency_percent ?? 0) >= 50
      ? 'text-yellow-600'
      : 'text-red-500'

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-2xl font-bold text-gray-900">Dashboard</h2>
        <p className="text-gray-500 text-sm">Your study overview for this week</p>
      </div>

      {/* Metric Cards */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <MetricCard
          label="Actual Study Hours"
          value={`${data?.study_hours_this_week ?? 0}h`}
          sub={`Planned: ${data?.planned_hours_this_week ?? 0}h`}
        />
        <MetricCard
          label="Efficiency"
          value={`${data?.efficiency_percent ?? 0}%`}
          sub="Actual vs planned time"
          color={effColor}
        />
        <MetricCard
          label="Task Completion"
          value={`${taskCompletion}%`}
          sub={`${data?.task_stats?.completed ?? 0} / ${data?.task_stats?.total ?? 0} tasks`}
          color={taskCompletion >= 70 ? 'text-green-600' : 'text-indigo-600'}
        />
        <MetricCard
          label="Done Today"
          value={data?.today_done ?? 0}
          sub="Tasks completed today"
        />
      </div>

      {/* Task Overview + Pass Probabilities */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="card">
          <h3 className="font-semibold text-gray-900 mb-4">This Week's Tasks</h3>
          <div className="space-y-3">
            {[
              { label: 'Completed', value: data?.task_stats?.completed ?? 0, color: 'bg-green-500' },
              { label: 'Pending',   value: data?.task_stats?.pending   ?? 0, color: 'bg-yellow-400' },
              { label: 'Skipped',   value: data?.task_stats?.skipped   ?? 0, color: 'bg-red-400' },
            ].map(({ label, value, color }) => {
              const total = data?.task_stats?.total ?? 1
              return (
                <div key={label} className="flex items-center gap-3">
                  <div className={`w-3 h-3 rounded-full ${color}`} />
                  <span className="text-sm text-gray-600 flex-1">{label}</span>
                  <span className="text-sm font-semibold text-gray-900">{value}</span>
                  <div className="w-24 h-2 bg-gray-100 rounded-full overflow-hidden">
                    <div className={`h-full ${color} rounded-full`} style={{ width: `${Math.round((value / Math.max(1, total)) * 100)}%` }} />
                  </div>
                </div>
              )
            })}
            <div className="pt-2 border-t border-gray-100">
              <div className="flex items-center justify-between text-xs text-gray-500">
                <span>Overall progress</span>
                <span className="font-semibold">{taskCompletion}%</span>
              </div>
              <div className="mt-1 h-2 bg-gray-100 rounded-full overflow-hidden">
                <div className="h-full bg-green-500 rounded-full transition-all" style={{ width: `${taskCompletion}%` }} />
              </div>
            </div>
          </div>
        </div>

        <div className="card">
          <h3 className="font-semibold text-gray-900 mb-1">Subject Pass Rate</h3>
          <p className="text-xs text-gray-400 mb-4">Based on latest exam score per subject</p>
          <div className="space-y-3">
            {probData.length === 0 ? (
              <p className="text-sm text-gray-400 text-center py-6">Generate your schedule to see subjects.</p>
            ) : probData.map((p) => {
              const pct = p.probability
              const barColor = p.noExam ? 'bg-gray-200' : pct >= 70 ? 'bg-green-500' : pct >= 50 ? 'bg-yellow-400' : 'bg-red-400'
              const labelColor = p.noExam ? 'text-gray-400' : pct >= 70 ? 'text-green-600' : pct >= 50 ? 'text-yellow-600' : 'text-red-500'
              return (
                <div key={p.name}>
                  <div className="flex items-center justify-between mb-1">
                    <span className="text-sm font-medium text-gray-700">{p.name}</span>
                    <div className="flex items-center gap-2">
                      {p.noExam ? (
                        <span className="text-xs text-gray-400">No exam taken</span>
                      ) : (
                        <>
                          <span className={`text-xs font-semibold ${labelColor}`}>{pct}%</span>
                          <span className={`text-[10px] font-bold px-1.5 py-0.5 rounded-full ${pct >= 70 ? 'bg-green-100 text-green-700' : 'bg-red-100 text-red-600'}`}>
                            {p.label}
                          </span>
                          <span className="text-[10px] text-gray-400">{p.exams} exam{p.exams !== 1 ? 's' : ''}</span>
                        </>
                      )}
                    </div>
                  </div>
                  <div className="h-2 bg-gray-100 rounded-full overflow-hidden">
                    <div className={`h-full rounded-full transition-all ${barColor}`} style={{ width: `${pct}%` }} />
                  </div>
                </div>
              )
            })}
          </div>
        </div>
      </div>

      {/* Weak Topics */}
      <div className="card">
        <h3 className="font-semibold text-gray-900 mb-4">Weak Topics</h3>
        {(weakTopics as unknown[]).length === 0 ? (
          <p className="text-gray-400 text-sm text-center py-6">Take practice exams to identify weak topics.</p>
        ) : (
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
            {(weakTopics as Array<{ topic: string; frequency: number }>).slice(0, 10).map(({ topic, frequency }) => {
              const max = (weakTopics as Array<{ topic: string; frequency: number }>)[0]?.frequency ?? 1
              return (
                <div key={topic} className="flex items-center gap-3">
                  <span className="text-sm text-gray-700 flex-1 truncate">{topic}</span>
                  <div className="w-20 h-2 bg-gray-100 rounded-full overflow-hidden">
                    <div className="h-full bg-red-400 rounded-full" style={{ width: `${Math.min(100, (frequency / max) * 100)}%` }} />
                  </div>
                  <span className="text-xs text-gray-400 w-4 text-right">{frequency}x</span>
                </div>
              )
            })}
          </div>
        )}
      </div>

      {/* Quick Actions */}
      <div className="card">
        <h3 className="font-semibold text-gray-900 mb-3">Quick Actions</h3>
        <div className="flex flex-wrap gap-2">
          <TriggerButton event="manual_analysis" label="📊 Run Performance Analysis" />
          <TriggerButton event="full_analysis"   label="🤖 Full AI Analysis" />
        </div>
      </div>
    </div>
  )
}
