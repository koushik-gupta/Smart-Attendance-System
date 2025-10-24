// app/static/js/notifications.js

document.addEventListener('DOMContentLoaded', function() {
    // These URLs are made available by a script tag in the base.html template
    const API_URL = window.NOTIFICATIONS_API_URL;
    const MARK_READ_URL = window.NOTIFICATIONS_MARK_READ_URL;

    const bell = document.getElementById('notification-bell');
    const countBadge = document.getElementById('notification-count');
    const dropdown = document.getElementById('notifications-dropdown');
    const list = document.getElementById('notifications-list');

    if (!bell) {
        // If the bell doesn't exist on this page, do nothing.
        return;
    }

    function fetchNotifications() {
        fetch(API_URL)
            .then(response => response.json())
            .then(data => {
                if (data.status === 'success' && data.notifications.length > 0) {
                    countBadge.textContent = data.notifications.length;
                    countBadge.style.display = 'block';
                    list.innerHTML = ''; // Clear old notifications
                    data.notifications.forEach(n => {
                        const item = document.createElement('a');
                        item.href = n.link || '#';
                        item.className = 'notification-item';
                        item.dataset.id = n.id;
                        item.innerHTML = `
                            <p class="mb-1">${n.message}</p>
                            <small>${new Date(n.created_at + ' UTC').toLocaleString()}</small>
                        `;
                        list.appendChild(item);
                    });
                } else {
                    countBadge.style.display = 'none';
                    list.innerHTML = '<div class="text-center p-3 text-muted">No new notifications.</div>';
                }
            })
            .catch(error => console.error('Error fetching notifications:', error));
    }

    bell.addEventListener('click', function() {
        dropdown.style.display = dropdown.style.display === 'block' ? 'none' : 'block';
    });

    list.addEventListener('click', function(e) {
        const item = e.target.closest('.notification-item');
        if (item) {
            e.preventDefault(); // Prevent navigation if it's just a mark-as-read action
            const notificationId = item.dataset.id;
            
            fetch(MARK_READ_URL, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ notification_id: notificationId })
            }).then(() => {
                // Only navigate if there is a valid link
                if (item.href && item.href !== window.location.href + '#') {
                    window.location.href = item.href;
                }
                // Optimistically remove from view
                item.remove();
                const currentCount = parseInt(countBadge.textContent || '0') - 1;
                if (currentCount > 0) {
                    countBadge.textContent = currentCount;
                } else {
                    countBadge.style.display = 'none';
                    list.innerHTML = '<div class="text-center p-3 text-muted">No new notifications.</div>';
                }
            });
        }
    });

    // Close dropdown if clicking outside
    document.addEventListener('click', function(e) {
        if (!bell.contains(e.target) && !dropdown.contains(e.target)) {
            dropdown.style.display = 'none';
        }
    });

    // Fetch notifications on page load and then every 60 seconds
    fetchNotifications();
    setInterval(fetchNotifications, 60000);
});
