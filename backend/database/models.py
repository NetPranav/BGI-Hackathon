"""
SQLAlchemy ORM models for the infrastructure inspection database.
Phase 1: TelemetryLog, Mission, InspectionEvent, StructureUpdate, ConnectionLog
Phase 2+: Issue, InspectionSession, Structure (preserved)
"""

from datetime import datetime
from sqlalchemy import Boolean, Column, DateTime, Float, Integer, String, Text, func
from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    pass


class TelemetryLog(Base):
    __tablename__ = "telemetry_logs"
    id = Column(Integer, primary_key=True, autoincrement=True)
    timestamp = Column(DateTime, nullable=False, default=func.now(), index=True)
    battery = Column(Float, nullable=True)
    altitude = Column(Float, nullable=True)
    velocity_x = Column(Float, nullable=True)
    velocity_y = Column(Float, nullable=True)
    velocity_z = Column(Float, nullable=True)
    yaw = Column(Float, nullable=True)
    gps_lat = Column(Float, nullable=True)
    gps_lon = Column(Float, nullable=True)
    flight_mode = Column(String, nullable=True)
    optical_flow_active = Column(Boolean, nullable=True)

    def to_dict(self):
        return {
            "id": self.id,
            "timestamp": self.timestamp.isoformat() if self.timestamp else None,
            "battery": self.battery, "altitude": self.altitude,
            "velocity": [self.velocity_x, self.velocity_y, self.velocity_z],
            "yaw": self.yaw,
            "gps": {"lat": self.gps_lat, "lon": self.gps_lon} if self.gps_lat else None,
            "flight_mode": self.flight_mode,
            "optical_flow_active": self.optical_flow_active,
        }


class Mission(Base):
    __tablename__ = "missions"
    id = Column(String, primary_key=True)
    start_time = Column(DateTime, nullable=False)
    end_time = Column(DateTime, nullable=True)
    status = Column(String, nullable=False, default="recording")
    frame_count = Column(Integer, default=0)
    data_path = Column(String, nullable=True)
    inspection_id = Column(String, nullable=True, index=True)

    def to_dict(self):
        return {
            "id": self.id,
            "start_time": self.start_time.isoformat() if self.start_time else None,
            "end_time": self.end_time.isoformat() if self.end_time else None,
            "status": self.status, "frame_count": self.frame_count,
            "data_path": self.data_path, "inspection_id": self.inspection_id,
        }


class InspectionEvent(Base):
    __tablename__ = "inspection_events"
    id = Column(Integer, primary_key=True, autoincrement=True)
    timestamp = Column(DateTime, nullable=False, default=func.now(), index=True)
    target_id = Column(String, nullable=True, index=True)
    inspection_state = Column(String, nullable=True)
    tracking_confidence = Column(Float, nullable=True)
    inspection_mode = Column(String, nullable=True)
    status = Column(String, nullable=True)
    video_start = Column(Float, nullable=True)
    video_end = Column(Float, nullable=True)
    inspection_quality = Column(Float, nullable=True)
    mission_id = Column(String, nullable=True, index=True)

    def to_dict(self):
        return {
            "id": self.id,
            "timestamp": self.timestamp.isoformat() if self.timestamp else None,
            "target_id": self.target_id, "inspection_state": self.inspection_state,
            "tracking_confidence": self.tracking_confidence,
            "inspection_mode": self.inspection_mode, "status": self.status,
            "video_start": self.video_start, "video_end": self.video_end,
            "inspection_quality": self.inspection_quality, "mission_id": self.mission_id,
        }


class StructureUpdate(Base):
    __tablename__ = "structure_updates"
    id = Column(Integer, primary_key=True, autoincrement=True)
    timestamp = Column(DateTime, nullable=False, default=func.now(), index=True)
    structure_id = Column(String, nullable=False, index=True)
    structure_type = Column(String, nullable=True)
    data = Column(Text, nullable=True)
    mission_id = Column(String, nullable=True, index=True)

    def to_dict(self):
        return {
            "id": self.id,
            "timestamp": self.timestamp.isoformat() if self.timestamp else None,
            "structure_id": self.structure_id, "structure_type": self.structure_type,
            "data": self.data, "mission_id": self.mission_id,
        }


class ConnectionLog(Base):
    __tablename__ = "connection_logs"
    id = Column(Integer, primary_key=True, autoincrement=True)
    timestamp = Column(DateTime, nullable=False, default=func.now(), index=True)
    state = Column(String, nullable=False)
    source = Column(String, nullable=True)

    def to_dict(self):
        return {
            "id": self.id,
            "timestamp": self.timestamp.isoformat() if self.timestamp else None,
            "state": self.state, "source": self.source,
        }


# ── Phase 2+ Models (preserved) ────────────────────────────────

class Issue(Base):
    __tablename__ = "issues"
    id = Column(Integer, primary_key=True, autoincrement=True)
    issue_type = Column(String, nullable=False, index=True)
    confidence = Column(Float, nullable=False)
    timestamp = Column(DateTime, nullable=False, default=func.now(), index=True)
    bbox_x1 = Column(Float, nullable=False)
    bbox_y1 = Column(Float, nullable=False)
    bbox_x2 = Column(Float, nullable=False)
    bbox_y2 = Column(Float, nullable=False)
    image_path = Column(String, nullable=True)
    frame_number = Column(Integer, nullable=True)
    gps_lat = Column(Float, nullable=True)
    gps_lon = Column(Float, nullable=True)
    altitude = Column(Float, nullable=True)
    drone_battery = Column(Float, nullable=True)
    drone_speed = Column(Float, nullable=True)
    drone_mode = Column(String, nullable=True)
    structure_id = Column(String, nullable=True, index=True)
    structure_type = Column(String, nullable=True)
    inspection_id = Column(String, nullable=True, index=True)
    frame_id = Column(Integer, nullable=True)
    tracking_id = Column(Integer, nullable=True, index=True)
    full_frame_path = Column(String, nullable=True)
    world_x = Column(Float, nullable=True)
    world_y = Column(Float, nullable=True)
    world_z = Column(Float, nullable=True)

    def to_dict(self):
        d = {"id": self.id, "issue_type": self.issue_type,
             "confidence": round(self.confidence, 3),
             "timestamp": self.timestamp.isoformat() if self.timestamp else None,
             "bbox": [self.bbox_x1, self.bbox_y1, self.bbox_x2, self.bbox_y2],
             "structure_id": self.structure_id, "tracking_id": self.tracking_id}
        return d


class InspectionSession(Base):
    __tablename__ = "inspection_sessions"
    id = Column(String, primary_key=True)
    start_time = Column(DateTime, nullable=False)
    end_time = Column(DateTime, nullable=True)
    status = Column(String, nullable=False, default="active")
    total_issues = Column(Integer, default=0)
    total_structures = Column(Integer, default=0)
    notes = Column(String, nullable=True)

    def to_dict(self):
        return {"id": self.id, "status": self.status,
                "start_time": self.start_time.isoformat() if self.start_time else None,
                "end_time": self.end_time.isoformat() if self.end_time else None}


class Structure(Base):
    __tablename__ = "structures"
    id = Column(String, primary_key=True)
    structure_type = Column(String, nullable=False)
    first_seen = Column(DateTime, nullable=False)
    last_seen = Column(DateTime, nullable=True)
    inspection_id = Column(String, nullable=True, index=True)
    issue_count = Column(Integer, default=0)
    bbox_x1 = Column(Float, nullable=True)
    bbox_y1 = Column(Float, nullable=True)
    bbox_x2 = Column(Float, nullable=True)
    bbox_y2 = Column(Float, nullable=True)

    def to_dict(self):
        return {"id": self.id, "structure_type": self.structure_type,
                "first_seen": self.first_seen.isoformat() if self.first_seen else None,
                "last_seen": self.last_seen.isoformat() if self.last_seen else None,
                "issue_count": self.issue_count}


class ReconstructionJobModel(Base):
    __tablename__ = "reconstruction_jobs"
    id = Column(String, primary_key=True)
    structure_id = Column(String, nullable=False, index=True)
    clip_path = Column(String, nullable=False)
    status = Column(String, nullable=False, index=True)
    priority = Column(Float, default=0.5)
    progress = Column(Float, default=0.0)
    retries = Column(Integer, default=0)
    error_message = Column(Text, nullable=True)
    workspace_dir = Column(String, nullable=True)
    created_at = Column(DateTime, nullable=False, default=func.now())
    updated_at = Column(DateTime, nullable=False, default=func.now(), onupdate=func.now())


class DigitalTwinModel(Base):
    __tablename__ = "digital_twins"
    structure_id = Column(String, primary_key=True)
    reconstruction_status = Column(String, nullable=False, index=True)
    gaussian_model_path = Column(String, nullable=True)
    mesh_path = Column(String, nullable=True)
    quality_score = Column(Float, nullable=True)
    metadata_json = Column("metadata", Text, nullable=True)
    created_at = Column(DateTime, nullable=False, default=func.now())
    updated_at = Column(DateTime, nullable=False, default=func.now(), onupdate=func.now())


class GaussianModel(Base):
    __tablename__ = "gaussian_models"
    id = Column(Integer, primary_key=True, autoincrement=True)
    structure_id = Column(String, nullable=False, index=True)
    model_path = Column(String, nullable=False)
    iterations = Column(Integer, nullable=True)
    status = Column(String, nullable=False, default="ready")
    created_at = Column(DateTime, nullable=False, default=func.now())


class ProjectionRegistryModel(Base):
    __tablename__ = "projection_registry"
    id = Column(Integer, primary_key=True, autoincrement=True)
    issue_id = Column(String, nullable=False, index=True)
    structure_id = Column(String, nullable=False, index=True)
    projection_data = Column(Text, nullable=False)
    severity = Column(String, nullable=True)
    created_at = Column(DateTime, nullable=False, default=func.now())


class ReconstructionValidationModel(Base):
    __tablename__ = "reconstruction_validation"
    id = Column(Integer, primary_key=True, autoincrement=True)
    structure_id = Column(String, nullable=False, index=True)
    reconstruction_quality = Column(Float, nullable=True)
    mesh_quality = Column(Float, nullable=True)
    gaussian_quality = Column(Float, nullable=True)
    projection_quality = Column(Float, nullable=True)
    overall_score = Column(Float, nullable=True)
    valid = Column(Boolean, default=False)
    created_at = Column(DateTime, nullable=False, default=func.now())


class MeshAsset(Base):
    __tablename__ = "mesh_assets"
    id = Column(Integer, primary_key=True, autoincrement=True)
    structure_id = Column(String, nullable=False, index=True)
    mesh_path = Column(String, nullable=False)
    asset_type = Column(String, nullable=False)
    created_at = Column(DateTime, nullable=False, default=func.now())


# ── Phase 10: Project Dashboard Models ──────────────────────────

class Project(Base):
    __tablename__ = "projects"
    id = Column(String, primary_key=True)
    name = Column(String, nullable=False)
    description = Column(Text, nullable=True)
    created_at = Column(DateTime, nullable=False, default=func.now())
    updated_at = Column(DateTime, nullable=False, default=func.now(), onupdate=func.now())
    video_path = Column(String, nullable=True)
    duration_seconds = Column(Float, nullable=True)
    thumbnail_path = Column(String, nullable=True)
    total_detections = Column(Integer, default=0)
    mission_id = Column(String, nullable=True, index=True)
    status = Column(String, nullable=False, default="ready")  # processing | ready | archived
    video_fps = Column(Float, nullable=True)

    def to_dict(self):
        return {
            "id": self.id, "name": self.name,
            "description": self.description,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
            "video_path": self.video_path,
            "duration_seconds": self.duration_seconds,
            "thumbnail_path": self.thumbnail_path,
            "total_detections": self.total_detections,
            "mission_id": self.mission_id,
            "status": self.status,
            "video_fps": self.video_fps,
        }


class ProjectDetection(Base):
    __tablename__ = "project_detections"
    id = Column(Integer, primary_key=True, autoincrement=True)
    project_id = Column(String, nullable=False, index=True)
    video_timestamp_sec = Column(Float, nullable=False, index=True)
    frame_number = Column(Integer, nullable=True)
    class_name = Column(String, nullable=False, index=True)
    confidence = Column(Float, nullable=False)
    severity = Column(String, nullable=True)
    bbox_x1 = Column(Float, nullable=False)
    bbox_y1 = Column(Float, nullable=False)
    bbox_x2 = Column(Float, nullable=False)
    bbox_y2 = Column(Float, nullable=False)
    thumbnail_path = Column(String, nullable=True)
    telemetry_json = Column(Text, nullable=True)
    tracking_id = Column(String, nullable=True)
    issue_id = Column(String, nullable=True)
    nim_analysis = Column(Text, nullable=True)
    created_at = Column(DateTime, nullable=False, default=func.now())

    def to_dict(self):
        import json as _json
        telem = None
        if self.telemetry_json:
            try:
                telem = _json.loads(self.telemetry_json)
            except Exception:
                telem = {}
        return {
            "id": self.id, "project_id": self.project_id,
            "video_timestamp_sec": self.video_timestamp_sec,
            "frame_number": self.frame_number,
            "class_name": self.class_name, "confidence": round(self.confidence, 3),
            "severity": self.severity,
            "bbox": [self.bbox_x1, self.bbox_y1, self.bbox_x2, self.bbox_y2],
            "thumbnail_path": self.thumbnail_path,
            "telemetry": telem,
            "tracking_id": self.tracking_id,
            "issue_id": self.issue_id,
            "nim_analysis": self.nim_analysis,
        }
