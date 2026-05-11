import { useState } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import toast from 'react-hot-toast'
import client from '../api/client'

export default function SyllabusTracker() {
  const qc = useQueryClient()
  const [uploading, setUploading] = useState(false)
  const [selectedSubject, setSelectedSubject] = useState('')
  const [file, setFile] = useState<File | null>(null)

  const { data: syllabuses = [], isLoading } = useQuery({
    queryKey: ['syllabus'],
    queryFn: () => client.get('/syllabus').then((r) => r.data),
  })

  const { data: subjects = [] } = useQuery({
    queryKey: ['subjects'],
    queryFn: () => client.get('/subjects').then((r) => r.data),
  })

  const uploadMut = useMutation({
    mutationFn: async () => {
      if (!file || !selectedSubject) return
      const fd = new FormData()
      fd.append('file', file)
      fd.append('subject_id', selectedSubject)
      return client.post('/syllabus/upload', fd, { headers: { 'Content-Type': 'multipart/form-data' } })
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['syllabus'] })
      setFile(null)
      toast.success('Syllabus uploaded! AI parsing in progress...')
    },
    onError: () => toast.error('Upload failed'),
  })

  const deleteMut = useMutation({
    mutationFn: (id: string) => client.delete(`/syllabus/${id}`),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['syllabus'] }),
  })

  const subjectMap: Record<string, string> = {}
  subjects.forEach((s: { id: string; name: string }) => { subjectMap[s.id] = s.name })

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-2xl font-bold text-gray-900">Syllabus Tracker</h2>
        <p className="text-sm text-gray-500">Upload syllabi and track curriculum coverage</p>
      </div>

      {/* Upload Card */}
      <div className="card border-2 border-dashed border-primary-200">
        <h3 className="font-semibold text-gray-900 mb-3">Upload Syllabus PDF</h3>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
          <select
            className="input"
            value={selectedSubject}
            onChange={(e) => setSelectedSubject(e.target.value)}
          >
            <option value="">Select Subject</option>
            {subjects.map((s: { id: string; name: string }) => (
              <option key={s.id} value={s.id}>{s.name}</option>
            ))}
          </select>
          <input
            type="file"
            accept=".pdf"
            className="input text-sm file:mr-2 file:py-1 file:px-3 file:rounded file:border-0 file:bg-primary-50 file:text-primary-700"
            onChange={(e) => setFile(e.target.files?.[0] || null)}
          />
          <button
            className="btn-primary"
            onClick={() => uploadMut.mutate()}
            disabled={!file || !selectedSubject || uploadMut.isPending}
          >
            {uploadMut.isPending ? 'Uploading...' : '📤 Upload & Parse'}
          </button>
        </div>
        <p className="text-xs text-gray-400 mt-2">AI will extract topics, units, weightage, and exam patterns automatically.</p>
      </div>

      {isLoading ? (
        <div className="text-center py-12 text-gray-400">Loading...</div>
      ) : (
        <div className="space-y-4">
          {syllabuses.length === 0 && (
            <div className="card text-center py-12 text-gray-400">No syllabuses uploaded yet.</div>
          )}
          {syllabuses.map((syl: {
            id: string
            subject_id: string
            source_type: string
            original_filename: string | null
            parsed_structure: {
              units?: Array<{
                name: string
                weightage_percent?: number
                chapters?: Array<{ name: string; topics?: string[]; completion_percent?: number }>
              }>
            } | null
            faiss_indexed: boolean
          }) => (
            <div key={syl.id} className="card">
              <div className="flex items-center justify-between mb-3">
                <div>
                  <h4 className="font-semibold text-gray-900">{subjectMap[syl.subject_id] || 'Unknown Subject'}</h4>
                  <p className="text-xs text-gray-400">{syl.original_filename || syl.source_type}</p>
                </div>
                <div className="flex items-center gap-2">
                  {syl.faiss_indexed && <span className="badge bg-green-100 text-green-700">Indexed</span>}
                  <span className="badge bg-gray-100 text-gray-600">{syl.source_type}</span>
                  <button className="text-xs text-red-400 hover:text-red-600" onClick={() => deleteMut.mutate(syl.id)}>Delete</button>
                </div>
              </div>

              {syl.parsed_structure?.units ? (
                <div className="space-y-2">
                  {syl.parsed_structure.units.map((unit, i) => (
                    <details key={i} className="border border-gray-100 rounded-lg">
                      <summary className="px-3 py-2 cursor-pointer text-sm font-medium text-gray-700 flex items-center justify-between">
                        <span>{unit.name}</span>
                        <div className="flex items-center gap-2">
                          {unit.weightage_percent && <span className="text-xs text-gray-400">{unit.weightage_percent}%</span>}
                        </div>
                      </summary>
                      <div className="px-3 pb-2">
                        {unit.chapters?.map((ch, j) => (
                          <div key={j} className="flex items-center justify-between py-1 text-sm text-gray-600 border-t border-gray-50">
                            <span>{ch.name}</span>
                            <div className="flex items-center gap-2">
                              <div className="w-20 h-1.5 bg-gray-200 rounded-full overflow-hidden">
                                <div className="h-full bg-green-400 rounded-full" style={{ width: `${ch.completion_percent || 0}%` }} />
                              </div>
                              <span className="text-xs text-gray-400">{ch.completion_percent || 0}%</span>
                            </div>
                          </div>
                        ))}
                      </div>
                    </details>
                  ))}
                </div>
              ) : (
                <p className="text-sm text-gray-400 italic">AI parsing in progress...</p>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
