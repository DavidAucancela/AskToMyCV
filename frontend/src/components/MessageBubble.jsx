import React from 'react'
import Markdown from 'react-markdown'
import SourceChips from './SourceChips'

export default function MessageBubble({ message }) {
  const isUser = message.role === 'user'

  return (
    <div className={`message-wrapper ${isUser ? 'user' : 'assistant'}`}>
      <div className="avatar">{isUser ? '👤' : '🤖'}</div>
      <div className="bubble-container">
        <div className={`bubble ${isUser ? 'bubble-user' : 'bubble-assistant'}`}>
          {isUser ? (
            <p className="bubble-text">{message.content}</p>
          ) : (
            <div className="bubble-text markdown-body">
              <Markdown>{message.content}</Markdown>
            </div>
          )}
        </div>
        {!isUser && message.sources && (
          <SourceChips sources={message.sources} />
        )}
      </div>
    </div>
  )
}
