import { useState } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import toast from 'react-hot-toast'
import client from '../api/client'

type StatusFilter = 'pending' | 'approved' | 'rejected' | 'all'

interface Rec {
  id: string
  recommendation_type: string
  title: string
  reason: string
  expected_impact: string
  confidence_score: number
  supporting_data: Record<string, unknown> | null
  payload: Record<string, unknown> | null
  status: string
  created_at: string
}

const TYPE_META: Record<string, { icon: string; color: string; label: string }> = {
  time_adjustment:  { icon: '⏱', color: 'bg-blue-100 text-blue-700 border-blue-200',    label: 'Time Adjustment'  },
  skip_pattern:     { icon: '⚠️', color: 'bg-yellow-100 text-yellow-700 border-yellow-200', label: 'Skip Pattern'  },
  subject_focus:    { icon: '📚', color: 'bg-purple-100 text-purple-700 border-purple-200', label: 'Subject Focus' },
  schedule_change:  { icon: '📅', color: 'bg-orange-100 text-orange-700 border-orange-200', label: 'Schedule'      },
  general:          { icon: '💡', color: 'bg-gray-100 text-gray-700 border-gray-200',     label: 'General'         },
  data_collection_request: { icon: '📊', color: 'bg-gray-100 text-gray-600 border-gray-200', label: 'Info' },
}

function ConfidenceBar({ score }: { score: number }) {
  const pct = Math.round(score * 100)
  const color = pct >= 80 ? 'bg-green-400' : pct >= 60 ? 'bg-yellow-400' : 'bg-red-400'
  return (
    <div className="flex items-center gap-2">
      <div className="flex-1 h-1.5 bg-gray-100 rounded-full overflow-hidden">
        <div className={`h-full ${color} rounded-full transition-all`} style={{ width: `${pct}%` }} />
      </div>
      <span className="text-xs font-medium text-gray-500 w-8 text-right">{pct}%</span>
    </div>
  )
}

function RecCard({ rec, onAction }: { rec: Rec; onAction: () => void }) {
  const qc = useQueryClient()
  const meta = TYPE_META[rec.recommendation_type] ?? TYPE_META.general
  const [showData, setShowData] = useState(false)

  const invalidate = () => {
    qc.invalidateQueries({ queryKey: ['recommendations'] })
    qc.invalidateQueries({ queryKey: ['rec-count'] })
    onAction()
  }

  const approveMut = useMutation({
    mutationFn: () => client.post(`/recommendations/${rec.id}/approve`),
    onSuccess: () => { toast.success('Recommendation approved!'); invalidate() },
    onError: () => toast.error('Failed to approve'),
  })

  const rejectMut = useMutation({
    mutationFn: () => client.post(`/recommendations/${rec.id}/reject`, { reason: '' }),
    onSuccess: () => { toast('Dismissed', { icon: '✕' }); invalidate() },
    onError: () => toast.error('Failed to reject'),
  })

  const isPending = rec.status === 'pending'
  const statusColors: Record<string, string> = {
    approved:  'bg-green-50 border-green-200',
    rejected:  'bg-gray-50 border-gray-200',
    dismissed: 'bg-gray-50 border-gray-200',
  }

  return (
    <div className={`rounded-xl border p-4 transition-all ${isPending ? 'bg-white border-gray-200 shadow-sm hover:shadow-md' : `${statusColors[rec.status] ?? ''} opacity-60`}`}>
      {/* header */}
      <div className="flex items-start justify-between gap-3 mb-3">
        <div className="flex items-start gap-3 flex-1 min-w-0">
          <span className="text-xl shrink-0 mt-0.5">{meta.icon}</span>
          <div className="min-w-0">
            <div className="flex items-center gap-2 flex-wrap mb-1">
              <span className={`text-[11px] font-semibold px-2 py-0.5 rounded-full border ${meta.color}`}>
                {meta.label}
              </span>
              <span className="text-[11px] text-gray-400">
                {new Date(rec.created_at).toLocaleDateString('en-IN', { day: 'numeric', month: 'short' })}
              </span>
            </div>
            <h3 className={`font-semibold text-gray-900 leading-snug ${!isPending ? 'line-through text-gray-500' : ''}`}>
              {rec.title}
            </h3>
          </div>
        </div>
        {!isPending && (
          <span className={`text-xs font-semibold px-2 py-1 rounded-full shrink-0 ${rec.status === 'approved' ? 'bg-green-100 text-green-700' : 'bg-gray-100 text-gray-500'}`}>
            {rec.status}
          </span>
        )}
      </div>

      {isPending && (
        <>
          {/* reason */}
          <div className="mb-3 pl-9">
            <p className="text-xs font-semibold text-gray-400 uppercase tracking-wide mb-1">Why</p>
            <p className="text-sm text-gray-700 leading-relaxed">{rec.reason}</p>
          </div>

          {/* impact */}
          <div className="mb-3 pl-9">
            <p className="text-xs font-semibold text-gray-400 uppercase tracking-wide mb-1">Expected Impact</p>
            <p className="text-sm text-gray-600">{rec.expected_impact}</p>
          </div>

          {/* confidence */}
          <div className="mb-4 pl-9">
            <p className="text-xs font-semibold text-gray-400 uppercase tracking-wide mb-1.5">AI Confidence</p>
            <ConfidenceBar score={rec.confidence_score} />
          </div>

          {/* supporting data (collapsible) */}
          {rec.supporting_data && Object.keys(rec.supporting_data).length > 0 && (
            <div className="pl-9 mb-4">
              <button
                className="text-xs text-indigo-500 hover:text-indigo-700 font-medium"
                onClick={() => setShowData(!showData)}
              >
                {showData ? '▾ Hide data' : '▸ Show supporting data'}
              </button>
              {showData && (
                <div className="mt-2 grid grid-cols-2 gap-2">
                  {Object.entries(rec.supporting_data).map(([k, v]) => (
                    <div key={k} className="bg-gray-50 rounded-lg px-3 py-2">
                      <p className="text-[10px] text-gray-400 uppercase tracking-wide">{k.replace(/_/g, ' ')}</p>
                      <p className="text-sm font-semibold text-gray-700">{String(v)}</p>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}

          {/* actions */}
          <div className="flex gap-2 pl-9">
            <button
              className="flex-1 py-2 px-4 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white text-sm font-semibold transition-colors disabled:opacity-50"
              onClick={() => approveMut.mutate()}
              disabled={approveMut.isPending || rejectMut.isPending}
            >
              {approveMut.isPending ? 'Saving…' : '✓ Apply'}
            </button>
            <button
              className="py-2 px-4 rounded-lg border border-gray-200 hover:bg-gray-50 text-gray-600 text-sm font-medium transition-colors disabled:opacity-50"
              onClick={() => rejectMut.mutate()}
              disabled={approveMut.isPending || rejectMut.isPending}
            >
              Dismiss
            </button>
          </div>
        </>
      )}
    </div>
  )
}

export default function RecommendationApproval() {
  const qc = useQueryClient()
  const [filter, setFilter] = useState<StatusFilter>('pending')
  const [analysing, setAnalysing] = useState(false)

  const { data: recs = [], isLoading, refetch } = useQuery<Rec[]>({
    queryKey: ['recommendations', filter],
    queryFn: () =>
      client.get('/recommendations', { params: filter !== 'all' ? { status: filter } : {} })
        .then((r) => r.data),
    refetchInterval: 20000,
  })

  const { data: counts } = useQuery<{ pending: number; total: number }>({
    queryKey: ['rec-count'],
    queryFn: async () => {
      const [allR, pendR] = await Promise.all([
        client.get('/recommendations'),
        client.get('/recommendations', { params: { status: 'pending' } }),
      ])
      return { total: allR.data.length, pending: pendR.data.length }
    },
    refetchInterval: 20000,
  })

  const clearMut = useMutation({
    mutationFn: () => client.delete('/recommendations/clear-all'),
    onSuccess: () => {
      toast.success('All recommendations cleared')
      qc.invalidateQueries({ queryKey: ['recommendations'] })
      qc.invalidateQueries({ queryKey: ['rec-count'] })
    },
  })

  const handleAnalyse = async () => {
    setAnalysing(true)
    try {
      const res = await client.post('/recommendations/analyze')
      toast.success(res.data.message)
      refetch()
      qc.invalidateQueries({ queryKey: ['rec-count'] })
    } catch (err: unknown) {
      const detail = (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail
      toast.error(detail ?? 'Analysis failed')
    } finally {
      setAnalysing(false)
    }
  }

  const pendingCount = counts?.pending ?? 0
  const totalCount = counts?.total ?? 0

  const TABS: { key: StatusFilter; label: string }[] = [
    { key: 'pending',  label: `Pending${pendingCount > 0 ? ` (${pendingCount})` : ''}` },
    { key: 'approved', label: 'Approved' },
    { key: 'rejected', label: 'Dismissed' },
    { key: 'all',      label: 'All' },
  ]

  return (
    <div className="space-y-5 max-w-2xl">
      {/* header */}
      <div className="flex items-start justify-between gap-4">
        <div>
          <h2 className="text-2xl font-bold text-gray-900">AI Recommendations</h2>
          <p className="text-sm text-gray-500 mt-0.5">
            AI analyses your week's tasks and suggests improvements for next week.
            {totalCount > 0 && <span className="ml-1 text-gray-400">· {totalCount} total</span>}
          </p>
        </div>

        <div className="flex items-center gap-2 shrink-0">
          {totalCount > 0 && (
            <button
              className="text-xs text-gray-400 hover:text-red-500 transition-colors px-2 py-1 rounded hover:bg-red-50"
              onClick={() => clearMut.mutate()}
              disabled={clearMut.isPending}
            >
              {clearMut.isPending ? 'Clearing…' : 'Clear all'}
            </button>
          )}
          <button
            className="btn-primary text-sm flex items-center gap-1.5"
            onClick={handleAnalyse}
            disabled={analysing}
          >
            {analysing ? (
              <>
                <span className="animate-spin inline-block w-3 h-3 border-2 border-white border-t-transparent rounded-full" />
                Analysing…
              </>
            ) : (
              '🤖 Run Analysis'
            )}
          </button>
        </div>
      </div>

      {/* info banner when empty */}
      {!isLoading && recs.length === 0 && filter === 'pending' && totalCount === 0 && (
        <div className="rounded-xl border border-indigo-100 bg-indigo-50 p-5 text-center">
          <p className="text-2xl mb-2">🤖</p>
          <p className="font-semibold text-indigo-800 mb-1">No recommendations yet</p>
          <p className="text-sm text-indigo-600 mb-4">
            Click "Run Analysis" to let AI review your week and suggest improvements.
            Works best after completing a few tasks so there's data to analyse.
          </p>
          <button className="btn-primary text-sm" onClick={handleAnalyse} disabled={analysing}>
            {analysing ? 'Analysing…' : '🤖 Run Analysis Now'}
          </button>
        </div>
      )}

      {/* filter tabs */}
      {(totalCount > 0 || filter !== 'pending') && (
        <div className="flex gap-1 p-1 bg-gray-100 rounded-xl w-fit">
          {TABS.map(({ key, label }) => (
            <button
              key={key}
              onClick={() => setFilter(key)}
              className={`px-3 py-1.5 rounded-lg text-sm font-medium transition-all ${
                filter === key
                  ? 'bg-white shadow text-gray-900'
                  : 'text-gray-500 hover:text-gray-700'
              }`}
            >
              {label}
            </button>
          ))}
        </div>
      )}

      {/* list */}
      {isLoading ? (
        <div className="text-center py-12 text-gray-400">Loading…</div>
      ) : recs.length === 0 && totalCount > 0 ? (
        <div className="text-center py-12 text-gray-400">
          No {filter !== 'all' ? filter : ''} recommendations
        </div>
      ) : (
        <div className="space-y-3">
          {recs.map((rec) => (
            <RecCard key={rec.id} rec={rec} onAction={() => refetch()} />
          ))}
        </div>
      )}
    </div>
  )
}
