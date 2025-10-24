document.getElementById("resetForm").addEventListener("submit", async function (e) {
      e.preventDefault();

      const btn = document.getElementById("resetBtn");
      const msg = document.getElementById("resetMessage");
      const err = document.getElementById("errorMessage");
      const email = document.getElementById("emailInput").value;

      btn.classList.add("loading");
      msg.style.display = "none";
      err.style.display = "none";

      try {
        const res = await fetch("{{ url_for('auth.forgot_password') }}", {
          method: "POST",
          headers: {
            "Content-Type": "application/x-www-form-urlencoded",
            "X-Requested-With": "XMLHttpRequest"
          },
          body: new URLSearchParams({ email })
        });

        const data = await res.json();

        btn.classList.remove("loading");
        if (data.success) {
          btn.textContent = "Resend Reset Link";
          msg.textContent = "✅ " + data.message;
          msg.style.display = "block";
        } else {
          err.textContent = data.message || "Something went wrong.";
          err.style.display = "block";
        }
      } catch (error) {
        btn.classList.remove("loading");
        err.textContent = "Network error, please try again.";
        err.style.display = "block";
      }
    });