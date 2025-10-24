document.addEventListener('DOMContentLoaded', () => {

    // --- DOM elements ---
    const enrollmentCard = document.getElementById('enrollment-card');
    const studentIdInput = document.getElementById('student-id-input');
    const enrollBtn = document.getElementById('enroll-btn');
    const enrollmentMessageBox = document.getElementById('enrollment-message-box');
    
    // Video and Capture Elements
    const videoCard = document.getElementById('video-card');
    const videoFeed = document.getElementById('video-feed');
    const cancelBtn = document.getElementById('cancel-btn');
    const instructionText = document.getElementById('instruction-text');
    const captureProgress = document.getElementById('capture-progress');
    const progressLabel = document.getElementById('progress-label');

    // Train Card Elements
    const trainCard = document.getElementById('train-card');
    const trainModelBtn = document.getElementById('train-model-btn');
    const trainMessageBox = document.getElementById('train-message-box');
    const enrollAnotherBtn = document.getElementById('enroll-another-btn');
    const enrollmentSuccessMessage = document.getElementById('enrollment-success-message');
    
    // Add Student Form Elements
    const addStudentForm = document.getElementById('add-student-form');
    const addStudentMessageBox = document.getElementById('add-student-message-box');
    
    // Notice Elements
    const noticesList = document.querySelector('.notices-list'); // For dismiss functionality

    // Subject Management Elements
    const subjectForm = document.getElementById('add-subject-form');
    const subjectMessageBox = document.getElementById('subject-message-box');
    const subjectsTableBody = document.getElementById('subjects-table-body');
    const editModalEl = document.getElementById('editSubjectModal');
    const editModal = editModalEl ? new bootstrap.Modal(editModalEl) : null;
    const editSubjectMessageBox = document.getElementById('edit-subject-message-box');

    // Attendance Filtering Elements
    const filterForm = document.getElementById('filter-attendance-form');
    const filterMessageBox = document.getElementById('filter-message-box');
    const attendanceTableBody = document.getElementById('attendance-table-body');

    // View Students Elements
    const filterStudentsForm = document.getElementById('filter-students-form');
    const viewStudentsMessageBox = document.getElementById('view-students-message-box');
    const studentTableBody = document.getElementById('student-table-body');

    // --- State variables ---
    let stream; 
    let isCapturing = false;
    const captureInstructions = ["Look Straight", "Look Left", "Look Right", "Look Up", "Look Down"];
    let currentCaptureIndex = 0;

    // ============================================
    // UI State Management
    // ============================================

    function showEnrollmentState() {
        if (addStudentForm) addStudentForm.parentElement.style.display = 'block';
        if (enrollmentCard) enrollmentCard.style.display = 'block';
        if (videoCard) videoCard.style.display = 'none';
        if (trainCard) trainCard.style.display = 'none';
        if (studentIdInput) studentIdInput.value = '';
        if (trainMessageBox) trainMessageBox.style.display = 'none';
    }

    function showCaptureState() {
        if (addStudentForm) addStudentForm.parentElement.style.display = 'none';
        if (enrollmentCard) enrollmentCard.style.display = 'none';
        if (videoCard) videoCard.style.display = 'block';
        if (trainCard) trainCard.style.display = 'none';
    }

    function showTrainState(successMessage) {
        if (addStudentForm) addStudentForm.parentElement.style.display = 'none';
        if (enrollmentCard) enrollmentCard.style.display = 'none';
        if (videoCard) videoCard.style.display = 'none';
        if (trainCard) trainCard.style.display = 'block';
        if (enrollmentSuccessMessage) enrollmentSuccessMessage.textContent = successMessage;
    }


    // ============================================
    // Face Enrollment Logic
    // ============================================

    async function startCamera() {
        try {
            if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
                showEnrollmentMessage("Camera not supported in this browser.", "error");
                return false;
            }
            stream = await navigator.mediaDevices.getUserMedia({ video: true });
            videoFeed.srcObject = stream;
            showCaptureState();
            enrollmentMessageBox.style.display = 'none';
            videoFeed.style.transform = 'scaleX(-1)';
            await new Promise(resolve => videoFeed.onloadedmetadata = resolve);
            return true;
        } catch (err) {
            console.error("Error accessing the camera:", err);
            const message = err.name === 'NotAllowedError' ? "Camera access denied. Please allow permissions." :
                                     err.name === 'NotFoundError' ? "No camera found. Please ensure a camera is connected." :
                                     "Could not start camera.";
            showEnrollmentMessage(message, "error");
            stopCamera();
            return false;
        }
    }

    function stopCamera() {
        if (stream) {
            stream.getTracks().forEach(track => track.stop());
        }
        showEnrollmentState();
        if (videoFeed) videoFeed.srcObject = null;
        isCapturing = false;
        currentCaptureIndex = 0;
    }

    function captureImage() {
        if (!videoFeed || videoFeed.videoWidth === 0 || videoFeed.videoHeight === 0 || !videoFeed.srcObject) {
            console.error("Video feed not ready or has zero dimensions.");
            return null;
        }
        const canvas = document.createElement('canvas');
        canvas.width = videoFeed.videoWidth;
        canvas.height = videoFeed.videoHeight;
        const context = canvas.getContext('2d');
        context.translate(canvas.width, 0);
        context.scale(-1, 1);
        context.drawImage(videoFeed, 0, 0, canvas.width, canvas.height);
        return canvas.toDataURL('image/jpeg', 0.8);
    }

    async function startEnrollmentSequence() {
        if (isCapturing || currentCaptureIndex >= captureInstructions.length) return;

        isCapturing = true;
        const studentId = studentIdInput.value.trim();
        instructionText.textContent = captureInstructions[currentCaptureIndex];
        instructionText.parentElement.style.opacity = 1;

        setTimeout(async () => {
            if (!stream) return;

            const imageData = captureImage();
            if (!imageData) {
                showEnrollmentMessage("Failed to capture image. Please try again.", "error");
                stopCamera();
                return;
            }
            
            const response = await enrollFace(studentId, imageData, currentCaptureIndex + 1, captureInstructions.length);
            
            if (response && response.status !== 'error') {
                const progress = ((currentCaptureIndex + 1) / captureInstructions.length) * 100;
                captureProgress.style.width = `${progress}%`;
                progressLabel.textContent = `Capturing images... (${currentCaptureIndex + 1}/${captureInstructions.length})`;
                
                currentCaptureIndex++;
                isCapturing = false;

                if (currentCaptureIndex < captureInstructions.length) {
                    startEnrollmentSequence();
                } else if (response.status === 'complete') {
                    stopCamera();
                    showTrainState(response.message);
                }
            } else {
                stopCamera();
            }
        }, 2500);
    }

    async function enrollFace(studentId, imageData, imageCount, totalImages) {
        try {
            const response = await fetch('/admin/enroll_face', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ 
                    student_id: studentId, 
                    image_data: imageData,
                    image_count: imageCount,
                    total_images: totalImages
                })
            });
            const result = await response.json();

            if (result.status === 'error') {
                showEnrollmentMessage(result.message, 'error');
            }
            return result;
        } catch (error) {
            console.error("Error during face enrollment:", error);
            showEnrollmentMessage("A network error occurred. Aborting enrollment.", "error");
            return { status: 'error', message: 'Network error' };
        }
    }

    if (enrollBtn) {
        enrollBtn.addEventListener('click', async () => {
            const studentId = studentIdInput.value.trim();
            
            if (studentId.length !== 11) {
                showEnrollmentMessage("Enrollment number must be exactly 11 characters.", "error");
                return;
            }
            
            const response = await fetch(`/admin/check_enrollment_status?enrollment_no=${studentId}`);
            const data = await response.json();

            if (data.status === 'error') {
                showEnrollmentMessage(data.message, 'error');
                return;
            }
            if (data.is_enrolled) {
                showEnrollmentMessage('This student already has face data enrolled. To re-enroll, please delete the student record first.', 'error');
                return;
            }
            
            showEnrollmentMessage("Starting camera...", "info");
            const cameraStarted = await startCamera();
            if (cameraStarted) {
                if (captureProgress) captureProgress.style.width = '0%';
                if (progressLabel) progressLabel.textContent = `Capturing images... (0/${captureInstructions.length})`;
                startEnrollmentSequence();
            }
        });
    }

    if (cancelBtn) {
        cancelBtn.addEventListener('click', () => {
            stopCamera();
            showEnrollmentMessage("Enrollment cancelled.", "warning");
        });
    }

    // ============================================
    // Add Student Logic
    // ============================================
    if (addStudentForm) {
        addStudentForm.addEventListener('submit', async (e) => {
            e.preventDefault();
            const formData = {
                enrollment_no: document.getElementById('new-enrollment-no').value,
                department: document.getElementById('new-department').value,
                year: document.getElementById('new-year').value,
                section: document.getElementById('new-section').value,
                semester: document.getElementById('new-semester').value,
            };

            try {
                const response = await fetch('/admin/add_student', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify(formData)
                });
                const result = await response.json();
                
                if (result.status === 'success') {
                    addStudentForm.reset();
                }
                showMessage(addStudentMessageBox, result.message, result.status);

            } catch (error) {
                console.error("Error adding student:", error);
                showMessage(addStudentMessageBox, "An unexpected network error occurred.", 'error');
            }
        });
    }


    // ============================================
    // Training and Workflow Logic
    // ============================================
    if (trainModelBtn) {
        trainModelBtn.addEventListener('click', async () => {
            trainModelBtn.disabled = true;
            enrollAnotherBtn.disabled = true;
            showTrainMessage("Training model... This may take a moment.", "info");
            try {
                const response = await fetch('/admin/train_model', { method: 'POST' });
                const result = await response.json();
                showTrainMessage(result.message, result.status === 'success' ? 'success' : 'error');

                if (result.status === 'success') {
                    setTimeout(() => {
                        showEnrollmentState();
                    }, 2000); 
                } else {
                    trainModelBtn.disabled = false;
                    enrollAnotherBtn.disabled = false;
                }

            } catch (error) {
                console.error("Error training model:", error);
                showTrainMessage("An error occurred during training.", "error");
                trainModelBtn.disabled = false;
                enrollAnotherBtn.disabled = false;
            }
        });
    }

    if (enrollAnotherBtn) {
        enrollAnotherBtn.addEventListener('click', () => {
            showEnrollmentState();
        });
    }
    
    // ============================================
    // View & Manage Students Logic
    // ============================================
    if (filterStudentsForm) {
        filterStudentsForm.addEventListener('submit', async (e) => {
            e.preventDefault();
            const department = document.getElementById('view-department').value;
            const year = document.getElementById('view-year').value;
            const section = document.getElementById('view-section').value;

            if ((year || section) && !department) {
                showMessage(viewStudentsMessageBox, "Please select a department when filtering by year or section.", 'error');
                return;
            }
            
            const params = new URLSearchParams({ department, year, section });
            if (studentTableBody) studentTableBody.innerHTML = `<tr><td colspan="5" class="text-center">Loading...</td></tr>`;

            try {
                const response = await fetch(`/admin/filter_students?${params.toString()}`);
                const data = await response.json();

                if (data.status === 'success') {
                    if (data.students.length > 0) {
                        if (studentTableBody) studentTableBody.innerHTML = data.students.map(student => `
                            <tr data-student-id="${student.id}">
                                <td>${student.enrollment_no}</td>
                                <td>${student.name || 'N/A'}</td>
                                <td>${student.department} - Year ${student.year} - Sec ${student.section}</td>
                                <td>${student.status}</td>
                                <td>
                                    <button class="btn btn-sm btn-danger delete-student-btn">Delete</button>
                                </td>
                            </tr>
                        `).join('');
                    } else {
                        if (studentTableBody) studentTableBody.innerHTML = `<tr><td colspan="5" class="text-center">No students found for the selected criteria.</td></tr>`;
                    }
                } else {
                    showMessage(viewStudentsMessageBox, data.message, 'error');
                }
            } catch (error) {
                console.error("Error fetching students:", error);
                showMessage(viewStudentsMessageBox, "An unexpected network error occurred.", 'error');
                if (studentTableBody) studentTableBody.innerHTML = `<tr><td colspan="5" class="text-center">An error occurred.</td></tr>`;
            }
        });
    }

    if (studentTableBody) {
        studentTableBody.addEventListener('click', async (event) => {
            const button = event.target.closest('.delete-student-btn');
            if (!button) return;

            const row = button.closest('tr');
            const studentId = row.dataset.studentId;
            const enrollmentNo = row.cells[0].textContent;

            if (confirm(`Are you sure you want to permanently delete student ${enrollmentNo}? This will remove all their data, including face scans.`)) {
                try {
                    const response = await fetch(`/admin/delete_student/${studentId}`, { method: 'POST' });
                    const result = await response.json();

                    if (result.status === 'success') {
                        row.remove();
                        showMessage(viewStudentsMessageBox, result.message, 'success');
                    } else {
                        showMessage(viewStudentsMessageBox, result.message, 'error');
                    }
                } catch (error) {
                    console.error("Error deleting student:", error);
                    showMessage(viewStudentsMessageBox, "An unexpected network error occurred.", 'error');
                }
            }
        });
    }

    // ============================================
    // Other Admin Features
    // ============================================
    
    // --- MODIFIED: Dismiss Notice Logic ---
    if (noticesList) {
        noticesList.addEventListener('click', async (e) => {
            const button = e.target.closest('.delete-notice-btn');
            if (!button) return;

            e.preventDefault();
            if (button.classList.contains('delete')) return;

            const noticeItem = button.closest('.notice-item');
            const noticeId = noticeItem.dataset.noticeId;

            button.classList.add('delete');

            setTimeout(async () => {
                try {
                    // Calls the new dismiss endpoint instead of delete
                    const response = await fetch(`/admin/dismiss_notice/${noticeId}`, { method: 'POST' });
                    const result = await response.json();

                    if (result.status !== 'success') {
                        button.classList.remove('delete');
                        alert(`Error: ${result.message}`);
                    }
                } catch (error) {
                    button.classList.remove('delete');
                    alert('An error occurred. Please try again.');
                }
            }, 1500);

            setTimeout(() => {
                noticeItem.style.transition = 'opacity 0.5s ease';
                noticeItem.style.opacity = '0';
                setTimeout(() => noticeItem.remove(), 500);
            }, 2800);
        });
    }


    // Subject Form
    if (subjectForm) {
        subjectForm.addEventListener('submit', async (event) => {
            event.preventDefault();
            const subjectName = document.getElementById('subject-name').value.trim();
            const code = document.getElementById('code').value.trim();

            if (!subjectName || !code) {
                showSubjectMessage('Please fill out both fields.', 'error');
                return;
            }

            try {
                const response = await fetch('/admin/add-subject', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ subject_name: subjectName, code: code }),
                });
                const data = await response.json();
                if (data.status === 'success') {
                    subjectForm.reset();
                    addSubjectRowToTable(data.subject);
                }
                showSubjectMessage(data.message, data.status === 'success' ? 'success' : 'error');
            } catch (error) {
                console.error('Error:', error);
                showSubjectMessage('An unexpected error occurred.', 'error');
            }
        });
    }

    // Attendance Filter Form
    if (filterForm) {
        filterForm.addEventListener('submit', async (e) => {
            e.preventDefault();
            const formData = new FormData(filterForm);
            const params = new URLSearchParams(formData);

            if (attendanceTableBody) attendanceTableBody.innerHTML = `<tr><td colspan="5" class="text-center">Loading...</td></tr>`;

            try {
                const response = await fetch(`/admin/filter_attendance?${params.toString()}`);
                const data = await response.json();

                if (data.status === 'success') {
                    if (data.attendance.length > 0) {
                        if (attendanceTableBody) attendanceTableBody.innerHTML = data.attendance.map(rec => `
                            <tr>
                                <td>${rec.enrollment_no}</td>
                                <td>${rec.student_name}</td>
                                <td>${rec.subject_name}</td>
                                <td class="status-${(rec.status || 'absent').toLowerCase()}">${rec.status || 'Absent'}</td>
                                <td>${rec.time_slot}</td>
                            </tr>
                        `).join('');
                    } else {
                        if (attendanceTableBody) attendanceTableBody.innerHTML = `<tr><td colspan="5" class="text-center">No attendance records found.</td></tr>`;
                    }
                } else {
                    showMessage(filterMessageBox, data.message, 'error');
                    if (attendanceTableBody) attendanceTableBody.innerHTML = `<tr><td colspan="5" class="text-center">An error occurred.</td></tr>`;
                }
            } catch (error) {
                console.error("Error fetching attendance:", error);
                showMessage(filterMessageBox, "An unexpected network error occurred.", 'error');
                if (attendanceTableBody) attendanceTableBody.innerHTML = `<tr><td colspan="5" class="text-center">An error occurred.</td></tr>`;
            }
        });
    }
    
    // ============================================
    // Utility Functions
    // ============================================
    function showMessage(box, message, type) {
        if (box) {
            box.textContent = message;
            box.className = `message-box alert alert-${type === 'success' ? 'success' : 'danger'}`;
            box.style.display = 'block';
            setTimeout(() => {
                box.style.display = 'none';
            }, 5000);
        }
    }
    
    function showEnrollmentMessage(message, type) { showMessage(enrollmentMessageBox, message, type); }
    function showTrainMessage(message, type) { showMessage(trainMessageBox, message, type); }
    function showSubjectMessage(message, type) { showMessage(subjectMessageBox, message, type); }
    
    function addSubjectRowToTable(subject) {
        const noSubjectsRow = document.getElementById('no-subjects-row');
        if(noSubjectsRow) noSubjectsRow.remove();
        if (subjectsTableBody) {
            const newRow = subjectsTableBody.insertRow();
            newRow.dataset.subjectId = subject.id;
            newRow.innerHTML = `
                <td class="subject-code">${subject.code}</td>
                <td class="subject-name">${subject.name}</td>
                <td class="subject-department">${subject.department}</td>
                <td class="subject-year">${subject.year}</td>
                <td class="subject-semester">${subject.semester}</td>
                <td>
                    <button class="btn btn-sm btn-info edit-subject-btn">Edit</button>
                    <button class="btn btn-sm btn-danger delete-subject-btn">Delete</button>
                </td>
            `;
        }
    }

    // Edit & Delete Subject Logic
    if (subjectsTableBody) {
        subjectsTableBody.addEventListener('click', function(event) {
            const target = event.target;
            const row = target.closest('tr');
            if (!row || !row.dataset.subjectId) return;
            const subjectId = row.dataset.subjectId;

            if (target.classList.contains('delete-subject-btn')) {
                if (confirm('Are you sure you want to delete this subject?')) {
                    fetch(`/admin/delete-subject/${subjectId}`, { method: 'POST' })
                    .then(response => response.json())
                    .then(data => {
                        if (data.status === 'success') {
                            row.remove();
                            showSubjectMessage(data.message, 'success');
                        } else {
                            alert(`Error: ${data.message}`);
                        }
                    })
                    .catch(error => console.error('Error:', error));
                }
            }

            if (target.classList.contains('edit-subject-btn')) {
                document.getElementById('edit-subject-id').value = subjectId;
                document.getElementById('edit-subject-name').value = row.querySelector('.subject-name').textContent;
                document.getElementById('edit-code').value = row.querySelector('.subject-code').textContent;
                if(editModal) editModal.show();
            }
        });
    }

    if (document.getElementById('save-subject-changes-btn')) {
        document.getElementById('save-subject-changes-btn').addEventListener('click', function() {
            const subjectId = document.getElementById('edit-subject-id').value;
            const subjectName = document.getElementById('edit-subject-name').value.trim();
            const code = document.getElementById('edit-code').value.trim();

            if (!subjectName || !code) {
                showMessage(editSubjectMessageBox, 'All fields are required.', 'error');
                return;
            }

            fetch(`/admin/update-subject/${subjectId}`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ subject_name: subjectName, code: code }),
            })
            .then(response => response.json())
            .then(data => {
                if (data.status === 'success') {
                    const row = subjectsTableBody.querySelector(`tr[data-subject-id='${subjectId}']`);
                    row.querySelector('.subject-name').textContent = data.subject.name;
                    row.querySelector('.subject-code').textContent = data.subject.code;
                    row.querySelector('.subject-department').textContent = data.subject.department;
                    row.querySelector('.subject-year').textContent = data.subject.year;
                    row.querySelector('.subject-semester').textContent = data.subject.semester;
                    if(editModal) editModal.hide();
                    showSubjectMessage(data.message, 'success');
                } else {
                    showMessage(editSubjectMessageBox, data.message, 'error');
                }
            })
            .catch(error => {
                console.error('Error:', error);
                showMessage(editSubjectMessageBox, 'An unexpected error occurred.', 'error');
            });
        });
    }
});