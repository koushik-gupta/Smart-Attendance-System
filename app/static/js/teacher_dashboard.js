document.addEventListener('DOMContentLoaded', function () {
    const messageBox = document.getElementById('session-message-box');
    const startSessionButtons = document.querySelectorAll('.start-session-btn');

    // Helper function to display messages to the teacher
    function showMessage(message, type = 'info') {
        messageBox.textContent = message;
        messageBox.className = `message-box alert alert-${type}`;
        messageBox.style.display = 'block';
        setTimeout(() => {
            messageBox.style.display = 'none';
        }, 5000);
    }

    // Function to handle the Bluetooth beacon scan
    async function scanForBeacon() {
        if (!navigator.bluetooth) {
            showMessage('Web Bluetooth is not available on this browser. Please use Chrome or Edge.', 'danger');
            return null;
        }

        try {
            showMessage('Scanning for classroom beacon...', 'info');
            
            const device = await navigator.bluetooth.requestDevice({
                acceptAllDevices: true,
                optionalServices: ['battery_service'] // A common service to discover devices
            });

            // For this project, the device.id is a great unique identifier.
            // In a real product, you'd scan for a specific service UUID.
            console.log('Found device:', device.name, 'ID:', device.id);
            return device.id;

        } catch (error) {
            console.error('Bluetooth Scan Error:', error);
            if (error.name === 'NotFoundError') {
                showMessage('No Bluetooth devices found. Make sure the beacon is active.', 'warning');
            } else {
                showMessage('Could not connect to beacon. Please ensure Bluetooth is enabled and permissions are granted.', 'danger');
            }
            return null;
        }
    }

    // Add click event listener to all "Start Session" buttons
    startSessionButtons.forEach(button => {
        button.addEventListener('click', async function () {
            this.disabled = true;
            this.querySelector('.btn-text').textContent = 'Scanning...';

            const subjectId = this.dataset.subjectId;
            const section = this.dataset.section;

            // 1. Scan for the beacon
            const beaconUuid = await scanForBeacon();
            
            if (!beaconUuid) {
                // If scan fails or is cancelled, re-enable the button
                this.disabled = false;
                this.querySelector('.btn-text').textContent = 'Start Session';
                return;
            }

            // 2. Send the beacon UUID to the server to start the session
            try {
                const response = await fetch(window.START_SESSION_URL, {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({
                        subject_id: subjectId,
                        section: section,
                        beacon_uuid: beaconUuid
                    })
                });

                const data = await response.json();

                if (data.status === 'success') {
                    showMessage(data.message, 'success');
                    this.querySelector('.btn-text').textContent = 'Session Live';
                    this.classList.remove('btn-success');
                    this.classList.add('btn-secondary');
                    // Optionally, start a countdown timer
                } else {
                    showMessage(data.message, 'danger');
                    this.disabled = false;
                    this.querySelector('.btn-text').textContent = 'Start Session';
                }

            } catch (error) {
                showMessage('A network error occurred. Please try again.', 'danger');
                this.disabled = false;
                this.querySelector('.btn-text').textContent = 'Start Session';
            }
        });
    });
});