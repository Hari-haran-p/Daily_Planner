import { useEffect, useState } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import toast from 'react-hot-toast'
import client from '../api/client'
import { useNotificationStore } from '../store/notificationStore'

interface Question {
  id: number
  question: string
  type: string
  options?: string[]
  correct_answer: string
  marks: number
  topic: string
}

interface Exam {
  id: string
  subject_id: string
  title: string
  total_marks: number
  scored_marks: number | null
  percentage: number | null
  difficulty_level: number
  taken_at: string | null
  weak_topics: string[]
  trigger_type: string
  triggered_by_task_id: string | null
  question_data: Question[] | null
}

export default function ExamDashboard() {
  const qc = useQueryClient()
  const { setPendingExamsCount } = useNotificationStore()
  const [activeExam, setActiveExam] = useState<null | { id: string; title: string; questions: Question[] }>(null)
  const [answers, setAnswers] = useState<Record<number, string>>({})
  const [resultExam, setResultExam] = useState<null | Exam>(null)

  const { data: exams = [], isLoading } = useQuery({
    queryKey: ['exams'],
    queryFn: () => client.get('/exams').then((r) => r.data),
    refetchInterval: 10000,
  })

  const { data: subjects = [] } = useQuery({
    queryKey: ['subjects'],
    queryFn: () => client.get('/subjects').then((r) => r.data),
  })

  // Clear badge when user visits this page
  useEffect(() => {
    client.get('/exams/pending/count').then((r) => setPendingExamsCount(r.data.count)).catch(() => {})
  }, [exams])

  const submitMut = useMutation({
    mutationFn: ({ examId, ans }: { examId: string; ans: object[] }) =>
      client.post(`/exams/${examId}/submit`, { answers: ans }),
    onSuccess: (res) => {
      toast.success(`Exam submitted! Score: ${res.data.percentage?.toFixed(1)}%`)
      qc.invalidateQueries({ queryKey: ['exams'] })
      setActiveExam(null)
      setAnswers({})
      setResultExam(res.data)
    },
  })

  const subjectMap: Record<string, string> = {}
  subjects.forEach((s: { id: string; name: string }) => { subjectMap[s.id] = s.name })

  const pending = (exams as Exam[]).filter((e) => !e.taken_at && e.question_data)
  const completed = (exams as Exam[]).filter((e) => e.taken_at)

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-2xl font-bold text-gray-900">Exam Dashboard</h2>
        <p className="text-sm text-gray-500">Exams are auto-generated when you miss a scheduled task</p>
      </div>

      {isLoading ? (
        <div className="text-center py-12 text-gray-400">Loading exams...</div>
      ) : (
        <>
          {/* Pending exams */}
          {pending.length > 0 && (
            <div>
              <h3 className="text-sm font-semibold text-gray-700 mb-3 flex items-center gap-2">
                <span className="w-2 h-2 rounded-full bg-orange-400 inline-block"></span>
                Pending Exams ({pending.length})
              </h3>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                {pending.map((exam) => (
                  <ExamCard
                    key={exam.id}
                    exam={exam}
                    subjectName={subjectMap[exam.subject_id] || 'Unknown'}
                    onStart={() => setActiveExam({ id: exam.id, title: exam.title, questions: exam.question_data! })}
                  />
                ))}
              </div>
            </div>
          )}

          {/* Completed exams */}
          {completed.length > 0 && (
            <div>
              <h3 className="text-sm font-semibold text-gray-700 mb-3 flex items-center gap-2">
                <span className="w-2 h-2 rounded-full bg-green-400 inline-block"></span>
                Completed Exams ({completed.length})
              </h3>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                {completed.map((exam) => (
                  <ExamCard
                    key={exam.id}
                    exam={exam}
                    subjectName={subjectMap[exam.subject_id] || 'Unknown'}
                    onViewResult={() => setResultExam(exam)}
                  />
                ))}
              </div>
            </div>
          )}

          {exams.length === 0 && (
            <div className="card text-center py-16 col-span-2">
              <p className="text-4xl mb-3">📝</p>
              <p className="font-medium text-gray-700">No exams yet</p>
              <p className="text-sm text-gray-400 mt-1">When you miss a scheduled task, an AI practice exam will appear here automatically.</p>
            </div>
          )}
        </>
      )}

      {/* Active Exam Modal */}
      {activeExam && (
        <div className="fixed inset-0 bg-black/40 flex items-center justify-center z-50 overflow-y-auto py-8">
          <div className="bg-white rounded-xl p-6 w-full max-w-2xl shadow-xl mx-4">
            <h3 className="font-bold text-gray-900 mb-1">{activeExam.title}</h3>
            <p className="text-sm text-gray-400 mb-4">{activeExam.questions.length} questions</p>
            <div className="space-y-6 max-h-[60vh] overflow-y-auto pr-2">
              {activeExam.questions.map((q, idx) => (
                <div key={q.id} className="border border-gray-100 rounded-lg p-4">
                  <p className="font-medium text-gray-900 mb-2">{idx + 1}. {q.question}</p>
                  {q.type === 'mcq' && q.options ? (
                    <div className="space-y-1.5">
                      {q.options.map((opt) => (
                        <label key={opt} className="flex items-center gap-2 cursor-pointer text-sm text-gray-700">
                          <input
                            type="radio"
                            name={`q-${q.id}`}
                            value={opt}
                            checked={answers[q.id] === opt}
                            onChange={() => setAnswers({ ...answers, [q.id]: opt })}
                          />
                          {opt}
                        </label>
                      ))}
                    </div>
                  ) : (
                    <textarea
                      className="input resize-none h-20 text-sm"
                      placeholder="Your answer..."
                      value={answers[q.id] || ''}
                      onChange={(e) => setAnswers({ ...answers, [q.id]: e.target.value })}
                    />
                  )}
                  <p className="text-xs text-gray-400 mt-1">{q.marks} mark{q.marks > 1 ? 's' : ''} · {q.topic}</p>
                </div>
              ))}
            </div>
            <div className="flex gap-2 mt-4">
              <button
                className="btn-primary flex-1"
                onClick={() => submitMut.mutate({
                  examId: activeExam.id,
                  ans: activeExam.questions.map((q) => ({ question_id: q.id, answer: answers[q.id] || '' })),
                })}
                disabled={submitMut.isPending}
              >
                Submit Exam
              </button>
              <button className="btn-secondary" onClick={() => { setActiveExam(null); setAnswers({}) }}>Cancel</button>
            </div>
          </div>
        </div>
      )}

      {/* Results Modal */}
      {resultExam && (
        <div className="fixed inset-0 bg-black/40 flex items-center justify-center z-50 overflow-y-auto py-8">
          <div className="bg-white rounded-xl p-6 w-full max-w-2xl shadow-xl mx-4">
            <div className="flex items-start justify-between mb-4">
              <div>
                <h3 className="font-bold text-gray-900">{resultExam.title}</h3>
                <p className="text-sm text-gray-400">{subjectMap[resultExam.subject_id] || 'Unknown'} · {resultExam.taken_at ? new Date(resultExam.taken_at).toLocaleDateString() : ''}</p>
              </div>
              <div className="text-right">
                <p className={`text-2xl font-bold ${(resultExam.percentage ?? 0) >= 60 ? 'text-green-600' : (resultExam.percentage ?? 0) >= 40 ? 'text-yellow-600' : 'text-red-600'}`}>
                  {resultExam.percentage?.toFixed(1)}%
                </p>
                <p className="text-xs text-gray-400">{resultExam.scored_marks}/{resultExam.total_marks} marks</p>
              </div>
            </div>

            {resultExam.weak_topics?.length > 0 && (
              <div className="mb-4 p-3 bg-red-50 rounded-lg">
                <p className="text-xs font-semibold text-red-600 mb-1">Weak Topics to Review</p>
                <div className="flex flex-wrap gap-1">
                  {resultExam.weak_topics.map((t) => <span key={t} className="badge bg-red-100 text-red-700">{t}</span>)}
                </div>
              </div>
            )}

            <div className="space-y-4 max-h-[50vh] overflow-y-auto pr-2">
              {(resultExam.question_data ?? []).map((q, idx) => (
                <div key={q.id} className="border border-gray-100 rounded-lg p-4">
                  <p className="font-medium text-gray-900 mb-2">{idx + 1}. {q.question}</p>
                  <div className="flex items-center gap-2 mt-2">
                    <span className="text-xs font-semibold text-gray-500">Correct Answer:</span>
                    <span className="text-xs font-bold text-green-700 bg-green-50 px-2 py-0.5 rounded">{q.correct_answer}</span>
                  </div>
                  <p className="text-xs text-gray-400 mt-1">{q.marks} mark{q.marks > 1 ? 's' : ''} · {q.topic}</p>
                </div>
              ))}
            </div>

            <button className="btn-secondary w-full mt-4" onClick={() => setResultExam(null)}>Close</button>
          </div>
        </div>
      )}
    </div>
  )
}

function ExamCard({
  exam,
  subjectName,
  onStart,
  onViewResult,
}: {
  exam: Exam
  subjectName: string
  onStart?: () => void
  onViewResult?: () => void
}) {
  const isAutoGenerated = exam.trigger_type === 'task_overdue'

  return (
    <div className="card">
      <div className="flex items-start justify-between mb-2">
        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-2 mb-0.5">
            <p className="text-xs text-gray-400">{subjectName}</p>
            {isAutoGenerated && (
              <span className="badge bg-orange-100 text-orange-700 text-xs">Auto-generated</span>
            )}
          </div>
          <h4 className="font-semibold text-gray-900 truncate">{exam.title}</h4>
        </div>
        <div className="text-right ml-2 shrink-0">
          {exam.percentage != null ? (
            <span className={`badge text-sm font-bold ${exam.percentage >= 60 ? 'bg-green-100 text-green-700' : exam.percentage >= 40 ? 'bg-yellow-100 text-yellow-700' : 'bg-red-100 text-red-700'}`}>
              {exam.percentage.toFixed(1)}%
            </span>
          ) : (
            <span className="badge bg-blue-100 text-blue-700">Pending</span>
          )}
        </div>
      </div>

      <div className="flex items-center gap-3 text-xs text-gray-500 mb-3">
        <span>Marks: {exam.scored_marks ?? '—'}/{exam.total_marks}</span>
        <span>Difficulty: {'★'.repeat(exam.difficulty_level)}{'☆'.repeat(5 - exam.difficulty_level)}</span>
        {exam.taken_at && <span>{new Date(exam.taken_at).toLocaleDateString()}</span>}
      </div>

      {exam.weak_topics?.length > 0 && (
        <div className="flex flex-wrap gap-1 mb-3">
          {exam.weak_topics.slice(0, 3).map((t) => (
            <span key={t} className="badge bg-red-50 text-red-600">{t}</span>
          ))}
        </div>
      )}

      {!exam.taken_at && exam.question_data && onStart && (
        <button className="btn-primary text-sm w-full" onClick={onStart}>
          Start Exam →
        </button>
      )}
      {exam.taken_at && exam.question_data && onViewResult && (
        <button className="btn-secondary text-sm w-full mt-1" onClick={onViewResult}>
          View Results
        </button>
      )}
    </div>
  )
}
