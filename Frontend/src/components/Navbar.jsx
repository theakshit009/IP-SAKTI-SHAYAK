function Navbar({ activeView, onNavigate, health }) {
  const statusLabel =
    health.status === 'ok'
      ? `${health.collectionCount} provisions indexed`
      : health.status === 'checking'
        ? 'Checking backend...'
        : 'Backend offline'

  const dotClass =
    health.status === 'ok'
      ? 'bg-herbbright'
      : health.status === 'checking'
        ? 'bg-turmericbright animate-pulse'
        : 'bg-seal'

  return (
    <nav className="max-w-[90vw] mx-auto px-8 flex flex-wrap justify-between items-center gap-4 pt-7 pb-7">
      <button
        type="button"
        onClick={() => onNavigate('landing')}
        className="font-display text-[20px] text-[#F5EFDE] text-left cursor-pointer hover:opacity-90 transition-opacity"
      >
        IP-SAKTI <span className="text-turmericbright">Sahayak</span>
      </button>

      <div className="flex flex-wrap items-center gap-4">
        <div
          className="flex items-center gap-2 text-[12px] text-inklight bg-parchment/[0.05] border border-parchment/[0.14] px-3 py-1.5 rounded-sm"
          title={health.error || 'Flask RAG API status'}
        >
          <span className={`inline-block w-2 h-2 rounded-full ${dotClass}`} />
          <span>{statusLabel}</span>
        </div>

        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => onNavigate('landing')}
            className={`text-[13.5px] px-3.5 py-1.5 rounded-sm transition-colors cursor-pointer ${
              activeView === 'landing'
                ? 'bg-parchment/15 text-[#F5EFDE] border border-parchment/25'
                : 'text-inklight hover:text-parchment'
            }`}
          >
            Overview
          </button>
          <button
            type="button"
            onClick={() => onNavigate('assistant')}
            className={`text-[13.5px] font-semibold px-4 py-1.5 rounded-sm transition-colors cursor-pointer ${
              activeView === 'assistant'
                ? 'bg-turmeric text-[#1A1410]'
                : 'bg-turmeric/90 text-[#1A1410] hover:bg-turmericbright'
            }`}
          >
            Ask Sahayak
          </button>
        </div>
      </div>
    </nav>
  )
}

export default Navbar
