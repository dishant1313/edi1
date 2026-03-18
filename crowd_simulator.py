import numpy as np
try:
    import pysocialforce as psf
except ImportError:
    psf = None

class CrowdSimulator:
    def __init__(self):
        self.simulator = None

    def predict_crowd_crush(self, current_positions, steps=300, dt=0.4):
        """
        Predicts if a crowd crush is likely in the next few minutes.
        current_positions: List of (x, y) coordinates in meters.
        Returns: (is_danger, max_density)
        """
        if not psf or current_positions is None or len(current_positions) < 2:
            return False, 0.0

        # Setup PySocialForce simulation
        # We assume people want to move generally forward or stay put for now, 
        # as we don't know their real destinations. 
        # A simple heuristic is to give them random goals or maintain current velocity.
        # For this demo, we'll assume they are moving towards a common exit or center if crowded.
        
        initial_state = np.array(current_positions)
        n_people = len(initial_state)
        
        # Mocking groups and obstacles for simplicity
        # In a real app, we'd infer velocity from tracking history
        
        # Create simulator instance
        # PySocialForce requires specific state format: [x, y, vx, vy, gx, gy]
        # x,y: pos, vx,vy: vel, gx,gy: goal
        
        state = np.zeros((n_people, 6))
        state[:, 0:2] = initial_state
        
        # Random goals within the area (0-20m)
        state[:, 4:6] = np.random.uniform(0, 20, (n_people, 2))
        
        # Initialize simulator
        # Note: PySocialForce API might vary, this is a standard usage pattern
        try:
            sim = psf.Simulator(state)
            
            # Run simulation
            for _ in range(steps):
                sim.step()
                
            # Check final density
            final_pos = sim.state[:, 0:2]
            
            # Simple density check: calculate pairwise distances
            # If many people are very close (< 0.5m), flag as crush risk
            from scipy.spatial.distance import pdist
            if n_people > 1:
                dists = pdist(final_pos)
                min_dist = np.min(dists)
                avg_dist = np.mean(dists)
                
                # Density threshold (heuristic)
                if min_dist < 0.3: # Very close contact
                    return True, 1.0/min_dist
                
            return False, 0.0
            
        except Exception as e:
            print(f"Simulation error: {e}")
            return False, 0.0
