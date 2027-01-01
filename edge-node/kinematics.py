import math
from dataclasses import dataclass


@dataclass
class Vec3:
    x: float
    y: float
    z: float


@dataclass
class KinematicState:
    pos: Vec3
    vel: Vec3
    acc: Vec3
    timestamp_ms: int


def predict_position(state: KinematicState, now_ms: int) -> Vec3:
    """
    Core Dead-Reckoning Equation: P = P0 + V0*dt + 0.5*A0*dt^2
    Both Python (drone) and Java (ground station) run this exact formula.
    """
    dt = max(0.0, (now_ms - state.timestamp_ms) / 1000.0)
    return Vec3(
        x=state.pos.x + state.vel.x * dt + 0.5 * state.acc.x * dt * dt,
        y=state.pos.y + state.vel.y * dt + 0.5 * state.acc.y * dt * dt,
        z=state.pos.z + state.vel.z * dt + 0.5 * state.acc.z * dt * dt,
    )


def distance(a: Vec3, b: Vec3) -> float:
    return math.sqrt((a.x - b.x) ** 2 + (a.y - b.y) ** 2 + (a.z - b.z) ** 2)