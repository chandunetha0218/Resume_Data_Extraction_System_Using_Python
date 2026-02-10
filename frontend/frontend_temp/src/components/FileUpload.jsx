import React, { useCallback } from 'react';
import { useDropzone } from 'react-dropzone';
import axios from 'axios';

const FileUpload = ({ onUploadSuccess }) => {
    const [loading, setLoading] = React.useState(false);

    const onDrop = useCallback(acceptedFiles => {
        setLoading(true);
        const formData = new FormData();
        acceptedFiles.forEach(file => {
            formData.append('files', file);
        });

        axios.post('http://localhost:8000/upload', formData, {
            headers: {
                'Content-Type': 'multipart/form-data',
            },
        })
            .then(response => {
                console.log(response.data);
                onUploadSuccess();
                alert(`Successfully processed ${acceptedFiles.length} file(s)!`);
            })
            .catch(error => {
                console.error('Error uploading files:', error);
                alert('Error uploading files. Please try again.');
            })
            .finally(() => {
                setLoading(false);
            });
    }, [onUploadSuccess]);

    const { getRootProps, getInputProps, isDragActive } = useDropzone({ onDrop, disabled: loading });

    return (
        <div
            {...getRootProps()}
            className={`p-10 border-2 border-dashed rounded-lg text-center cursor-pointer transition 
                ${loading ? 'bg-gray-100 border-yellow-400 cursor-wait' : 'bg-white border-gray-400 hover:bg-gray-50'}
                ${isDragActive ? 'border-blue-500 bg-blue-50' : ''}
            `}
        >
            <input {...getInputProps()} />
            {
                loading ? (
                    <div className="flex flex-col items-center justify-center">
                        <svg className="animate-spin h-8 w-8 text-yellow-500 mb-2" xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24">
                            <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4"></circle>
                            <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path>
                        </svg>
                        <p className="text-gray-700 font-semibold">Processing files... Please wait.</p>
                    </div>
                ) : isDragActive ? (
                    <p className="text-blue-500 font-semibold">Drop the files here ...</p>
                ) : (
                    <div>
                        <p className="text-gray-600 text-lg">Drag & drop resumes here, or click to select files</p>
                        <p className="text-gray-400 text-sm mt-2">(Supported: PDF, DOCX, ZIP, Excel)</p>
                    </div>
                )
            }
        </div>
    );
};

export default FileUpload;
