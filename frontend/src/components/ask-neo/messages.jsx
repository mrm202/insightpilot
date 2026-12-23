import { useRef, useEffect, memo } from "react";
import { Sparkles, Clock, Search, Zap } from "lucide-react";
import ChartDisplay from '@/components/ask-neo/chart-display';
import TaskStatusIndicator from '@/components/ask-neo/task-status-indicator';
import MessageActions from '@/components/ask-neo/message-actions';
// import Markdown from 'react-markdown';
// import remarkGfm from 'remark-gfm';

const Messages = memo(({ messages, chatLoading, taskStatus, user, onSuggestedAction }) => {

    const messagesEndRef = useRef(null);

    useEffect(() => {
        scrollToBottom()
    }, [messages])

    const scrollToBottom = () => {
        messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' })
    }

    return (
        <div className="flex-1 h-full overflow-auto p-6 space-y-4 mt-4 myScroll bg-opacity-20 rounded-lg">
            {messages.map((message) => (
                <div
                    key={message.id}
                    className={`flex ${message.type === 'user' ? 'justify-end' : 'justify-center'}`}
                >
                    <div className={`p-4 rounded-xl ${message.type === 'user'
                        ? 'bg-gradient-to-r from-[#5b9fe3] to-[#4a8ed2] backdrop-blur-sm w-auto max-w-[70%]'
                        : 'w-full'
                        }`}>
                        <div
                            className={`mb-2 flex gap-2 items-center ${message.type === "user" ? "flex-row-reverse justify-start" : "flex-row"}`}
                        >

                            {/* Icon / User Badge */}
                            <div
                                className={`w-8 h-8 rounded-lg flex items-center justify-center flex-shrink-0 ${message.type === "user"
                                    ? "bg-white/30"
                                    : "bg-gradient-to-br from-[#5b9fe3] to-[#6abb49]"
                                    }`}
                            >
                                {message.type === "user" ? (
                                    <span className="text-white text-xs">{user}</span>
                                ) : (
                                    <Sparkles className="w-4 h-4 text-white" />
                                )}
                            </div>

                            {/* Label */}
                            <strong>{message.type === "user" ? "You" : "Neo"}</strong>
                        </div>

                        {/* <p className="whitespace-pre-wrap">{message.content}</p> */}
                        {/* <Markdown remarkPlugins={[remarkGfm]}>{message.content}</Markdown> */}
                        <div
                            className="message-content"
                            dangerouslySetInnerHTML={{ __html: message.content }}
                        />
                        {message.chart && <ChartDisplay chartData={message.chart} />}

                        {/* Suggested actions — only on the last message, hidden while loading */}
                        {!chatLoading &&
                            message.suggestedActions?.length > 0 &&
                            message.id === messages[messages.length - 1].id && (
                                <div className="mt-4 grid grid-cols-2 gap-2 w-[70%]">
                                    {message.suggestedActions.map((action, idx) => (
                                        <button
                                            key={idx}
                                            onClick={() => onSuggestedAction(action.text, action.type)}
                                            className={`flex items-center justify-between gap-2 text-xs px-3 py-1.5 rounded-full border transition-colors ${
                                                action.type === 'query'
                                                    ? 'border-white/20 bg-white/10 hover:bg-white/20 text-gray-200'
                                                    : 'border-orange-400 bg-orange-500/40 hover:bg-orange-500/50 text-orange-50'
                                            }`}
                                        >
                                            <span className="truncate text-left">{action.text}</span>
                                            {action.type === 'query'
                                                ? <Search className="w-3 h-3 flex-shrink-0" />
                                                : <Zap className="w-3 h-3 flex-shrink-0" />
                                            }
                                        </button>
                                    ))}
                                </div>
                            )
                        }

                        {/* Show additional data from assistant responses */}
                        {false && message.type === 'assistant' && message.data && (
                            <div className="mt-3 pt-3 border-t border-gray-200">
                                {message.data.recommendations?.length > 0 && (
                                    <div className="mb-3">
                                        <p className="font-semibold text-sm mb-1">Recommendations:</p>
                                        <ul className="text-sm list-disc list-inside space-y-1">
                                            {message.data.recommendations.map((rec, idx) => (
                                                <li key={idx}>{rec}</li>
                                            ))}
                                        </ul>
                                    </div>
                                )}

                                {message.data.confidence_score && (
                                    <p className="text-xs text-gray-100">
                                        Confidence: {(message.data.confidence_score * 100).toFixed(1)}%
                                    </p>
                                )}
                            </div>
                        )}

                        {/* Timestamp and Action Buttons */}
                        <div className="flex items-center justify-between mt-3 pt-3 border-t border-white/10">
                            <div className="flex items-center gap-2 text-gray-300 text-xs">
                                <Clock className="w-3 h-3" />
                                <span>{message.timestamp.toLocaleTimeString()}</span>
                            </div>

                            {message.type === 'assistant' && (
                                <MessageActions message={message} />
                            )}
                        </div>
                    </div>
                </div>
            ))}
            {chatLoading && <TaskStatusIndicator taskStatus={taskStatus} />}
            <div ref={messagesEndRef} />
        </div>
    )
})

export default Messages
