'use client';

import React, { useState } from 'react';
import ReactMarkdown from 'react-markdown';

interface Source {
  source: string;
  score: number;
  content?: string;
}

interface MessageProps {
  message: {
    id: string;
    role: 'user' | 'assistant';
    content: string;
    sources?: Source[];
    isError?: boolean;
  };
}

export default function Message({ message }: MessageProps) {
  const [showSources, setShowSources] = useState(false);
  const isUser = message.role === 'user';

  return (
    <div
      className={`flex ${isUser ? 'justify-end' : 'justify-start'} animate-fade-in`}
    >
      <div
        className={`max-w-[85%] ${
          isUser
            ? 'bg-primary-600 text-white rounded-2xl rounded-br-sm'
            : message.isError
            ? 'bg-red-50 text-red-900 border border-red-200 rounded-2xl rounded-bl-sm'
            : 'bg-white border border-gray-200 text-gray-900 rounded-2xl rounded-bl-sm shadow-sm'
        } px-4 py-3`}
      >
        {/* Avatar and name for assistant */}
        {!isUser && (
          <div className="flex items-center gap-2 mb-2">
            <div className="w-6 h-6 bg-gradient-to-br from-primary-500 to-secondary-500 rounded-full flex items-center justify-center">
              <svg className="w-4 h-4 text-white" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M13 10V3L4 14h7v7l9-11h-7z" />
              </svg>
            </div>
            <span className="text-xs font-medium text-gray-500">AI Assistant</span>
          </div>
        )}

        {/* Message content */}
        <div className={`prose prose-sm ${isUser ? 'prose-invert' : ''} max-w-none`}>
          <ReactMarkdown>
            {message.content}
          </ReactMarkdown>
        </div>

        {/* Sources toggle button */}
        {!isUser && message.sources && message.sources.length > 0 && (
          <div className="mt-3 pt-2 border-t border-gray-200">
            <button
              onClick={() => setShowSources(!showSources)}
              className="flex items-center gap-1 text-xs text-gray-500 hover:text-gray-700 transition-colors"
            >
              <svg
                className={`w-4 h-4 transition-transform ${showSources ? 'rotate-180' : ''}`}
                fill="none"
                stroke="currentColor"
                viewBox="0 0 24 24"
              >
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 9l-7 7-7-7" />
              </svg>
              Sources ({message.sources.length})
            </button>

            {/* Sources panel */}
            {showSources && (
              <div className="mt-2 space-y-2 animate-slide-up">
                {message.sources.map((source, index) => (
                  <div
                    key={index}
                    className="text-xs bg-gray-50 rounded p-2 border border-gray-100"
                  >
                    <div className="flex items-center justify-between mb-1">
                      <span className="font-medium text-gray-700 truncate max-w-[200px]">
                        {source.source}
                      </span>
                      <span className="text-gray-400">
                        Score: {source.score}
                      </span>
                    </div>
                    {source.content && (
                      <p className="text-gray-600 line-clamp-2">{source.content}</p>
                    )}
                  </div>
                ))}
              </div>
            )}
          </div>
        )}

        {/* Timestamp */}
        <div className={`text-xs mt-2 ${isUser ? 'text-primary-100' : 'text-gray-400'}`}>
          {new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
        </div>
      </div>
    </div>
  );
}
