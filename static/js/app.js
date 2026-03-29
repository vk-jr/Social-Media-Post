// Global utility functions for PostGen

document.addEventListener('DOMContentLoaded', function() {
    // Add current page highlight to sidebar
    const currentPath = window.location.pathname;
    document.querySelectorAll('.sidebar-link').forEach(link => {
        if (link.getAttribute('href') === currentPath) {
            link.classList.add('active');
        }
    });
});
