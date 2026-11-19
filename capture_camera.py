import os
import cv2
import rclpy

from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import Image
from cv_bridge import CvBridge

OUTPUT_DIR = "external_validation/simreal_case_01/captures"
TARGET_FRAMES = 30

class CameraCapture(Node):
    def __init__(self):
        super().__init__("camera_capture")
        self.bridge = CvBridge()
        self.count = 0

        os.makedirs(OUTPUT_DIR, exist_ok=True)

        self.subscription = self.create_subscription(
            Image,
            "/sim2real/camera/image",
            self.callback,
            qos_profile_sensor_data
        )

        self.get_logger().info("Waiting for camera frames...")

    def callback(self, msg):
        if self.count >= TARGET_FRAMES:
            return

        try:
            image = self.bridge.imgmsg_to_cv2(
                msg, desired_encoding="rgb8"
            )
            image = cv2.cvtColor(image, cv2.COLOR_RGB2BGR)

            self.count += 1
            filename = f"frame_{self.count:04d}.png"
            path = os.path.join(OUTPUT_DIR, filename)

            cv2.imwrite(path, image)

            self.get_logger().info(
                f"Saved {self.count}/{TARGET_FRAMES}: {filename}"
            )

            if self.count == TARGET_FRAMES:
                self.get_logger().info("Capture complete.")
                rclpy.shutdown()

        except Exception as error:
            self.get_logger().error(str(error))


def main():
    rclpy.init()
    node = CameraCapture()

    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        if rclpy.ok():
            rclpy.shutdown()
        node.destroy_node()


if __name__ == "__main__":
    main()
