import { create } from 'zustand'

interface Notification {
  id: string
  type: string
  message: string
  payload?: unknown
  timestamp: number
}

interface NotificationStore {
  notifications: Notification[]
  pendingRecsCount: number
  pendingExamsCount: number
  addNotification: (n: Omit<Notification, 'id' | 'timestamp'>) => void
  setPendingRecsCount: (count: number) => void
  setPendingExamsCount: (count: number) => void
  clearAll: () => void
}

export const useNotificationStore = create<NotificationStore>((set) => ({
  notifications: [],
  pendingRecsCount: 0,
  pendingExamsCount: 0,
  addNotification: (n) =>
    set((state) => ({
      notifications: [
        { ...n, id: Math.random().toString(36).slice(2), timestamp: Date.now() },
        ...state.notifications.slice(0, 19),
      ],
    })),
  setPendingRecsCount: (count) => set({ pendingRecsCount: count }),
  setPendingExamsCount: (count) => set({ pendingExamsCount: count }),
  clearAll: () => set({ notifications: [] }),
}))
