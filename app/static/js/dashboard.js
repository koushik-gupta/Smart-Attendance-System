document.addEventListener('DOMContentLoaded', () => {

    // --- DOM elements ---
    const videoCard = document.getElementById('video-card');
    const videoFeed = document.getElementById('video-feed');
    const cancelBtn = document.getElementById('cancel-btn');
    const attendanceMessageBox = document.getElementById('attendance-message-box');
    const scanInstructions = document.getElementById('scan-instructions');
    const scheduleTableBody = document.getElementById('schedule-table-body');
    const deleteAccountBtn = document.getElementById('delete-account-btn');
    const noticesList = document.querySelector('.notices-list');

    // --- State variables ---
    let stream;
    let scanInterval;
    let currentSubjectId = null;
    let detectedBeaconUuid = null; // NEW: To store the beacon ID
    let isScanning = false;

    /**
     * Shows a message in the main attendance section.
     * @param {string} message The message to display.
     * @param {string} type 'success', 'error', or 'warning'.
     */
    function showAttendanceMessage(message, type) {
        attendanceMessageBox.textContent = message;
        const alertType = type === 'error' ? 'danger' : type;
        attendanceMessageBox.className = `message-box alert alert-${alertType}`;
        attendanceMessageBox.style.display = 'block';
        setTimeout(() => {
            attendanceMessageBox.style.display = 'none';
        }, 5000);
    }

    /**
     * NEW: Scans for a Bluetooth Beacon
     * @returns {Promise<string|null>} The UUID of the detected beacon, or null if failed.
     */
    async function scanForBeacon() {
        if (!navigator.bluetooth) {
            showAttendanceMessage("Bluetooth is not available on this browser. Please use Chrome or Edge.", "error");
            return null;
        }

        try {
            showAttendanceMessage('Verifying location... Please approve the Bluetooth request.', 'info');
            
            const device = await navigator.bluetooth.requestDevice({
                acceptAllDevices: true,
                optionalServices: ['battery_service']
            });
            
            console.log('Found beacon:', device.name, 'ID:', device.id);
            return device.id;

        } catch (error) {
            console.error('Bluetooth Scan Error:', error);
            const message = error.name === 'NotFoundError' ? 'Scan cancelled. No device selected.' : 'Could not connect to beacon. Please ensure Bluetooth is on.';
            showAttendanceMessage(message, 'danger');
            return null;
        }
    }

    /**
     * Starts the camera video feed.
     * @returns {Promise<boolean>} True if the camera started, false otherwise.
     */
    async function startCamera() {
        try {
            if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
                showAttendanceMessage("Camera not supported in this browser.", "error");
                return false;
            }
            stream = await navigator.mediaDevices.getUserMedia({ video: true });
            videoFeed.srcObject = stream;
            videoCard.style.display = 'block';
            attendanceMessageBox.style.display = 'none';
            videoFeed.style.transform = 'scaleX(-1)'; // Mirror effect
            await new Promise(resolve => videoFeed.onloadedmetadata = resolve);
            return true;
        } catch (err) {
            console.error("Error accessing the camera:", err);
            const message = err.name === 'NotAllowedError' ? "Camera access denied. Please allow permissions." :
                            err.name === 'NotFoundError' ? "No camera found. Please ensure a camera is connected." :
                            "Could not start camera.";
            showAttendanceMessage(message, "error");
            return false;
        }
    }

    /**
     * Stops the camera and the scanning process.
     */
    function stopCameraAndScan() {
        clearInterval(scanInterval);
        scanInterval = null;
        isScanning = false;
        if (stream) {
            stream.getTracks().forEach(track => track.stop());
        }
        videoCard.style.display = 'none';
        videoFeed.srcObject = null;
        scanInstructions.textContent = 'Look Straight';
    }

    /**
     * Captures a single frame from the video feed.
     * @returns {string} A base64 encoded image data URL.
     */
    function captureImage() {
        const canvas = document.createElement('canvas');
        canvas.width = videoFeed.videoWidth;
        canvas.height = videoFeed.videoHeight;
        const context = canvas.getContext('2d');
        context.translate(canvas.width, 0);
        context.scale(-1, 1);
        context.drawImage(videoFeed, 0, 0, canvas.width, canvas.height);
        return canvas.toDataURL('image/jpeg', 0.8);
    }

    /**
     * The main function for the automatic face scanning loop.
     */
    async function scanAndMarkAttendance() {
        if (isScanning || videoFeed.readyState < 4) return;

        isScanning = true;
        scanInstructions.textContent = 'Processing...';
        const imageData = captureImage();

        try {
            const response = await fetch(window.MARK_ATTENDANCE_URL, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    subject_id: currentSubjectId,
                    image_data: imageData,
                    beacon_uuid: detectedBeaconUuid // NEW: Send the beacon ID with the request
                })
            });

            const result = await response.json();

            if (result.status === 'success' || result.status === 'warning') {
                stopCameraAndScan();
                showAttendanceMessage(result.message, result.status);
                if (result.status === 'success') {
                    updateUIAfterSuccess(currentSubjectId);
                }
            } else {
                scanInstructions.textContent = result.message; // Show error (e.g., face not matched)
            }
        } catch (error) {
            console.error("Error during attendance scan:", error);
            scanInstructions.textContent = 'An error occurred. Retrying...';
        } finally {
            isScanning = false; // Allow the next scan attempt
        }
    }

    /**
     * Updates the table row after attendance is successfully marked.
     * @param {string} subjectId The ID of the subject that was marked.
     */
    function updateUIAfterSuccess(subjectId) {
        const row = scheduleTableBody.querySelector(`tr[data-subject-id='${subjectId}']`);
        if (!row) return;

        const statusCell = row.querySelector('.status-cell');
        const actionCell = row.querySelector('td:last-child');

        statusCell.textContent = 'Present';
        statusCell.className = 'status-cell status-present';
        
        actionCell.innerHTML = '<span class="badge bg-success">Marked</span>';
    }


    // --- Event Listeners ---

    if (scheduleTableBody) {
        scheduleTableBody.addEventListener('click', async (event) => {
            const button = event.target.closest('.mark-attendance-btn');
            if (!button || button.disabled) {
                return;
            }
        
            currentSubjectId = button.dataset.subjectId;
            const subjectName = button.dataset.subjectName;
            
            // --- NEW BEACON LOGIC ---
            // 1. Scan for beacon first
            detectedBeaconUuid = await scanForBeacon();

            if (!detectedBeaconUuid) {
                // If the beacon scan fails or is cancelled, do not proceed.
                // The scanForBeacon function will have already shown an error message.
                return; 
            }

            // 2. If beacon is found, then start the camera
            showAttendanceMessage(`Beacon verified! Starting camera for ${subjectName}...`, 'info');
            const cameraStarted = await startCamera();
            if (cameraStarted) {
                // 3. Start the face scanning loop
                scanInterval = setInterval(scanAndMarkAttendance, 2500);
            }
        });
    }

    if (cancelBtn) {
        cancelBtn.addEventListener('click', () => {
            stopCameraAndScan();
            showAttendanceMessage("Attendance cancelled.", "warning");
        });
    }

    // --- NEW: Dismiss Notice Logic ---
    if (noticesList) {
        noticesList.addEventListener('click', async (e) => {
            const button = e.target.closest('.delete-notice-btn');
            if (!button) return;

            e.preventDefault();
            if (button.classList.contains('delete')) return; // Prevent multiple clicks

            const noticeItem = button.closest('.notice-item');
            const noticeId = noticeItem.dataset.noticeId;

            button.classList.add('delete'); // Start animation

            setTimeout(async () => {
                try {
                    const response = await fetch(`/student/dismiss_notice/${noticeId}`, { method: 'POST' });
                    const result = await response.json();

                    if (result.status !== 'success') {
                        button.classList.remove('delete');
                        alert(`Error: ${result.message}`); // A custom modal would be better
                    }
                } catch (error) {
                    button.classList.remove('delete');
                    alert('A network error occurred. Please try again.');
                }
            }, 1500);

            // Remove the element from the page after the animation finishes
            setTimeout(() => {
                noticeItem.style.transition = 'opacity 0.5s ease';
                noticeItem.style.opacity = '0';
                setTimeout(() => noticeItem.remove(), 500);
            }, 2800);
        });
    }

    // --- Delete Account Logic ---
    if (deleteAccountBtn) {
        deleteAccountBtn.addEventListener('click', () => {
            const confirmation = confirm('Are you sure you want to permanently delete your account? This will remove all your attendance data and face scans. This action cannot be undone.');
            
            if (confirmation) {
                // If user confirms, create and submit a form to the delete route
                const form = document.createElement('form');
                form.method = 'POST';
                form.action = '/student/delete_account';
                
                document.body.appendChild(form);
                form.submit();
            }
        });
    }
});
