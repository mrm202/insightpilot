import React, { useState, useRef } from 'react';
import { Upload, File, FileSpreadsheet, X, CheckCircle, AlertCircle, Loader2 } from 'lucide-react';
import { coreDataAPI } from '@/lib/api/core-data';
import type { FileItem } from '@/lib/types/core-data';
import { useAuth } from '@/contexts/auth-context';

interface MultiFileUploadProps {
    onUploadComplete?: () => void | Promise<void>;
}

const MultiFileUpload = ({ onUploadComplete }: MultiFileUploadProps) => {

    const [files, setFiles] = useState<FileItem[]>([]);
    const [isDragging, setIsDragging] = useState(false);
    const fileInputRef = useRef<HTMLInputElement>(null);
    const { user } = useAuth();

    // Allowed file types
    const ALLOWED_EXTENSIONS = ['.csv', '.xlsx', '.xls'];
    const ALLOWED_MIME_TYPES = [
        'text/csv',
        'application/vnd.ms-excel',
        'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    ];

    // Generate unique file ID based on name and last modified
    const generateFileId = (file: File): string => {
        return `${file.name}_${file.lastModified}`;
    };

    // Format file size
    const formatFileSize = (bytes: number): string => {
        if (bytes === 0) return '0 Bytes';
        const k = 1024;
        const sizes = ['Bytes', 'KB', 'MB', 'GB'];
        const i = Math.floor(Math.log(bytes) / Math.log(k));
        return Math.round(bytes / Math.pow(k, i) * 100) / 100 + ' ' + sizes[i];
    };

    // Check if file is allowed
    const isFileAllowed = (file: File): boolean => {
        const extension = '.' + file.name.split('.').pop()?.toLowerCase();
        return ALLOWED_EXTENSIONS.includes(extension) || ALLOWED_MIME_TYPES.includes(file.type);
    };

    // Process and add files
    const processFiles = (fileList: FileList | File[]) => {
        const newFiles: File[] = Array.from(fileList);
        const allowedFiles: File[] = [];
        const rejectedFiles: string[] = [];

        // Filter files
        newFiles.forEach(file => {
            if (isFileAllowed(file)) {
                allowedFiles.push(file);
            } else {
                rejectedFiles.push(file.name);
            }
        });

        // Show alert for rejected files
        if (rejectedFiles.length > 0) {
            alert(
                `The following files were rejected (only CSV and Excel files are allowed):\n\n${rejectedFiles.join('\n')}`
            );
        }

        // Check for duplicates and add new files
        if (allowedFiles.length > 0) {
            setFiles(prev => {
                const existingIds = new Set(prev.map(f => f.id));
                const uniqueNewFiles = allowedFiles
                    .filter(file => {
                        const id = generateFileId(file);
                        return !existingIds.has(id);
                    })
                    .map(file => ({
                        id: generateFileId(file),
                        file,
                        name: file.name,
                        size: file.size,
                        type: file.type,
                        status: 'pending' as const,
                        progress: 0
                    }));

                if (uniqueNewFiles.length < allowedFiles.length) {
                    const duplicateCount = allowedFiles.length - uniqueNewFiles.length;
                    alert(`${duplicateCount} duplicate file(s) were ignored.`);
                }

                return [...prev, ...uniqueNewFiles];
            });
        }
    };

    // Handle drag events
    const handleDragEnter = (e: React.DragEvent) => {
        e.preventDefault();
        e.stopPropagation();
        setIsDragging(true);
    };

    const handleDragLeave = (e: React.DragEvent) => {
        e.preventDefault();
        e.stopPropagation();
        setIsDragging(false);
    };

    const handleDragOver = (e: React.DragEvent) => {
        e.preventDefault();
        e.stopPropagation();
    };

    const handleDrop = (e: React.DragEvent) => {
        e.preventDefault();
        e.stopPropagation();
        setIsDragging(false);

        const droppedFiles = e.dataTransfer.files;
        if (droppedFiles.length > 0) {
            processFiles(droppedFiles);
        }
    };

    // Handle file input change
    const handleFileSelect = (e: React.ChangeEvent<HTMLInputElement>) => {
        if (e.target.files && e.target.files.length > 0) {
            processFiles(e.target.files);
            e.target.value = ''; // Reset input
        }
    };

    // Remove file
    const removeFile = (id: string) => {
        setFiles(prev => prev.filter(f => f.id !== id));
    };

    function generatePublicId(fileName: string, userId?: string): string {
        // Remove extension
        const baseName = fileName.replace(/\.[^/.]+$/, "");

        // Sanitize
        const sanitized = baseName
            .toLowerCase()
            .replace(/[^a-z0-9]+/g, "-")
            .replace(/^-+|-+$/g, "");

        // Add timestamp for uniqueness
        const timestamp = Date.now();

        // Build public_id
        if (userId) {
            return `${userId}-${sanitized}-${timestamp}`;
        }
        return `${sanitized}-${timestamp}`;
    }

    const uploadAndProcessFile = async (fileItem: FileItem): Promise<void> => {
        try {
            // Step 1: Update UI → uploading
            setFiles(prev =>
                prev.map(f =>
                    f.id === fileItem.id
                        ? {
                            ...f,
                            status: "uploading",
                            progress: 5,
                            currentStep: "Preparing upload...",
                        }
                        : f
                )
            );

            // Generate public_id first
            const publicId = generatePublicId(fileItem.file.name, user?.id);

            // Step 2: Get Cloudinary signature
            const sigRes = await fetch("/api/cloudinary-signature", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ publicId }),
            });

            if (!sigRes.ok) {
                throw new Error("Failed to get upload signature");
            }

            const { signature, timestamp, cloudName, apiKey, folder } = await sigRes.json();

            // Step 3: Upload file directly to Cloudinary
            const formData = new FormData();
            formData.append("file", fileItem.file);
            formData.append("api_key", apiKey);
            formData.append("timestamp", timestamp);
            formData.append("signature", signature);
            formData.append("folder", folder);
            formData.append("use_filename", "true");
            formData.append("unique_filename", "false");
            formData.append("public_id", publicId);

            setFiles(prev =>
                prev.map(f =>
                    f.id === fileItem.id
                        ? {
                            ...f,
                            progress: 15,
                            currentStep: "Uploading to storage...",
                        }
                        : f
                )
            );

            const cloudinaryRes = await fetch(
                `https://api.cloudinary.com/v1_1/${cloudName}/auto/upload`,
                { method: "POST", body: formData }
            );

            if (!cloudinaryRes.ok) {
                throw new Error("Cloudinary upload failed");
            }

            const uploadResult = await cloudinaryRes.json();
            const fileUrl = uploadResult.secure_url;

            // Submit for ingestion
            setFiles(prev => prev.map(f =>
                f.id === fileItem.id
                    ? { ...f, status: 'processing', progress: 30, currentStep: 'Processing data...' }
                    : f
            ));

            const task = await coreDataAPI.ingestUploadedFile(fileUrl);

            // Poll for completion
            const completedTask = await coreDataAPI.pollTaskStatus(
                task.task_id,
                (updatedTask) => {
                    setFiles(prev => prev.map(f =>
                        f.id === fileItem.id
                            ? {
                                ...f,
                                progress: 30 + (updatedTask.progress_percentage * 0.7),
                                currentStep: updatedTask.current_step || 'Processing...'
                            }
                            : f
                    ));
                }
            );

            // Update with results
            setFiles(prev => prev.map(f =>
                f.id === fileItem.id
                    ? {
                        ...f,
                        status: 'completed',
                        progress: 100,
                        taskId: completedTask.task_id,
                        rowsProcessed: completedTask.rows_processed,
                        rowsSucceeded: completedTask.rows_succeeded,
                        rowsFailed: completedTask.rows_failed
                    }
                    : f
            ));

            // Call the callback to refresh data
            await onUploadComplete?.();
            
        } catch (error) {
            setFiles(prev => prev.map(f =>
                f.id === fileItem.id
                    ? {
                        ...f,
                        status: 'error',
                        error: error instanceof Error ? error.message : 'Upload failed'
                    }
                    : f
            ));
        }
    };

    // Upload all files
    const handleUploadAll = async () => {
        const pendingFiles = files.filter(f => f.status === 'pending');

        // Process files sequentially (or use Promise.all for parallel)
        for (const file of pendingFiles) {
            await uploadAndProcessFile(file);
        }
    };

    // Get file icon
    const getFileIcon = (fileName: string) => {
        const extension = fileName.split('.').pop()?.toLowerCase();
        if (extension === 'csv') {
            return <File className="w-8 h-8 text-green-600" />;
        }
        return <FileSpreadsheet className="w-8 h-8 text-blue-600" />;
    };

    // Get status badge
    const getStatusBadge = (file: FileItem) => {
        switch (file.status) {
            case 'pending':
                return <span className="text-xs px-2 py-1 bg-gray-100 text-gray-700 rounded">Pending</span>;
            case 'uploading':
                return (
                    <span className="text-xs px-2 py-1 bg-blue-100 text-blue-700 rounded flex items-center gap-1">
                        <Loader2 className="w-3 h-3 animate-spin" />
                        Uploading
                    </span>
                );
            case 'processing':
                return (
                    <span className="text-xs px-2 py-1 bg-yellow-100 text-yellow-700 rounded flex items-center gap-1">
                        <Loader2 className="w-3 h-3 animate-spin" />
                        Processing
                    </span>
                );
            case 'completed':
                return (
                    <span className="text-xs px-2 py-1 bg-green-100 text-green-700 rounded flex items-center gap-1">
                        <CheckCircle className="w-3 h-3" />
                        Completed
                    </span>
                );
            case 'error':
                return (
                    <span className="text-xs px-2 py-1 bg-red-100 text-red-700 rounded flex items-center gap-1">
                        <AlertCircle className="w-3 h-3" />
                        Error
                    </span>
                );
        }
    };

    const hasFilesToUpload = files.some(f => f.status === 'pending');
    const isUploading = files.some(f => f.status === 'uploading' || f.status === 'processing');

    return (

        <div className="w-full bg-gray-200 rounded-xl shadow-sm border p-6 mb-8 space-y-6">
            <h2 className="text-xl font-semibold text-gray-700 mb-2">Upload Data Files</h2>
            {/* Drop Zone */}
            <div
                className={`
          border-2 border-dashed rounded-lg p-12 text-center cursor-pointer
          transition-colors duration-200
          ${isDragging
                        ? 'border-blue-500 bg-blue-50'
                        : 'border-gray-300 hover:border-gray-400 bg-gray-50'
                    }
        `}
                onDragEnter={handleDragEnter}
                onDragOver={handleDragOver}
                onDragLeave={handleDragLeave}
                onDrop={handleDrop}
                onClick={() => fileInputRef.current?.click()}
            >
                <Upload className="w-12 h-12 mx-auto mb-4 text-gray-400" />
                <p className="text-lg font-medium text-gray-700 mb-2">
                    Drop files here or click to browse
                </p>
                <p className="text-sm text-gray-500">
                    Only CSV and Excel files (.csv, .xlsx, .xls) are allowed. Maximum file size: 100MB
                </p>
                <input
                    ref={fileInputRef}
                    type="file"
                    multiple
                    accept=".csv,.xlsx,.xls"
                    onChange={handleFileSelect}
                    className="hidden"
                />
            </div>

            {/* File List */}
            {files.length > 0 && (
                <div className="space-y-4">
                    <div className="flex justify-between items-center">
                        <h3 className="text-lg font-semibold text-gray-900">
                            Files ({files.length})
                        </h3>
                        <button
                            onClick={handleUploadAll}
                            disabled={!hasFilesToUpload || isUploading}
                            className={`text-sm px-4 py-2 rounded-lg font-medium bg-gradient-to-r from-[#5b9fe3] to-[#6abb49] text-white hover:from-[#4a8ed2] hover:to-[#5aa939] transition-all 
                                ${hasFilesToUpload && !isUploading
                                    ? ''
                                    : 'opacity-70 cursor-not-allowed'
                                }`
                            }
                        >
                            {isUploading ? 'Processing...' : 'Upload & Process'}
                        </button>
                    </div>

                    <div className="grid gap-4">
                        {files.map(file => (
                            <div
                                key={file.id}
                                className="border border-gray-200 rounded-lg p-4 bg-gray-300 shadow-sm"
                            >
                                <div className="flex items-start gap-4">
                                    {/* File Icon */}
                                    <div className="flex-shrink-0">
                                        {getFileIcon(file.name)}
                                    </div>

                                    {/* File Info */}
                                    <div className="flex-grow min-w-0">
                                        <div className="flex items-start justify-between gap-2 mb-2">
                                            <div className="min-w-0 flex-grow">
                                                <p className="font-medium text-gray-900 truncate">
                                                    {file.name}
                                                </p>
                                                <p className="text-sm text-gray-500">
                                                    {formatFileSize(file.size)}
                                                </p>
                                            </div>
                                            <div className="flex items-center gap-2 flex-shrink-0">
                                                {getStatusBadge(file)}
                                                {file.status === 'pending' && (
                                                    <button
                                                        onClick={() => removeFile(file.id)}
                                                        className="text-gray-400 hover:text-red-600 transition-colors"
                                                    >
                                                        <X className="w-4 h-4" />
                                                    </button>
                                                )}
                                            </div>
                                        </div>

                                        {/* Progress Bar */}
                                        {(file.status === 'uploading' || file.status === 'processing') && (
                                            <div className="space-y-1">
                                                <div className="flex justify-between text-xs text-gray-600">
                                                    <span>{file.currentStep}</span>
                                                    <span>{Math.round(file.progress)}%</span>
                                                </div>
                                                <div className="w-full bg-gray-200 rounded-full h-2">
                                                    <div
                                                        className="bg-blue-600 h-2 rounded-full transition-all duration-300"
                                                        style={{ width: `${file.progress}%` }}
                                                    />
                                                </div>
                                            </div>
                                        )}

                                        {/* Success Details */}
                                        {/* {file.status === 'completed' && (
                                            <div className="mt-2 p-3 bg-green-50 rounded border border-green-200">
                                                <p className="text-sm font-medium text-green-900 mb-1">
                                                    Processing Complete
                                                </p>
                                                <div className="text-xs text-green-700 space-y-1">
                                                    <p>Task ID: {file.taskId}</p>
                                                    <p>Rows Processed: {file.rowsProcessed}</p>
                                                    <p>Rows Succeeded: {file.rowsSucceeded}</p>
                                                    {file.rowsFailed && file.rowsFailed > 0 && (
                                                        <p>Rows Failed: {file.rowsFailed}</p>
                                                    )}
                                                </div>
                                            </div>
                                        )} */}

                                        {/* Error Details */}
                                        {file.status === 'error' && (
                                            <div className="mt-2 p-3 bg-red-50 rounded border border-red-200">
                                                <p className="text-sm font-medium text-red-900 mb-1">
                                                    Processing Failed
                                                </p>
                                                <p className="text-xs text-red-700">{file.error}</p>
                                                <button
                                                    onClick={() => uploadAndProcessFile(file)}
                                                    className="mt-2 text-xs text-red-700 hover:text-red-900 font-medium"
                                                >
                                                    Retry
                                                </button>
                                            </div>
                                        )}
                                    </div>
                                </div>
                            </div>
                        ))}
                    </div>
                </div>
            )}
        </div>
    );
};

export default MultiFileUpload;