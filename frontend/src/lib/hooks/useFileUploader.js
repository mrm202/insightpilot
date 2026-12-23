import { coreDataAPI } from '@/lib/api/core-data';

export default function useFileUploader() {

    const fileUploader = async (currentFile) => {

        // Optional: Show progress update to user
        // setUploadStatus(`Uploading file ${i + 1}/${files.length}: ${currentFile.name}`);

        const reader = new FileReader();
        const fileData = await new Promise((resolve, reject) => {
            reader.onload = (e) => resolve(e.target.result);
            reader.onerror = (e) => reject(e);
            reader.readAsDataURL(currentFile);
        });
        const res = await fetch('/api/upload-to-cloudinary', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify({ data: fileData }),
        });
        const data = await res.json();
        const file_url = data.url;

        // Azure Blob Storage upload (commented out)
        // const res = await fetch("/api/generate-sas", {
        //     method: 'POST',
        //     headers: { 'Content-Type': 'application/json' },
        //     body: JSON.stringify({
        //         fileName: currentFile.name,
        //         fileType: currentFile.type,
        //     }),
        // });
        // const { sasUrl } = await res.json();
        // const uploadResponse = await fetch(sasUrl, {
        //     method: "PUT",
        //     headers: {
        //         "x-ms-blob-type": "BlockBlob",
        //         "Content-Type": currentFile.type,
        //     },
        //     body: currentFile,
        // });
        // if (!uploadResponse.ok) {
        //     console.log(sasUrl, currentFile);
        //     throw new Error(`Upload failed for file: ${currentFile.name}`);
        // }
        // fileUrl = sasUrl.split("?")[0];

        // Send file for data ingestion
        const response = await coreDataAPI.ingestUploadedFile(file_url);

        const { task_id, file_id } = response;
        return { taskID: task_id, fileID: file_id };

    }

    // Upload Initiator function
    const uploadInitiator = async (newFiles, onPreviewUpdate) => {
        const uploadPromises = newFiles.map(async (file, index) => {
            try {
                // Update preview to show uploading status
                onPreviewUpdate(prev => ({
                    ...prev,
                    [index]: {
                        ...prev[index],
                        status: 'uploading',
                        progress: 10
                    }
                }));

                const uploadedInfo = await fileUploader(file);

                // Update preview to show processing status
                onPreviewUpdate(prev => ({
                    ...prev,
                    [index]: {
                        ...prev[index],
                        status: 'processing',
                        progress: 50,
                        fileID: uploadedInfo.fileID,
                        taskID: uploadedInfo.taskID
                    }
                }));

                return { index, taskID: uploadedInfo.taskID, success: true };
            } catch (error) {
                console.log("Upload error:", error);

                // Update preview to show error status
                onPreviewUpdate(prev => ({
                    ...prev,
                    [index]: {
                        ...prev[index],
                        status: 'error',
                        progress: 0,
                        error: error.message
                    }
                }));

                return { index, success: false, error };
            }
        });

        return await Promise.all(uploadPromises);
    };

    // Updated uploadPoller function with concurrent processing
    // const uploadPoller = async (uploadResults, onPreviewUpdate) => {
    //     const successfulUploads = uploadResults.filter(result => result.success);

    //     if (successfulUploads.length === 0) {
    //         console.log('No successful uploads to process');
    //         return;
    //     }

    //     // Process all uploads concurrently for better performance
    //     const pollingPromises = successfulUploads.map(async ({ index, taskID }) => {
    //         return await pollSingleDocument(index, taskID, onPreviewUpdate);
    //     });

    //     await Promise.all(pollingPromises);
    // };

    // Extracted single document polling logic
    // const pollSingleDocument = async (index, taskID, onPreviewUpdate) => {
    //     const pollInterval = 3000;
    //     const maxAttempts = 200;
    //     let attempts = 0;
    //     let documentCompleted = false;

    //     while (attempts < maxAttempts && !documentCompleted) {
    //         try {
    //             const response = await API.get(`/check-status/${taskID}`);
    //             const status = response.data.status;

    //             if (status === 'validated') {
    //                 onPreviewUpdate(prev => ({
    //                     ...prev,
    //                     [index]: {
    //                         ...prev[index],
    //                         status: 'complete',
    //                         progress: 100,
    //                         result: response.data.result
    //                     }
    //                 }));
    //                 documentCompleted = true;
    //             } else if (status === 'failed') {
    //                 console.log(`Document ${index} failed during processing`);

    //                 onPreviewUpdate(prev => ({
    //                     ...prev,
    //                     [index]: {
    //                         ...prev[index],
    //                         status: 'error',
    //                         progress: 0,
    //                         error: response.data.error || 'Task failed'
    //                     }
    //                 }));
    //                 documentCompleted = true;
    //             }
    //         } catch (error) {
    //             console.error(`Error checking status for document ${index}:`, error);

    //             if (error.response?.status === 429) {
    //                 console.log(`Rate limited for document ${index}, waiting longer...`);
    //                 await new Promise(resolve => setTimeout(resolve, 5000));
    //                 continue;
    //             }

    //             onPreviewUpdate(prev => ({
    //                 ...prev,
    //                 [index]: {
    //                     ...prev[index],
    //                     status: 'error',
    //                     progress: 0,
    //                     error: 'Status check failed'
    //                 }
    //             }));
    //             documentCompleted = true;
    //         }

    //         if (!documentCompleted) {
    //             attempts++;
    //             await new Promise(resolve => setTimeout(resolve, pollInterval));
    //         }
    //     }

    //     if (!documentCompleted) {
    //         console.warn(`Document ${index} polling timed out`);
    //         onPreviewUpdate(prev => ({
    //             ...prev,
    //             [index]: {
    //                 ...prev[index],
    //                 status: 'error',
    //                 progress: 0,
    //                 error: 'Processing timeout'
    //             }
    //         }));
    //     }
    // };
}