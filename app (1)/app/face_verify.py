import face_recognition
import pickle
import cv2

def verify_face(image_path):

    with open("trainer/encodings.pickle", "rb") as f:
        data = pickle.load(f)

    image = cv2.imread(image_path)
    rgb = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)

    boxes = face_recognition.face_locations(rgb)
    encodings = face_recognition.face_encodings(rgb, boxes)

    for encoding in encodings:

        matches = face_recognition.compare_faces(data["encodings"], encoding, tolerence=0.45)

        if True in matches:

            matchedIdxs = [i for (i, b) in enumerate(matches) if b]
            name = data["names"][matchedIdxs[0]]

            return name

    return None