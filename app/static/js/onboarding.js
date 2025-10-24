// A mapping of years to valid semesters.
const semestersByYear = {
    '1': [1, 2],
    '2': [3, 4],
    '3': [5, 6],
    '4': [7, 8]
};

// Function to update the semester options based on the selected year.
function updateSemesters() {
    const yearSelect = document.getElementById('year');
    const semesterSelect = document.getElementById('semester');
    
    const selectedYear = yearSelect.value;
    const validSemesters = semestersByYear[selectedYear] || [];
    
    // Clear existing options
    semesterSelect.innerHTML = '';
    
    // Add a default placeholder option if no year is selected.
    const placeholderOption = document.createElement('option');
    placeholderOption.value = "";
    placeholderOption.text = "-- Select Semester --";
    placeholderOption.disabled = true;
    placeholderOption.selected = true;
    semesterSelect.appendChild(placeholderOption);

    // Add new options based on the selected year.
    validSemesters.forEach(sem => {
        const option = document.createElement('option');
        option.value = sem;
        option.text = `${sem}th Semester`;
        semesterSelect.appendChild(option);
    });

    // Handle the case of updating an existing student's profile by
    // checking for a pre-filled semester value from the Flask backend.
    const existingSemester = semesterSelect.dataset.existingSemester;
    if (existingSemester) {
        semesterSelect.value = existingSemester;
    }
}

// Add an event listener to run the update function when the DOM is ready.
document.addEventListener('DOMContentLoaded', function () {
    const yearSelect = document.getElementById('year');
    
    // Listen for changes on the year dropdown to update semesters dynamically.
    yearSelect.addEventListener('change', updateSemesters);

    // Call the function on page load to initialize the semester dropdown
    // based on the initially selected year.
    updateSemesters();
});
