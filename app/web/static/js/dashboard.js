// Minimal JS for search functionality
document.addEventListener("DOMContentLoaded", function () {
    // Auto-submit search form on filter change
    var filters = document.querySelectorAll(".auto-submit");
    filters.forEach(function (el) {
        el.addEventListener("change", function () {
            this.form.submit();
        });
    });
});
