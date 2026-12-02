import { useEffect, useState } from 'react'
import { checkHealth } from './api/client'
import ChatWorkspace from './components/ChatWorkspace'
import Landing from './components/Landing'
import Navbar from './components/Navbar'

function App() {
  const [activeView, setActiveView] = useState('chat')
  const [health, setHealth] = useState({
    status: 'checking',
    collectionCount: 0,
    error: null,
  })

  function refreshHealth() {
    setHealth((prev) => ({ ...prev, status: 'checking' }))
    return checkHealth()
      .then((data) => {
        setHealth({
          status: data.status === 'ok' ? 'ok' : 'offline',
          collectionCount: data.collection_count ?? 0,
          error: null,
        })
      })
      .catch((err) => {
        setHealth({
          status: 'offline',
          collectionCount: 0,
          error: err.message,
        })
      })
  }

  useEffect(() => {
    let cancelled = false
    checkHealth()
      .then((data) => {
        if (cancelled) return
        setHealth({
          status: data.status === 'ok' ? 'ok' : 'offline',
          collectionCount: data.collection_count ?? 0,
          error: null,
        })
      })
      .catch((err) => {
        if (cancelled) return
        setHealth({
          status: 'offline',
          collectionCount: 0,
          error: err.message,
        })
      })
    return () => {
      cancelled = true
    }
  }, [])

  function handleNavigate(view) {
    setActiveView(view)
    window.scrollTo({ top: 0, behavior: 'smooth' })
  }

  if (activeView === 'chat') {
    return (
      <ChatWorkspace
        health={health}
        onRetryHealth={refreshHealth}
        onOpenOverview={() => handleNavigate('landing')}
      />
    )
  }

  return (
    <div className="min-h-screen bg-ink text-parchment font-sans leading-relaxed flex flex-col">
      <Navbar activeView="landing" onNavigate={(v) => handleNavigate(v === 'assistant' ? 'chat' : 'landing')} health={health} />

      <div className="flex-1">
        <Landing onLaunchAssistant={() => handleNavigate('chat')} />
      </div>

      <footer className="border-t border-parchment/[0.14] py-10">
        <div className="max-w-[1180px] mx-auto px-8 flex justify-between items-end flex-wrap gap-5">
          <div className="text-[13px] text-inkfaint">
            IP-SAKTI Sahayak &mdash; Final Year Project, Group 57 &middot; KIET Group of Institutions
          </div>
          <div className="text-[12px] text-inkfaint max-w-[40ch] text-right">
            This tool provides informational guidance only and does not constitute
            legal advice. Consult a qualified IP professional for your specific case.
          </div>
        </div>
      </footer>
    </div>
  )
}

export default App
