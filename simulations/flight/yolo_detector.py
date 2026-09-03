"""Run YOLO inference on Gazebo camera frames and publish ROS 2 results."""

import sys
import time
import csv
from pathlib import Path

import cv2
import rclpy
from rclpy.node import Node

from cv_bridge import CvBridge
from sensor_msgs.msg import Image
from std_msgs.msg import Bool, Int32, Float32

from ultralytics import YOLO

from .camera_interface import CameraInterface


class YOLOCameraTest(Node):
    """Detect objects in camera frames and publish images and performance data."""

    def __init__(self, world,run_directory=None):
        """Initialize camera input, the YOLO model, and result publishers."""
        super().__init__('yolo_camera_test')

        self.world = world

        self.run_directory = (
            Path(run_directory)
            if run_directory is not None
            else None
        )

        self.frames_directory = None
        self.predictions_file = None
        self.timing_file = None
        self.timing_writer = None
        self.predictions_writer = None
        self.bridge = CvBridge()

        #Inference and experimental recording remain disbaled
        #Until the emergency landing is triggered
        self.record_active = (
            self.run_directory is None
        )

        # -------------------------------------------------
        # Camera interface
        # -------------------------------------------------

        self.camera = CameraInterface(self, world)

        # -------------------------------------------------
        # Load YOLO model
        # -------------------------------------------------

        self.model = YOLO(str(Path(__file__).resolve().parents[2] / 'models' / 'yolo' / 'yolo26n.pt'))

        if self.run_directory is not None:
            self.frames_directory = self.run_directory / "frames"
            predictions_directory = self.run_directory / "predictions"
            timing_directory = self.run_directory / "timing"    
            self.frames_directory.mkdir(parents=True, exist_ok=True)
            predictions_directory.mkdir(parents=True, exist_ok=True)
            timing_directory.mkdir(parents=True, exist_ok=True)
            self.predictions_file = open(
                predictions_directory / "predictions.csv", mode="w", newline="",encoding="utf-8"
            )
            self.predictions_writer = csv.writer(self.predictions_file)

            self.predictions_writer.writerow([
                "frame_id",
                "sim_time_sec",
                "sim_time_nanosec",
                "class_id",
                "class_name",
                "confidence",
                "x1",
                "y1",
                "x2",
                "y2",
            ])

            self.timing_file = open(
                timing_directory / "inference.csv", mode="w", newline="", encoding="utf-8"
            )

            self.timing_writer = csv.writer(self.timing_file)
            self.timing_writer.writerow([
                "frame_id",
                "sim_time_sec",
                "sim_time_nanosec",
                "inference_time_ms",
                "fps",
                "detection_count",
            ])
        # -------------------------------------------------
        # ROS 2 publishers
        # -------------------------------------------------

        # YOLO annotated camera image
        self.annotated_image_pub = self.create_publisher(Image, '/thesis/yolo/annotated_image', 10)

        # Number of detections in the current frame
        self.detection_count_pub = self.create_publisher(Int32, '/thesis/yolo/detection_count', 10)

        # Current inference time in milliseconds
        self.inference_time_pub = self.create_publisher(Float32, '/thesis/yolo/inference_time_ms', 10)

        # Current YOLO processing FPS
        self.fps_pub = self.create_publisher(Float32, '/thesis/yolo/fps', 10)

        self.recording_subscription =(
            self.create_subscription(
                Bool,
                "/thesis/experiment/record_active",
                self.recording_status_callback,
                10,
            )
        )

        # -------------------------------------------------
        # Performance counters
        # -------------------------------------------------

        self.frame_count = 0
        self.inference_count = 0

        self.start_time = time.monotonic()

        self.inference_time_total = 0.0

        # -------------------------------------------------
        # Startup information
        # -------------------------------------------------

        self.get_logger().info('YOLO model loaded successfully.')

        self.get_logger().info('Publishing YOLO annotated image on: ' '/thesis/yolo/annotated_image')

        self.get_logger().info('Publishing detection count on: ' '/thesis/yolo/detection_count')

        self.get_logger().info('Publishing inference time on: ' '/thesis/yolo/inference_time_ms')

        self.get_logger().info('Publishing FPS on: ' '/thesis/yolo/fps')

        self.get_logger().info(f'Listening to camera from world: {world}')

        # -------------------------------------------------
        # Subscribe to Gazebo camera
        # -------------------------------------------------

        self.subscription = self.create_subscription(Image, self.camera.camera_topic, self.image_callback, 10)

    def recording_status_callback(self, msg):
        """Enable or disable inference for the evaluation window."""

        previous_state = self.record_active

        self.record_active = msg.data

        if (
            self.record_active
            and not previous_state
        ):
            self.get_logger().info(
                "Emergency evaluation window STARTED."
            )

        elif (
            not self.record_active
            and previous_state
        ):
            self.get_logger().info(
                "Emergency evaluation window STOPPED."
            )
    def image_callback(self, msg):
        """Run inference for one ROS image and publish its results and timing."""
        if not self.record_active:
            return
        # -------------------------------------------------
        # ROS Image -> OpenCV
        # -------------------------------------------------

        try:

            frame = self.bridge.imgmsg_to_cv2(msg, desired_encoding='bgr8')

        except Exception as e:

            self.get_logger().error(f'Image conversion failed: {e}')

            return

        self.frame_count += 1

        frame_id = self.frame_count

        sim_sec = msg.header.stamp.sec
        sim_nanosec = msg.header.stamp.nanosec

        # -------------------------------------------------
        # YOLO inference
        # -------------------------------------------------

        start = time.perf_counter()

        results = list(self.model.predict(source=frame, verbose=False, conf=0.25))

        inference_time = (
            time.perf_counter() - start
       )

        self.inference_time_total += inference_time
        self.inference_count += 1

        # -------------------------------------------------
        # Get YOLO result
        # -------------------------------------------------

        result = results[0]
        if self.frames_directory is not None:
            frame_path = (self.frames_directory/ f"frame_{frame_id:06d}.png")

            success = cv2.imwrite(
                str(frame_path),
                frame,
            )

            if not success:
                self.get_logger().error(f"Failed to save frame: {frame_path}")

        if self.predictions_writer is not None:
            for box in result.boxes:
                class_id = int(
                    box.cls[0].item()
                )

                confidence = float(
                    box.conf[0].item()
                )

                x1, y1, x2, y2 = (
                    box.xyxy[0]
                    .cpu()
                    .tolist()
                )

                class_name = self.model.names[
                    class_id
                ]

                self.predictions_writer.writerow([
                    frame_id,
                    sim_sec,
                    sim_nanosec,
                    class_id,
                    class_name,
                    confidence,
                    x1,
                    y1,
                    x2,
                    y2,
                ])

            self.predictions_file.flush()

        # Number of detected objects
        detection_count = len(result.boxes)

        # -------------------------------------------------
        # Create annotated image
        # -------------------------------------------------

        annotated_frame = result.plot()

        # -------------------------------------------------
        # Calculate current inference FPS
        # -------------------------------------------------

        current_fps = (
            1.0 / inference_time
            if inference_time > 0
            else 0.0
       )
        if self.timing_writer is not None:
            self.timing_writer.writerow([
                frame_id,
                sim_sec,
                sim_nanosec,
                inference_time * 1000.0,
                current_fps,
                detection_count,
            ])

            self.timing_file.flush()

        # -------------------------------------------------
        # Publish annotated image
        # -------------------------------------------------

        try:

            annotated_msg = (
                self.bridge.cv2_to_imgmsg(annotated_frame, encoding='bgr8')
           )

            # Preserve the original camera timestamp
            annotated_msg.header = msg.header

            self.annotated_image_pub.publish(annotated_msg)

        except Exception as e:

            self.get_logger().error(f'Failed to publish annotated image: {e}')

        # -------------------------------------------------
        # Publish detection count
        # -------------------------------------------------

        detection_msg = Int32()

        detection_msg.data = detection_count

        self.detection_count_pub.publish(detection_msg)

        # -------------------------------------------------
        # Publish inference time
        # -------------------------------------------------

        inference_msg = Float32()

        inference_msg.data = float(inference_time * 1000.0)

        self.inference_time_pub.publish(inference_msg)

        # -------------------------------------------------
        # Publish current FPS
        # -------------------------------------------------

        fps_msg = Float32()

        fps_msg.data = float(current_fps)

        self.fps_pub.publish(fps_msg)

        # -------------------------------------------------
        # Temporary OpenCV visualization
        # -------------------------------------------------

        #cv2.imshow(
        #   'YOLO - Gazebo Camera',
        #   annotated_frame
        #)

        #key = cv2.waitKey(1) & 0xFF

        #if key == 27:

        #    rclpy.shutdown()

        # -------------------------------------------------
        # Periodic performance report
        # -------------------------------------------------

        if self.frame_count % 50 == 0:

            elapsed = (
                time.monotonic()
                - self.start_time
           )

            camera_fps = (
                self.frame_count / elapsed
           )

            average_inference_ms = (
                self.inference_time_total
                / self.inference_count
           ) * 1000.0

            inference_fps = (
                1000.0 / average_inference_ms
                if average_inference_ms > 0
                else 0.0
           )

            self.get_logger().info(f'Frames: {self.frame_count} | ' f'Camera FPS: {camera_fps:.2f} | ' f'Inference: ' f'{average_inference_ms:.2f} ms | ' f'YOLO FPS: ' f'{inference_fps:.2f} | ' f'Detections: ' f'{detection_count}')

    def close_recording_files(self):
        """Close experiment recording files if recording is enabled."""

        if self.predictions_file is not None:
            self.predictions_file.close()

        if self.timing_file is not None:
            self.timing_file.close()

def main():
    """Start the detector node for the world named on the command line."""

    # -----------------------------------------------------
    # Check command-line arguments
    # -----------------------------------------------------

    if len(sys.argv) not in (2,3):

        print(
            "Usage: "
            "python3 -m simulations.flight.yolo_detector "
            "<world> [run_directory]"
        )

        return

    world = sys.argv[1]

    run_directory = sys.argv[2] if len(sys.argv) == 3 else None

    # -----------------------------------------------------
    # Initialize ROS 2
    # -----------------------------------------------------

    rclpy.init()

    node = YOLOCameraTest(
        world=world,
        run_directory=run_directory
    )

    # -----------------------------------------------------
    # Run node
    # -----------------------------------------------------

    try:

        rclpy.spin(node)

    except KeyboardInterrupt:

        pass

    finally:

        #cv2.destroyAllWindows()
        node.close_recording_files()

        node.destroy_node()

        if rclpy.ok():

            rclpy.shutdown()


if __name__ == '__main__':

    main()
