'use client';

import React from 'react';

export default function LoadingIndicator() {
  return (
    <div className="flex justify-start animate-fade-in">
      <div className="bg-white border border-gray-200 rounded-2xl rounded-bl-sm shadow-sm px-4 py-3">
        <div className="flex items-center gap-3">
          {/* Avatar */}
          <div className="w-6 h-6 bg-gradient-to-br from-primary-500 to-secondary-500 rounded-full flex items-center justify-center">
            <svg className="w-4 h-4 text-white" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M13 10V3L4 14h7v7l9-11h-7z" />
            </svg>
          </div>

          {/* Loading dots */}
          <div className="flex items-center gap-1">
            <span className="w-2 h-2 bg-gray-400 rounded-full loading-dot" />
            <span className="w-2 h-2 bg-gray-400 rounded-full loading-dot" />
            <span className="w-2 h-2 bg-gray-400 rounded-full loading-dot" />
          </div>

          <span className="text-sm text-gray-500">AI is thinking...</span>
        </div>
      </div>
    </div>
  );
}
