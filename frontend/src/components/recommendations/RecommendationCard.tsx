import { useState } from 'react'
import toast from 'react-hot-toast'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import client from '../../api/client'
import ConfidenceMeter from '../common/ConfidenceMeter'

interface Recommendation {
  id: string
  agent_type: string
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

const AGENT_LABELS: Record<string, string> = {
  schedule_optimizer: 'Schedule Optimizer',
  performance_analyzer: 'Performance Analysis',
  curriculum_agent: 'Curriculum',
  leave: 'Leave & Holidays',
  exam_generator: 'Exam Generator',
  performance_predictor: 'Performance Predictor',
  adaptive_learning: 'Adaptive Learning',
  study_strategy: 'Study Strategy',
}

const AGENT_COLORS: Record<string, string> = {
  schedule_optimizer: 'bg-blue-100 text-blue-700',
  performance_analyzer: 'bg-purple-100 text-purple-700',
  curriculum_agent: 'bg-green-100 text-green-700',
  leave: 'bg-sky-100 text-sky-700',
  exam_generator: 'bg-orange-100 text-orange-700',
  performance_predictor: 'bg-pink-100 text-pink-700',
  adaptive_learning: 'bg-teal-100 text-teal-700',
  study_strategy: 'bg-indigo-100 text-indigo-700',
}

export default function RecommendationCard({ rec }: { rec: Recommendation }) {
  const qc = useQueryClient()
  const [modifyMode, setModifyMode] = useState(false)
  const [modifiedPayload, setModifiedPayload] = useState(JSON.stringify(rec.payload || {}, null, 2))
  const [comment, setComment] = useState('')

  const invalidate = () => qc.invalidateQueries({ queryKey: ['recommendations'] })

  const approveMut = useMutation({
    mutationFn: () => client.post(`/recommendations/${rec.id}/approve`),
    onSuccess: () => { toast.success('Recommendation approved!'); invalidate() },
  })

  const rejectMut = useMutation({
    mutationFn: () => client.post(`/recommendations/${rec.id}/reject`, { reason: comment }),
    onSuccess: () => { toast('Recommendation rejected', { icon: '❌' }); invalidate() },
  })

  const modifyMut = useMutation({
    mutationFn: () => client.post(`/recommendations/${rec.id}/modify`, {
      modified_payload: JSON.parse(modifiedPayload),
      comment,
    }),
    onSuccess: () => { toast.success('Recommendation modified and applied!'); invalidate() },
  })

  if (rec.status !== 'pending') {
    const statusColors = { approved: 'bg-green-50 border-green-200', rejected: 'bg-red-50 border-red-200', modified: 'bg-blue-50 border-blue-200' }
    return (
      <div className={`card border ${statusColors[rec.status as keyof typeof statusColors] || ''} opacity-60`}>
        <div className="flex items-center justify-between">
          <span className="text-sm font-medium text-gray-700">{rec.title}</span>
          <span className={`badge ${rec.status === 'approved' ? 'bg-green-100 text-green-700' : rec.status === 'rejected' ? 'bg-red-100 text-red-700' : 'bg-blue-100 text-blue-700'}`}>
            {rec.status}
          </span>
        </div>
      </div>
    )
  }

  return (
    <div className="card border border-yellow-200 bg-yellow-50/30">
      <div className="flex items-start justify-between gap-3 mb-3">
        <div className="flex-1">
          <div className="flex items-center gap-2 mb-1">
            <span className={`badge ${AGENT_COLORS[rec.agent_type] || 'bg-gray-100 text-gray-700'}`}>
              {AGENT_LABELS[rec.agent_type] || rec.agent_type}
            </span>
            <span className="text-xs text-gray-500">{new Date(rec.created_at).toLocaleDateString()}</span>
          </div>
          <h3 className="font-semibold text-gray-900">{rec.title}</h3>
        </div>
        <span className="badge bg-yellow-100 text-yellow-800">Pending Review</span>
      </div>

      <div className="space-y-3 mb-4">
        <div>
          <p className="text-xs font-semibold text-gray-500 uppercase tracking-wide mb-1">Reason</p>
          <p className="text-sm text-gray-700">{rec.reason}</p>
        </div>
        <div>
          <p className="text-xs font-semibold text-gray-500 uppercase tracking-wide mb-1">Expected Impact</p>
          <p className="text-sm text-gray-700">{rec.expected_impact}</p>
        </div>
        <div>
          <p className="text-xs font-semibold text-gray-500 uppercase tracking-wide mb-1">Confidence</p>
          <ConfidenceMeter score={rec.confidence_score} />
        </div>
        {rec.supporting_data && Object.keys(rec.supporting_data).length > 0 && (
          <details className="text-xs text-gray-500 cursor-pointer">
            <summary className="font-medium">Supporting Data</summary>
            <pre className="mt-1 bg-gray-100 rounded p-2 overflow-x-auto text-xs">
              {JSON.stringify(rec.supporting_data, null, 2)}
            </pre>
          </details>
        )}
      </div>

      {modifyMode ? (
        <div className="space-y-2 mb-3">
          <p className="text-xs font-semibold text-gray-500">Modify Payload (JSON)</p>
          <textarea
            className="input font-mono text-xs h-32 resize-none"
            value={modifiedPayload}
            onChange={(e) => setModifiedPayload(e.target.value)}
          />
          <input
            className="input"
            placeholder="Comment (optional)"
            value={comment}
            onChange={(e) => setComment(e.target.value)}
          />
          <div className="flex gap-2">
            <button className="btn-primary text-sm flex-1" onClick={() => modifyMut.mutate()} disabled={modifyMut.isPending}>
              Apply Modified
            </button>
            <button className="btn-secondary text-sm" onClick={() => setModifyMode(false)}>Cancel</button>
          </div>
        </div>
      ) : (
        <div className="flex gap-2">
          <button
            className="btn-primary text-sm flex-1"
            onClick={() => approveMut.mutate()}
            disabled={approveMut.isPending}
          >
            ✓ Approve
          </button>
          <button
            className="btn-secondary text-sm flex-1"
            onClick={() => setModifyMode(true)}
          >
            ✏️ Modify
          </button>
          <button
            className="btn-danger text-sm flex-1"
            onClick={() => rejectMut.mutate()}
            disabled={rejectMut.isPending}
          >
            ✕ Reject
          </button>
        </div>
      )}
    </div>
  )
}
