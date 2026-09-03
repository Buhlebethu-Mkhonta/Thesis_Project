"""Convert ROS camera messages and save them as timestamped PNG frames."""

import os
import time

import cv2
from cv_bridge import CvBridge

class CameraRecorder:
    """Persist incoming ROS camera frames as OpenCV image files."""

    def __init__(self,output_dir):
        """Prepare ``output_dir`` and the ROS-to-OpenCV image converter."""

        self.output_dir = output_dir
        self.bridge = CvBridge()  # Bridge to convert ROS image messages to OpenCV format

        self.frame_count = 0  # Counter to track number of frames saved

        os.makedirs(self.output_dir,exist_ok=True)  # Create output directory if it doesn't exist


    def record(self,image_msg):
        """Convert and save one ROS image, returning whether it succeeded."""

        # Convert ROS image message to OpenCV format
        try:
            image = self.bridge.imgmsg_to_cv2(image_msg,desired_encoding='bgr8')

        except Exception as error:
            print(f'Failed to convert camera image {error}')
            return False

        # Create timestamp and filename for the frame
        timestamp = time.time()

        filename = (f'frame_{self.frame_count:06d}'
                    f'_{timestamp:6f}.png')

        filepath = os.path.join(self.output_dir,filename)

        # Save the image to disk
        success = cv2.imwrite(filepath,image)

        # Return success and increment counter if save was successful
        if success:
            self.frame_count +=1
            return True

        print(f'Failed to save image:{filepath}')
        return False
