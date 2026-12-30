
document.addEventListener("DOMContentLoaded", () => {
    const dateInput = document.querySelector(
        'input[name="appointment_date"]'
    );

    if (dateInput) {
        const today = new Date();
        const localDate = [
            today.getFullYear(),
            String(today.getMonth() + 1).padStart(2, "0"),
            String(today.getDate()).padStart(2, "0")
        ].join("-");

        dateInput.min = localDate;
    }

    const passwordInput = document.querySelector("#password");
    const passwordToggle = document.querySelector("[data-password-toggle]");

    if (passwordInput && passwordToggle) {
        passwordToggle.addEventListener("click", () => {
            const showPassword = passwordInput.type === "password";
            passwordInput.type = showPassword ? "text" : "password";
            passwordToggle.textContent = showPassword ? "Hide" : "Show";
            passwordToggle.setAttribute(
                "aria-label",
                showPassword ? "Hide password" : "Show password"
            );
            passwordToggle.setAttribute(
                "aria-pressed",
                String(showPassword)
            );
        });
    }
});
