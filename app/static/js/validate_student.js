// This script is specifically for the student OTP validation page.
document.addEventListener('DOMContentLoaded', function() {
    const resendLink = document.getElementById('resend-link');
    const cooldownTimer = document.getElementById('cooldown-timer');
    let cooldown = 60; // Cooldown in seconds

    function startCooldown() {
        resendLink.classList.add('disabled');
        let timer = cooldown;
        cooldownTimer.textContent = ` (wait ${timer}s)`;

        const interval = setInterval(() => {
            timer--;
            cooldownTimer.textContent = ` (wait ${timer}s)`;
            if (timer <= 0) {
                clearInterval(interval);
                cooldownTimer.textContent = '';
                resendLink.classList.remove('disabled');
            }
        }, 1000);
    }

    resendLink.addEventListener('click', function(e) {
        e.preventDefault();
        if (this.classList.contains('disabled')) {
            return;
        }
        
        const resendUrl = resendLink.getAttribute('data-url');
        
        fetch(resendUrl, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' }
        })
        .then(response => response.json())
        .then(data => {
            alert(data.message);
            if (data.status === 'success') {
                startCooldown();
            }
        });
    });

    startCooldown();
});