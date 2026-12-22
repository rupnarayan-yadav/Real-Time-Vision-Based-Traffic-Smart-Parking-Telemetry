from __future__ import annotations

import argparse
from pathlib import Path

import cv2
import numpy as np


WIDTH = 960
HEIGHT = 540
FPS = 15


def draw_frame(frame_index: int, camera_index: int) -> np.ndarray:
    frame = np.full((HEIGHT, WIDTH, 3), (72, 83, 73), dtype=np.uint8)
    cv2.rectangle(frame, (0, 80), (WIDTH, 390), (65, 65, 65), thickness=-1)
    cv2.line(frame, (0, 235), (WIDTH, 235), (210, 210, 210), thickness=3)
    cv2.line(frame, (0, 245), (WIDTH, 245), (210, 210, 210), thickness=2)

    for slot_index in range(5):
        x1 = 60 + slot_index * 175
        cv2.rectangle(frame, (x1, 325), (x1 + 145, 500), (185, 185, 185), thickness=3)

    vehicle_x = (frame_index * 9 + camera_index * 180) % (WIDTH + 120) - 120
    vehicle_color = (40, 150 + camera_index * 35, 215)
    cv2.rectangle(frame, (vehicle_x, 150), (vehicle_x + 110, 215), vehicle_color, -1)
    cv2.rectangle(frame, (vehicle_x + 18, 135), (vehicle_x + 88, 180), vehicle_color, -1)
    cv2.circle(frame, (vehicle_x + 25, 218), 13, (20, 20, 20), -1)
    cv2.circle(frame, (vehicle_x + 88, 218), 13, (20, 20, 20), -1)

    cv2.putText(
        frame,
        f"Synthetic camera {camera_index + 1} | frame {frame_index}",
        (24, 42),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.8,
        (255, 255, 255),
        2,
        cv2.LINE_AA,
    )
    return frame


def generate_clip(output_path: Path, duration_sec: int, fps: int, camera_index: int) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    writer = cv2.VideoWriter(
        str(output_path),
        cv2.VideoWriter_fourcc(*"mp4v"),
        fps,
        (WIDTH, HEIGHT),
    )
    if not writer.isOpened():
        raise RuntimeError(f"Could not create video file {output_path}")
    try:
        for frame_index in range(duration_sec * fps):
            writer.write(draw_frame(frame_index, camera_index))
    finally:
        writer.release()


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate synthetic multi-camera MP4 feeds")
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path(__file__).resolve().parent,
        help="Directory to write the generated MP4 files",
    )
    parser.add_argument("--duration-sec", type=int, default=30)
    parser.add_argument("--fps", type=int, default=FPS)
    args = parser.parse_args()
    if args.duration_sec <= 0 or args.fps <= 0:
        parser.error("--duration-sec and --fps must be positive")

    names = ("north-avenue.mp4", "central-market.mp4")
    for camera_index, name in enumerate(names):
        output_path = args.output_dir / name
        generate_clip(output_path, args.duration_sec, args.fps, camera_index)
        print(f"Created {output_path}")


if __name__ == "__main__":
    main()
