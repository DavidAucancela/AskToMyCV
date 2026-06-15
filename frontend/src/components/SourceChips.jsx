import React, { useState } from 'react'

export default function SourceChips({ sources }) {
  const [expanded, setExpanded] = useState(null)

  if (!sources || sources.length === 0) return null

  return (
    <div className="sources-container">
      <p className="sources-label">Fuentes consultadas:</p>
      <div className="chips-row">
        {sources.map((src, i) => (
          <button
            key={i}
            className={`source-chip ${expanded === i ? 'active' : ''}`}
            onClick={() => setExpanded(expanded === i ? null : i)}
            title={`Score: ${(src.score * 100).toFixed(0)}% relevancia`}
          >
            📄 {src.source}
            <span className="score-badge">{(src.score * 100).toFixed(0)}%</span>
          </button>
        ))}
      </div>
      {expanded !== null && (
        <div className="source-preview">
          <p className="source-preview-text">"{sources[expanded].text}"</p>
        </div>
      )}
    </div>
  )
}
