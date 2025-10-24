// app/static/js/reports.js

document.addEventListener('DOMContentLoaded', function() {
    const filterForm = document.getElementById('report-filter-form');
    const resultsCard = document.getElementById('report-results-card');
    const tableBody = document.getElementById('report-table-body');
    const exportButtons = document.querySelector('.export-buttons');
    const csvBtn = document.getElementById('export-csv-btn');
    const pdfBtn = document.getElementById('export-pdf-btn');
    
    // These URLs are passed from the HTML template
    const API_URL = window.FETCH_REPORT_URL;
    const EXPORT_URL_BASE = window.EXPORT_REPORT_URL_BASE;

    let attendanceChart = null; // To hold the chart instance

    filterForm.addEventListener('submit', function(e) {
        e.preventDefault();
        
        const formData = new FormData(filterForm);
        const params = new URLSearchParams(formData);
        const queryString = params.toString();

        tableBody.innerHTML = '<tr><td colspan="6" class="text-center">Loading report...</td></tr>';
        resultsCard.style.display = 'block';
        exportButtons.style.display = 'none';

        fetch(`${API_URL}?${queryString}`)
            .then(response => response.json())
            .then(data => {
                tableBody.innerHTML = '';
                if (data.status === 'success' && data.data.length > 0) {
                    data.data.forEach(row => {
                        const tableRow = `
                            <tr>
                                <td>${row.attendance_date}</td>
                                <td>${row.student_name}</td>
                                <td>${row.enrollment_no || 'N/A'}</td>
                                <td>${row.department_name}</td>
                                <td>${row.subject_name}</td>
                                <td><span class="badge bg-${getStatusColor(row.status)}">${row.status}</span></td>
                            </tr>
                        `;
                        tableBody.insertAdjacentHTML('beforeend', tableRow);
                    });
                    
                    // Update export links and show buttons
                    csvBtn.href = `${EXPORT_URL_BASE}/csv?${queryString}`;
                    pdfBtn.href = `${EXPORT_URL_BASE}/pdf?${queryString}`;
                    exportButtons.style.display = 'block';

                    // Update chart
                    updateChart(data.data);

                } else {
                    tableBody.innerHTML = '<tr><td colspan="6" class="text-center">No data found for the selected filters.</td></tr>';
                    if (attendanceChart) attendanceChart.destroy();
                }
            })
            .catch(err => {
                console.error("Fetch error:", err);
                tableBody.innerHTML = '<tr><td colspan="6" class="text-center text-danger">An error occurred.</td></tr>';
            });
    });

    function getStatusColor(status) {
        switch(status) {
            case 'Present': return 'success';
            case 'Absent': return 'danger';
            case 'Late': return 'warning';
            case 'Excused': return 'info';
            default: return 'secondary';
        }
    }

    function updateChart(data) {
        const ctx = document.getElementById('attendanceChart').getContext('2d');
        const statusCounts = data.reduce((acc, record) => {
            acc[record.status] = (acc[record.status] || 0) + 1;
            return acc;
        }, {});

        const chartData = {
            labels: Object.keys(statusCounts),
            datasets: [{
                label: 'Attendance Records',
                data: Object.values(statusCounts),
                backgroundColor: [
                    'rgba(40, 167, 69, 0.7)', // Present (Success)
                    'rgba(220, 53, 69, 0.7)', // Absent (Danger)
                    'rgba(255, 193, 7, 0.7)', // Late (Warning)
                    'rgba(23, 162, 184, 0.7)'  // Excused (Info)
                ],
                borderColor: [
                    'rgba(40, 167, 69, 1)',
                    'rgba(220, 53, 69, 1)',
                    'rgba(255, 193, 7, 1)',
                    'rgba(23, 162, 184, 1)'
                ],
                borderWidth: 1
            }]
        };

        if (attendanceChart) {
            attendanceChart.destroy();
        }

        attendanceChart = new Chart(ctx, {
            type: 'pie', // or 'bar', 'doughnut'
            data: chartData,
            options: {
                responsive: true,
                plugins: {
                    legend: {
                        position: 'top',
                    },
                    title: {
                        display: false,
                        text: 'Attendance Status Distribution'
                    }
                }
            }
        });
    }
});
