'use client';

import { useState, useRef, useEffect } from 'react';
import { X, Send, Loader2 } from 'lucide-react';
import { dashboardAPI } from '@/lib/api/dashboards';

const EXAMPLES = [
  'Change the title of the first chart to "Revenue Overview"',
  'Add a bar chart showing total sales by region from the invoices table',
  'Remove the last chart',
  'Make all charts use a pie layout',
];

export default function ChatEditPanel({ dashboardId, isOpen, onClose, onDashboardUpdated }) {
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const messagesEndRef = useRef(null);
  const textareaRef = useRef(null);

  // Auto-scroll to bottom when messages change
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages]);

  // Focus textarea when panel opens
  useEffect(() => {
    if (isOpen) {
      setTimeout(() => textareaRef.current?.focus(), 200);
    }
  }, [isOpen]);

  const [loadingStep, setLoadingStep] = useState('Processing your request...');

  const handleSend = async () => {
    const trimmed = input.trim();
    if (!trimmed || loading) return;

    const userMessage = { role: 'user', content: trimmed };
    setMessages(prev => [...prev, userMessage]);
    setInput('');
    setLoading(true);
    setLoadingStep('Processing your request...');

    try {
      // Dispatch background task — returns immediately with task ID
      const task = await dashboardAPI.chatEditDashboard(Number(dashboardId), trimmed);
      const taskId = task.id;

      // Poll for completion
      const MAX_ATTEMPTS = 60;
      const POLL_INTERVAL = 3000;

      for (let attempt = 0; attempt < MAX_ATTEMPTS; attempt++) {
        await new Promise(resolve => setTimeout(resolve, POLL_INTERVAL));

        const status = await dashboardAPI.getDashboardTaskStatus(taskId);

        if (status.current_step) {
          setLoadingStep(status.current_step);
        }

        if (status.status === 'SUCCESS') {
          const result = status.result || {};
          const assistantContent = result.summary || 'Done.';
          const hasErrors = result.errors && result.errors.length > 0;

          setMessages(prev => [
            ...prev,
            {
              role: 'assistant',
              content: assistantContent,
              errors: hasErrors ? result.errors : null,
              operationsExecuted: result.operations_executed,
            },
          ]);

          if (result.operations_executed > 0 && onDashboardUpdated) {
            onDashboardUpdated();
          }
          setLoading(false);
          return;
        }

        if (status.status === 'FAILURE') {
          throw new Error(status.error_message || 'Chat edit failed.');
        }
      }

      // Timed out
      throw new Error('Request timed out. Please try again.');
    } catch (error) {
      setMessages(prev => [
        ...prev,
        {
          role: 'assistant',
          content: error.message || 'Something went wrong. Please try again.',
          isError: true,
        },
      ]);
      setLoading(false);
    }
  };

  const handleKeyDown = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  };

  if (!isOpen) return null;

  return (
    <div className="fixed top-16 right-0 bottom-4 w-[420px] bg-white shadow-2xl border-l border-gray-200 z-50 flex flex-col rounded-bl-2xl">
      {/* Header */}
      <div
        className="flex items-center justify-between px-5 py-4 border-b border-gray-200"
        style={{ background: 'linear-gradient(135deg, #5b9fe3 0%, #6abb49 100%)' }}
      >
        <h3 className="text-white font-bold text-lg">AI Chat Edit</h3>
        <button
          onClick={onClose}
          className="text-white/80 hover:text-white transition-colors p-1 rounded-lg hover:bg-white/20"
        >
          <X className="w-5 h-5" />
        </button>
      </div>

      {/* Messages area */}
      <div className="flex-1 overflow-y-auto px-4 py-4 space-y-3">
        {messages.length === 0 && (
          <div className="text-center py-8 space-y-4">
            <p className="text-gray-500 text-sm">
              Describe what you want to change on this dashboard. You can edit, add, or remove charts.
            </p>
            <div className="space-y-2">
              <p className="text-xs font-semibold text-gray-400 uppercase tracking-wide">
                Examples
              </p>
              {EXAMPLES.map((ex, i) => (
                <button
                  key={i}
                  onClick={() => setInput(ex)}
                  className="block w-full text-left text-sm text-[#5b9fe3] hover:text-[#3a7fc4] bg-[#e0eefb]/50 hover:bg-[#e0eefb] rounded-lg px-3 py-2 transition-colors"
                >
                  {ex}
                </button>
              ))}
            </div>
          </div>
        )}

        {messages.map((msg, i) => (
          <div
            key={i}
            className={`flex ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}
          >
            <div
              className={`max-w-[85%] rounded-2xl px-4 py-2.5 text-sm leading-relaxed ${
                msg.role === 'user'
                  ? 'bg-[#5b9fe3] text-white rounded-br-md'
                  : msg.isError
                    ? 'bg-red-50 text-red-700 border border-red-200 rounded-bl-md'
                    : 'bg-gray-100 text-gray-800 rounded-bl-md'
              }`}
            >
              <p className="whitespace-pre-wrap">{msg.content}</p>
              {msg.errors && msg.errors.length > 0 && (
                <div className="mt-2 pt-2 border-t border-red-200">
                  <p className="text-xs font-semibold text-red-600 mb-1">Errors:</p>
                  {msg.errors.map((err, j) => (
                    <p key={j} className="text-xs text-red-500">{err}</p>
                  ))}
                </div>
              )}
              {msg.operationsExecuted !== undefined && msg.operationsExecuted > 0 && (
                <p className="text-xs mt-1 opacity-70">
                  {msg.operationsExecuted} operation{msg.operationsExecuted !== 1 ? 's' : ''} applied
                </p>
              )}
            </div>
          </div>
        ))}

        {loading && (
          <div className="flex justify-start">
            <div className="bg-gray-100 rounded-2xl rounded-bl-md px-4 py-3 flex items-center gap-2">
              <Loader2 className="w-4 h-4 text-[#5b9fe3] animate-spin" />
              <span className="text-sm text-gray-500">{loadingStep}</span>
            </div>
          </div>
        )}

        <div ref={messagesEndRef} />
      </div>

      {/* Input area */}
      <div className="border-t border-gray-200 px-4 py-3">
        <div className="flex items-end gap-2">
          <textarea
            ref={textareaRef}
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder="Describe your changes..."
            disabled={loading}
            rows={2}
            className="flex-1 resize-none border border-gray-300 rounded-xl px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-[#5b9fe3] focus:border-transparent disabled:opacity-50 disabled:bg-gray-50"
          />
          <button
            onClick={handleSend}
            disabled={!input.trim() || loading}
            className="flex-shrink-0 w-10 h-10 rounded-xl bg-gradient-to-r from-[#5b9fe3] to-[#6abb49] text-white flex items-center justify-center hover:from-[#4a8ed2] hover:to-[#5aa939] disabled:opacity-40 disabled:cursor-not-allowed transition-all"
          >
            <Send className="w-4 h-4" />
          </button>
        </div>
      </div>
    </div>
  );
}
