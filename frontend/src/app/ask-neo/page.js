'use client'

import { useState, useEffect, useRef, useCallback } from 'react';
import { useAuth } from '@/contexts/auth-context'
import {
	Sparkles, Paperclip, Loader2, Send, RotateCcw, History, ChevronLeft, Pencil
} from 'lucide-react';
import { Tooltip, TooltipContent, TooltipProvider, TooltipTrigger } from '@/components/ui/tooltip';
import { Button } from '@/components/ui/home-button';
import Messages from '@/components/ask-neo/messages';
import ChatHistoryPanel from '@/components/ask-neo/chat-history-panel';
import { nlpAPI } from '@/lib/api/nlp-interface';
import { coreDataAPI } from '@/lib/api/core-data';

const AskNeo = () => {

	const [messages, setMessages] = useState([]);
	const [loading, setLoading] = useState(false);
	const [conversationId, setConversationId] = useState(null);
	const [input, setInput] = useState('');
	const [chatLoading, setChatLoading] = useState(false);
	const [taskStatus, setTaskStatus] = useState(null);
	const [uploading, setUploading] = useState(false);
	const [historyOpen, setHistoryOpen] = useState(true);
	const [sessionLoading, setSessionLoading] = useState(false);
	const [historyRefreshKey, setHistoryRefreshKey] = useState(0);
	const [sessionTitle, setSessionTitle] = useState(null);
	const [isEditingTitle, setIsEditingTitle] = useState(false);
	const [editTitleValue, setEditTitleValue] = useState('');
	const hasAutoCollapsed = useRef(false);
	const eventSourceRef = useRef(null);
	const { user } = useAuth();
	const suggestions = [
		'Give me a breakdown of payables for Q1 2025',
		'What is the total AR Balance?',
		'What is DPO of Q1 2025?',
		'Show me a breakdown of payables based on suppliers',
	];

	const startNewChat = useCallback(() => {
		if (eventSourceRef.current) {
			eventSourceRef.current.close()
			eventSourceRef.current = null
		}
		setMessages([])
		setInput('')
		setConversationId(undefined)
		setChatLoading(false)
		setTaskStatus(null)
		setSessionTitle(null)
		setIsEditingTitle(false)
		hasAutoCollapsed.current = false
		setHistoryRefreshKey(prev => prev + 1)
	}, [])

	useEffect(() => {
		if (input.length > 0 && historyOpen && !hasAutoCollapsed.current) {
			setHistoryOpen(false)
			hasAutoCollapsed.current = true
		}
	}, [input])

	useEffect(() => {
		return () => {
			if (eventSourceRef.current) {
				eventSourceRef.current.close()
			}
		}
	}, [])

	const pollTaskStatus = useCallback(async (taskId, sessionId) => {
		if (eventSourceRef.current) {
			eventSourceRef.current.close()
			eventSourceRef.current = null
		}

		const showError = (message) => {
			const errorMessage = {
				id: (Date.now() + 1).toString(),
				type: 'assistant',
				content: message || 'Sorry, I encountered an error processing your request. Please try again.',
				timestamp: new Date()
			}
			setMessages(prev => [...prev, errorMessage])
			setChatLoading(false)
			setTaskStatus(null)
		}

		let streamToken
		try {
			const res = await nlpAPI.getStreamToken()
			streamToken = res.stream_token
		} catch (err) {
			console.error('Failed to obtain stream token:', err)
			showError('Sorry, I encountered an error processing your request. Please try again.')
			return
		}

		const baseURL = process.env.NEXT_PUBLIC_API_URL
		const url = `${baseURL}/nlp/task-stream/${encodeURIComponent(taskId)}?token=${encodeURIComponent(streamToken)}`
		const eventSource = new EventSource(url)
		eventSourceRef.current = eventSource

		eventSource.addEventListener('status', (event) => {
			try {
				const status = JSON.parse(event.data)

				setTaskStatus({ progress: status.progress, current_step: status.current_step })

				if (status.status === 'COMPLETED' && status.message) {
					eventSource.close()
					eventSourceRef.current = null
					const msg = status.message
					const assistantMessage = {
						id: (Date.now() + 1).toString(),
						type: 'assistant',
						content: msg.content,
						timestamp: new Date(msg.timestamp),
						data: msg.metadata,
						chart: msg.metadata?.chart_config || null,
						suggestedActions: msg.suggested_actions || null
					}
					setMessages(prev => [...prev, assistantMessage])
					const resolvedSessionId = status.session_id || sessionId
					setConversationId(resolvedSessionId)
					setHistoryRefreshKey(prev => prev + 1)
					setChatLoading(false)
					setTaskStatus(null)
					// Fetch the backend-generated session title after first response
					nlpAPI.getChatHistory(resolvedSessionId, 0, 1)
						.then(d => { if (d.session_info?.session_title) setSessionTitle(d.session_info.session_title) })
						.catch(() => {})
				} else if (status.status === 'FAILED') {
					eventSource.close()
					eventSourceRef.current = null
					showError(status.error_message)
				}
			} catch (err) {
				console.error('Failed to process SSE event:', err)
				eventSource.close()
				eventSourceRef.current = null
				showError('Sorry, I encountered an error processing your request. Please try again.')
			}
		})

		eventSource.onerror = () => {
			console.error('SSE connection error')
			eventSource.close()
			eventSourceRef.current = null
			showError('Sorry, I encountered an error processing your request. Please try again.')
		}
	}, [])

	const handleSend = useCallback(async () => {
		if (!input.trim() || chatLoading) return

		const userMessage = {
			id: Date.now().toString(),
			type: 'user',
			content: input,
			timestamp: new Date()
		}

		setMessages(prev => [...prev, userMessage])
		setInput('')
		setChatLoading(true)
		setTaskStatus(null)

		try {
			const query = {
				query: input,
				conversation_id: conversationId
			}

			const taskResponse = await nlpAPI.processQuery(query)
			const { task_id, session_id } = taskResponse

			if (!conversationId) setConversationId(session_id)

			pollTaskStatus(task_id, session_id)
		} catch (error) {
			console.error('Failed to submit query:', error)
			const errorMessage = {
				id: (Date.now() + 1).toString(),
				type: 'assistant',
				content: 'Sorry, I encountered an error processing your request. Please try again.',
				timestamp: new Date()
			}
			setMessages(prev => [...prev, errorMessage])
			setChatLoading(false)
			setTaskStatus(null)
		}
	}, [input, chatLoading, conversationId, pollTaskStatus])

	const handleKeyPress = useCallback((e) => {
		if (e.key === 'Enter' && !e.shiftKey) {
			e.preventDefault()
			handleSend()
		}
	}, [handleSend])

	const handleFileUpload = async (event) => {
		const file = event.target.files?.[0]
		if (!file) return

		setUploading(true)
		try {
			await coreDataAPI.uploadFile(file)
			// await loadData() // Refresh data
		} catch (error) {
			console.error('Upload failed:', error)
			alert('Upload failed. Please try again.')
		} finally {
			setUploading(false)
			if (event.target) {
				event.target.value = ''
			}
		}
	}

	const handleSelectSession = async (session) => {
		if (session.session_id === conversationId) return

		setSessionLoading(true)
		try {
			const data = await nlpAPI.getChatHistory(session.session_id)
			const mappedMessages = data.messages.map((msg) => ({
				id: msg.id.toString(),
				type: msg.role,
				content: msg.content,
				timestamp: new Date(msg.timestamp),
				chart: msg.metadata?.chart_config || null,
				data: msg.role === 'assistant' ? msg.metadata : undefined,
				suggestedActions: msg.role === 'assistant' ? (msg.suggested_actions || null) : null,
			}))
			setMessages(mappedMessages)
			setConversationId(session.session_id)
			setSessionTitle(data.session_info.session_title)
			setIsEditingTitle(false)
			setInput('')
			hasAutoCollapsed.current = false
		} catch (error) {
			console.error('Failed to load chat history:', error)
		} finally {
			setSessionLoading(false)
		}
	}

	// Called by the sidebar when a session is renamed there
	const handleTitleChange = useCallback((sessionId, newTitle) => {
		if (sessionId === conversationId) setSessionTitle(newTitle)
	}, [conversationId])

	const handleTitleSave = async () => {
		setIsEditingTitle(false)
		const trimmed = editTitleValue.trim()
		if (!trimmed || trimmed === sessionTitle) return
		try {
			await nlpAPI.updateSessionTitle(conversationId, trimmed)
			setSessionTitle(trimmed)
			setHistoryRefreshKey(prev => prev + 1)
		} catch (err) {
			console.error('Failed to update session title:', err)
		}
	}

	return (
		<div className="w-full h-screen flex bg-gradient-to-br from-[#063232] via-[#0a4a4a] to-[#2d5a7b]">
			{/* Main Chat Content */}
			<div className="flex-1 flex flex-col p-8 text-white relative overflow-hidden">

				{/* Session title box — top-left, visible only when a session is active */}
				{conversationId && (
					<div className="absolute top-6 left-6 z-10 max-w-[220px]">
						{isEditingTitle ? (
							<input
								autoFocus
								value={editTitleValue}
								onChange={e => setEditTitleValue(e.target.value)}
								onKeyDown={e => {
									if (e.key === 'Enter') { e.preventDefault(); handleTitleSave() }
									if (e.key === 'Escape') setIsEditingTitle(false)
								}}
								onBlur={handleTitleSave}
								className="w-full bg-white/15 text-white text-xs rounded-lg px-2.5 py-1.5 outline-none border border-[#5b9fe3]/60 focus:border-[#5b9fe3] backdrop-blur-sm"
							/>
						) : (
							<button
								onClick={() => { setEditTitleValue(sessionTitle || ''); setIsEditingTitle(true) }}
								title="Rename session"
								className="flex items-center gap-1.5 bg-white/10 hover:bg-white/20 backdrop-blur-sm rounded-lg px-2.5 py-1.5 text-xs text-gray-200 transition-colors group max-w-full"
							>
								<span className="truncate">{sessionTitle || 'Untitled Chat'}</span>
								<Pencil className="w-2.5 h-2.5 flex-shrink-0 opacity-50 group-hover:opacity-100 transition-opacity" />
							</button>
						)}
					</div>
				)}

				{/* Icon and Header */}
				<div className="flex items-center justify-center gap-4 flex-shrink-0">
					<div className="w-16 h-16 bg-gradient-to-br from-[#5b9fe3] to-[#6abb49] rounded-2xl flex items-center justify-center">
						<Sparkles className="w-8 h-8 text-white" />
					</div>
					<div>
						<h2 className="text-white text-2xl font-medium">Ask Neo</h2>
						<p className="text-gray-300 text-[16px] font-medium">Your AI-powered financial assistant</p>
					</div>
				</div>

				{/* Welcome Message or Actual Messages */}
				{sessionLoading ? (
					<div className="flex-1 flex items-center justify-center">
						<Loader2 className="w-8 h-8 text-[#5b9fe3] animate-spin" />
					</div>
				) : messages.length === 0 ? (
					<div className="text-center flex-1 text-white bg-gray-600 bg-opacity-20 rounded-lg p-6 my-24">
						<p className="text-3xl font-bold mb-10">Hello! I'm Neo, your intelligent financial assistant.</p>
						<p className='text-xl'>I can help you analyze data, generate reports, forecast trends, and answer any questions about your financial metrics.</p>
					</div>
				) : (
					<Messages
						messages={messages}
						chatLoading={chatLoading}
						taskStatus={taskStatus}
						user={user?.full_name
							? user.full_name
								.split(' ')
								.map((n) => n[0])
								.join('')
							: 'U'
						}
						onSuggestedAction={(text, type) => {
							if (type === 'query') setInput(text)
							else console.log('[Action]', text)
						}}
					/>
				)}

				{/* Input Section */}
				<div className="w-full bg-white/10 backdrop-blur-sm rounded-xl px-6 pt-6 flex-shrink-0">
					<TooltipProvider>
						<div className="relative">
							<textarea
								placeholder="Ask Neo anything about your financial data"
								className="w-full pl-4 pr-24 py-3 bg-white/90 text-gray-900 rounded-xl focus:outline-none focus:ring-2 focus:ring-[#5b9fe3] resize-vertical scrollbar-hide"
								style={{ maxHeight: '200px', minHeight: "60px" }}
								onInput={(e) => {
									const target = e.target;
									target.style.height = 'auto';
									target.style.height = target.scrollHeight + 'px';
									setInput(target.value);
								}}
								onKeyPress={handleKeyPress}
								disabled={chatLoading}
								value={input}
							/>
							<div className="absolute right-3 top-1/2 -translate-y-1/2 flex items-center gap-2 bg-gray-200 p-2 rounded-lg">
								<Tooltip>
									<TooltipTrigger asChild>
										<div className="relative">
											<input
												type="file"
												id="file-upload-chat"
												className="hidden"
												accept=".csv,.xlsx,.xls"
												onChange={handleFileUpload}
												disabled={uploading}
											/>
											<label
												htmlFor="file-upload-chat"
												className={`p-2 hover:bg-gray-200/50 rounded-lg transition-colors inline-flex items-center justify-center ${uploading ? 'opacity-50 cursor-not-allowed' : 'cursor-pointer'
													}`}
											>
												{uploading ? (
													<Loader2 className="w-4 h-4 text-gray-700 animate-spin" />
												) : (
													<Paperclip className="w-4 h-4 text-gray-700" />
												)}
											</label>
										</div>
									</TooltipTrigger>
									<TooltipContent>
										<p>Upload Files</p>
									</TooltipContent>
								</Tooltip>
								<div className="h-8 w-px bg-gray-300"></div>
								<Tooltip>
									<TooltipTrigger asChild>
										<button
											className="p-2 bg-gradient-to-r from-[#5b9fe3] to-[#6abb49] rounded-lg hover:shadow-lg transition-all"
											onClick={handleSend}
											disabled={chatLoading || !input.trim()}
										>
											<Send className="w-4 h-4 text-white" />
										</button>
									</TooltipTrigger>
									<TooltipContent>
										<p>Send Message</p>
									</TooltipContent>
								</Tooltip>
							</div>
						</div>
					</TooltipProvider>
					{/* Disclaimer */}
					<p className="text-gray-300 text-xs text-center p-1 relative bottom-1">
						Ask Neo can make mistakes. Check important details carefully.
					</p>
				</div>

				{/* Suggestions */}
				{messages.length === 0 && (
					<div className='mt-4'>
						<p className="text-gray-300 mb-3 font-semibold">Try asking:</p>
						<div className="grid grid-cols-2 gap-3">
							{suggestions.map((suggestion, index) => (
								<button
									key={index}
									className="text-left px-4 py-2 bg-white/10 hover:bg-white/20 rounded-lg transition-all text-white text-sm"
									onClick={() => setInput(suggestion)}
								>
									{suggestion}
								</button>
							))}
						</div>
					</div>
				)}
			</div>

			{/* Toggle button when sidebar is closed */}
			{!historyOpen && (
				<div className="flex-shrink-0 flex items-start pt-4 px-1">
					<Button
						className="bg-gradient-to-r from-[#5b9fe3] to-[#6abb49] text-white hover:from-[#4a8ed2] hover:to-[#5aa939] h-9 px-2"
						onClick={() => setHistoryOpen(true)}
						title="Show chat history"
					>
						<History className="w-4 h-4" />
						<ChevronLeft className="w-3 h-3" />
					</Button>
				</div>
			)}

			{/* Chat History Sidebar */}
			<ChatHistoryPanel
				isOpen={historyOpen}
				onToggle={() => setHistoryOpen(prev => !prev)}
				onSelectSession={handleSelectSession}
				activeSessionId={conversationId}
				refreshKey={historyRefreshKey}
				onNewChat={startNewChat}
				onTitleChange={handleTitleChange}
			/>
		</div>
	)
}

export default AskNeo