'use client'

import { useState, useEffect } from 'react'
import {
	History, PanelRightClose, MessageSquare, Loader2, RotateCcw,
	Archive, ArchiveRestore, Trash2, CheckSquare, Square, Pencil,
} from 'lucide-react'
import { Button } from '@/components/ui/home-button'
import { nlpAPI } from '@/lib/api/nlp-interface'
import { formatDistanceToNow } from 'date-fns'

const ChatHistoryPanel = ({ isOpen, onToggle, onSelectSession, activeSessionId, refreshKey, onNewChat, onTitleChange }) => {
	const [sessions, setSessions] = useState([])
	const [loading, setLoading] = useState(false)
	const [pagination, setPagination] = useState({ skip: 0, limit: 10, total: 0, has_more: false })
	const [loadingMore, setLoadingMore] = useState(false)
	const [showArchived, setShowArchived] = useState(false)
	const [bulkMode, setBulkMode] = useState(false)
	const [selectedIds, setSelectedIds] = useState(new Set())
	const [processingIds, setProcessingIds] = useState(new Set())
	const [editingId, setEditingId] = useState(null)
	const [editTitle, setEditTitle] = useState('')

	const setProcessing = (id, on) =>
		setProcessingIds(prev => {
			const s = new Set(prev)
			on ? s.add(id) : s.delete(id)
			return s
		})

	const fetchSessions = async (skip = 0, append = false) => {
		if (append) {
			setLoadingMore(true)
		} else {
			setLoading(true)
		}
		try {
			const data = await nlpAPI.getChatSessions(skip, pagination.limit, !showArchived)
			const filtered = showArchived
				? data.sessions.filter(s => !s.is_active)
				: data.sessions
			if (append) {
				setSessions(prev => [...prev, ...filtered])
			} else {
				setSessions(filtered)
			}
			setPagination(data.pagination)
		} catch (error) {
			console.error('Failed to fetch chat sessions:', error)
		} finally {
			setLoading(false)
			setLoadingMore(false)
		}
	}

	useEffect(() => {
		setSelectedIds(new Set())
		setBulkMode(false)
		fetchSessions(0, false)
	}, [refreshKey, showArchived])

	const handleLoadMore = () => {
		const nextSkip = pagination.skip + pagination.limit
		fetchSessions(nextSkip, true)
	}

	// ── Single actions ──────────────────────────────────────────────
	const handleArchive = async (e, sessionId) => {
		e.stopPropagation()
		setProcessing(sessionId, true)
		try {
			await nlpAPI.updateSessionStatus(sessionId, false)
			setSessions(prev => prev.filter(s => s.session_id !== sessionId))
			if (activeSessionId === sessionId) onNewChat()
		} catch (err) { console.error(err) }
		finally { setProcessing(sessionId, false) }
	}

	const handleRestore = async (e, sessionId) => {
		e.stopPropagation()
		setProcessing(sessionId, true)
		try {
			await nlpAPI.updateSessionStatus(sessionId, true)
			setSessions(prev => prev.filter(s => s.session_id !== sessionId))
		} catch (err) { console.error(err) }
		finally { setProcessing(sessionId, false) }
	}

	const handlePermanentDelete = async (e, sessionId) => {
		e.stopPropagation()
		setProcessing(sessionId, true)
		try {
			await nlpAPI.permanentDeleteSession(sessionId)
			setSessions(prev => prev.filter(s => s.session_id !== sessionId))
			if (activeSessionId === sessionId) onNewChat()
		} catch (err) { console.error(err) }
		finally { setProcessing(sessionId, false) }
	}

	// ── Bulk actions ────────────────────────────────────────────────
	const toggleSelect = (id) =>
		setSelectedIds(prev => {
			const s = new Set(prev)
			s.has(id) ? s.delete(id) : s.add(id)
			return s
		})

	const handleSelectAll = () => setSelectedIds(new Set(sessions.map(s => s.session_id)))
	const handleClearSelection = () => setSelectedIds(new Set())

	const handleBulkArchive = async () => {
		const ids = [...selectedIds]
		try {
			await nlpAPI.bulkUpdateSessionStatus(ids, false)
			setSessions(prev => prev.filter(s => !selectedIds.has(s.session_id)))
			if (selectedIds.has(activeSessionId)) onNewChat()
			setSelectedIds(new Set())
		} catch (err) { console.error(err) }
	}

	const handleBulkRestore = async () => {
		const ids = [...selectedIds]
		try {
			await nlpAPI.bulkUpdateSessionStatus(ids, true)
			setSessions(prev => prev.filter(s => !selectedIds.has(s.session_id)))
			setSelectedIds(new Set())
		} catch (err) { console.error(err) }
	}

	const handleBulkDelete = async () => {
		const ids = [...selectedIds]
		try {
			await nlpAPI.bulkPermanentDeleteSessions(ids)
			setSessions(prev => prev.filter(s => !selectedIds.has(s.session_id)))
			if (selectedIds.has(activeSessionId)) onNewChat()
			setSelectedIds(new Set())
		} catch (err) { console.error(err) }
	}

	// ── Rename ──────────────────────────────────────────────────────
	const startEdit = (e, session) => {
		e.stopPropagation()
		setEditingId(session.session_id)
		setEditTitle(session.session_title || '')
	}

	const handleSaveTitle = async (sessionId) => {
		const originalTitle = sessions.find(s => s.session_id === sessionId)?.session_title
		const trimmed = editTitle.trim()
		setEditingId(null)
		if (!trimmed || trimmed === originalTitle) return
		try {
			await nlpAPI.updateSessionTitle(sessionId, trimmed)
			setSessions(prev => prev.map(s =>
				s.session_id === sessionId ? { ...s, session_title: trimmed } : s
			))
			onTitleChange?.(sessionId, trimmed)
		} catch (err) {
			console.error('Failed to update session title:', err)
		}
	}

	// ── Helpers ─────────────────────────────────────────────────────
	const formatDate = (dateStr) => {
		if (!dateStr) return 'Unknown'
		try {
			// Append Z if no timezone info present so the string is parsed as UTC
			const utcStr = /Z|[+-]\d{2}:\d{2}$/.test(dateStr) ? dateStr : dateStr + 'Z'
			return formatDistanceToNow(new Date(utcStr), { addSuffix: true })
		} catch {
			return 'Unknown'
		}
	}

	const selectedCount = selectedIds.size

	return (
		<div
			className={`h-full flex-shrink-0 overflow-hidden transition-all duration-300 ease-in-out ${
				isOpen ? 'w-[260px]' : 'w-0'
			}`}
		>
			<div className={`w-[260px] min-w-[260px] h-full flex flex-col border-l border-white/10 text-white transition-colors duration-300 ${showArchived ? 'bg-[rgba(0,0,0,0.6)]' : 'bg-[rgba(0,0,0,0.3)]'}`}>

				{/* Header */}
				<div className="flex items-center justify-between px-4 py-3 border-b border-white/10 flex-shrink-0">
					<h3 className="text-white text-sm font-semibold flex items-center gap-2">
						<History className="w-4 h-4" />
						Chat History
					</h3>
					<Button
						className="bg-gradient-to-r from-[#5b9fe3] to-[#6abb49] text-white hover:from-[#4a8ed2] hover:to-[#5aa939] h-8 px-2"
						onClick={onToggle}
						size="sm"
					>
						<PanelRightClose className="w-4 h-4" />
					</Button>
				</div>

				{/* New Chat */}
				<div className="px-3 py-3 border-b border-white/10 flex-shrink-0">
					<Button
						className="w-full bg-gradient-to-r from-[#5b9fe3] to-[#6abb49] text-white hover:from-[#4a8ed2] hover:to-[#5aa939]"
						onClick={onNewChat}
					>
						<RotateCcw className="w-4 h-4 mr-1" />
						<span className="text-gray-100 font-semibold">New Chat</span>
					</Button>
				</div>

				{/* Toolbar row: archive toggle + bulk select */}
				<div className="px-3 py-2 border-b border-white/10 flex-shrink-0 flex items-center gap-2">
					<button
						onClick={() => {
							setBulkMode(prev => !prev)
							setSelectedIds(new Set())
						}}
						title={bulkMode ? 'Exit bulk select' : 'Bulk select'}
						className={`p-1.5 rounded-md transition-colors flex-shrink-0 ${
							bulkMode
								? 'bg-[#5b9fe3]/30 text-[#5b9fe3]'
								: 'text-gray-400 hover:text-white hover:bg-white/10'
						}`}
					>
						{bulkMode ? <CheckSquare className="w-4 h-4" /> : <Square className="w-4 h-4" />}
					</button>
					<button
						onClick={() => setShowArchived(prev => !prev)}
						className={`flex-1 text-xs py-1.5 px-2 rounded-md transition-colors flex items-center justify-center gap-1.5 ${
							showArchived
								? 'bg-white/20 text-white'
								: 'text-gray-400 hover:text-white hover:bg-white/10'
						}`}
					>
						<Archive className="w-3 h-3" />
						{showArchived ? 'Viewing Archived' : 'Show Archived'}
					</button>
				</div>

				{/* Bulk action bar */}
				{bulkMode && sessions.length > 0 && (
					<div className="px-3 py-2 border-b border-white/10 flex-shrink-0 flex items-center gap-1.5">
						<button
							onClick={handleSelectAll}
							className="text-xs text-gray-400 hover:text-white transition-colors"
						>
							All
						</button>
						<span className="text-white/20">|</span>
						<button
							onClick={handleClearSelection}
							className="text-xs text-gray-400 hover:text-white transition-colors"
						>
							Clear
						</button>
						<span className="text-xs text-gray-400 ml-1 flex-1">
							{selectedCount > 0 ? `${selectedCount} selected` : ''}
						</span>

						{selectedCount > 0 && (
							<div className="flex items-center gap-1">
								{showArchived ? (
									<>
										<button
											onClick={handleBulkRestore}
											title="Restore selected"
											className="p-1.5 rounded text-gray-400 hover:text-[#6abb49] hover:bg-white/10 transition-colors"
										>
											<ArchiveRestore className="w-3.5 h-3.5" />
										</button>
										<button
											onClick={handleBulkDelete}
											title="Permanently delete selected"
											className="p-1.5 rounded text-gray-400 hover:text-red-400 hover:bg-white/10 transition-colors"
										>
											<Trash2 className="w-3.5 h-3.5" />
										</button>
									</>
								) : (
									<>
										<button
											onClick={handleBulkArchive}
											title="Archive selected"
											className="p-1.5 rounded text-gray-400 hover:text-[#5b9fe3] hover:bg-white/10 transition-colors"
										>
											<Archive className="w-3.5 h-3.5" />
										</button>
										<button
											onClick={handleBulkDelete}
											title="Permanently delete selected"
											className="p-1.5 rounded text-gray-400 hover:text-red-400 hover:bg-white/10 transition-colors"
										>
											<Trash2 className="w-3.5 h-3.5" />
										</button>
									</>
								)}
							</div>
						)}
					</div>
				)}

				{/* Session List */}
				<div className="flex-1 overflow-y-auto p-2 space-y-1 myScroll">
					{loading ? (
						<div className="flex items-center justify-center py-6">
							<Loader2 className="w-5 h-5 text-[#5b9fe3] animate-spin" />
						</div>
					) : sessions.length === 0 ? (
						<p className="text-gray-400 text-xs text-center py-4">
							{showArchived ? 'No archived chats' : 'No previous chats'}
						</p>
					) : (
						<>
							{sessions.map((session) => {
								const isSelected = selectedIds.has(session.session_id)
								const isProcessing = processingIds.has(session.session_id)

								return (
									<div
										key={session.session_id}
										className={`relative group flex items-center rounded-lg transition-colors ${
											isSelected ? 'bg-[#5b9fe3]/20' : ''
										}`}
									>
										{/* Checkbox (bulk mode) */}
										{bulkMode && (
											<button
												onClick={() => toggleSelect(session.session_id)}
												className="flex-shrink-0 pl-2 pr-1 py-2.5 text-gray-400 hover:text-white transition-colors"
											>
												{isSelected
													? <CheckSquare className="w-3.5 h-3.5 text-[#5b9fe3]" />
													: <Square className="w-3.5 h-3.5" />
												}
											</button>
										)}

										{/* Session content — inline input when renaming, button otherwise */}
										{editingId === session.session_id ? (
											<div className="flex-1 min-w-0 px-2 py-1.5">
												<input
													autoFocus
													value={editTitle}
													onChange={e => setEditTitle(e.target.value)}
													onKeyDown={e => {
														if (e.key === 'Enter') { e.preventDefault(); handleSaveTitle(session.session_id) }
														if (e.key === 'Escape') setEditingId(null)
													}}
													onBlur={() => handleSaveTitle(session.session_id)}
													onClick={e => e.stopPropagation()}
													className="w-full bg-white/10 text-white text-sm rounded px-2 py-1 outline-none border border-[#5b9fe3]/50 focus:border-[#5b9fe3]"
												/>
											</div>
										) : (
											<button
												onClick={() => {
													if (bulkMode) {
														toggleSelect(session.session_id)
													} else {
														onSelectSession(session)
													}
												}}
												className={`flex-1 min-w-0 text-left px-3 py-2.5 rounded-lg transition-colors text-sm ${
													bulkMode ? 'pl-1' : ''
												} ${
													!bulkMode && activeSessionId === session.session_id
														? 'bg-[#5b9fe3]/30 border border-[#5b9fe3]/50'
														: !isSelected ? 'hover:bg-white/10' : ''
												} ${
													showArchived ? 'pr-20' : 'pr-14'
												}`}
											>
												<div className="flex items-center justify-between">
													<span className="text-white font-medium truncate">
														{session.session_title || 'Untitled Chat'}
													</span>
												</div>
												<div className="text-gray-400 text-xs mt-0.5 flex items-center gap-1">
													{formatDate(session.last_message_at || session.updated_at)}
													<span className="flex items-center gap-0.5 ml-1">
														· <MessageSquare className="w-3 h-3 ml-0.5" /> {session.message_count}
													</span>
												</div>
											</button>
										)}

										{/* Action buttons — hidden while renaming */}
										{editingId !== session.session_id && (
											isProcessing ? (
												<div className="absolute right-2 top-1/2 -translate-y-1/2">
													<Loader2 className="w-3 h-3 animate-spin text-gray-400" />
												</div>
											) : showArchived ? (
												/* Archived: pencil on hover + restore + delete always visible */
												<div className="absolute right-1 top-1/2 -translate-y-1/2 flex items-center gap-0.5">
													<button
														onClick={(e) => startEdit(e, session)}
														title="Rename chat"
														className="p-1.5 rounded text-gray-400 hover:text-white hover:bg-white/10 transition-colors opacity-0 group-hover:opacity-100"
													>
														<Pencil className="w-3 h-3" />
													</button>
													<button
														onClick={(e) => handleRestore(e, session.session_id)}
														title="Restore chat"
														className="p-1.5 rounded text-gray-400 hover:text-[#6abb49] hover:bg-white/10 transition-colors"
													>
														<ArchiveRestore className="w-3 h-3" />
													</button>
													<button
														onClick={(e) => handlePermanentDelete(e, session.session_id)}
														title="Delete permanently"
														className="p-1.5 rounded text-gray-400 hover:text-red-400 hover:bg-white/10 transition-colors"
													>
														<Trash2 className="w-3 h-3" />
													</button>
												</div>
											) : (
												/* Active: pencil + archive on hover */
												<div className="absolute right-1 top-1/2 -translate-y-1/2 flex items-center gap-0.5 opacity-0 group-hover:opacity-100 transition-opacity">
													<button
														onClick={(e) => startEdit(e, session)}
														title="Rename chat"
														className="p-1.5 rounded text-gray-400 hover:text-white hover:bg-white/10 transition-colors"
													>
														<Pencil className="w-3 h-3" />
													</button>
													<button
														onClick={(e) => handleArchive(e, session.session_id)}
														title="Archive chat"
														className="p-1.5 rounded text-gray-400 hover:text-[#5b9fe3] hover:bg-white/10 transition-colors"
													>
														<Archive className="w-3 h-3" />
													</button>
												</div>
											)
										)}
									</div>
								)
							})}

							{pagination.has_more && (
								<button
									onClick={handleLoadMore}
									disabled={loadingMore}
									className="w-full text-center py-2 text-xs text-[#5b9fe3] hover:text-[#6abb49] transition-colors disabled:opacity-50"
								>
									{loadingMore ? (
										<Loader2 className="w-3 h-3 animate-spin mx-auto" />
									) : (
										'Load more'
									)}
								</button>
							)}
						</>
					)}
				</div>
			</div>
		</div>
	)
}

export default ChatHistoryPanel
