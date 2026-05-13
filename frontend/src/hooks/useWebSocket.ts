import { useCallback } from 'react'
import { useWsStore } from '../store/wsStore'

export function useWebSocket() {
  const setConnected = useWsStore((s) => s.setConnected)
  const pushEvent = useWsStore((s) => s.pushEvent)

  const connect = useCallback(() => {
    let ws: WebSocket | null = null
    let retryTimeout: number | null = null
    let retryDelay = 3000
    let unmounted = false

    function open() {
      const proto = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
      const url = `${proto}//${window.location.host}/ws`
      ws = new WebSocket(url)

      ws.onopen = () => {
        setConnected(true)
        retryDelay = 3000
      }

      ws.onmessage = (e) => {
        try {
          const data = JSON.parse(e.data)
          pushEvent(data)
        } catch {}
      }

      ws.onclose = () => {
        setConnected(false)
        ws = null
        if (!unmounted) {
          retryTimeout = window.setTimeout(() => {
            retryDelay = Math.min(retryDelay * 1.5, 30000)
            open()
          }, retryDelay)
        }
      }

      ws.onerror = () => ws?.close()
    }

    // Heartbeat ping every 20s to keep connection alive
    const pingInterval = setInterval(() => {
      if (ws?.readyState === WebSocket.OPEN) {
        ws.send('ping')
      }
    }, 20000)

    open()

    return () => {
      unmounted = true
      clearInterval(pingInterval)
      if (retryTimeout) clearTimeout(retryTimeout)
      ws?.close()
    }
  }, [setConnected, pushEvent])

  return connect
}
