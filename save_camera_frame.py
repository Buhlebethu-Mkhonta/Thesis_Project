import rclpy
from rclpy.node import Node
from sensor_msgs.msg import Image
from cv_bridge import CvBridge
import cv2


class CameraSaver(Node):

    def __init__(self):
        super().__init__("camera_saver")

        self.bridge = CvBridge()
        self.subscription = self.create_subscription(
            Image,
            "/world/exp_test/model/x500_mono_cam_down_0/link/camera_link/sensor/camera/image",
            self.image_callback,
            10,
        )

        self.saved = False

    def image_callback(self, msg):

        if self.saved:
            return

        try:
            image = self.bridge.imgmsg_to_cv2(
                msg,
                desired_encoding="bgr8"
            )

            output_path = (
                "/home/buhle/Thesis-Project/"
                "datasets/raw/test_000001.png"
            )

            cv2.imwrite(output_path, image)

            print(f"Saved camera frame to:")
            print(output_path)

            self.saved = True
            rclpy.shutdown()

        except Exception as e:
            self.get_logger().error(
                f"Failed to save image: {e}"
            )


def main():
    rclpy.init()

    node = CameraSaver()

    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()


if __name__ == "__main__":
    main()
