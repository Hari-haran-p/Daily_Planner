import { useEffect, useRef } from 'react'
import toast from 'react-hot-toast'
import { useAuthStore } from '../store/authStore'
import { useNotificationStore } from '../store/notificationStore'

export function useWebSocket() {
  const ws = useRef<WebSocket | null>(null)
  const { user } = useAuthStore()
  const { addNotification, setPendingRecsCount, setPendingExamsCount } = useNotificationStore()
  const reconnectDelay = useRef(1000)

  useEffect(() => {
    if (!user?.id) return

    const connect = () => {
      const protocol = window.location.protocol === 'https:' ? 'wss' : 'ws'
      ws.current = new WebSocket(`${protocol}://${window.location.host}/ws/${user.id}`)

      ws.current.onmessage = (event) => {
        try {
          const msg = JSON.parse(event.data)
          addNotification({ type: msg.type, message: getMessageText(msg), payload: msg.payload })

          if (msg.type === 'recommendations_ready') {
            const count = msg.payload?.count || 0
            setPendingRecsCount(count)
            toast.success(`${count} new AI recommendation${count > 1 ? 's' : ''} ready for review!`)
          } else if (msg.type === 'exam_auto_generated') {
            const count = msg.payload?.pending_exams_count || 0
            setPendingExamsCount(count)
            toast(`📝 Exam auto-generated for "${msg.payload?.task_title}" — head to Exams to take it!`, { duration: 6000 })
          } else if (msg.type === 'burnout_alert') {
            toast.error('Burnout risk detected! Check recommendations.')
          } else if (msg.type === 'leave_alert') {
            toast(`Holiday/leave detected: ${msg.payload?.message}`, { icon: '📅' })
          }
        } catch {}
      }

      ws.current.onclose = () => {
        setTimeout(() => {
          reconnectDelay.current = Math.min(reconnectDelay.current * 2, 30000)
          connect()
        }, reconnectDelay.current)
      }

      ws.current.onopen = () => {
        reconnectDelay.current = 1000
      }
    }

    connect()
    const ping = setInterval(() => ws.current?.readyState === 1 && ws.current.send('ping'), 30000)

    return () => {
      clearInterval(ping)
      ws.current?.close()
    }
  }, [user?.id])
}

function getMessageText(msg: { type: string; payload?: Record<string, unknown> }): string {
  switch (msg.type) {
    case 'recommendations_ready': return `${msg.payload?.count} new AI recommendations`
    case 'prediction_complete': return `Performance prediction updated`
    case 'exam_ready': return `New practice exam ready`
    case 'burnout_alert': return `Burnout risk detected`
    case 'leave_alert': return `Holiday/leave detected`
    default: return msg.type
  }
}
