import React, { useState, useRef, useEffect } from 'react'
import MessageBubble from './MessageBubble'

const API_BASE = '/chat'

const SUGGESTED_QUESTIONS = [
  '¿Cuál es tu experiencia con IA?',
  '¿Qué proyectos has desarrollado?',
  '¿Qué tecnologías dominas?',
  '¿Cuáles son tus certificaciones?',
]

export default function ChatWidget() {
  const [messages, setMessages] = useState([
    {
      role: 'assistant',
      content: '¡Hola! 👋 Soy el asistente de Jonathan. Puedes preguntarme sobre su experiencia profesional, habilidades, proyectos o educación. ¿En qué te puedo ayudar?',
      sources: [],
    },
  ])
  const [input, setInput] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)
  const messagesEndRef = useRef(null)
  const inputRef = useRef(null)

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages])

  const getHistory = () =>
    messages
      .filter((m) => m.role !== 'system')
      .slice(-6)
      .map((m) => ({ role: m.role, content: m.content }))

  const sendMessage = async (text) => {
    if (!text.trim() || loading) return
    setError(null)

    const userMsg = { role: 'user', content: text }
    setMessages((prev) => [...prev, userMsg])
    setInput('')
    setLoading(true)

    // Add empty assistant bubble that will be filled as tokens arrive
    const assistantIdx = messages.length + 1
    setMessages((prev) => [
      ...prev,
      { role: 'assistant', content: '', sources: [], has_context: false, streaming: true },
    ])

    try {
      const res = await fetch(API_BASE + '/stream', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ message: text, history: getHistory() }),
      })

      if (!res.ok) {
        const err = await res.json()
        throw new Error(err.detail || 'Error en el servidor')
      }

      const reader = res.body.getReader()
      const decoder = new TextDecoder()
      let buffer = ''

      const updateLast = (updater) =>
        setMessages((prev) => {
          const next = [...prev]
          next[next.length - 1] = updater(next[next.length - 1])
          return next
        })

      while (true) {
        const { done, value } = await reader.read()
        if (done) break

        buffer += decoder.decode(value, { stream: true })
        const parts = buffer.split('\n\n')
        buffer = parts.pop() // keep incomplete chunk

        for (const part of parts) {
          if (!part.trim()) continue
          const eventMatch = part.match(/^event: (\w+)/)
          const dataMatch = part.match(/^data: (.+)$/m)
          if (!eventMatch || !dataMatch) continue

          const eventType = eventMatch[1]
          const payload = JSON.parse(dataMatch[1])

          if (eventType === 'sources') {
            updateLast((msg) => ({
              ...msg,
              sources: payload.sources,
              has_context: payload.has_context,
            }))
          } else if (eventType === 'token') {
            updateLast((msg) => ({ ...msg, content: msg.content + payload.text }))
          } else if (eventType === 'done') {
            updateLast((msg) => ({ ...msg, streaming: false }))
          } else if (eventType === 'error') {
            throw new Error(payload.detail)
          }
        }
      }
    } catch (err) {
      setError(err.message)
      setMessages((prev) => {
        const next = [...prev]
        next[next.length - 1] = {
          role: 'assistant',
          content: 'Lo siento, ocurrió un error al procesar tu consulta. Por favor intenta de nuevo.',
          sources: [],
          streaming: false,
        }
        return next
      })
    } finally {
      setLoading(false)
      setTimeout(() => inputRef.current?.focus(), 100)
    }
  }

  const handleSubmit = (e) => {
    e.preventDefault()
    sendMessage(input)
  }

  return (
    <div className="chat-widget">
      <div className="chat-header">
        <div className="header-avatar">🤖</div>
        <div>
          <h2 className="header-title">Pregúntale a mi CV</h2>
          <p className="header-subtitle">Asistente con RAG · Powered by Claude</p>
        </div>
        <div className="header-status">
          <span className="status-dot" />
          online
        </div>
      </div>

      <div className="messages-container">
        {messages.map((msg, i) => (
          <MessageBubble key={i} message={msg} />
        ))}
        {loading && messages[messages.length - 1]?.content === '' && (
          <div className="message-wrapper assistant">
            <div className="avatar">🤖</div>
            <div className="bubble bubble-assistant typing-bubble">
              <span className="dot" /><span className="dot" /><span className="dot" />
            </div>
          </div>
        )}
        <div ref={messagesEndRef} />
      </div>

      {messages.length === 1 && (
        <div className="suggestions">
          {SUGGESTED_QUESTIONS.map((q, i) => (
            <button key={i} className="suggestion-chip" onClick={() => sendMessage(q)}>
              {q}
            </button>
          ))}
        </div>
      )}

      {error && <p className="error-banner">⚠️ {error}</p>}

      <form className="input-form" onSubmit={handleSubmit}>
        <input
          ref={inputRef}
          className="chat-input"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder="Pregúntame sobre la experiencia de Jonathan..."
          disabled={loading}
          autoFocus
        />
        <button
          type="submit"
          className="send-button"
          disabled={loading || !input.trim()}
        >
          {loading ? '⏳' : '➤'}
        </button>
      </form>
    </div>
  )
}
