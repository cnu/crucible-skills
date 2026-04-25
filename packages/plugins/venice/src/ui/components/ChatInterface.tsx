/**
 * ChatInterface Component
 * 
 * Main chat UI for Venice.ai conversations
 */

import React, { useState, useRef, useEffect } from 'react';
import type { ChatMessage } from '../../lib/types.js';
import { ModelSelector } from './ModelSelector.js';
import type { ModelInfo } from '../../lib/types.js';

interface ChatInterfaceProps {
  models: ModelInfo[];
  selectedModel: string;
  onModelChange: (model: string) => void;
  onSendMessage: (options: {
    messages: ChatMessage[];
    model?: string;
    veniceParams?: {
      enableWebSearch?: boolean;
      characterSlug?: string;
    };
    onStreamChunk?: (chunk: string, fullResponse: string) => void;
  }) => Promise<{
    response: string;
    webSearchResults?: Array<{
      title: string;
      url: string;
      snippet: string;
    }>;
  } | null>;
  isLoading: boolean;
}

interface ChatSession {
  id: string;
  messages: ChatMessage[];
  title: string;
  createdAt: Date;
}

export const ChatInterface: React.FC<ChatInterfaceProps> = ({
  models,
  selectedModel,
  onModelChange,
  onSendMessage,
  isLoading,
}) => {
  const [sessions, setSessions] = useState<ChatSession[]>([
    {
      id: 'default',
      messages: [],
      title: 'New Chat',
      createdAt: new Date(),
    },
  ]);
  const [activeSessionId, setActiveSessionId] = useState('default');
  const [input, setInput] = useState('');
  const [isStreaming, setIsStreaming] = useState(false);
  const [streamingContent, setStreamingContent] = useState('');
  const [enableWebSearch, setEnableWebSearch] = useState(false);
  const [webSearchResults, setWebSearchResults] = useState<Array<{
    title: string;
    url: string;
    snippet: string;
  }> | null>(null);
  
  const messagesEndRef = useRef<HTMLDivElement>(null);

  const activeSession = sessions.find(s => s.id === activeSessionId) || sessions[0];

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  };

  useEffect(() => {
    scrollToBottom();
  }, [activeSession.messages, streamingContent]);

  const handleSend = async () => {
    if (!input.trim() || isLoading || isStreaming) return;

    const userMessage: ChatMessage = {
      role: 'user',
      content: input.trim(),
    };

    // Add user message to session
    setSessions(prev => prev.map(s =>
      s.id === activeSessionId
        ? { ...s, messages: [...s.messages, userMessage] }
        : s
    ));
    setInput('');
    setStreamingContent('');
    setWebSearchResults(null);

    // Prepare messages for API
    const messagesForApi = [...activeSession.messages, userMessage];

    setIsStreaming(true);

    try {
      let fullResponse = '';

      const result = await onSendMessage({
        messages: messagesForApi,
        model: selectedModel,
        veniceParams: {
          enableWebSearch,
        },
        onStreamChunk: (chunk, full) => {
          fullResponse = full;
          setStreamingContent(full);
        },
      });

      if (result) {
        const assistantMessage: ChatMessage = {
          role: 'assistant',
          content: result.response || fullResponse,
        };

        setSessions(prev => prev.map(s =>
          s.id === activeSessionId
            ? { ...s, messages: [...s.messages, assistantMessage] }
            : s
        ));

        if (result.webSearchResults) {
          setWebSearchResults(result.webSearchResults);
        }
      }
    } catch (error) {
      console.error('Chat error:', error);
    } finally {
      setIsStreaming(false);
      setStreamingContent('');
    }
  };

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  };

  const startNewChat = () => {
    const newSession: ChatSession = {
      id: Date.now().toString(),
      messages: [],
      title: 'New Chat',
      createdAt: new Date(),
    };
    setSessions(prev => [...prev, newSession]);
    setActiveSessionId(newSession.id);
    setStreamingContent('');
    setWebSearchResults(null);
  };

  return (
    <div className="chat-interface">
      <div className="chat-sidebar">
        <button onClick={startNewChat} className="new-chat-button">
          + New Chat
        </button>
        <div className="sessions-list">
          {sessions.map(session => (
            <div
              key={session.id}
              className={`session-item ${session.id === activeSessionId ? 'active' : ''}`}
              onClick={() => setActiveSessionId(session.id)}
            >
              {session.title}
              <span className="session-date">
                {session.createdAt.toLocaleDateString()}
              </span>
            </div>
          ))}
        </div>
      </div>

      <div className="chat-main">
        <div className="chat-header">
          <ModelSelector
            models={models}
            selectedModel={selectedModel}
            onSelect={onModelChange}
            disabled={isLoading || isStreaming}
          />
          
          <div className="chat-options">
            <label className="web-search-toggle">
              <input
                type="checkbox"
                checked={enableWebSearch}
                onChange={(e) => setEnableWebSearch(e.target.checked)}
                disabled={isLoading || isStreaming}
              />
              🔍 Web Search
            </label>
          </div>
        </div>

        <div className="chat-messages">
          {activeSession.messages.length === 0 && !streamingContent && (
            <div className="empty-state">
              <h3>Start a conversation</h3>
              <p>Send a message to begin chatting with Venice.ai</p>
            </div>
          )}

          {activeSession.messages.map((msg, index) => (
            <div key={index} className={`message ${msg.role}`}>
              <div className="message-header">
                {msg.role === 'user' ? '👤 You' : '🤖 Assistant'}
              </div>
              <div className="message-content">
                {msg.content}
              </div>
            </div>
          ))}

          {isStreaming && streamingContent && (
            <div className="message assistant streaming">
              <div className="message-header">🤖 Assistant</div>
              <div className="message-content">
                {streamingContent}
                <span className="cursor">▊</span>
              </div>
            </div>
          )}

          {isLoading && !isStreaming && (
            <div className="loading-indicator">
              <span className="spinner">◐</span> Thinking...
            </div>
          )}

          <div ref={messagesEndRef} />
        </div>

        {webSearchResults && webSearchResults.length > 0 && (
          <div className="web-search-results">
            <h4>🔍 Web Search Results</h4>
            {webSearchResults.map((result, idx) => (
              <div key={idx} className="search-result">
                <a href={result.url} target="_blank" rel="noopener noreferrer">
                  {result.title}
                </a>
                <p>{result.snippet}</p>
              </div>
            ))}
          </div>
        )}

        <div className="chat-input-area">
          <textarea
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder="Type your message... (Shift+Enter for new line)"
            disabled={isLoading || isStreaming}
            rows={3}
          />
          <button
            onClick={handleSend}
            disabled={!input.trim() || isLoading || isStreaming}
            className="send-button"
          >
            {isStreaming ? 'Stop' : 'Send'}
          </button>
        </div>
      </div>
    </div>
  );
};

export default ChatInterface;
