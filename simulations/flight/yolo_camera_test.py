import sys
import time

import cv2
import rclpy

from rclpy.node import Node
from cv_bridge import CvBridge
from sensor_msgs.msg import Image
from ultralytics import YOLO

from camera_interface import CameraInterface


class YOLOCameraTest(Node):

    def __init__(self, world):

        super().__init__('yolo_camera_test')

        self.world = world
        self.bridge = CvBridge()
        self.camera = CameraInterface(self, world)

        # Load pretrained YOLO model
        self.model = YOLO(
            '/home/buhle/Thesis-Project/yolov8n.pt'
        )

        self.frame_count = 0
        self.inference_count = 0

        self.start_time = time.monotonic()
        self.inference_time_total = 0.0

        self.get_logger().info(
            'YOLO model loaded successfully.'
        )

        self.get_logger().info(
            f'Listening to camera from world: {world}'
        )

        self.subscription = self.create_subscription(
            Image,
            self.camera.camera_topic,
            self.image_callback,
            10
        )

    def image_callback(self, msg):

        try:
            # ROS Image -> OpenCV
            frame = self.bridge.imgmsg_to_cv2(
                msg,
                desired_encoding='bgr8'
            )

        except Exception as e:

            self.get_logger().error(
                f'Image conversion failed: {e}'
            )

            return

        self.frame_count += 1

        # Measure YOLO inference time
        start = time.perf_counter()

        results = self.model.predict(
            source=frame,
            verbose=False,
            conf=0.25
        )

        inference_time = time.perf_counter() - start

        self.inference_time_total += inference_time
        self.inference_count += 1

        # Draw YOLO detections
        annotated_frame = results[0].plot()

        # Display
        cv2.imshow(
            'YOLO - Gazebo Camera',
            annotated_frame
        )

        key = cv2.waitKey(1) & 0xFF

        if key == 27:
            rclpy.shutdown()

        # Report every 50 frames
        if self.frame_count % 50 == 0:

            elapsed = time.monotonic() - self.start_time

            camera_fps = self.frame_count / elapsed

            average_inference_ms = (
                self.inference_time_total /
                self.inference_count
            ) * 1000

            inference_fps = (
                1000 / average_inference_ms
                if average_inference_ms > 0
                else 0
            )

            self.get_logger().info(
                f'Frames: {self.frame_count} | '
                f'Camera FPS: {camera_fps:.2f} | '
                f'Inference: {average_inference_ms:.2f} ms | '
                f'YOLO FPS: {inference_fps:.2f}'
            )


def main():

    if len(sys.argv) != 2:

        print(
            'Usage: '
            'python3 yolo_camera_test.py <world>'
        )

        print(
            'Example: '
            'python3 yolo_camera_test.py exp_test'
        )

        return

    world = sys.argv[1]

    rclpy.init()

    node = YOLOCameraTest(world)

    try:

        rclpy.spin(node)

    except KeyboardInterrupt:

        pass

    finally:

        cv2.destroyAllWindows()

        node.destroy_node()

        if rclpy.ok():
            rclpy.shutdown()


if __name__ == '__main__':
    main()