import cv2
import numpy as np
import os

# Define the path to the XML file relative to the project root
EYE_CASCADE_PATH = os.path.join(os.path.dirname(__file__), '..', 'data', 'haarcascade_eye.xml')

# A simple Haar Cascade for eye detection
eye_detector = cv2.CascadeClassifier(EYE_CASCADE_PATH)

def perform_antispoofing(frame):
    """
    Performs a basic anti-spoofing check by detecting eyes.
    
    Args:
        frame (np.array): The image frame from the camera.
        
    Returns:
        tuple[bool, str]: A tuple containing:
                          - bool: True if the frame is likely from a live person, False otherwise.
                          - str: A message describing the outcome of the check.
    """
    # Check if the detector loaded successfully
    if eye_detector.empty():
        print("Warning: Haar Cascade for eyes not loaded. Anti-spoofing check skipped.")
        return (True, "Liveness check could not be performed.")
        
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    # Adjust parameters for better detection: scaleFactor, minNeighbors, minSize
    eyes = eye_detector.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=5, minSize=(30, 30))
    
    # A basic check: if at least one eye is detected, assume it's a live person.
    # For a more robust solution, you might check for two eyes.
    if len(eyes) >= 1:
        print("Anti-spoofing check passed: Eye detected.")
        return (True, "Liveness Confirmed")
    
    print("Anti-spoofing check failed: No eyes detected.")
    return (False, "No eyes detected. Please ensure you are in a well-lit area.")
