import cv2

IMAGE_PATH = "datasets/raw/test_000001.png"
LABEL_PATH = "datasets/annotations/test.txt"
OUTPUT_PATH = "datasets/processed/ground_truth_test.png"

image = cv2.imread(IMAGE_PATH)

if image is None:
    raise RuntimeError(f"Could not load image: {IMAGE_PATH}")

height, width = image.shape[:2]

with open(LABEL_PATH, "r") as file:
    for line in file:
        parts = line.strip().split()

        if len(parts) != 5:
            continue

        class_id, x, y, w, h = map(float, parts)

        x_center = x * width
        y_center = y * height
        box_width = w * width
        box_height = h * height

        x1 = int(x_center - box_width / 2)
        y1 = int(y_center - box_height / 2)
        x2 = int(x_center + box_width / 2)
        y2 = int(y_center + box_height / 2)

        cv2.rectangle(
            image,
            (x1, y1),
            (x2, y2),
            (0, 255, 0),
            2,
        )

        cv2.putText(
            image,
            f"class {int(class_id)}",
            (x1, max(y1 - 5, 15)),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.5,
            (0, 255, 0),
            1,
        )

cv2.imwrite(OUTPUT_PATH, image)

print(f"Saved verification image:")
print(OUTPUT_PATH)
