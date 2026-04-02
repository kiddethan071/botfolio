/**
 * Bot mascot with three mood states based on portfolio P&L %.
 *  happy   — pnlPct > +1%
 *  neutral — -1% to +1%
 *  nervous — pnlPct < -1%
 */

function HappyFace() {
  return (
    <svg viewBox="0 0 80 80" fill="none" xmlns="http://www.w3.org/2000/svg" className="w-full h-full">
      {/* Head */}
      <circle cx="40" cy="44" r="28" fill="#6366f1" />
      {/* Antenna */}
      <line x1="40" y1="16" x2="40" y2="8" stroke="#6366f1" strokeWidth="3" strokeLinecap="round" />
      <circle cx="40" cy="6" r="4" fill="#a5b4fc" />
      {/* Eyes — happy squint */}
      <path d="M28 38 Q31 34 34 38" stroke="white" strokeWidth="2.5" strokeLinecap="round" fill="none" />
      <path d="M46 38 Q49 34 52 38" stroke="white" strokeWidth="2.5" strokeLinecap="round" fill="none" />
      {/* Big smile */}
      <path d="M28 50 Q40 62 52 50" stroke="white" strokeWidth="2.5" strokeLinecap="round" fill="none" />
      {/* Cheek blush */}
      <ellipse cx="27" cy="52" rx="5" ry="3" fill="#a5b4fc" opacity="0.6" />
      <ellipse cx="53" cy="52" rx="5" ry="3" fill="#a5b4fc" opacity="0.6" />
    </svg>
  )
}

function NeutralFace() {
  return (
    <svg viewBox="0 0 80 80" fill="none" xmlns="http://www.w3.org/2000/svg" className="w-full h-full">
      {/* Head */}
      <circle cx="40" cy="44" r="28" fill="#6366f1" />
      {/* Antenna */}
      <line x1="40" y1="16" x2="40" y2="8" stroke="#6366f1" strokeWidth="3" strokeLinecap="round" />
      <circle cx="40" cy="6" r="4" fill="#a5b4fc" />
      {/* Eyes — normal circles */}
      <circle cx="31" cy="38" r="4" fill="white" />
      <circle cx="49" cy="38" r="4" fill="white" />
      <circle cx="32" cy="39" r="2" fill="#312e81" />
      <circle cx="50" cy="39" r="2" fill="#312e81" />
      {/* Straight mouth */}
      <line x1="30" y1="53" x2="50" y2="53" stroke="white" strokeWidth="2.5" strokeLinecap="round" />
    </svg>
  )
}

function NervousFace() {
  return (
    <svg viewBox="0 0 80 80" fill="none" xmlns="http://www.w3.org/2000/svg" className="w-full h-full">
      {/* Head — slightly different colour when down */}
      <circle cx="40" cy="44" r="28" fill="#818cf8" />
      {/* Antenna — drooping */}
      <path d="M40 16 Q38 10 35 7" stroke="#818cf8" strokeWidth="3" strokeLinecap="round" fill="none" />
      <circle cx="34" cy="6" r="4" fill="#c7d2fe" />
      {/* Eyes — worried (raised inner brows implied by tilt) */}
      <ellipse cx="31" cy="37" rx="4.5" ry="4" fill="white" />
      <ellipse cx="49" cy="37" rx="4.5" ry="4" fill="white" />
      <circle cx="32" cy="38" r="2" fill="#312e81" />
      <circle cx="50" cy="38" r="2" fill="#312e81" />
      {/* Worried brow lines */}
      <line x1="27" y1="32" x2="35" y2="34" stroke="white" strokeWidth="2" strokeLinecap="round" />
      <line x1="45" y1="34" x2="53" y2="32" stroke="white" strokeWidth="2" strokeLinecap="round" />
      {/* Frown */}
      <path d="M29 55 Q40 47 51 55" stroke="white" strokeWidth="2.5" strokeLinecap="round" fill="none" />
      {/* Sweat drop */}
      <path d="M57 36 Q59 32 61 36 Q61 40 59 40 Q57 40 57 36Z" fill="#bfdbfe" opacity="0.8" />
    </svg>
  )
}

function statusLabel(isRunning, marketOpen, hasDecisions) {
  if (!isRunning) return 'Bot is stopped'
  if (!marketOpen) return 'Market is closed'
  if (!hasDecisions) return 'Watching the market…'
  return 'All systems go!'
}

export default function Mascot({ pnlPct, isRunning, hasDecisions, marketOpen }) {
  const mood = pnlPct > 1 ? 'happy' : pnlPct < -1 ? 'nervous' : 'neutral'

  return (
    <div className="flex flex-col items-center gap-2">
      <div className="w-20 h-20">
        {mood === 'happy' && <HappyFace />}
        {mood === 'neutral' && <NeutralFace />}
        {mood === 'nervous' && <NervousFace />}
      </div>
      <p className="text-xs text-slate-500">{statusLabel(isRunning, marketOpen, hasDecisions)}</p>
    </div>
  )
}
