from __future__ import annotations

import math
from typing import Protocol

import numpy as np
from forge_kinematics import RobotModel
from forge_msgs import Pose

from .config import RelativePosePolicyConfig

# Real joint encoders at rest near soft stops can read a few milliradians outside
# the nominal URDF range. A measured state is projected onto the range only inside
# this small tolerance; anything further out is treated as a real limit violation.
START_LIMIT_TOLERANCE_RAD = 0.05


class ForwardKinematics(Protocol):
    def forward(self, positions: tuple[float, ...]) -> Pose: ...


class ForgeKinematicsAdapter:
    def __init__(self, config: RelativePosePolicyConfig) -> None:
        model = RobotModel.from_urdf(config.urdf_path)
        self._config = config
        self._group = model.create_group(
            name=config.group_name,
            joint_names=config.joint_names,
            base_frame=config.base_frame,
            tip_frames=(config.tip_frame,),
        )

    def forward(self, positions: tuple[float, ...]) -> Pose:
        return matrix_to_pose(self._group.forward(self.clamp_positions(positions)))

    def clamp_positions(self, positions: tuple[float, ...]) -> tuple[float, ...]:
        """Project a measured state onto the URDF range within one small tolerance.

        Forward kinematics must use the measured robot attitude, while tolerating a
        stationary encoder reading a few milliradians outside the soft limits; only a
        value further out than ``START_LIMIT_TOLERANCE_RAD`` is treated as a fault.
        """

        values = np.asarray(positions, dtype=np.float64)
        if values.shape != (len(self._config.joint_names),) or not np.all(np.isfinite(values)):
            raise ValueError(
                f"positions must be a finite vector of {len(self._config.joint_names)} joints"
            )
        lower = np.asarray(self._group.lower_limits, dtype=np.float64)
        upper = np.asarray(self._group.upper_limits, dtype=np.float64)
        if np.any(lower - values > START_LIMIT_TOLERANCE_RAD) or np.any(
            values - upper > START_LIMIT_TOLERANCE_RAD
        ):
            raise ValueError("measured joint state is outside the URDF position limits")
        return tuple(float(value) for value in np.clip(values, lower, upper))


def pose_to_matrix(pose: Pose) -> np.ndarray:
    values = (pose.x, pose.y, pose.z, pose.qx, pose.qy, pose.qz, pose.qw)
    if any(not math.isfinite(value) for value in values):
        raise ValueError("pose values must be finite")
    norm = math.sqrt(pose.qx**2 + pose.qy**2 + pose.qz**2 + pose.qw**2)
    if norm <= 1e-12:
        raise ValueError("pose quaternion norm is too small")
    x, y, z, w = (pose.qx / norm, pose.qy / norm, pose.qz / norm, pose.qw / norm)
    rotation = np.array(
        [
            [1.0 - 2.0 * (y * y + z * z), 2.0 * (x * y - z * w), 2.0 * (x * z + y * w)],
            [2.0 * (x * y + z * w), 1.0 - 2.0 * (x * x + z * z), 2.0 * (y * z - x * w)],
            [2.0 * (x * z - y * w), 2.0 * (y * z + x * w), 1.0 - 2.0 * (x * x + y * y)],
        ],
        dtype=np.float64,
    )
    matrix = np.eye(4, dtype=np.float64)
    matrix[:3, :3] = rotation
    matrix[:3, 3] = np.array([pose.x, pose.y, pose.z], dtype=np.float64)
    return matrix


def matrix_to_pose(matrix: object) -> Pose:
    transform = np.array(matrix, dtype=np.float64, copy=True)
    if transform.shape != (4, 4) or not np.all(np.isfinite(transform)):
        raise ValueError("FK transform must be a finite 4x4 matrix")
    rotation = transform[:3, :3]
    qx, qy, qz, qw = _quaternion_from_rotation(rotation)
    return Pose(
        x=float(transform[0, 3]),
        y=float(transform[1, 3]),
        z=float(transform[2, 3]),
        qx=qx,
        qy=qy,
        qz=qz,
        qw=qw,
    )


def _quaternion_from_rotation(rotation: np.ndarray) -> tuple[float, float, float, float]:
    trace = float(np.trace(rotation))
    if trace > 0.0:
        scale = math.sqrt(trace + 1.0) * 2.0
        qw = 0.25 * scale
        qx = (rotation[2, 1] - rotation[1, 2]) / scale
        qy = (rotation[0, 2] - rotation[2, 0]) / scale
        qz = (rotation[1, 0] - rotation[0, 1]) / scale
    else:
        index = int(np.argmax(np.diag(rotation)))
        if index == 0:
            scale = math.sqrt(1.0 + rotation[0, 0] - rotation[1, 1] - rotation[2, 2]) * 2.0
            qw = (rotation[2, 1] - rotation[1, 2]) / scale
            qx = 0.25 * scale
            qy = (rotation[0, 1] + rotation[1, 0]) / scale
            qz = (rotation[0, 2] + rotation[2, 0]) / scale
        elif index == 1:
            scale = math.sqrt(1.0 + rotation[1, 1] - rotation[0, 0] - rotation[2, 2]) * 2.0
            qw = (rotation[0, 2] - rotation[2, 0]) / scale
            qx = (rotation[0, 1] + rotation[1, 0]) / scale
            qy = 0.25 * scale
            qz = (rotation[1, 2] + rotation[2, 1]) / scale
        else:
            scale = math.sqrt(1.0 + rotation[2, 2] - rotation[0, 0] - rotation[1, 1]) * 2.0
            qw = (rotation[1, 0] - rotation[0, 1]) / scale
            qx = (rotation[0, 2] + rotation[2, 0]) / scale
            qy = (rotation[1, 2] + rotation[2, 1]) / scale
            qz = 0.25 * scale
    norm = math.sqrt(qx * qx + qy * qy + qz * qz + qw * qw)
    return qx / norm, qy / norm, qz / norm, qw / norm


__all__ = [
    "START_LIMIT_TOLERANCE_RAD",
    "ForgeKinematicsAdapter",
    "ForwardKinematics",
    "matrix_to_pose",
    "pose_to_matrix",
]
