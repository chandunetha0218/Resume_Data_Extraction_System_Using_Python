import React, { useEffect, useState } from 'react';
import axios from 'axios';

const ResumeTable = ({ refresh }) => {
    const [resumes, setResumes] = useState([]);

    useEffect(() => {
        fetchResumes();

        // Auto-refresh every 5 seconds to show background progress
        const intervalId = setInterval(() => {
            fetchResumes();
        }, 5000);

        return () => clearInterval(intervalId);
    }, [refresh]);

    const fetchResumes = () => {
        axios.get('http://localhost:8000/resumes')
            .then(response => {
                setResumes(response.data);
            })
            .catch(error => {
                console.error('Error fetching resumes:', error);
            });
    };

    const handleDownload = () => {
        window.open('http://localhost:8000/download', '_blank');
    };

    const handleClearHistory = () => {
        if (window.confirm("Are you sure you want to delete all history? This action cannot be undone.")) {
            axios.delete('http://localhost:8000/delete_all')
                .then(() => {
                    fetchResumes(); // Refresh the table
                })
                .catch(error => {
                    console.error('Error deleting history:', error);
                    alert("Failed to delete history");
                });
        }
    };

    return (
        <div className="mt-8">
            <div className="flex justify-between items-center mb-4">
                <h2 className="text-2xl font-bold text-gray-800">Extracted Resumes</h2>
                <div className="space-x-4">
                    <button
                        onClick={handleClearHistory}
                        className="bg-red-600 text-white px-4 py-2 rounded hover:bg-red-700 transition"
                    >
                        Clear History
                    </button>
                    <button
                        onClick={handleDownload}
                        className="bg-green-600 text-white px-4 py-2 rounded hover:bg-green-700 transition"
                    >
                        Download Excel
                    </button>
                </div>
            </div>
            <div className="overflow-x-auto shadow-md sm:rounded-lg">
                <table className="w-full text-sm text-left text-gray-500">
                    <thead className="text-xs text-gray-700 uppercase bg-gray-50">
                        <tr>
                            <th scope="col" className="px-6 py-3">Serial No</th>
                            <th scope="col" className="px-6 py-3">Name</th>
                            <th scope="col" className="px-6 py-3">Email</th>
                            <th scope="col" className="px-6 py-3">Contact</th>
                            <th scope="col" className="px-6 py-3">Experience</th>
                            <th scope="col" className="px-6 py-3">Role</th>
                            <th scope="col" className="px-6 py-3">Company</th>
                            <th scope="col" className="px-6 py-3">Actions</th>
                        </tr>
                    </thead>
                    <tbody>
                        {resumes.map((resume, index) => (
                            <tr key={resume.id} className="bg-white border-b hover:bg-gray-50">
                                <td className="px-6 py-4">{index + 1}</td>
                                <td className="px-6 py-4 font-medium text-gray-900 whitespace-nowrap">
                                    {resume.name.replace(/^Name[:\s-]+/i, '')}
                                </td>
                                <td className="px-6 py-4">{resume.email_id}</td>
                                <td className="px-6 py-4">{resume.contact_number}</td>
                                <td className="px-6 py-4">{resume.experience}</td>
                                <td className="px-6 py-4">{resume.current_role}</td>
                                <td className="px-6 py-4">{resume.current_company}</td>
                                <td className="px-6 py-4">
                                    {resume.file_path ? (
                                        <a
                                            href={`http://localhost:8000/files/${resume.file_path}`}
                                            target="_blank"
                                            rel="noopener noreferrer"
                                            className="font-medium text-blue-600 dark:text-blue-500 hover:underline"
                                        >
                                            View
                                        </a>
                                    ) : (
                                        <span className="text-gray-400">NA</span>
                                    )}
                                </td>
                            </tr>
                        ))}
                    </tbody>
                </table>
            </div>
        </div>
    );
};

export default ResumeTable;
