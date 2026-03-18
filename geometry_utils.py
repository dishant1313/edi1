import cv2
import numpy as np

def get_perspective_transform(src_points, dst_points):
    """
    Calculates the perspective transform matrix.
    src_points: List of 4 points [(x,y), ...] from the image.
    dst_points: List of 4 points [(x,y), ...] in the top-down view (meters).
    """
    src = np.float32(src_points)
    dst = np.float32(dst_points)
    matrix = cv2.getPerspectiveTransform(src, dst)
    return matrix

def map_points(points, matrix):
    """
    Maps points from image coordinates to top-down coordinates.
    points: List of points [(x,y), ...]
    matrix: Perspective transform matrix
    """
    if not points:
        return []
    
    pts = np.float32([points]).reshape(-1, 1, 2)
    transformed_pts = cv2.perspectiveTransform(pts, matrix)
    return transformed_pts.reshape(-1, 2)

# Default calibration (Example values - should be calibrated per camera)
# Assuming a standard 1080p frame and mapping to a 10x10 meter area
DEFAULT_SRC = [(0, 1080), (1920, 1080), (1920, 0), (0, 0)]
DEFAULT_DST = [(0, 0), (10, 0), (10, 10), (0, 10)] 

def get_default_matrix(width=1920, height=1080):
    src = [(0, height), (width, height), (width, 0), (0, 0)]
    # Mapping whole screen to 20x20 meters for simulation
    dst = [(0, 0), (20, 0), (20, 20), (0, 20)] 
    return get_perspective_transform(src, dst)
