# Smart College Management System

[![Python Version](https://img.shields.io/badge/python-3.x-blue.svg)](https://python.org)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

A modern, secure, and scalable attendance management platform built with Python, Flask, and OpenCV. This system enhances traditional attendance methods with a high-tech solution featuring face recognition and anti-spoofing.

This application is built with a robust three-tier architecture, providing distinct, secure dashboards and functionalities for **Admins**, **Teachers**, and **Students**.

## Core Features

* **Face Recognition Attendance:** Students mark their attendance using a live face scan, verified against their enrolled biometric data.
* **Anti-Spoofing:** A liveness check (using Haar Cascades for eye detection) runs during face scans to prevent the use of photos or videos.
* **Proximity Verification (Conceptual):** A planned anti-cheating feature using Bluetooth Low Energy (BLE) Beacons in classrooms to ensure physical presence.
* **Role-Based Access Control:** Secure, separate dashboards and permissions for Admins, Teachers, and Students.
* **Multi-Step Secure Registration:** A sophisticated, role-aware registration flow with email/OTP validation for Admins and Teachers, and Enrollment Number claiming for Students.
* **Comprehensive Admin Panel:** A full-featured dashboard for managing users, departments, class schedules, and attendance reports.

## Technology Stack

* **Backend:** Python 3, Flask
* **Database:** MySQL
* **Face Recognition:** OpenCV (`cv2`), `numpy`
* **Anti-Spoofing:** OpenCV Haar Cascades
* **Frontend:** HTML5, CSS3, JavaScript (ES6+), Bootstrap 5, FontAwesome
* **Authentication:** Email/Password (`bcrypt`), Google OAuth 2.0
* **Reporting/Data Handling:** `pandas`, `WeasyPrint` (PDF), `ics` (Calendar)

## Features by Role

| Feature | Admin | Teacher | Student |
| :--- | :---: | :---: | :---: |
| Manage Users (Add/Delete) | ✅ | ❌ | ❌ |
| Manage Departments & Subjects | ✅ | ❌ | ❌ |
| Assign Subjects to Teachers | ✅ | ❌ | ❌ |
| Upload Schedules | ✅ | ❌ | ❌ |
| View Reports & Analytics | ✅ | ❌ | ❌ |
| Export Reports (CSV/PDF) | ✅ | ❌ | ❌ |
| View Audit Logs | ✅ | ❌ | ❌ |
| Publish Notices | ✅ | ❌ | ❌ |
| View/Manage Class Attendance | ✅ | ✅ | ✅ *(Own)* |
| Manually Override Attendance | ❌ | ✅ | ❌ |
| Mark Attendance (Face Scan) | ❌ | ❌ | ✅ |
| View Personal Attendance | ❌ | ❌ | ✅ |
| Export Schedule (.ics) | ❌ | ❌ | ✅ |
| Receive Notifications | ❌ | ✅ | ✅ |
| Delete Own Account | ❌ | ✅ | ✅ |

*(✅ = Full Access, ❌ = No Access)*

---

### 👨‍💻 Admin Features

* **Dashboard:** A high-level overview of total student and teacher counts.
* **User Management:**
    * **Pre-register Teachers:** Creates unverified teacher accounts. Teachers must then sign up with the same email, set their password, and verify via OTP.
    * **Delete Users:** Securely delete any user account and their associated data.
* **Student Management:**
    * **Add Student Records:** Creates student profiles (enrollment no, department, etc.) that students "claim" during signup.
    * **Bulk Add Student Records:** Upload a CSV file to create multiple student records at once.
    * **Face Enrollment:** A dedicated interface to capture and enroll a student's face data.
* **Academic Management:**
    * **Manage Departments:** Full CRUD (Create, Read, Update, Delete) for academic departments.
    * **Manage Subjects:** Full CRUD for all subjects, linking them to departments.
    * **Upload Schedules:** Upload a CSV file of the weekly class schedule.
* **Teacher & Subject Assignment:** A UI to link verified teachers to the subjects they teach.
* **Reporting & Analytics:**
    * A dedicated reports page with filtering by date range, department, subject, or student name.
    * Data visualization of attendance statistics.
    * Export functionality for all reports to **CSV** and **PDF**.
* **System Auditing:** A "System Logs" page that displays a chronological log of all important actions.
* **Notice Management:** Ability to publish notices for students.

### 👩‍🏫 Teacher Features

* **Dedicated Teacher Dashboard:** A unique dashboard showing a list of assigned subjects.
* **Attendance Management:**
    * View attendance records for their specific subjects, filtered by date.
    * Manually override or update a student's attendance status (e.g., change 'Absent' to 'Late' or 'Excused').
* **Real-time Notifications:** Bell icon for system updates.
* **Account Management:** Teachers can securely delete their own accounts.

### 🎓 Student Features

* **Dedicated Student Dashboard:** Shows overall attendance stats, daily schedule, notices, and calendar events.
* **Secure Onboarding:**
    1.  Sign up (Name, Email, Password).
    2.  Claim a pre-added student record using their unique Enrollment Number.
    3.  Verify their email via a 6-digit OTP.
* **Mark Attendance:**
    * Button to mark attendance for classes in their daily schedule.
    * Launches webcam for a live face scan with anti-spoofing check.
* **Personalized Attendance Insights:**
    * View "Overall Attendance" percentage.
    * See a detailed percentage breakdown for each subject.
    * **Attendance Calculator:** Shows how many classes are needed to reach 75%.
    * **Detailed View:** Click any subject to see a day-by-day attendance history.
* **Calendar Integration:** Download the class schedule as an `.ics` file for Google Calendar, Outlook, etc.
* **Real-time Notifications:**
    * Bell icon for new notices.
    * Automatic alerts for low attendance.
* **Account Management:** Securely delete their own account (also removes face data and attendance records).

## Key Workflows

### 1. Secure Registration Flow

* **Admin:**
    1.  **Adds Student Record** (Enrollment No, Dept, etc.) -> `students` table.
    2.  **Pre-registers Teacher** (Name, Email, Dept) -> `users` table (`is_verified=0`).
* **Student Signup:**
    1.  Signs up (Name, Email, Password).
    2.  Redirected to Onboarding -> Enters Enrollment No.
    3.  System validates Enrollment No. is unclaimed.
    4.  Sends OTP to Student's Email.
    5.  Student enters OTP -> Account created in `users`, linked to `students`, and logged in.
* **Teacher Signup:**
    1.  Signs up (Name, Email, Password).
    2.  System finds matching unverified teacher account in `users`.
    3.  Sends OTP to Teacher's Email.
    4.  Teacher enters OTP -> Password is set, account is marked `is_verified=1`, logged in.

### 2. Proximity Attendance (Beacon) Workflow [Conceptual]

This is the system's core innovation to prevent remote attendance.

1.  **Setup:** Admin registers `Beacon_ID_ABC` to `Classroom_101`.
2.  **Teacher Action:** Teacher enters `Classroom_101` and clicks "Start Session". The teacher's device scans/selects `Beacon_ID_ABC`.
3.  **Server Action:** Creates a record in `active_attendance_sessions` with `Beacon_ID_ABC` and an expiry time.
4.  **Student Action:** Clicks "Mark Attendance". Browser scans for BLE beacons.
5.  **Verification:** Student's app sends detected `Beacon_ID_ABC` + Face Scan.
6.  **Server Check:** Does the beacon match the active session? Does the face scan match? -> Mark "Present".
7.  **Failure:** A student at home (no beacon) or in the wrong class (wrong beacon) tries to check in. The beacon ID check fails, and the request is rejected.

## Database Schema

Key tables:

* `users`: Stores login info (id, name, email, password_hash, role, department_id, is_verified).
* `students`: Stores student-specific data (id, enrollment_no, department, year, section, semester, user_id \[FK to users]).
* `departments`: College departments (id, name).
* `subjects`: Course subjects (id, code, name, department, year, semester, department_id \[FK to departments]).
* `schedule`: The weekly timetable, linking subjects, sections, and time slots.
* `teacher_subject_assignments`: A join table linking teachers (`users`) to the `subjects` they teach.
* `attendance`: The main transaction table. Stores every record, linking a `user_id` and `subject_id` with a timestamp and status.
* `user_verifications`: Stores OTP codes for account verification (id, user_id, code, expires_at, attempts, resend_after).
* `notifications`: User-specific alerts (id, user_id, message, link, is_read, created_at).
* `dismissed_notices`: Tracks which user dismissed which notice.
* `notices`: General announcements.
* `audit_logs`: Records admin/teacher actions.
* `calendar_events`: Stores holidays, exams, etc.
* `beacons`: Stores registered Bluetooth beacons and their assigned classroom names.
* `active_attendance_sessions`: A temporary table that holds "live" attendance sessions.

## Installation & Setup

1.  **Clone the Repository:**
    ```bash
    git clone <your-repository-url>
    cd <project-directory>
    ```

2.  **Create a Virtual Environment:**
    ```bash
    python -m venv venv
    venv\Scripts\activate  # On Windows
    # source venv/bin/activate  # On macOS/Linux
    ```

3.  **Install Dependencies:**
    ```bash
    pip install Flask flask-mysqldb bcrypt opencv-python numpy pandas WeasyPrint ics python-dotenv requests oauthlib itsdangerous cffi
    ```

4.  **WeasyPrint Installation (Windows):**
    * `WeasyPrint` requires GTK3. Install MSYS2 from [msys2.org](https://www.msys2.org/).
    * Open the **MSYS2 MSYS** terminal and run `pacman -Syu` (you may need to run it twice).
    * Run `pacman -S mingw-w64-x86_64-gtk3 mingw-w64-x86_64-pango`.
    * Add `C:\msys64\mingw64\bin` to your system's PATH environment variables.
    * Restart your terminal/IDE.

5.  **Database Setup:**
    * In MySQL Workbench, create a new database (e.g., `smart_attendance`).
    * Manually create the tables listed in the **Database Schema** section above.

6.  **Environment (`.env` file):**
    * Create a `.env` file in the root of the project.
    * Add your secret keys and configuration:
    ```env
    # Flask Core
    SECRET_KEY=YOUR_OWN_STRONG_SECRET_KEY

    # MySQL Database
    MYSQL_HOST=localhost
    MYSQL_USER=root
    MYSQL_PASSWORD=your_mysql_password
    MYSQL_DB=smart_attendance

    # Mail Configuration (Example for Gmail)
    MAIL_SERVER=smtp.gmail.com
    MAIL_PORT=587
    MAIL_USE_TLS=true
    MAIL_USERNAME=your-email@gmail.com
    MAIL_PASSWORD=your-16-digit-google-app-password

    # Google OAuth
    GOOGLE_CLIENT_ID=YOUR_GOOGLE_CLIENT_ID
    GOOGLE_CLIENT_SECRET=YOUR_GOOGLE_CLIENT_SECRET
    GOOGLE_REDIRECT_URI=http://localhost:5000/login/google/authorized

    # Admin Registration
    ALLOWED_ADMIN_EMAIL=your_admin_email@gmail.com
    ```

7.  **AI Models:**
    * Download Haar Cascade XML files (e.g., `haarcascade_frontalface_default.xml`, `haarcascade_eye.xml`) and place them in the `app/data/` directory.

8.  **Run the Application:**
    ```bash
    python run.py
    ```
    The application will be running at `http://127.0.0.1:5000`.

## Frequently Asked Questions (FAQ)

**Q: How does the anti-spoofing work?**
A: The system uses an OpenCV Haar Cascade classifier during the face scan to detect if eyes are present and open. This acts as a basic liveness check to prevent spoofing with a static photo or simple video loops.

**Q: How do teachers register?**
A: An administrator must first **pre-register** the teacher using their name, email, and department via the "Manage Users" page. The teacher then goes to the public signup page, selects the "Teacher" role, enters their details (using the *exact same email*), and sets their *own* password. They complete the process by verifying their email via a 6-digit OTP code sent to them.

**Q: How do students register?**
A: An administrator must first **add a student record** with their unique Enrollment Number via the "Manage Users" page (either individually or via bulk upload). The student then goes to the public signup page, enters their name, email, and password. They are then redirected to an onboarding page where they must enter their Enrollment Number. If it matches an unclaimed record, an OTP code is sent to their email. After entering the OTP, their account is created and linked to the student record.

**Q: What if face recognition fails?**
A: The system will provide an error message (e.g., "Face not recognized," "Multiple faces detected," or an anti-spoofing failure). The student can try again. If issues persist, the **Teacher** has the ability to log in to their dashboard and manually update the student's attendance status for that class.

**Q: How often does the face recognition model need to be trained?**
A: The model needs to be retrained **every time** a new student's face is successfully enrolled or when a student's record (and associated face data) is deleted. An admin must click the "Train Face Recognition Model" button on the admin dashboard after making these changes.

**Q: Can teachers see attendance for classes they don't teach?**
A: No. Teachers can only view and manage attendance records for the specific subjects they have been assigned by the administrator via the "Assign Subjects" page.

**Q: How does the attendance calculator work?**
A: The student dashboard calculates, for each subject where attendance is below 75%, the minimum number of *consecutive* future classes the student must attend to reach the 75% threshold. It assumes future attendance is 100%.

**Q: What information is included in the exported reports (CSV/PDF)?**
A: The reports include Student Name, Enrollment Number, Department, Subject Name, Attendance Status (Present/Absent/etc.), Attendance Date, and Attendance Time, based on the filters applied by the admin.

**Q: What actions are recorded in the Audit Logs?**
A: The system logs critical actions performed by administrators, such as creating/deleting users and departments, updating teacher assignments, uploading schedules, exporting reports, and retraining the face recognition model.

**Q: What happens when an admin deletes a user?**
A: Deleting a user account (Teacher or Student) is a permanent action. It removes the user's login credentials (`users` table) and cascades to delete all associated data, including their student record (`students` table, if applicable), all their attendance history (`attendance` table), notifications, and any saved face data files.

**Q: Can the 75% attendance threshold be changed?**
A: Currently, the 75% threshold for the student calculator and low-attendance notifications is hardcoded in the `student.py` file. Modifying it would require a code change.

**Q: Is the Bluetooth Beacon feature fully implemented?**
A: No, the Bluetooth Beacon proximity verification is currently a **conceptual feature** outlined in the project documentation. The database schema includes the necessary tables (`beacons`, `active_attendance_sessions`), but the frontend JavaScript (using the Web Bluetooth API) and the corresponding backend logic in the teacher and student routes need to be implemented to make it functional.

**Q: Is the Bluetooth Beacon feature fully implemented?**
A: No, the Bluetooth Beacon proximity verification is currently a **conceptual feature** outlined in the project documentation. The database schema includes the necessary tables (`beacons`, `active_attendance_sessions`), but the frontend JavaScript (using the Web Bluetooth API) and the corresponding backend logic in the teacher and student routes need to be implemented to make it functional.

**Q: Why are beacons needed if there's already face recognition?**
A: Face recognition verifies *who* is marking attendance, while the beacon verifies *where* they are marking it from. This combination prevents students from having someone else mark attendance for them *and* prevents them from marking attendance while outside the designated classroom.

**Q: How does a teacher start a beacon-linked attendance session?**
A: *(Conceptual)* The teacher would log into their dashboard on a mobile device inside the classroom, select their current class, and click "Start Session". Their device would scan for nearby BLE beacons. The teacher selects the correct beacon for that classroom from a list. The server then records this specific beacon ID as the *only* valid one for that class session for a limited time (e.g., 15 minutes).

**Q: How close does a student need to be to the beacon?**
A: *(Conceptual)* Bluetooth Low Energy typically has a range of a few meters up to potentially 50+ meters depending on the beacon's power and environmental factors (walls, interference). The implementation would rely on the student's device successfully detecting the beacon's signal within the classroom.

**Q: Can students fake the beacon signal?**
A: *(Conceptual)* While significantly harder than faking a face scan remotely, spoofing BLE signals is technically possible with specialized hardware and software. However, the system's security relies on the *combination* of factors: the teacher initiating a *time-limited* session linked to a *specific* beacon ID, and the student needing to pass *both* the beacon check and the face scan within that window. This makes successful cheating much more difficult.

**Q: How secure is the attendance if the beacon feature isn't used?**
A: Without the beacon proximity check, the system relies solely on face recognition and the anti-spoofing (liveness detection). While the liveness check helps prevent basic spoofing with photos, more sophisticated attacks (like using a video feed or 3D mask) might bypass it. The main vulnerability without beacons is that a student could potentially mark attendance from anywhere outside the classroom if they can bypass the liveness check.

**Q: How reliable is the current anti-spoofing (eye detection)?**
A: The current Haar Cascade eye detection provides a basic level of liveness checking. It's effective against simple photo attacks but might be fooled by high-quality video or other advanced methods. Upgrading to blink detection using libraries like `dlib` (as mentioned in Future Improvements) would significantly increase security.

**Q: Can teachers or admins misuse the manual attendance override?**
A: All manual overrides performed by teachers are (or should be) recorded in the **Audit Log**. Administrators can review these logs to monitor for any unusual patterns or potential misuse of the override feature, ensuring accountability.

**Q: Where is the sensitive face data stored?**
A: The face enrollment data (likely image files or feature encodings) is stored locally on the server's filesystem, typically within the `app/static/face_data/` directory, organized by student ID. Access control for this directory should be strictly managed at the server level.

## Future Improvements

* **Upgrade Anti-Spoofing:** Implement robust blink detection using `dlib` landmarks to create a state-of-the-art liveness check.

* **Enhance Beacon UX:** Improve the Bluetooth scanning JavaScript to filter for a specific "Service UUID" and remember "paired" devices.