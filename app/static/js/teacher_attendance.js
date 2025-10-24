document.addEventListener('DOMContentLoaded', function () {
    const filterForm = document.getElementById('attendance-filter-form');
    const resultsCard = document.getElementById('attendance-results-card');
    const tableBody = document.getElementById('attendance-table-body');
    const messageBox = document.getElementById('message-box');
    const finalizeBtn = document.getElementById('finalize-btn');

    // Store current filter values to use them for updates and finalization
    let currentFilter = {
        subjectId: null,
        section: null,
        date: null
    };

    // Set the date input to today by default
    const dateSelect = document.getElementById('date-select');
    dateSelect.value = new Date().toISOString().split('T')[0];

    // --- 1. HANDLE FILTER FORM SUBMISSION ---
    filterForm.addEventListener('submit', function (e) {
        e.preventDefault();
        const subjectId = document.getElementById('subject-select').value;
        const section = document.getElementById('section-select').value;
        const date = dateSelect.value;

        if (!subjectId || !section || !date) {
            alert('Please select a subject, section, and date.');
            return;
        }

        currentFilter = { subjectId, section, date };

        // --- THIS IS THE CORRECTED LINE ---
        // We now build the URL with query parameters directly as a string.
        const url = `${window.FETCH_ATTENDANCE_URL}?subject_id=${subjectId}&section=${section}&date=${date}`;

        fetch(url)
            .then(response => response.json())
            .then(data => {
                resultsCard.style.display = 'block';
                tableBody.innerHTML = ''; // Clear previous results

                if (data.status === 'success') {
                    if (data.attendance.length === 0) {
                        tableBody.innerHTML = '<tr><td colspan="3" class="text-center">No students found for this class and section.</td></tr>';
                        finalizeBtn.style.display = 'none'; // Hide button if no students
                        return;
                    }
                    
                    // Populate the table with student records
                    data.attendance.forEach(student => {
                        const row = document.createElement('tr');
                        row.innerHTML = `
                            <td>${student.student_name}</td>
                            <td>${student.enrollment_no}</td>
                            <td>
                                <select class="form-select form-select-sm attendance-status" data-user-id="${student.user_id}" ${data.is_finalized ? 'disabled' : ''}>
                                    <option value="Present" ${student.status === 'Present' ? 'selected' : ''}>Present</option>
                                    <option value="Absent" ${student.status === 'Absent' ? 'selected' : ''}>Absent</option>
                                    <option value="Late" ${student.status === 'Late' ? 'selected' : ''}>Late</option>
                                    <option value="Excused" ${student.status === 'Excused' ? 'selected' : ''}>Excused</option>
                                </select>
                            </td>
                        `;
                        tableBody.appendChild(row);
                    });

                    // Show/hide or disable/enable the finalize button based on the status
                    if (data.is_finalized) {
                        finalizeBtn.textContent = 'Attendance Finalized';
                        finalizeBtn.disabled = true;
                        finalizeBtn.classList.remove('btn-success');
                        finalizeBtn.classList.add('btn-secondary');
                        finalizeBtn.style.display = 'inline-block';
                    } else {
                        finalizeBtn.textContent = 'Finalize Attendance';
                        finalizeBtn.disabled = false;
                        finalizeBtn.classList.add('btn-success');
                        finalizeBtn.classList.remove('btn-secondary');
                        finalizeBtn.style.display = 'inline-block';
                    }

                } else {
                    tableBody.innerHTML = `<tr><td colspan="3" class="text-center">Error: ${data.message}</td></tr>`;
                }
            });
    });

    // --- 2. HANDLE MANUAL ATTENDANCE UPDATE ---
    tableBody.addEventListener('change', function (e) {
        if (e.target.classList.contains('attendance-status')) {
            const selectElement = e.target;
            const userId = selectElement.dataset.userId;
            const newStatus = selectElement.value;

            fetch(window.UPDATE_ATTENDANCE_URL, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    user_id: userId,
                    subject_id: currentFilter.subjectId,
                    date: currentFilter.date,
                    status: newStatus
                })
            })
            .then(response => response.json())
            .then(data => {
                messageBox.textContent = data.message;
                messageBox.className = `message-box mb-3 alert alert-${data.status === 'success' ? 'success' : 'danger'}`;
                messageBox.style.display = 'block';
                setTimeout(() => { messageBox.style.display = 'none'; }, 3000);
            });
        }
    });

    // --- 3. HANDLE FINALIZE BUTTON CLICK ---
    finalizeBtn.addEventListener('click', function () {
        if (!confirm('Are you sure you want to finalize attendance? Once finalized, students can no longer mark their own attendance for this class.')) {
            return;
        }

        fetch(window.FINALIZE_ATTENDANCE_URL, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                subject_id: currentFilter.subjectId,
                section: currentFilter.section,
                date: currentFilter.date
            })
        })
        .then(response => response.json())
        .then(data => {
            messageBox.textContent = data.message;
            messageBox.className = `message-box mb-3 alert alert-${data.status === 'success' ? 'success' : 'danger'}`;
            messageBox.style.display = 'block';
            setTimeout(() => { messageBox.style.display = 'none'; }, 3000);

            if (data.status === 'success') {
                // Disable all controls
                document.querySelectorAll('.attendance-status').forEach(select => select.disabled = true);
                finalizeBtn.textContent = 'Attendance Finalized';
                finalizeBtn.disabled = true;
                finalizeBtn.classList.remove('btn-success');
                finalizeBtn.classList.add('btn-secondary');
            }
        });
    });
});