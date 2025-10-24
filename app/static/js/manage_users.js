document.addEventListener('DOMContentLoaded', function() {
    const selectAllCheckbox = document.getElementById('select-all-users');
    const userCheckboxes = document.querySelectorAll('.user-checkbox');
    const bulkDeleteBtn = document.getElementById('bulk-delete-btn');
    const bulkDeleteForm = document.getElementById('bulk-delete-form');

    // Function to enable/disable the bulk delete button based on checkbox selection
    function toggleDeleteButton() {
        const anyChecked = Array.from(userCheckboxes).some(cb => cb.checked);
        bulkDeleteBtn.disabled = !anyChecked;
    }

    // Event listener for the "select all" checkbox
    if (selectAllCheckbox) {
        selectAllCheckbox.addEventListener('change', function() {
            userCheckboxes.forEach(checkbox => {
                // Only check/uncheck if it's not disabled (i.e., not the current admin's own account)
                if (!checkbox.disabled) {
                    checkbox.checked = this.checked;
                }
            });
            toggleDeleteButton();
        });
    }

    // Event listeners for individual user checkboxes
    userCheckboxes.forEach(checkbox => {
        checkbox.addEventListener('change', function() {
            // If any individual box is unchecked, uncheck the "select all" box
            if (!this.checked) {
                selectAllCheckbox.checked = false;
            }
            toggleDeleteButton();
        });
    });

    // Confirmation prompt for the bulk delete form submission
    if (bulkDeleteForm) {
        bulkDeleteForm.addEventListener('submit', function(e) {
            const selectedCount = document.querySelectorAll('.user-checkbox:checked').length;
            if (selectedCount === 0) {
                e.preventDefault();
                alert('Please select at least one user to delete.');
                return;
            }
            if (!confirm(`Are you sure you want to delete the ${selectedCount} selected users? This action cannot be undone.`)) {
                e.preventDefault();
            }
        });
    }

    // Initial check in case the page is reloaded with checkboxes already checked
    toggleDeleteButton();
});