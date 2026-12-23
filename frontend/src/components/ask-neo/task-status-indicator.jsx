import { Sparkles } from "lucide-react";

const TaskStatusIndicator = ({ taskStatus }) => {
	return (
		<div className="flex justify-start">
			<div className="bg-[#5b9fe3]/30 rounded-lg p-4 flex flex-col gap-2 w-full max-w-md">
				<div className="flex items-center gap-2">
					<div className="w-8 h-8 rounded-lg flex items-center justify-center flex-shrink-0 bg-gradient-to-br from-[#5b9fe3] to-[#6abb49]">
						<Sparkles className="w-4 h-4 text-white" />
					</div>
					<strong>Neo</strong>
				</div>
				{taskStatus?.current_step?.length > 0 
					? (
						<div className="flex flex-col gap-2">
							{/* Steps list with connecting lines */}
							<div className="relative flex flex-col">

								{/* Vertical timeline spine */}
								<div className="absolute left-1.5 top-3 bottom-3 w-[4px] bg-[#1F8DED] z-0" />

								{taskStatus.current_step.map((step, idx) => {
									const isLast = idx === taskStatus.current_step.length - 1;
									const isCompleted = step === "Completed";
									const showSpinner = isLast && !isCompleted;
									return (
										<div key={idx} className="flex items-center gap-4 h-6 relative">
											<div className="relative z-10 flex items-center justify-center w-4 h-4">
											{showSpinner 
												? (
												<div className="w-4 h-4 rounded-full border-2 border-[#03FC3C]/25 border-t-[#03FC3C] animate-spin bg-[#15BFAB]" />
												) : <div className="w-3 h-3 rounded-full bg-[#15BFAB] border-2 border-[#1F09E3]/30" />
											}
											</div>
											<p className={`text-sm ${isLast ? "text-gray-200" : "text-gray-400"}`}>
											{step}
											</p>
										</div>
									);
								})}
							</div>
							{/* Progress bar with shimmer */}
							{taskStatus.progress > 0 && (
								<div className="w-full bg-white/10 rounded-full h-1.5 overflow-hidden">
									<div
										className="relative bg-gradient-to-r from-[#5b9fe3] to-[#6abb49] h-1.5 rounded-full transition-all duration-500 overflow-hidden"
										style={{ width: `${taskStatus.progress}%` }}
									>
										<div
											className="progress-shimmer absolute inset-0"
											style={{ background: 'linear-gradient(90deg, transparent, rgba(255,255,255,0.35), transparent)' }}
										/>
									</div>
								</div>
							)}
						</div>
					) : (
						/* Fallback bouncing dots while waiting for first step */
						<div className="flex space-x-2 m-3">
							<div className="w-2 h-2 bg-gray-400 rounded-full animate-bounce"></div>
							<div className="w-2 h-2 bg-gray-400 rounded-full animate-bounce" style={{ animationDelay: '0.1s' }}></div>
							<div className="w-2 h-2 bg-gray-400 rounded-full animate-bounce" style={{ animationDelay: '0.2s' }}></div>
						</div>
					)
				}
			</div>
		</div>
	);
};

export default TaskStatusIndicator;
