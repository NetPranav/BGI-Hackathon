"""
Project Builder — Phase 10
===========================
Creates a reviewable Project from a completed mission's data.
Reads snapshot JSON metadata + images from the mission folder,
computes video timestamps from frame numbers, and persists everything
to the database.
"""

import json
import logging
import os
import shutil
import uuid
from pathlib import Path

import cv2

from backend.config.settings import settings

logger = logging.getLogger(__name__)


class ProjectBuilder:
    """Builds a Project + ProjectDetections from an existing mission folder."""

    def __init__(self):
        self._projects_dir = Path(settings.data_dir) / "projects"
        self._projects_dir.mkdir(parents=True, exist_ok=True)

    async def build_from_mission(
        self, mission_id: str, name: str, description: str = ""
    ) -> dict:
        """
        Build project data from a mission folder.
        Returns a dict with project info + detection list ready for DB insertion.
        """
        missions_dir = Path(settings.missions_dir)
        mission_dir = missions_dir / mission_id

        # Also check the video in the backend root (bridge_video.mp4 / tour_video.mp4)
        video_path = mission_dir / "full_recording.mp4"
        if not video_path.exists():
            # Fallback to the backend video file source
            video_path = Path(settings.video_file_source)
            if not video_path.exists():
                raise FileNotFoundError(f"No video found for mission {mission_id}")

        # Get video metadata
        cap = cv2.VideoCapture(str(video_path))
        fps = cap.get(cv2.CAP_PROP_FPS) or 10.0
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        duration = total_frames / fps if fps > 0 else 0

        # Generate thumbnail from first frame
        project_id = str(uuid.uuid4())[:8]
        project_dir = self._projects_dir / project_id
        project_dir.mkdir(parents=True, exist_ok=True)
        (project_dir / "thumbnails").mkdir(exist_ok=True)

        thumbnail_path = None
        ret, frame = cap.read()
        if ret:
            thumb_file = str(project_dir / "thumbnail.jpg")
            cv2.imwrite(thumb_file, frame, [cv2.IMWRITE_JPEG_QUALITY, 85])
            thumbnail_path = f"/data/projects/{project_id}/thumbnail.jpg"
        cap.release()

        # Copy video to project folder for serving
        project_video_path = project_dir / "video.mp4"
        shutil.copy2(str(video_path), str(project_video_path))

        # Read snapshot data from mission
        snapshots_dir = mission_dir / "snapshots"
        detections = []

        if snapshots_dir.exists():
            json_files = sorted(snapshots_dir.glob("*.json"))
            seen_issues = set()  # deduplicate by issue_id

            for jf in json_files:
                try:
                    with open(jf, "r") as f:
                        meta = json.load(f)
                except Exception:
                    continue

                issue_id = meta.get("issue_id", "")
                if issue_id in seen_issues:
                    continue
                seen_issues.add(issue_id)

                crop_path = meta.get("crop_path")
                if crop_path and Path(crop_path).exists():
                    img_file = Path(crop_path)
                else:
                    img_file = jf.with_suffix(".jpg")
                
                thumb_url = None
                if img_file.exists():
                    dest = project_dir / "thumbnails" / img_file.name
                    shutil.copy2(str(img_file), str(dest))
                    thumb_url = f"/data/projects/{project_id}/thumbnails/{img_file.name}"

                frame_num = self._extract_frame_number(jf.stem)
                video_ts = frame_num / fps if frame_num > 0 else 0.0

                bbox = meta.get("bbox", [0, 0, 0, 0])
                detections.append({
                    "project_id": project_id,
                    "video_timestamp_sec": round(video_ts, 2),
                    "frame_number": frame_num,
                    "class_name": meta.get("class_name", "unknown"),
                    "confidence": meta.get("confidence", 0),
                    "severity": meta.get("severity"),
                    "bbox": bbox,
                    "thumbnail_path": thumb_url,
                    "telemetry": meta.get("telemetry", {}),
                    "tracking_id": str(meta.get("tracking_id", "")),
                    "issue_id": issue_id,
                    "nim_analysis": meta.get("nim_analysis"),
                })

        # Also load all raw tracked detections from detections.jsonl for the timeline playback
        dets_jsonl = mission_dir / "detections.jsonl"
        if dets_jsonl.exists():
            try:
                with open(dets_jsonl, "r") as f:
                    for line in f:
                        line = line.strip()
                        if line:
                            try:
                                d = json.loads(line)
                                frame_id = d.get("frame", 0)
                                video_ts = frame_id / fps if fps > 0 else 0.0
                                detections.append({
                                    "project_id": project_id,
                                    "video_timestamp_sec": round(video_ts, 2),
                                    "frame_number": frame_id,
                                    "class_name": d.get("class_name", "unknown"),
                                    "confidence": d.get("confidence", 0),
                                    "severity": d.get("severity"),
                                    "bbox": d.get("bbox", [0, 0, 0, 0]),
                                    "thumbnail_path": None,
                                    "telemetry": {},
                                    "tracking_id": str(d.get("tracking_id", "")),
                                    "issue_id": d.get("issue_id", ""),
                                })
                            except Exception:
                                pass
            except Exception:
                pass

        # Sort detections by timestamp
        detections.sort(key=lambda d: d["video_timestamp_sec"])

        # Read telemetry file if exists
        telemetry_data = []
        telemetry_file = mission_dir / "telemetry.json"
        if telemetry_file.exists():
            with open(telemetry_file, "r") as f:
                for line in f:
                    line = line.strip()
                    if line:
                        try:
                            entry = json.loads(line)
                            # Convert frame number to video timestamp
                            frame_num = entry.get("frame", 0)
                            entry["video_timestamp_sec"] = round(frame_num / fps, 2)
                            telemetry_data.append(entry)
                        except Exception:
                            pass

        # Save telemetry as JSON for the project
        if telemetry_data:
            with open(project_dir / "telemetry.json", "w") as f:
                json.dump(telemetry_data, f)

        project_data = {
            "id": project_id,
            "name": name,
            "description": description,
            "video_path": f"/data/projects/{project_id}/video.mp4",
            "duration_seconds": round(duration, 2),
            "thumbnail_path": thumbnail_path,
            "total_detections": len(detections),
            "mission_id": mission_id,
            "status": "ready",
            "video_fps": fps,
        }

        return {
            "project": project_data,
            "detections": detections,
            "telemetry": telemetry_data,
        }

    def _extract_frame_number(self, filename: str) -> int:
        """Extract frame number from snapshot filename like 'crack_301_491'."""
        parts = filename.split("_")
        if len(parts) >= 3:
            try:
                return int(parts[-1])
            except ValueError:
                pass
        if len(parts) >= 2:
            try:
                return int(parts[-1])
            except ValueError:
                pass
        return 0
