import { useState, useEffect } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import toast from 'react-hot-toast'
import client from '../api/client'

const SUBJECT_COLORS: Record<string, string> = {
  Physics: '#3b82f6',
  Maths: '#6366f1',
  Chemistry: '#10b981',
  'Computer Science': '#8b5cf6',
}

const DEFAULT_CONFIG = {
  sleep: { start: '22:00', end: '05:00' },
  school: { start: '09:00', end: '17:00' },
  homework_minutes: 60,
  revision_minutes: 45,
  tuition_minutes: 90,
  subject_minutes: {
    Physics: 60,
    Maths: 75,
    Chemistry: 60,
    'Computer Science': 45,
  },
  optimization_sensitivity: 0.7,
}

function sleepHours(start: string, end: string): number {
  const [sh, sm] = start.split(':').map(Number)
  const [eh, em] = end.split(':').map(Number)
  const startMin = sh * 60 + sm
  const endMin = eh * 60 + em
  const diff = endMin < startMin ? 24 * 60 - startMin + endMin : endMin - startMin
  return Math.round((diff / 60) * 10) / 10
}

export default function Configuration() {
  const qc = useQueryClient()
  const [config, setConfig] = useState<Record<string, unknown>>(DEFAULT_CONFIG)
  const [sleepWarning, setSleepWarning] = useState('')

  const { data: configData } = useQuery({
    queryKey: ['config'],
    queryFn: () => client.get('/users/me/config').then((r) => r.data),
  })

  useEffect(() => {
    if (configData && Object.keys(configData).length > 0) {
      setConfig({ ...DEFAULT_CONFIG, ...configData })
    }
  }, [configData])

  const saveMut = useMutation({
    mutationFn: () => client.put('/users/me/config', { config_json: config }),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['config'] }); toast.success('Configuration saved!') },
  })

  const get = <T,>(path: string[], fallback: T): T => {
    let cur: unknown = config
    for (const key of path) {
      if (typeof cur !== 'object' || cur === null) return fallback
      cur = (cur as Record<string, unknown>)[key]
    }
    return (cur ?? fallback) as T
  }

  const setNested = (path: string[], value: unknown) => {
    setConfig((prev) => {
      const next = { ...prev }
      let cur = next as Record<string, unknown>
      for (let i = 0; i < path.length - 1; i++) {
        cur[path[i]] = { ...(cur[path[i]] as Record<string, unknown> || {}) }
        cur = cur[path[i]] as Record<string, unknown>
      }
      cur[path[path.length - 1]] = value
      return next
    })
  }

  const handleSleepChange = (field: 'start' | 'end', value: string) => {
    const other = field === 'start'
      ? get(['sleep', 'end'], '05:30') as string
      : get(['sleep', 'start'], '22:00') as string
    const [start, end] = field === 'start' ? [value, other] : [other, value]
    const hrs = sleepHours(start, end)
    setSleepWarning(hrs < 7 ? `⚠️ Only ${hrs}h of sleep — minimum 7h recommended` : '')
    setNested(['sleep', field], value)
  }

  const sleepStart = get(['sleep', 'start'], '22:00') as string
  const sleepEnd   = get(['sleep', 'end'],   '05:30') as string
  const currentSleepHrs = sleepHours(sleepStart, sleepEnd)

  return (
    <div className="space-y-6 max-w-3xl">
      <div>
        <h2 className="text-2xl font-bold text-gray-900">Configuration</h2>
        <p className="text-sm text-gray-500">Set your schedule constraints — AI uses these to plan your week automatically</p>
      </div>

      {/* Sleep */}
      <div className="card">
        <h3 className="font-semibold text-gray-900 mb-1">🌙 Sleep Time</h3>
        <p className="text-xs text-gray-400 mb-3">AI will never schedule tasks during sleep hours. Minimum 7h enforced.</p>
        <div className="grid grid-cols-2 gap-4">
          <div>
            <label className="text-xs font-medium text-gray-600">Bedtime</label>
            <input type="time" className="input mt-1" value={sleepStart}
              onChange={(e) => handleSleepChange('start', e.target.value)} />
          </div>
          <div>
            <label className="text-xs font-medium text-gray-600">Wake up</label>
            <input type="time" className="input mt-1" value={sleepEnd}
              onChange={(e) => handleSleepChange('end', e.target.value)} />
          </div>
        </div>
        {sleepWarning ? (
          <p className="text-xs text-red-500 mt-2">{sleepWarning}</p>
        ) : (
          <p className="text-xs text-green-600 mt-2">✓ {currentSleepHrs}h of sleep scheduled</p>
        )}
      </div>

      {/* School */}
      <div className="card">
        <h3 className="font-semibold text-gray-900 mb-1">🏫 School Time</h3>
        <p className="text-xs text-gray-400 mb-3">AI fixes this block Mon–Fri and plans everything after school ends.</p>
        <div className="grid grid-cols-2 gap-4">
          <div>
            <label className="text-xs font-medium text-gray-600">School starts</label>
            <input type="time" className="input mt-1"
              value={get(['school', 'start'], '09:00') as string}
              onChange={(e) => setNested(['school', 'start'], e.target.value)} />
          </div>
          <div>
            <label className="text-xs font-medium text-gray-600">School ends</label>
            <input type="time" className="input mt-1"
              value={get(['school', 'end'], '15:00') as string}
              onChange={(e) => setNested(['school', 'end'], e.target.value)} />
          </div>
        </div>
      </div>

      {/* Session durations */}
      <div className="card">
        <h3 className="font-semibold text-gray-900 mb-1">⏱ Session Durations</h3>
        <p className="text-xs text-gray-400 mb-4">Default duration for each activity type (minutes).</p>
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          {[
            { label: '📝 Homework', key: 'homework_minutes', default: 60 },
            { label: '🔁 Revision', key: 'revision_minutes', default: 45 },
          ].map(({ label, key, default: def }) => (
            <div key={key}>
              <label className="text-xs font-medium text-gray-600">{label}</label>
              <div className="flex items-center gap-2 mt-1">
                <input
                  type="number" min={15} max={180} step={5}
                  className="input flex-1"
                  value={get([key], def) as number}
                  onChange={(e) => setConfig({ ...config, [key]: +e.target.value })}
                />
                <span className="text-xs text-gray-400 whitespace-nowrap">min</span>
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* Weekday self-study per subject */}
      <div className="card">
        <h3 className="font-semibold text-gray-900 mb-1">📚 Weekday Self-Study Duration per Subject</h3>
        <p className="text-xs text-gray-400 mb-4">
          Each weekday AI schedules self-study for the 2 subjects of that day (before tuition).
          AI will auto-adjust these based on your actual completion times.
        </p>
        <div className="grid grid-cols-2 gap-4">
          {(['Physics', 'Maths', 'Chemistry', 'Computer Science'] as const).map((name) => (
            <div key={name} className="flex items-center gap-3">
              <div className="w-3 h-3 rounded-full shrink-0" style={{ background: SUBJECT_COLORS[name] }} />
              <span className="text-sm text-gray-700 flex-1">{name}</span>
              <input
                type="number" min={10} max={120} step={5}
                className="input w-20 text-sm text-center"
                value={get(['weekday_subject_minutes', name], 45) as number}
                onChange={(e) => setNested(['weekday_subject_minutes', name], +e.target.value)}
              />
              <span className="text-xs text-gray-400">min</span>
            </div>
          ))}
        </div>
      </div>

      {/* Per-subject weekend study */}
      <div className="card">
        <h3 className="font-semibold text-gray-900 mb-1">📅 Weekend Study Duration per Subject</h3>
        <p className="text-xs text-gray-400 mb-4">
          How long to study each subject on weekends (minutes).
          AI will auto-adjust these based on your actual completion times.
        </p>
        <div className="grid grid-cols-2 gap-4">
          {(['Physics', 'Maths', 'Chemistry', 'Computer Science'] as const).map((name) => (
            <div key={name} className="flex items-center gap-3">
              <div className="w-3 h-3 rounded-full shrink-0" style={{ background: SUBJECT_COLORS[name] }} />
              <span className="text-sm text-gray-700 flex-1">{name}</span>
              <input
                type="number" max={180} step={5}
                className="input w-20 text-sm text-center"
                value={get(['subject_minutes', name], name === 'Maths' ? 75 : 60) as number}
                onChange={(e) => setNested(['subject_minutes', name], +e.target.value)}
              />
              <span className="text-xs text-gray-400">min</span>
            </div>
          ))}
        </div>
      </div>

      <button
        className="btn-primary"
        onClick={() => saveMut.mutate()}
        disabled={saveMut.isPending || !!sleepWarning}
      >
        {saveMut.isPending ? 'Saving…' : '💾 Save Configuration'}
      </button>
    </div>
  )
}
