import React, { useEffect, useState } from 'react';
import { Loader2, CheckCircle2, XCircle, TrendingUp, Database, Brain, Layout } from 'lucide-react';
import { dashboardAPI } from '@/lib/api/dashboards';

interface DashboardCreationProgressProps {
  taskId: string;
  onComplete: (dashboardId: number) => void;
  onError: (error: string) => void;
}

const STEP_ICONS = {
  0: Database,
  1: Database,
  2: Brain,
  3: Layout,
};

const STEP_LABELS = [
  'Analyzing Constraints',
  'Fetching Data',
  'AI Analysis',
  'Finalizing Dashboard',
];

export const DashboardCreationProgress: React.FC<DashboardCreationProgressProps> = ({
  taskId,
  onComplete,
  onError,
}) => {
  const [status, setStatus] = useState<any>(null);
  const [isPolling, setIsPolling] = useState(true);

  useEffect(() => {
    if (!taskId || !isPolling) return;

    const pollInterval = setInterval(async () => {
      try {
        const taskStatus = await dashboardAPI.getDashboardTaskStatus(taskId);
        setStatus(taskStatus);

        if (taskStatus.status === 'SUCCESS') {
          setIsPolling(false);
          clearInterval(pollInterval);
          if (taskStatus.dashboard_id) {
            onComplete(taskStatus.dashboard_id);
          }
        } else if (taskStatus.status === 'FAILURE') {
          setIsPolling(false);
          clearInterval(pollInterval);
          onError(taskStatus.error_message || 'Dashboard creation failed');
        }
      } catch (err: any) {
        setIsPolling(false);
        clearInterval(pollInterval);
        onError(err.message || 'Failed to check task status');
      }
    }, 5000); // Poll every 5 seconds

    return () => clearInterval(pollInterval);
  }, [taskId, isPolling, onComplete, onError]);

  if (!status) {
    return (
      <div className="flex items-center justify-center p-8">
        <Loader2 className="w-8 h-8 animate-spin text-blue-600" />
        <span className="ml-3 text-lg">Initializing...</span>
      </div>
    );
  }

  const progressPercentage = status.progress || 0;
  const currentStepIndex = Math.floor((progressPercentage / 100) * 4);

  return (
    <div className="w-full max-w-2xl mx-auto p-6">
      {/* Header */}
      <div className="flex items-center justify-between mb-6">
        <div className="flex items-center gap-3">
          {status.status === 'SUCCESS' && (
            <CheckCircle2 className="w-8 h-8 text-green-500" />
          )}
          {status.status === 'FAILURE' && (
            <XCircle className="w-8 h-8 text-red-500" />
          )}
          {(status.status === 'PENDING' || status.status === 'PROCESSING') && (
            <Loader2 className="w-8 h-8 text-blue-600 animate-spin" />
          )}
          <div>
            <h2 className="text-2xl font-bold text-gray-900">
              {status.status === 'SUCCESS' && 'Dashboard Created!'}
              {status.status === 'FAILURE' && 'Creation Failed'}
              {status.status === 'PENDING' && 'Starting...'}
              {status.status === 'PROCESSING' && 'Creating Dashboard'}
            </h2>
            <p className="text-sm text-gray-500">
              {status.dashboard_name || 'AI-Generated Dashboard'}
            </p>
          </div>
        </div>
      </div>

      {/* Progress Bar */}
      {(status.status === 'PENDING' || status.status === 'PROCESSING') && (
        <div className="mb-8">
          <div className="flex justify-between items-center mb-2">
            <span className="text-sm font-medium text-gray-700">
              {status.current_step || 'Processing...'}
            </span>
            <span className="text-sm font-medium text-gray-700">
              {progressPercentage}%
            </span>
          </div>
          <div className="w-full bg-gray-200 rounded-full h-3 overflow-hidden">
            <div
              className="bg-blue-600 h-full transition-all duration-500 ease-out rounded-full"
              style={{ width: `${progressPercentage}%` }}
            />
          </div>
        </div>
      )}

      {/* Steps */}
      <div className="grid grid-cols-4 gap-4 mb-6">
        {STEP_LABELS.map((label, idx) => {
          const Icon = STEP_ICONS[idx as keyof typeof STEP_ICONS];
          const isComplete = idx < currentStepIndex;
          const isCurrent = idx === currentStepIndex && status.status === 'PROCESSING';
          const isPending = idx > currentStepIndex;

          return (
            <div
              key={idx}
              className={`
                relative p-4 rounded-lg border-2 transition-all
                ${isComplete ? 'border-green-500 bg-green-50' : ''}
                ${isCurrent ? 'border-blue-500 bg-blue-50 shadow-lg' : ''}
                ${isPending ? 'border-gray-200 bg-gray-50' : ''}
              `}
            >
              <div className="flex flex-col items-center text-center">
                <Icon
                  className={`
                    w-6 h-6 mb-2
                    ${isComplete ? 'text-green-600' : ''}
                    ${isCurrent ? 'text-blue-600' : ''}
                    ${isPending ? 'text-gray-400' : ''}
                  `}
                />
                <span
                  className={`
                    text-xs font-medium
                    ${isComplete ? 'text-green-700' : ''}
                    ${isCurrent ? 'text-blue-700' : ''}
                    ${isPending ? 'text-gray-500' : ''}
                  `}
                >
                  {label}
                </span>
              </div>
              {isComplete && (
                <div className="absolute top-2 right-2">
                  <CheckCircle2 className="w-4 h-4 text-green-600" />
                </div>
              )}
              {isCurrent && (
                <div className="absolute top-2 right-2">
                  <Loader2 className="w-4 h-4 animate-spin text-blue-600" />
                </div>
              )}
            </div>
          );
        })}
      </div>

      {/* Task Details */}
      {status.status === 'PROCESSING' && (
        <div className="bg-blue-50 border border-blue-200 rounded-lg p-4">
          <h3 className="font-semibold text-blue-900 mb-2">Processing Details</h3>
          <div className="space-y-1 text-sm text-blue-800">
            <p>
              <span className="font-medium">Tables:</span> {status.table_names.join(', ')}
            </p>
            {status.query && (
              <p>
                <span className="font-medium">Query:</span> {status.query}
              </p>
            )}
            {status.started_at && (
              <p>
                <span className="font-medium">Started:</span>{' '}
                {new Date(status.started_at).toLocaleTimeString()}
              </p>
            )}
          </div>
        </div>
      )}

      {/* Success Message */}
      {status.status === 'SUCCESS' && (
        <div className="bg-green-50 border border-green-200 rounded-lg p-6">
          <h3 className="text-lg font-semibold text-green-900 mb-2">
            Dashboard Created Successfully!
          </h3>
          <div className="space-y-2 text-sm text-green-800 mb-4">
            <p>
              <span className="font-medium">Dashboard ID:</span> {status.dashboard_id}
            </p>
            <p>
              <span className="font-medium">Components:</span>{' '}
              {status.result?.component_count || 'N/A'} visualizations
            </p>
            {status.duration_seconds && (
              <p>
                <span className="font-medium">Duration:</span> {status.duration_seconds}s
              </p>
            )}
          </div>
          <p className="text-sm text-green-700">
            Redirecting to your dashboard...
          </p>
        </div>
      )}

      {/* Error Message */}
      {status.status === 'FAILURE' && (
        <div className="bg-red-50 border border-red-200 rounded-lg p-6">
          <h3 className="text-lg font-semibold text-red-900 mb-2">
            Dashboard Creation Failed
          </h3>
          <p className="text-red-700 mb-4">{status.error_message}</p>
          <div className="space-y-1 text-sm text-red-700">
            <p>
              <span className="font-medium">Tables:</span> {status.table_names.join(', ')}
            </p>
            {status.query && (
              <p>
                <span className="font-medium">Query:</span> {status.query}
              </p>
            )}
          </div>
        </div>
      )}
    </div>
  );
};

export default DashboardCreationProgress;