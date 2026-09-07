"""Run YOLO inference on Gazebo camera frames and publish ROS 2 results."""

import os
import sys
import time
import csv
from pathlib import Path

import cv2
import rclpy
from rclpy.node import Node
from rclpy.qos import (
    QoSProfile,
    ReliabilityPolicy,
    HistoryPolicy,
    DurabilityPolicy,
)

from cv_bridge import CvBridge
from sensor_msgs.msg import Image
from std_msgs.msg import Bool, Int32, Float32

from ultralytics import YOLO


class YOLOCameraTest(Node):
    """Detect objects, persist measurements, and optionally publish images."""

    def __init__(
        self,
        world,
        run_directory=None,
        model_path=None,
        visualization_enabled=False,
    ):
        """Initialize camera input, the YOLO model, and result publishers."""

        super().__init__("yolo_camera_test")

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

        self.visualization_enabled = bool(
            visualization_enabled
        )


        # -------------------------------------------------
        # Inference and experimental recording remain
        # disabled until the emergency landing is triggered
        # -------------------------------------------------

        self.record_active = (
            self.run_directory is None
        )


        # -------------------------------------------------
        # Gazebo camera topic
        # -------------------------------------------------

        self.camera_topic = (
            f"/world/{world}/model/x500_mono_cam_down_0/"
            "link/camera_link/sensor/camera/image"
        )


        # -------------------------------------------------
        # Load YOLO model
        # -------------------------------------------------

        project_root = Path(__file__).resolve().parents[2]


        if model_path is None:

            self.model_path = (
                project_root
                / "models"
                / "yolo"
                / "yolo26n.pt"
            )

        else:

            self.model_path = Path(model_path)


            if not self.model_path.is_absolute():

                self.model_path = (
                    project_root
                    / self.model_path
                )


        self.model_path = self.model_path.resolve()


        if not self.model_path.exists():

            raise FileNotFoundError(
                f"YOLO model not found: {self.model_path}"
            )


        self.model = YOLO(
            str(self.model_path)
        )


        # -------------------------------------------------
        # Prepare experiment recording files
        # -------------------------------------------------

        if self.run_directory is not None:

            self.frames_directory = (
                self.run_directory
                / "frames"
            )

            predictions_directory = (
                self.run_directory
                / "predictions"
            )

            timing_directory = (
                self.run_directory
                / "timing"
            )


            self.frames_directory.mkdir(
                parents=True,
                exist_ok=True
            )

            predictions_directory.mkdir(
                parents=True,
                exist_ok=True
            )

            timing_directory.mkdir(
                parents=True,
                exist_ok=True
            )


            self.predictions_file = open(
                predictions_directory / "predictions.csv",
                mode="w",
                newline="",
                encoding="utf-8"
            )


            self.predictions_writer = csv.writer(
                self.predictions_file
            )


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
                timing_directory / "inference.csv",
                mode="w",
                newline="",
                encoding="utf-8"
            )


            self.timing_writer = csv.writer(
                self.timing_file
            )


            self.timing_writer.writerow([
                "frame_id",
                "sim_time_sec",
                "sim_time_nanosec",
                "inference_time_ms",
                "inference_throughput_fps",
                "detection_count",
            ])


        # -------------------------------------------------
        # ROS 2 publishers
        # -------------------------------------------------

        self.annotated_image_pub = None

        if self.visualization_enabled:

            self.annotated_image_pub = self.create_publisher(
                Image,
                "/thesis/yolo/annotated_image",
                10
            )


        # These scalar topics are lightweight monitoring outputs. The CSV
        # files in the run directory remain the authoritative measurements.
        self.detection_count_pub = self.create_publisher(
            Int32,
            "/thesis/yolo/detection_count",
            10
        )


        self.inference_time_pub = self.create_publisher(
            Float32,
            "/thesis/yolo/inference_time_ms",
            10
        )


        self.inference_throughput_pub = self.create_publisher(
            Float32,
            "/thesis/yolo/inference_throughput_fps",
            10
        )


        self.recording_subscription = self.create_subscription(
            Bool,
            "/thesis/experiment/record_active",
            self.recording_status_callback,
            10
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

        self.get_logger().info(
            f"YOLO model loaded: {self.model_path}"
        )

        self.get_logger().info(
            f"YOLO classes: {self.model.names}"
        )

        if self.visualization_enabled:

            self.get_logger().info(
                "Publishing optional YOLO annotated image on: "
                "/thesis/yolo/annotated_image"
            )

        else:

            self.get_logger().info(
                "Annotated-image rendering disabled for measurement mode."
            )

        self.get_logger().info(
            "Publishing detection count on: "
            "/thesis/yolo/detection_count"
        )

        self.get_logger().info(
            "Publishing inference time on: "
            "/thesis/yolo/inference_time_ms"
        )

        self.get_logger().info(
            "Publishing inference throughput on: "
            "/thesis/yolo/inference_throughput_fps"
        )

        self.get_logger().info(
            f"Listening to camera from world: {world}"
        )


        # -------------------------------------------------
        # Subscribe to Gazebo camera
        # -------------------------------------------------

        # Keep only the newest pending frame while inference is busy.
        camera_qos = QoSProfile(
            reliability=ReliabilityPolicy.BEST_EFFORT,
            durability=DurabilityPolicy.VOLATILE,
            history=HistoryPolicy.KEEP_LAST,
            depth=1,
        )

        self.subscription = self.create_subscription(
            Image,
            self.camera_topic,
            self.image_callback,
            camera_qos
        )


    def recording_status_callback(self,msg):
        """Enable or disable inference for the evaluation window."""

        previous_state = self.record_active

        self.record_active = msg.data


        if self.record_active and not previous_state:

            self.get_logger().info(
                "Emergency evaluation window STARTED."
            )


        elif not self.record_active and previous_state:

            self.get_logger().info(
                "Emergency evaluation window STOPPED."
            )


    def image_callback(self,msg):
        """Run inference for one ROS image and publish its results and timing."""

        if not self.record_active:

            return


        # -------------------------------------------------
        # ROS Image -> OpenCV
        # -------------------------------------------------

        try:

            frame = self.bridge.imgmsg_to_cv2(
                msg,
                desired_encoding="bgr8"
            )

        except Exception as e:

            self.get_logger().error(
                f"Image conversion failed: {e}"
            )

            return


        self.frame_count += 1

        frame_id = self.frame_count

        sim_sec = msg.header.stamp.sec

        sim_nanosec = msg.header.stamp.nanosec


        # -------------------------------------------------
        # YOLO inference
        # -------------------------------------------------

        start = time.perf_counter()


        results = list(
            self.model.predict(
                source=frame,
                verbose=False,
                conf=0.25
            )
        )


        inference_time = (
            time.perf_counter()
            - start
        )


        self.inference_time_total += inference_time

        self.inference_count += 1


        # -------------------------------------------------
        # Get YOLO result
        # -------------------------------------------------

        result = results[0]


        # -------------------------------------------------
        # Save raw frame
        # -------------------------------------------------

        if self.frames_directory is not None:

            frame_path = (
                self.frames_directory
                / f"frame_{frame_id:06d}.png"
            )


            success = cv2.imwrite(
                str(frame_path),
                frame
            )


            if not success:

                self.get_logger().error(
                    f"Failed to save frame: {frame_path}"
                )


        # -------------------------------------------------
        # Save predictions
        # -------------------------------------------------

        if self.predictions_writer is not None:

            for box in result.boxes:

                class_id = int(
                    box.cls[0].item()
                )


                confidence = float(
                    box.conf[0].item()
                )


                x1,y1,x2,y2 = (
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


        detection_count = len(
            result.boxes
        )


        # -------------------------------------------------
        # Optional development visualization
        # -------------------------------------------------

        if self.visualization_enabled:

            annotated_frame = result.plot()

            try:

                annotated_msg = self.bridge.cv2_to_imgmsg(
                    annotated_frame,
                    encoding="bgr8"
                )


                annotated_msg.header = msg.header


                self.annotated_image_pub.publish(
                    annotated_msg
                )

            except Exception as e:

                self.get_logger().error(
                    f"Failed to publish annotated image: {e}"
                )


        # -------------------------------------------------
        # Calculate current inference throughput
        # -------------------------------------------------

        inference_throughput_fps = (
            1.0 / inference_time
            if inference_time > 0
            else 0.0
        )


        # -------------------------------------------------
        # Save inference timing
        # -------------------------------------------------

        if self.timing_writer is not None:

            self.timing_writer.writerow([
                frame_id,
                sim_sec,
                sim_nanosec,
                inference_time * 1000.0,
                inference_throughput_fps,
                detection_count,
            ])


            self.timing_file.flush()


        # -------------------------------------------------
        # Publish detection count
        # -------------------------------------------------

        detection_msg = Int32()

        detection_msg.data = detection_count

        self.detection_count_pub.publish(
            detection_msg
        )


        # -------------------------------------------------
        # Publish inference time
        # -------------------------------------------------

        inference_msg = Float32()

        inference_msg.data = float(
            inference_time * 1000.0
        )

        self.inference_time_pub.publish(
            inference_msg
        )


        # -------------------------------------------------
        # Publish current inference throughput
        # -------------------------------------------------

        throughput_msg = Float32()

        throughput_msg.data = float(
            inference_throughput_fps
        )

        self.inference_throughput_pub.publish(
            throughput_msg
        )


        # -------------------------------------------------
        # Periodic performance report
        # -------------------------------------------------

        if self.frame_count % 50 == 0:

            elapsed = (
                time.monotonic()
                - self.start_time
            )


            processed_frame_rate_fps = (
                self.frame_count
                / elapsed
            )


            average_inference_ms = (
                self.inference_time_total
                / self.inference_count
            ) * 1000.0


            average_inference_throughput_fps = (
                1000.0 / average_inference_ms
                if average_inference_ms > 0
                else 0.0
            )


            self.get_logger().info(
                f"Frames: {self.frame_count} | "
                f"Processed frame rate: "
                f"{processed_frame_rate_fps:.2f} FPS | "
                f"Inference: {average_inference_ms:.2f} ms | "
                f"Inference throughput: "
                f"{average_inference_throughput_fps:.2f} FPS | "
                f"Detections: {detection_count}"
            )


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

    if len(sys.argv) not in (2,3,4):

        print(
            "Usage: "
            "python3 -m simulations.flight.yolo_detector "
            "<world> [run_directory] [model_path]"
        )

        return


    world = sys.argv[1]


    run_directory = (
        sys.argv[2]
        if len(sys.argv) >= 3
        else None
    )


    model_path = (
        sys.argv[3]
        if len(sys.argv) == 4
        else None
    )


    visualization_enabled = (
        os.environ.get(
            "THESIS_MONITORING",
            "0",
        )
        == "1"
    )


    # -----------------------------------------------------
    # Initialize ROS 2
    # -----------------------------------------------------

    rclpy.init()


    node = YOLOCameraTest(
        world=world,
        run_directory=run_directory,
        model_path=model_path,
        visualization_enabled=visualization_enabled,
    )


    # -----------------------------------------------------
    # Run node
    # -----------------------------------------------------

    try:

        rclpy.spin(
            node
        )


    except KeyboardInterrupt:

        pass


    finally:

        node.close_recording_files()

        node.destroy_node()


        if rclpy.ok():

            rclpy.shutdown()



if __name__ == "__main__":

    main()
