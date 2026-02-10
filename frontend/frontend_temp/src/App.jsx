import React, { useState } from 'react';
import FileUpload from './components/FileUpload';
import ResumeTable from './components/ResumeTable';

function App() {
  const [refreshKey, setRefreshKey] = useState(0);

  const handleUploadSuccess = () => {
    setRefreshKey(oldKey => oldKey + 1);
  };

  return (
    <div className="min-h-screen bg-gray-100 py-10 px-5">
      <div className="max-w-7xl mx-auto">
        <header className="mb-10 text-center">
          <h1 className="text-4xl font-extrabold text-gray-900 mb-2">Resume Filtering System 🚀</h1>
          <p className="text-lg text-gray-600">Upload your resumes and extract structured data instantly.</p>
        </header>

        <main>
          <div className="bg-white p-6 rounded-lg shadow-md mb-6">
            <h2 className="text-xl font-semibold mb-4">Upload Resumes</h2>
            <FileUpload onUploadSuccess={handleUploadSuccess} />
          </div>

          <ResumeTable refresh={refreshKey} />
        </main>

        <footer className="mt-10 text-center text-gray-500 text-sm">
          &copy; 2024 Resume Filtering System. All rights reserved.
        </footer>
      </div>
    </div>
  );
}

export default App;
