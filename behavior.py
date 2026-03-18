import cv2
import numpy as np
import mediapipe as mp
import time

class BehaviorAnalyzer:
    def __init__(self, logger=None):
        self.logger = logger
        self.mp_pose = mp.solutions.pose
        self.pose = self.mp_pose.Pose(
            static_image_mode=True,
            model_complexity=1,
            enable_segmentation=False,
            min_detection_confidence=0.5
        )
        self.mp_drawing = mp.solutions.drawing_utils
        
        # Tracking history
        # {track_id: {'ratios': [r1, r2, ...], 'last_seen': timestamp}}
        self.track_history = {}
        
        # Fight detection history
        # {pair_key: start_time}
        self.proximity_history = {}

    def update_tracks(self, tracks):
        """
        Clean up old tracks.
        tracks: List of active track IDs.
        """
        current_time = time.time()
        
        # Cleanup tracks
        for tid in list(self.track_history.keys()):
            if tid not in tracks and current_time - self.track_history[tid]['last_seen'] > 2.0:
                del self.track_history[tid]
                
        # Cleanup proximity
        # (Simplified: clear all if no tracks, or just let them expire naturally in logic)

    def detect_fall(self, track_id, bbox):
        """
        Detects if a person has fallen based on aspect ratio change.
        bbox: (x1, y1, x2, y2)
        """
        x1, y1, x2, y2 = bbox
        w = x2 - x1
        h = y2 - y1
        if w == 0: return False
        
        ratio = h / w
        current_time = time.time()
        
        if track_id not in self.track_history:
            self.track_history[track_id] = {'ratios': [], 'last_seen': current_time}
            
        history = self.track_history[track_id]
        history['last_seen'] = current_time
        history['ratios'].append(ratio)
        
        # Keep last 30 frames (approx 1 sec at 30fps)
        if len(history['ratios']) > 30:
            history['ratios'].pop(0)
            
        # Fall Logic:
        # 1. Was standing recently? (Avg ratio > 1.2)
        # 2. Is lying down now? (Current ratio < 0.8)
        # 3. Sudden change?
        
        if len(history['ratios']) > 10:
            recent_avg = np.mean(history['ratios'][-5:])
            past_avg = np.mean(history['ratios'][:-5])
            
            if past_avg > 1.2 and recent_avg < 0.8:
                if self.logger:
                    self.logger.log_warning("BEHAVIOR_AI", f"Fall detected for ID {track_id}")
                return True
                
        return False

    def detect_fight(self, centroids, track_ids):
        """
        Detects potential fights based on proximity duration.
        centroids: List of (cx, cy)
        track_ids: List of track IDs corresponding to centroids
        """
        if len(centroids) < 2:
            return False
            
        current_time = time.time()
        fight_risk = False
        active_pairs = set()
        
        # Check pairwise distances
        for i in range(len(centroids)):
            for j in range(i + 1, len(centroids)):
                c1 = centroids[i]
                c2 = centroids[j]
                id1 = track_ids[i]
                id2 = track_ids[j]
                
                # Sort IDs to make key unique
                pair_key = tuple(sorted((id1, id2)))
                
                dist = np.linalg.norm(np.array(c1) - np.array(c2))
                
                if dist < 50: # 50 pixels threshold
                    active_pairs.add(pair_key)
                    if pair_key not in self.proximity_history:
                        self.proximity_history[pair_key] = current_time
                    elif current_time - self.proximity_history[pair_key] > 2.0: # > 2 seconds
                        fight_risk = True
                        if self.logger:
                             self.logger.log_warning("BEHAVIOR_AI", f"Fight/Congestion risk detected between IDs {id1} and {id2}")
                else:
                    if pair_key in self.proximity_history:
                        del self.proximity_history[pair_key]
                        
        # Cleanup old pairs
        for key in list(self.proximity_history.keys()):
            if key not in active_pairs:
                del self.proximity_history[key]
                
        return fight_risk

    def draw_skeleton(self, frame, bbox):
        """
        Draws MediaPipe skeleton on the person within the bbox.
        """
        x1, y1, x2, y2 = bbox
        h_img, w_img = frame.shape[:2]
        
        # Ensure bbox is within frame
        x1, y1 = max(0, x1), max(0, y1)
        x2, y2 = min(w_img, x2), min(h_img, y2)
        
        if x2 <= x1 or y2 <= y1:
            return
            
        # Crop person
        person_crop = frame[y1:y2, x1:x2]
        
        # Convert to RGB for MediaPipe
        person_rgb = cv2.cvtColor(person_crop, cv2.COLOR_BGR2RGB)
        
        # Process
        results = self.pose.process(person_rgb)
        
        if results.pose_landmarks:
            # Draw landmarks on the original frame
            # We need to manually draw or adjust coordinates because mp_drawing draws on the crop
            # Easier approach: Draw on crop, then paste back? 
            # No, mp_drawing modifies image in place.
            # Let's map landmarks to original frame and draw manually or adjust crop.
            
            # Drawing on crop is easiest for visualization
            self.mp_drawing.draw_landmarks(
                person_crop,
                results.pose_landmarks,
                self.mp_pose.POSE_CONNECTIONS,
                landmark_drawing_spec=self.mp_drawing.DrawingSpec(color=(0,255,0), thickness=2, circle_radius=2),
                connection_drawing_spec=self.mp_drawing.DrawingSpec(color=(255,255,255), thickness=2)
            )
            
            # Paste back (since person_crop is a view/slice, modifying it modifies frame? 
            # OpenCV slicing usually returns a view, but let's be safe)
            frame[y1:y2, x1:x2] = person_crop

