document.addEventListener("DOMContentLoaded", function () {
    const themeToggle = document.getElementById("themeToggle");
    const htmlElement = document.documentElement;

    // Load saved theme or use light theme by default.
    const savedTheme = localStorage.getItem("movieReviewTheme") || "light";

    htmlElement.setAttribute("data-bs-theme", savedTheme);

    // Update button label.
    function updateButtonLabel(theme) {
        if (!themeToggle) {
            return;
        }

        themeToggle.textContent =
            theme === "dark" ? "Light Mode" : "Dark Mode";
    }

    updateButtonLabel(savedTheme);

    // Toggle between light and dark themes.
    if (themeToggle) {
        themeToggle.addEventListener("click", function () {
            const currentTheme =
                htmlElement.getAttribute("data-bs-theme");

            const newTheme =
                currentTheme === "dark" ? "light" : "dark";

            htmlElement.setAttribute("data-bs-theme", newTheme);

            localStorage.setItem("movieReviewTheme", newTheme);

            updateButtonLabel(newTheme);
        });
    }
});