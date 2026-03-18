import numpy as np
from crowd_simulator import CrowdSimulator

sim = CrowdSimulator()
points = np.array([[1, 2], [3, 4], [5, 6]])
print(f"Testing with numpy array of shape {points.shape}")
try:
    danger, density = sim.predict_crowd_crush(points)
    print(f"Success! Result: {danger}, {density}")
except ValueError as e:
    print(f"Failed with ValueError: {e}")
except Exception as e:
    print(f"Failed with {type(e).__name__}: {e}")
