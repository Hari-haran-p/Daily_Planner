import { useState } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { format, startOfWeek, addDays, subWeeks, addWeeks, isSameWeek } from 'date-fns'
import toast from 'react-hot-toast'
import {
  DndContext,
  DragEndEvent,
  DragOverlay,
  DragStartEvent,
  PointerSensor,
  useSensor,
  useSensors,
  useDroppable,
  DragOverEvent,
} from '@dnd-kit/core'
import { SortableContext, useSortable, verticalListSortingStrategy } from '@dnd-kit/sortable'
import { CSS } from '@dnd-kit/utilities'
import client from '../api/client'

const DAYS = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']

const TYPE_META: Record<string, { bar: string; bg: string; label: string }> = {
  homework: { bar: 'bg-amber-400',  bg: 'bg-amber-50',  label: 'HW'  },
  revision:  { bar: 'bg-purple-400', bg: 'bg-purple-50', label: 'REV' },
  study:     { bar: 'bg-blue-400',   bg: 'bg-blue-50',   label: 'STD' },
  break:     { bar: 'bg-gray-300',   bg: 'bg-gray-50',   label: 'BRK' },
}

const STATUS_META: Record<string, { dot: string; text: string; label: string }> = {
  pending:     { dot: 'bg-gray-300',  text: 'text-gray-500',  label: 'Pending'     },
  in_progress: { dot: 'bg-blue-400',  text: 'text-blue-700',  label: 'In Progress' },
  completed:   { dot: 'bg-green-400', text: 'text-green-700', label: 'Completed'   },
  skipped:     { dot: 'bg-red-400',   text: 'text-red-600',   label: 'Skipped'     },
}

const STATUS_OPTIONS = ['pending', 'in_progress', 'completed', 'skipped']

interface Task {
  id: string
  title: string
  task_type: string
  planned_start: string | null
  planned_end: string | null
  actual_start: string | null
  actual_end: string | null
  status: string
  subject_id: string | null
  planned_duration_min: number | null
  priority: number
  tags: string[]
  description?: string | null
}

interface Subject {
  id: string
  name: string
  color_hex: string
}

// ── task card ──────────────────────────────────────────────────────────────

function TaskCard({
  task,
  subjectMap,
  onClick,
  overlay = false,
}: {
  task: Task
  subjectMap: Record<string, Subject>
  onClick: (task: Task) => void
  overlay?: boolean
}) {
  const { attributes, listeners, setNodeRef, transform, transition, isDragging } =
    useSortable({ id: task.id })

  const subj = task.subject_id ? subjectMap[task.subject_id] : null
  const meta = TYPE_META[task.task_type] ?? TYPE_META.study
  const statusMeta = STATUS_META[task.status] ?? STATUS_META.pending
  const fmt = (iso: string | null) => (iso ? format(new Date(iso), 'HH:mm') : null)
  const isCompleted = task.status === 'completed'
  const isSkipped = task.status === 'skipped'

  // Overlay card (inside DragOverlay) — no dnd refs, no click
  if (overlay) {
    return (
      <div className={`relative rounded-lg overflow-hidden border border-gray-200 shadow-2xl rotate-2 scale-105 ${meta.bg}`}>
        <div className={`absolute left-0 top-0 bottom-0 w-1 ${meta.bar}`} />
        <div className="pl-3 pr-2.5 py-2">
          <p className="text-xs font-bold text-gray-700">{task.title}</p>
          <p className="text-[10px] text-gray-400 mt-0.5">{fmt(task.planned_start)}–{fmt(task.planned_end)}</p>
        </div>
      </div>
    )
  }

  // All dnd-kit props on the single root element so the whole card is draggable.
  // PointerSensor activationConstraint distance:8 separates drag from click naturally.
  return (
    <div
      ref={setNodeRef}
      style={{ transform: CSS.Transform.toString(transform), transition, opacity: isDragging ? 0.3 : 1 }}
      {...listeners}
      {...attributes}
      onClick={() => onClick(task)}
      className={`relative rounded-lg overflow-hidden border border-gray-100 shadow-sm
        cursor-grab active:cursor-grabbing select-none
        transition-shadow hover:shadow-md
        ${meta.bg} ${isCompleted || isSkipped ? 'opacity-50' : ''}`}
    >
      {/* left accent bar */}
      <div className={`absolute left-0 top-0 bottom-0 w-1 ${meta.bar}`} />

      <div className="pl-3 pr-2.5 py-2">
        {/* top row: type badge + status */}
        <div className="flex items-center justify-between mb-1">
          <span className="text-[10px] font-bold tracking-wide text-gray-400 uppercase">{meta.label}</span>
          <div className="flex items-center gap-1">
            <span className={`inline-block w-1.5 h-1.5 rounded-full ${statusMeta.dot}`} />
            <span className={`text-[10px] font-medium ${statusMeta.text}`}>{statusMeta.label}</span>
          </div>
        </div>

        {/* title */}
        <p className={`text-xs font-semibold text-gray-800 leading-snug mb-1 ${isCompleted ? 'line-through' : ''}`}>
          {task.title}
        </p>

        {/* subject pill */}
        {subj && (
          <div className="flex items-center gap-1 mb-1.5">
            <span className="w-2 h-2 rounded-full shrink-0" style={{ background: subj.color_hex }} />
            <span className="text-[10px] text-gray-500">{subj.name}</span>
          </div>
        )}

        {/* time row */}
        <div className="flex items-center justify-between gap-1 text-[10px] text-gray-400">
          <span>
            {fmt(task.planned_start)}
            {fmt(task.planned_end) ? `–${fmt(task.planned_end)}` : ''}
          </span>
          {task.actual_start && (
            <span className="text-green-600 font-medium">
              ✓ {fmt(task.actual_start)}–{fmt(task.actual_end)}
            </span>
          )}
        </div>
      </div>
    </div>
  )
}

// ── day column ─────────────────────────────────────────────────────────────

function DayColumn({
  dayIdx,
  dayLabel,
  date,
  tasks,
  subjectMap,
  onCardClick,
}: {
  dayIdx: number
  dayLabel: string
  date: Date
  tasks: Task[]
  subjectMap: Record<string, Subject>
  onCardClick: (task: Task) => void
}) {
  const { setNodeRef, isOver } = useDroppable({ id: `day-${dayIdx}` })
  const isToday = format(date, 'yyyy-MM-dd') === format(new Date(), 'yyyy-MM-dd')
  const done = tasks.filter((t) => t.status === 'completed').length
  const totalMins = tasks.reduce((s, t) => s + (t.planned_duration_min ?? 0), 0)
  const isWeekend = dayIdx >= 5

  return (
    <div
      ref={setNodeRef}
      className={`flex flex-col min-w-[148px] rounded-xl border transition-colors
        ${isOver ? 'border-indigo-300 bg-indigo-50/30' : 'border-gray-200 bg-white'}
        ${isToday ? 'ring-2 ring-indigo-300 ring-offset-1' : ''}`}
    >
      {/* header */}
      <div
        className={`px-3 pt-2.5 pb-2 rounded-t-xl border-b
          ${isToday ? 'bg-indigo-600 border-indigo-700' : isWeekend ? 'bg-slate-100 border-gray-200' : 'bg-gray-50 border-gray-100'}`}
      >
        <div className="flex items-center justify-between">
          <div>
            <p className={`text-[11px] font-bold uppercase tracking-widest ${isToday ? 'text-indigo-200' : 'text-gray-400'}`}>
              {dayLabel.slice(0, 3)}
            </p>
            <p className={`text-lg font-black leading-tight ${isToday ? 'text-white' : 'text-gray-800'}`}>
              {format(date, 'd')}
            </p>
            <p className={`text-[10px] ${isToday ? 'text-indigo-200' : 'text-gray-400'}`}>
              {format(date, 'MMM')}
            </p>
          </div>
          {tasks.length > 0 && (
            <div className="text-right">
              <p className={`text-xs font-bold ${isToday ? 'text-white' : 'text-gray-700'}`}>
                {done}/{tasks.length}
              </p>
              <p className={`text-[10px] ${isToday ? 'text-indigo-200' : 'text-gray-400'}`}>
                {Math.round(totalMins / 60 * 10) / 10}h
              </p>
            </div>
          )}
        </div>
        {isToday && (
          <span className="mt-1 inline-block text-[10px] font-semibold bg-white/20 text-white px-1.5 py-0.5 rounded-full">
            Today
          </span>
        )}
      </div>

      {/* tasks */}
      <div className="flex-1 p-2 space-y-1.5 min-h-[200px]">
        <SortableContext items={tasks.map((t) => t.id)} strategy={verticalListSortingStrategy}>
          {tasks.map((task) => (
            <TaskCard key={task.id} task={task} subjectMap={subjectMap} onClick={onCardClick} />
          ))}
        </SortableContext>
        {tasks.length === 0 && (
          <p className="text-[11px] text-gray-300 text-center pt-6">Drop tasks here</p>
        )}
      </div>

      {/* progress bar */}
      {tasks.length > 0 && (
        <div className="h-1 rounded-b-xl overflow-hidden bg-gray-100">
          <div
            className="h-full bg-green-400 transition-all"
            style={{ width: `${Math.round((done / tasks.length) * 100)}%` }}
          />
        </div>
      )}
    </div>
  )
}

// ── task detail modal ──────────────────────────────────────────────────────

function TaskModal({
  task,
  subjectMap,
  onClose,
  onStatusUpdate,
  onComplete,
  onEdit,
  onDelete,
}: {
  task: Task
  subjectMap: Record<string, Subject>
  onClose: () => void
  onStatusUpdate: (id: string, status: string) => void
  onComplete: (id: string, start: string, end: string) => void
  onEdit: (id: string, fields: Partial<Task & { planned_start: string; planned_end: string }>) => void
  onDelete: (id: string) => void
}) {
  const [tab, setTab] = useState<'status' | 'edit'>('status')
  const [status, setStatus] = useState(task.status)

  const defaultStart = task.planned_start
    ? format(new Date(task.planned_start), "yyyy-MM-dd'T'HH:mm")
    : format(new Date(), "yyyy-MM-dd'T'HH:mm")
  const defaultEnd = task.planned_end
    ? format(new Date(task.planned_end), "yyyy-MM-dd'T'HH:mm")
    : format(new Date(), "yyyy-MM-dd'T'HH:mm")
  const [actualStart, setActualStart] = useState(
    task.actual_start ? format(new Date(task.actual_start), "yyyy-MM-dd'T'HH:mm") : defaultStart
  )
  const [actualEnd, setActualEnd] = useState(
    task.actual_end ? format(new Date(task.actual_end), "yyyy-MM-dd'T'HH:mm") : defaultEnd
  )

  // Edit fields
  const [editTitle, setEditTitle] = useState(task.title)
  const [editType, setEditType] = useState(task.task_type)
  const [editSubject, setEditSubject] = useState(task.subject_id ?? '')
  const [editStart, setEditStart] = useState(defaultStart)
  const [editEnd, setEditEnd] = useState(defaultEnd)

  const subj = task.subject_id ? subjectMap[task.subject_id] : null
  const meta = TYPE_META[task.task_type] ?? TYPE_META.study
  const durationMin = Math.round((new Date(actualEnd).getTime() - new Date(actualStart).getTime()) / 60000)
  const needsTimes = status === 'completed'

  const handleSave = () => {
    if (needsTimes && durationMin > 0) {
      onComplete(task.id, new Date(actualStart).toISOString(), new Date(actualEnd).toISOString())
    } else {
      onStatusUpdate(task.id, status)
    }
  }

  const handleEditSave = () => {
    const startIso = new Date(editStart).toISOString()
    const endIso = new Date(editEnd).toISOString()
    const durMin = Math.round((new Date(editEnd).getTime() - new Date(editStart).getTime()) / 60000)
    onEdit(task.id, {
      title: editTitle,
      task_type: editType,
      subject_id: editSubject || null,
      planned_start: startIso,
      planned_end: endIso,
      planned_duration_min: durMin > 0 ? durMin : task.planned_duration_min,
    })
  }

  return (
    <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50 p-4" onClick={onClose}>
      <div
        className="bg-white rounded-2xl w-full max-w-md shadow-2xl overflow-hidden"
        onClick={(e) => e.stopPropagation()}
      >
        <div className={`h-1.5 ${meta.bar}`} />

        <div className="p-5">
          {/* header */}
          <div className="flex items-start justify-between mb-3">
            <div className="flex-1 min-w-0 pr-3">
              <div className="flex items-center gap-2 mb-1">
                <span className={`text-[10px] font-bold uppercase tracking-widest px-1.5 py-0.5 rounded ${meta.bg} text-gray-500`}>
                  {meta.label}
                </span>
                {subj && (
                  <div className="flex items-center gap-1">
                    <span className="w-2.5 h-2.5 rounded-full" style={{ background: subj.color_hex }} />
                    <span className="text-xs text-gray-500">{subj.name}</span>
                  </div>
                )}
              </div>
              <h3 className="text-base font-bold text-gray-900 leading-snug">{task.title}</h3>
            </div>
            <button onClick={onClose} className="text-gray-400 hover:text-gray-600 text-xl leading-none shrink-0">×</button>
          </div>

          {/* tabs */}
          <div className="flex border-b border-gray-100 mb-4">
            {(['status', 'edit'] as const).map((t) => (
              <button
                key={t}
                onClick={() => setTab(t)}
                className={`px-4 py-1.5 text-xs font-semibold capitalize transition-colors
                  ${tab === t ? 'border-b-2 border-indigo-500 text-indigo-600' : 'text-gray-400 hover:text-gray-600'}`}
              >
                {t === 'status' ? 'Status' : 'Edit'}
              </button>
            ))}
          </div>

          {tab === 'status' && (
            <>
              {/* planned time */}
              <div className="flex items-center gap-2 text-sm text-gray-500 mb-4 bg-gray-50 rounded-lg px-3 py-2">
                <span className="text-gray-400">🕐</span>
                <span>
                  Planned:{' '}
                  <span className="font-medium text-gray-700">
                    {task.planned_start ? format(new Date(task.planned_start), 'EEE HH:mm') : '—'}
                    {task.planned_end ? ` – ${format(new Date(task.planned_end), 'HH:mm')}` : ''}
                  </span>
                  {task.planned_duration_min && (
                    <span className="text-gray-400 ml-1">({task.planned_duration_min} min)</span>
                  )}
                </span>
              </div>

              <div className="mb-4">
                <label className="text-xs font-semibold text-gray-600 uppercase tracking-wide mb-2 block">Status</label>
                <div className="grid grid-cols-3 gap-1.5">
                  {STATUS_OPTIONS.map((s) => {
                    const sm = STATUS_META[s]
                    return (
                      <button
                        key={s}
                        onClick={() => setStatus(s)}
                        className={`flex items-center gap-1.5 px-2 py-2 rounded-lg border text-xs font-medium transition-all
                          ${status === s
                            ? `border-current ${sm.text} bg-opacity-10 shadow-sm ring-1 ring-current ring-opacity-30`
                            : 'border-gray-200 text-gray-500 hover:border-gray-300'
                          }`}
                      >
                        <span className={`w-2 h-2 rounded-full shrink-0 ${sm.dot}`} />
                        {sm.label}
                      </button>
                    )
                  })}
                </div>
              </div>

              {needsTimes && (
                <div className="space-y-3 mb-4 p-3 bg-green-50 rounded-xl border border-green-100">
                  <p className="text-xs font-semibold text-green-700">Actual completion times (AI uses these to adapt your schedule)</p>
                  <div className="grid grid-cols-2 gap-3">
                    <div>
                      <label className="text-xs text-gray-600 mb-1 block">Started at</label>
                      <input type="datetime-local" className="input text-sm" value={actualStart} onChange={(e) => setActualStart(e.target.value)} />
                    </div>
                    <div>
                      <label className="text-xs text-gray-600 mb-1 block">Ended at</label>
                      <input type="datetime-local" className="input text-sm" value={actualEnd} onChange={(e) => setActualEnd(e.target.value)} />
                    </div>
                  </div>
                  {durationMin > 0 && (
                    <p className="text-xs text-green-600 font-medium">
                      Duration: {durationMin} min
                      {task.planned_duration_min && durationMin !== task.planned_duration_min && (
                        <span className="text-gray-400 ml-1">(planned {task.planned_duration_min} min)</span>
                      )}
                    </p>
                  )}
                </div>
              )}

              <div className="flex gap-2">
                <button className="flex-1 btn-primary" onClick={handleSave} disabled={needsTimes && durationMin <= 0}>Save</button>
                <button className="btn-secondary px-4" onClick={onClose}>Cancel</button>
              </div>
            </>
          )}

          {tab === 'edit' && (
            <div className="space-y-3">
              <div>
                <label className="text-xs font-semibold text-gray-600 mb-1 block">Title</label>
                <input
                  className="input w-full text-sm"
                  value={editTitle}
                  onChange={(e) => setEditTitle(e.target.value)}
                />
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="text-xs font-semibold text-gray-600 mb-1 block">Type</label>
                  <select className="input w-full text-sm" value={editType} onChange={(e) => setEditType(e.target.value)}>
                    {Object.entries(TYPE_META).map(([k, m]) => (
                      <option key={k} value={k}>{m.label} – {k}</option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="text-xs font-semibold text-gray-600 mb-1 block">Subject</label>
                  <select className="input w-full text-sm" value={editSubject} onChange={(e) => setEditSubject(e.target.value)}>
                    <option value="">None</option>
                    {Object.values(subjectMap).map((s) => (
                      <option key={s.id} value={s.id}>{s.name}</option>
                    ))}
                  </select>
                </div>
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="text-xs font-semibold text-gray-600 mb-1 block">Start time</label>
                  <input type="datetime-local" className="input w-full text-sm" value={editStart} onChange={(e) => setEditStart(e.target.value)} />
                </div>
                <div>
                  <label className="text-xs font-semibold text-gray-600 mb-1 block">End time</label>
                  <input type="datetime-local" className="input w-full text-sm" value={editEnd} onChange={(e) => setEditEnd(e.target.value)} />
                </div>
              </div>
              <div className="flex gap-2 pt-1">
                <button className="flex-1 btn-primary" onClick={handleEditSave}>Save changes</button>
                <button className="btn-secondary px-4" onClick={onClose}>Cancel</button>
              </div>
              <button
                className="mt-2 w-full text-xs text-red-500 hover:text-red-700 hover:bg-red-50 rounded-lg py-1.5 transition-colors border border-transparent hover:border-red-100"
                onClick={() => onDelete(task.id)}
              >
                Delete task
              </button>
            </div>
          )}
        </div>
      </div>
    </div>
  )
}

// ── main page ──────────────────────────────────────────────────────────────

export default function WeeklySchedule() {
  const qc = useQueryClient()
  const [weekOffset, setWeekOffset] = useState(0)
  const weekStart = startOfWeek(addWeeks(new Date(), weekOffset), { weekStartsOn: 1 })
  const weekStartStr = format(weekStart, 'yyyy-MM-dd')
  const isCurrentWeek = isSameWeek(weekStart, new Date(), { weekStartsOn: 1 })

  const [selectedTask, setSelectedTask] = useState<Task | null>(null)
  const [activeTask, setActiveTask] = useState<Task | null>(null)

  const { data: tasks = [], isLoading } = useQuery<Task[]>({
    queryKey: ['week-tasks', weekStartStr],
    queryFn: () => client.get('/tasks', { params: { week_start: weekStartStr } }).then((r) => r.data),
    refetchInterval: 30000,
  })

  const { data: subjects = [] } = useQuery<Subject[]>({
    queryKey: ['subjects'],
    queryFn: () => client.get('/subjects').then((r) => r.data),
  })

  const subjectMap: Record<string, Subject> = {}
  subjects.forEach((s) => { subjectMap[s.id] = s })

  const seedMut = useMutation({
    mutationFn: () => client.post('/schedules/seed-last-week'),
    onSuccess: (res) => {
      toast.success(res.data.message + '\n' + res.data.note, { duration: 7000 })
      qc.invalidateQueries({ queryKey: ['week-tasks'] })
    },
    onError: () => toast.error('Seed failed'),
  })

  const generateMut = useMutation({
    mutationFn: () => client.post('/schedules/generate-week'),
    onSuccess: (res) => {
      const adjs: Array<{ subject?: string; period?: string; type?: string; old: number; new: number; samples: number }> =
        res.data.timing_adjustments ?? []
      if (adjs.length > 0) {
        const lines = adjs.map((a) => {
          const label = a.subject ? `${a.subject} (${a.period})` : a.type === 'homework' ? 'Homework' : 'Revision'
          const dir = a.new < a.old ? '↓' : '↑'
          return `${label}: ${a.old}→${a.new} min ${dir}`
        })
        toast.success(
          `Generated ${res.data.count} tasks.\nAI adjusted ${adjs.length} timing(s) based on last week:\n${lines.join(', ')}`,
          { duration: 6000 }
        )
      } else {
        toast.success(`Generated ${res.data.count} tasks for this week!`)
      }
      qc.invalidateQueries({ queryKey: ['week-tasks'] })
    },
    onError: (err: unknown) => {
      const msg = (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail
      toast.error(msg ? `Generation failed: ${msg}` : 'Generation failed — check your configuration.')
    },
  })

  const statusMut = useMutation({
    mutationFn: ({ id, status }: { id: string; status: string }) =>
      client.patch(`/tasks/${id}/status`, { status }),
    onSuccess: () => {
      toast.success('Status updated!')
      qc.invalidateQueries({ queryKey: ['week-tasks'] })
      setSelectedTask(null)
    },
  })

  const completeMut = useMutation({
    mutationFn: ({ id, actual_start, actual_end }: { id: string; actual_start: string; actual_end: string }) =>
      client.patch(`/tasks/${id}/complete`, { actual_start, actual_end }),
    onSuccess: () => {
      toast.success('Task completed! AI will use your timing when you generate next week.')
      qc.invalidateQueries({ queryKey: ['week-tasks'] })
      setSelectedTask(null)
    },
  })

  const deleteMut = useMutation({
    mutationFn: (id: string) => client.delete(`/tasks/${id}`),
    onSuccess: () => {
      toast.success('Task deleted')
      qc.invalidateQueries({ queryKey: ['week-tasks'] })
      setSelectedTask(null)
    },
  })

  const editMut = useMutation({
    mutationFn: ({ id, fields }: { id: string; fields: Record<string, unknown> }) =>
      client.put(`/tasks/${id}`, {
        title: fields.title,
        task_type: fields.task_type,
        subject_id: fields.subject_id,
        status: fields.status ?? 'pending',
        tags: fields.tags ?? [],
        planned_start: fields.planned_start,
        planned_end: fields.planned_end,
        planned_duration_min: fields.planned_duration_min,
        priority: fields.priority ?? 3,
      }),
    onSuccess: () => {
      toast.success('Task updated!')
      qc.invalidateQueries({ queryKey: ['week-tasks'] })
      setSelectedTask(null)
    },
  })

  const moveMut = useMutation({
    mutationFn: ({ task, newDay }: { task: Task; newDay: number }) => {
      if (!task.planned_start) return client.patch(`/tasks/${task.id}/status`, { status: task.status })
      const orig = new Date(task.planned_start)
      const origEnd = task.planned_end ? new Date(task.planned_end) : null
      const duration = origEnd ? origEnd.getTime() - orig.getTime() : 0
      const target = addDays(weekStart, newDay)
      const newStart = new Date(target)
      newStart.setHours(orig.getHours(), orig.getMinutes(), 0, 0)
      const newEnd = new Date(newStart.getTime() + duration)
      return client.put(`/tasks/${task.id}`, {
        title: task.title,
        task_type: task.task_type,
        subject_id: task.subject_id,
        status: task.status,
        tags: task.tags,
        planned_start: newStart.toISOString(),
        planned_end: newEnd.toISOString(),
        planned_duration_min: Math.round(duration / 60000),
        priority: task.priority ?? 3,
      })
    },
    onSuccess: () => qc.invalidateQueries({ queryKey: ['week-tasks'] }),
  })

  // Swap planned times of two tasks in the same day (intra-day reorder)
  const swapMut = useMutation({
    mutationFn: ({ a, b }: { a: Task; b: Task }) =>
      Promise.all([
        client.put(`/tasks/${a.id}`, {
          title: a.title, task_type: a.task_type, subject_id: a.subject_id,
          status: a.status, tags: a.tags, priority: a.priority ?? 3,
          planned_start: b.planned_start, planned_end: b.planned_end,
          planned_duration_min: b.planned_duration_min,
        }),
        client.put(`/tasks/${b.id}`, {
          title: b.title, task_type: b.task_type, subject_id: b.subject_id,
          status: b.status, tags: b.tags, priority: b.priority ?? 3,
          planned_start: a.planned_start, planned_end: a.planned_end,
          planned_duration_min: a.planned_duration_min,
        }),
      ]),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['week-tasks'] }),
  })

  const sensors = useSensors(useSensor(PointerSensor, { activationConstraint: { distance: 8 } }))

  const tasksByDay: Task[][] = Array.from({ length: 7 }, (_, i) => {
    const day = addDays(weekStart, i)
    return tasks
      .filter((t) => {
        if (!t.planned_start) return false
        return format(new Date(t.planned_start), 'yyyy-MM-dd') === format(day, 'yyyy-MM-dd')
      })
      .sort((a, b) => (a.planned_start ?? '').localeCompare(b.planned_start ?? ''))
  })

  function handleDragStart(event: DragStartEvent) {
    setActiveTask(tasks.find((t) => t.id === event.active.id) ?? null)
  }

  function handleDragOver(_e: DragOverEvent) {}

  function handleDragEnd(event: DragEndEvent) {
    setActiveTask(null)
    const { active, over } = event
    if (!over || !active) return

    const overId = String(over.id)
    let targetDayIdx: number | null = null

    if (overId.startsWith('day-')) {
      targetDayIdx = parseInt(overId.replace('day-', ''))
    } else {
      const overTask = tasks.find((t) => t.id === overId)
      if (overTask?.planned_start) {
        for (let i = 0; i < 7; i++) {
          if (format(new Date(overTask.planned_start), 'yyyy-MM-dd') === format(addDays(weekStart, i), 'yyyy-MM-dd')) {
            targetDayIdx = i
            break
          }
        }
      }
    }

    if (targetDayIdx === null) return
    const draggedTask = tasks.find((t) => t.id === active.id)
    if (!draggedTask) return

    let currentDay = -1
    if (draggedTask.planned_start) {
      for (let i = 0; i < 7; i++) {
        if (format(new Date(draggedTask.planned_start), 'yyyy-MM-dd') === format(addDays(weekStart, i), 'yyyy-MM-dd')) {
          currentDay = i
          break
        }
      }
    }

    if (targetDayIdx !== currentDay) {
      // Cross-day move: shift all times to the new day
      moveMut.mutate({ task: draggedTask, newDay: targetDayIdx })
    } else if (!overId.startsWith('day-') && overId !== String(active.id)) {
      // Same-day reorder: swap planned times with the task it was dropped on
      const overTask = tasks.find((t) => t.id === overId)
      if (overTask && overTask.planned_start && draggedTask.planned_start) {
        swapMut.mutate({ a: draggedTask, b: overTask })
      }
    }
  }

  const doneTasks = tasks.filter((t) => t.status === 'completed').length
  const totalHours = tasks.reduce((s, t) => s + (t.planned_duration_min ?? 0), 0) / 60

  return (
    <div className="space-y-4 h-full">
      {/* page header */}
      <div className="flex items-start justify-between gap-4">
        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-2 mb-0.5">
            <h2 className="text-2xl font-bold text-gray-900">Weekly Schedule</h2>
            {!isCurrentWeek && (
              <span className="text-xs font-semibold bg-amber-100 text-amber-700 px-2 py-0.5 rounded-full">
                Past week
              </span>
            )}
          </div>
          <div className="flex items-center gap-2">
            <button
              onClick={() => setWeekOffset((o) => o - 1)}
              className="text-gray-400 hover:text-gray-700 text-lg leading-none px-1"
              title="Previous week"
            >‹</button>
            <p className="text-sm text-gray-600 font-medium">
              {format(weekStart, 'MMM d')} – {format(addDays(weekStart, 6), 'MMM d, yyyy')}
            </p>
            <button
              onClick={() => setWeekOffset((o) => o + 1)}
              className={`text-lg leading-none px-1 ${isCurrentWeek ? 'text-gray-200 cursor-not-allowed' : 'text-gray-400 hover:text-gray-700'}`}
              disabled={isCurrentWeek}
              title="Next week"
            >›</button>
            {!isCurrentWeek && (
              <button
                onClick={() => setWeekOffset(0)}
                className="text-xs text-indigo-600 hover:underline ml-1"
              >Today</button>
            )}
            <span className="mx-1 text-gray-300">·</span>
            <span className="text-green-600 font-medium text-sm">{doneTasks} done</span>
            <span className="text-gray-400 text-sm"> / {tasks.length} tasks</span>
            <span className="mx-1 text-gray-300">·</span>
            <span className="text-gray-500 text-sm">{Math.round(totalHours * 10) / 10}h planned</span>
          </div>
        </div>
        <div className="flex items-center gap-2 shrink-0">
          <button
            className="btn-secondary text-xs px-3 py-1.5 flex items-center gap-1"
            onClick={() => seedMut.mutate()}
            disabled={seedMut.isPending}
            title="Fill last week with completed tasks (Chemistry short, Physics long) for AI testing"
          >
            {seedMut.isPending ? '⏳…' : '🧪 Seed last week'}
          </button>
          {isCurrentWeek && (
            <button
              className="btn-primary text-sm flex items-center gap-1.5"
              onClick={() => generateMut.mutate()}
              disabled={generateMut.isPending}
            >
              {generateMut.isPending ? '⏳ Generating…' : '🤖 Generate Week'}
            </button>
          )}
        </div>
      </div>

      {/* legend */}
      <div className="flex items-center gap-4 text-[11px] text-gray-500 flex-wrap">
        {Object.entries(TYPE_META).filter(([k]) => k !== 'break').map(([key, m]) => (
          <div key={key} className="flex items-center gap-1.5">
            <span className={`w-2.5 h-2.5 rounded-sm ${m.bar}`} />
            <span className="capitalize">{key}</span>
          </div>
        ))}
        <span className="text-gray-300 mx-1">·</span>
        <span className="text-gray-400 italic">Drag to move between days · Click to update status or timing</span>
      </div>

      {isLoading ? (
        <div className="text-center py-16 text-gray-400">Loading tasks…</div>
      ) : tasks.length === 0 ? (
        <div className="text-center py-16">
          <p className="text-4xl mb-3">📅</p>
          <p className="font-semibold text-gray-700">No tasks this week</p>
          <p className="text-sm text-gray-400 mt-1 mb-4">Click "Generate Week" to let AI plan your week.</p>
          <button className="btn-primary" onClick={() => generateMut.mutate()} disabled={generateMut.isPending}>
            🤖 Generate Week
          </button>
        </div>
      ) : (
        <DndContext
          sensors={sensors}
          onDragStart={handleDragStart}
          onDragOver={handleDragOver}
          onDragEnd={handleDragEnd}
        >
          <div className="overflow-x-auto pb-2">
            <div className="flex gap-2" style={{ minWidth: '1100px' }}>
              {DAYS.map((day, idx) => (
                <div key={day} className="flex-1">
                  <DayColumn
                    dayIdx={idx}
                    dayLabel={day}
                    date={addDays(weekStart, idx)}
                    tasks={tasksByDay[idx]}
                    subjectMap={subjectMap}
                    onCardClick={setSelectedTask}
                  />
                </div>
              ))}
            </div>
          </div>

          <DragOverlay>
            {activeTask && (
              <TaskCard task={activeTask} subjectMap={subjectMap} onClick={() => {}} overlay />
            )}
          </DragOverlay>
        </DndContext>
      )}

      {selectedTask && (
        <TaskModal
          task={selectedTask}
          subjectMap={subjectMap}
          onClose={() => setSelectedTask(null)}
          onStatusUpdate={(id, status) => statusMut.mutate({ id, status })}
          onComplete={(id, s, e) => completeMut.mutate({ id, actual_start: s, actual_end: e })}
          onEdit={(id, fields) => editMut.mutate({ id, fields: { ...selectedTask, ...fields } })}
          onDelete={(id) => deleteMut.mutate(id)}
        />
      )}
    </div>
  )
}
