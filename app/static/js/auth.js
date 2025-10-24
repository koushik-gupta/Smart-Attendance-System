// Get the DOM elements
const container = document.getElementById('container');
const registerBtn = document.getElementById('register');
const loginBtn = document.getElementById('login');
const roleRadios = document.querySelectorAll('input[name="role"]');
const socialLinks = document.querySelectorAll('.social-signup-link');

// Define the base URLs for social sign-up. These will be read from the HTML.
const baseUrls = {
    google: '',
    facebook: ''
};

// Function to update the social signup links with the selected role.
function updateSocialLinks() {
    const selectedRole = document.querySelector('input[name="role"]:checked');
    if (selectedRole) {
        const roleValue = selectedRole.value;
        socialLinks.forEach(link => {
            const provider = link.dataset.provider;
            // Use the base URL from the data attribute on the link.
            const newUrl = link.dataset.baseUrl;
            if (newUrl) {
                 // Construct the new URL with the role parameter.
                link.href = `${newUrl}?role=${roleValue}`;
            }
        });
    }
}

// Event listener for the "Register" button to toggle the active class
registerBtn.addEventListener('click', () => {
    container.classList.add('active');
});

// Event listener for the "Login" button to toggle the active class
loginBtn.addEventListener('click', () => {
    container.classList.remove('active');
});

// Add a change event listener to each radio button in the role selector.
roleRadios.forEach(radio => {
    radio.addEventListener('change', updateSocialLinks);
});

// Call the update function on initial page load to ensure the links are correct
// based on the default selected role.
document.addEventListener('DOMContentLoaded', () => {
    // Read the base URLs from the data attributes on DOMContentLoaded.
    // This ensures Flask has already rendered the Jinja tags.
    socialLinks.forEach(link => {
        const provider = link.dataset.provider;
        if (link.dataset.baseUrl) {
            baseUrls[provider] = link.dataset.baseUrl;
        }
    });
    updateSocialLinks();
});
