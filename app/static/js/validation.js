// Rendered safely as a JS literal. If 'cooldown' missing, default to 60.
    let cooldown = Number("{{ cooldown | default(60) }}");
    if (isNaN(cooldown) || cooldown < 0) cooldown = 0;

    let timer;

    function applyCooldown(seconds) {
      const btn = document.getElementById('resendBtn');
      btn.disabled = true;
      btn.classList.add("disabled-btn");

      let timeLeft = Math.floor(seconds);
      btn.innerText = `Resend Code (${timeLeft}s)`;

      timer = setInterval(() => {
        timeLeft--;
        if (timeLeft > 0) {
          btn.innerText = `Resend Code (${timeLeft}s)`;
        } else {
          clearInterval(timer);
          btn.innerText = "Resend Code";
          btn.disabled = false;
          btn.classList.remove("disabled-btn");
        }
      }, 1000);
    }

    function resendCode() {
      const btn = document.getElementById('resendBtn');
      btn.disabled = true;
      btn.innerText = "Resending...";

      fetch("{{ url_for('auth.resend_admin_code') }}", {
        method: "POST",
        headers: { "X-Requested-With": "XMLHttpRequest" }
      })
      .then(async (res) => {
        const data = await res.json().catch(() => ({}));
        if (!res.ok) {
          alert(data.message || "Please wait before resending.");
          // If server returned remaining time in message, you could parse it.
          // Re-apply a default cooldown to be safe:
          applyCooldown(60);
          return;
        }
        alert(data.message || "Code resent. Check your email.");
        applyCooldown(60);
      })
      .catch(() => {
        alert("Something went wrong. Try again.");
        btn.disabled = false;
        btn.innerText = "Resend Code";
      });
    }

    // Start cooldown on load if there's remaining seconds from server
    if (cooldown > 0) {
      applyCooldown(cooldown);
    }