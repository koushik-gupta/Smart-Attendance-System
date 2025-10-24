import cv2
import numpy as np
import os
import shutil # Import the shutil module for directory operations

# Define the path where enrolled faces will be stored
DATA_PATH = "app/static/face_data"

# Define the path to the trained model file
MODEL_PATH = "app/static/face_data/trained_model.yml"

# Initialize a face recognizer model
face_recognizer = cv2.face.LBPHFaceRecognizer_create()

# --- Initialize multiple Haar Cascade detectors ---
# Main detector for frontal faces
FRONTAL_FACE_CASCADE_PATH = os.path.join(os.path.dirname(__file__), '..', 'data', 'haarcascade_frontalface_default.xml')
frontal_face_detector = cv2.CascadeClassifier(FRONTAL_FACE_CASCADE_PATH)

# Secondary detector for side profiles
PROFILE_FACE_CASCADE_PATH = os.path.join(os.path.dirname(__file__), '..', 'data', 'haarcascade_profileface.xml')
profile_face_detector = cv2.CascadeClassifier(PROFILE_FACE_CASCADE_PATH)


def train_model():
    """
    Trains the LBPH recognizer model on the enrolled face data.
    If no student face folders are found, the existing trained model is deleted.
    """
    faces = []
    labels = []

    # Get a list of all student folders (directories)
    try:
        student_folders = [f for f in os.listdir(DATA_PATH) if os.path.isdir(os.path.join(DATA_PATH, f))]
    except FileNotFoundError:
        student_folders = []
    
    # Check if there are any student folders to train on.
    # This is the core fix for the "last account deleted" edge case.
    if not student_folders:
        print("No student face data found. Checking if old model needs to be deleted.")
        if os.path.exists(MODEL_PATH):
            os.remove(MODEL_PATH)
            print("Old trained model deleted successfully.")
        return False # Return False as no model was trained

    # Proceed with training if student folders exist
    for student_folder in student_folders:
        try:
            student_id = int(student_folder)
        except ValueError:
            continue

        student_path = os.path.join(DATA_PATH, student_folder)

        for img_name in os.listdir(student_path):
            img_path = os.path.join(student_path, img_name)
            img = cv2.imread(img_path, cv2.IMREAD_GRAYSCALE)

            if img is not None:
                faces.append(img)
                labels.append(student_id)

    if not faces:
        print("No faces to train on. Deleting old model.")
        if os.path.exists(MODEL_PATH):
            os.remove(MODEL_PATH)
            print("Old trained model deleted successfully.")
        return False

    face_recognizer.train(faces, np.array(labels))
    face_recognizer.write(MODEL_PATH)
    print("Model trained and saved.")
    return True


def recognize_face(frame, student_id_to_match):
    """
    Detects a face in the frame and tries to recognize it using the trained model.
    """
    if not os.path.exists(MODEL_PATH):
        print("Error: Trained model file not found.")
        return (False, "Model not trained. Please contact admin.")

    face_recognizer.read(MODEL_PATH)

    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    faces = frontal_face_detector.detectMultiScale(gray, 1.3, 5)

    if len(faces) == 0:
        print("No face detected in the frame.")
        return (False, "No face was detected.")

    for (x, y, w, h) in faces:
        face_roi = gray[y:y+h, x:x+w]
        label, confidence = face_recognizer.predict(face_roi)
        print(f"Detected face with confidence: {confidence}, predicted label: {label}")

        if label == student_id_to_match and confidence < 100:
            print("Face recognized and matched successfully.")
            return (True, "Face Matched")

    print("Face not recognized or did not match the expected student ID.")
    return (False, "Face does not match your profile.")


def enroll_face(frame, student_id, image_count):
    """
    Detects a face, checks for duplicates if it's the first image, and saves it.
    
    Returns:
        tuple[bool, str]: (True, "Success message") or (False, "Error message").
    """
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    
    faces = frontal_face_detector.detectMultiScale(gray, 1.3, 5)
    if len(faces) == 0:
        faces = profile_face_detector.detectMultiScale(gray, 1.3, 5)

    if len(faces) == 0:
        return (False, "No face detected for enrollment by any detector.")

    (x, y, w, h) = faces[0]
    face_img = gray[y:y+h, x:x+w]

    # --- MODIFIED: Duplicate check with a more lenient threshold and better logging ---
    if image_count == 1:
        if os.path.exists(MODEL_PATH):
            face_recognizer.read(MODEL_PATH)
            label, confidence = face_recognizer.predict(face_img)
            
            # Print detailed debug info to the console
            print(f"--- DUPLICATE CHECK ---")
            print(f"   > New Student ID: {student_id}")
            print(f"   > Predicted Match ID: {label}")
            print(f"   > Confidence Score: {confidence} (Lower is better)")
            
            # A lower confidence score means a stronger match.
            # Increased threshold to 80. A value below this is a reasonably strong match.
            if confidence < 80 and label != student_id:
                error_msg = f"DUPLICATE DETECTED: This face is already enrolled for user ID: {label}."
                print(error_msg)
                return (False, error_msg)
            else:
                print(f"   > Result: No duplicate detected. Proceeding with enrollment.")
                print(f"-----------------------")

    student_dir = os.path.join(DATA_PATH, str(student_id))

    if image_count == 1 and os.path.exists(student_dir):
        shutil.rmtree(student_dir)
    
    os.makedirs(student_dir, exist_ok=True)

    file_path = os.path.join(student_dir, f"{image_count}.jpg")
    cv2.imwrite(file_path, face_img)

    print(f"Face image saved to {file_path}")
    return (True, "Face image saved successfully.")
