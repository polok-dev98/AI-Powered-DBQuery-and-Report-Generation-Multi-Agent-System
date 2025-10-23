document.addEventListener('DOMContentLoaded', function() {
    const queryForm = document.getElementById('queryForm');
    const userQuery = document.getElementById('userQuery');
    const generateBtn = document.getElementById('generateBtn');
    const loadingSection = document.getElementById('loadingSection');
    const resultSection = document.getElementById('resultSection');
    const successMessage = document.getElementById('successMessage');
    const errorMessage = document.getElementById('errorMessage');
    const errorText = document.getElementById('errorText');
    const viewPdfLink = document.getElementById('viewPdfLink');
    const newReportBtn = document.getElementById('newReportBtn');
    const retryBtn = document.getElementById('retryBtn');
    const reportsList = document.getElementById('reportsList');

    // Load recent reports on page load
    loadRecentReports();

    queryForm.addEventListener('submit', async function(e) {
        e.preventDefault();
        
        const query = userQuery.value.trim();
        if (!query) return;

        // Show loading state
        setLoadingState(true);
        hideResults();

        try {
            const response = await fetch('/generate-report', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify({ query: query })
            });

            const data = await response.json();

            if (response.ok && data.success) {
                showSuccess(data.pdf_url);
            } else {
                showError(data.error || 'Failed to generate report');
            }
        } catch (error) {
            showError('Network error: ' + error.message);
        } finally {
            setLoadingState(false);
        }
    });

    newReportBtn.addEventListener('click', function() {
        hideResults();
        userQuery.value = '';
        userQuery.focus();
    });

    retryBtn.addEventListener('click', function() {
        hideResults();
        queryForm.dispatchEvent(new Event('submit'));
    });

    function setLoadingState(loading) {
        if (loading) {
            generateBtn.disabled = true;
            generateBtn.textContent = 'Generating...';
            loadingSection.classList.remove('hidden');
        } else {
            generateBtn.disabled = false;
            generateBtn.textContent = 'Generate Report';
            loadingSection.classList.add('hidden');
        }
    }

    function showSuccess(pdfUrl) {
        viewPdfLink.href = pdfUrl;
        successMessage.classList.remove('hidden');
        resultSection.classList.remove('hidden');
        loadRecentReports(); // Refresh reports list
    }

    function showError(message) {
        errorText.textContent = message;
        errorMessage.classList.remove('hidden');
        resultSection.classList.remove('hidden');
    }

    function hideResults() {
        successMessage.classList.add('hidden');
        errorMessage.classList.add('hidden');
        resultSection.classList.add('hidden');
    }

    async function loadRecentReports() {
        try {
            const response = await fetch('/list-reports');
            const data = await response.json();

            if (response.ok && data.reports && data.reports.length > 0) {
                reportsList.innerHTML = data.reports.map(report => `
                    <div class="report-item">
                        <a href="${report.url}" target="_blank" class="report-link">
                            ${report.name}
                        </a>
                        <span class="report-size">${formatFileSize(report.size)}</span>
                    </div>
                `).join('');
            } else {
                reportsList.innerHTML = '<p class="no-reports">No reports generated yet</p>';
            }
        } catch (error) {
            reportsList.innerHTML = '<p class="no-reports">Error loading reports</p>';
        }
    }

    function formatFileSize(bytes) {
        if (bytes === 0) return '0 Bytes';
        const k = 1024;
        const sizes = ['Bytes', 'KB', 'MB', 'GB'];
        const i = Math.floor(Math.log(bytes) / Math.log(k));
        return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
    }
});