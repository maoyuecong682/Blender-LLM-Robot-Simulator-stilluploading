"""Platform-independent authored motions and deterministic trajectories."""

from motion.trajectory import Motion, MotionFormatError, load_motion

__all__ = ["Motion", "MotionFormatError", "load_motion"]
