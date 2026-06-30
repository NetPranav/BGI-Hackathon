"""
CRUD operations for the inspection database.
Phase 1: Telemetry, missions, inspection events, structure updates, connection logs.
"""

import json
from datetime import datetime, timezone

from sqlalchemy import desc, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from backend.database.models import (
    ConnectionLog, InspectionEvent, InspectionSession, Issue,
    Mission, Structure, StructureUpdate, TelemetryLog,
    ReconstructionJobModel, DigitalTwinModel, GaussianModel,
    ProjectionRegistryModel, ReconstructionValidationModel, MeshAsset,
)


# ── Telemetry ───────────────────────────────────────────────────────

async def create_telemetry(db: AsyncSession, data: dict) -> TelemetryLog:
    vel = data.get("velocity", [0, 0, 0])
    gps = data.get("gps", {})
    log = TelemetryLog(
        timestamp=data.get("timestamp", datetime.now(timezone.utc)),
        battery=data.get("battery"),
        altitude=data.get("altitude"),
        velocity_x=vel[0] if isinstance(vel, list) and len(vel) > 0 else None,
        velocity_y=vel[1] if isinstance(vel, list) and len(vel) > 1 else None,
        velocity_z=vel[2] if isinstance(vel, list) and len(vel) > 2 else None,
        yaw=data.get("yaw"),
        gps_lat=gps.get("lat") if isinstance(gps, dict) else None,
        gps_lon=gps.get("lon") if isinstance(gps, dict) else None,
        flight_mode=data.get("flight_mode"),
        optical_flow_active=data.get("optical_flow_active"),
    )
    db.add(log)
    await db.commit()
    await db.refresh(log)
    return log


async def create_telemetry_batch(db: AsyncSession, data_list: list[dict]) -> None:
    if not data_list:
        return
    logs = []
    for data in data_list:
        vel = data.get("velocity", [0, 0, 0])
        gps = data.get("gps", {})
        log = TelemetryLog(
            timestamp=data.get("timestamp", datetime.now(timezone.utc)),
            battery=data.get("battery"),
            altitude=data.get("altitude"),
            velocity_x=vel[0] if isinstance(vel, list) and len(vel) > 0 else None,
            velocity_y=vel[1] if isinstance(vel, list) and len(vel) > 1 else None,
            velocity_z=vel[2] if isinstance(vel, list) and len(vel) > 2 else None,
            yaw=data.get("yaw"),
            gps_lat=gps.get("lat") if isinstance(gps, dict) else None,
            gps_lon=gps.get("lon") if isinstance(gps, dict) else None,
            flight_mode=data.get("flight_mode"),
            optical_flow_active=data.get("optical_flow_active"),
        )
        logs.append(log)
    
    db.add_all(logs)
    await db.commit()


async def get_latest_telemetry(db: AsyncSession) -> TelemetryLog | None:
    result = await db.execute(
        select(TelemetryLog).order_by(desc(TelemetryLog.timestamp)).limit(1)
    )
    return result.scalar_one_or_none()


async def get_telemetry_history(db: AsyncSession, limit: int = 100) -> list[TelemetryLog]:
    result = await db.execute(
        select(TelemetryLog).order_by(desc(TelemetryLog.timestamp)).limit(limit)
    )
    return list(result.scalars().all())


# ── Inspection Events ───────────────────────────────────────────────

async def create_inspection_event(db: AsyncSession, data: dict) -> InspectionEvent:
    event = InspectionEvent(
        timestamp=data.get("timestamp", datetime.now(timezone.utc)),
        target_id=data.get("target_id"),
        inspection_state=data.get("inspection_state"),
        tracking_confidence=data.get("tracking_confidence"),
        inspection_mode=data.get("inspection_mode"),
        status=data.get("status"),
        video_start=data.get("video_start"),
        video_end=data.get("video_end"),
        inspection_quality=data.get("inspection_quality"),
        mission_id=data.get("mission_id"),
    )
    db.add(event)
    await db.commit()
    await db.refresh(event)
    return event


async def get_inspection_events(
    db: AsyncSession, target_id: str | None = None, limit: int = 100
) -> list[InspectionEvent]:
    q = select(InspectionEvent).order_by(desc(InspectionEvent.timestamp))
    if target_id:
        q = q.where(InspectionEvent.target_id == target_id)
    result = await db.execute(q.limit(limit))
    return list(result.scalars().all())


# ── Structure Updates ───────────────────────────────────────────────

async def create_structure_update(db: AsyncSession, data: dict) -> StructureUpdate:
    upd = StructureUpdate(
        timestamp=data.get("timestamp", datetime.now(timezone.utc)),
        structure_id=data["structure_id"],
        structure_type=data.get("structure_type"),
        data=json.dumps(data.get("data", {})),
        mission_id=data.get("mission_id"),
    )
    db.add(upd)
    await db.commit()
    await db.refresh(upd)
    return upd


# ── Connection Logs ─────────────────────────────────────────────────

async def create_connection_log(db: AsyncSession, state: str, source: str = "jetson") -> ConnectionLog:
    log = ConnectionLog(
        timestamp=datetime.now(timezone.utc),
        state=state,
        source=source,
    )
    db.add(log)
    await db.commit()
    await db.refresh(log)
    return log


# ── Missions ────────────────────────────────────────────────────────

async def create_mission(db: AsyncSession, data: dict) -> Mission:
    mission = Mission(**data)
    db.add(mission)
    await db.commit()
    await db.refresh(mission)
    return mission


async def update_mission(db: AsyncSession, mission_id: str, data: dict) -> None:
    await db.execute(update(Mission).where(Mission.id == mission_id).values(**data))
    await db.commit()


async def get_mission(db: AsyncSession, mission_id: str) -> Mission | None:
    result = await db.execute(select(Mission).where(Mission.id == mission_id))
    return result.scalar_one_or_none()


async def list_missions(db: AsyncSession, limit: int = 20) -> list[Mission]:
    result = await db.execute(
        select(Mission).order_by(desc(Mission.start_time)).limit(limit)
    )
    return list(result.scalars().all())


# ── Issues (Phase 2 — preserved) ───────────────────────────────────

async def create_issue(db: AsyncSession, data: dict) -> Issue:
    issue = Issue(
        issue_type=data["issue_type"], confidence=data["confidence"],
        timestamp=data.get("timestamp", datetime.now(timezone.utc)),
        bbox_x1=data["bbox"][0], bbox_y1=data["bbox"][1],
        bbox_x2=data["bbox"][2], bbox_y2=data["bbox"][3],
        image_path=data.get("image_path"), frame_number=data.get("frame_number"),
        gps_lat=data.get("gps_lat"), gps_lon=data.get("gps_lon"),
        altitude=data.get("altitude"),
        structure_id=data.get("structure_id"), structure_type=data.get("structure_type"),
        inspection_id=data.get("inspection_id"), frame_id=data.get("frame_id"),
        tracking_id=data.get("tracking_id"),
    )
    db.add(issue)
    await db.commit()
    await db.refresh(issue)
    return issue


async def get_recent_issues(db: AsyncSession, limit: int = 50) -> list[Issue]:
    result = await db.execute(select(Issue).order_by(desc(Issue.timestamp)).limit(limit))
    return list(result.scalars().all())


async def get_issue_counts(db: AsyncSession) -> dict[str, int]:
    result = await db.execute(
        select(Issue.issue_type, func.count(Issue.id)).group_by(Issue.issue_type)
    )
    return {row[0]: row[1] for row in result.all()}


# ── Inspections (Phase 2 — preserved) ──────────────────────────────

async def create_inspection(db: AsyncSession, data: dict) -> InspectionSession:
    session = InspectionSession(**data)
    db.add(session)
    await db.commit()
    await db.refresh(session)
    return session


async def get_active_inspection(db: AsyncSession) -> InspectionSession | None:
    result = await db.execute(
        select(InspectionSession).where(InspectionSession.status == "active")
        .order_by(desc(InspectionSession.start_time)).limit(1)
    )
    return result.scalar_one_or_none()


async def list_inspections(db: AsyncSession, limit: int = 20) -> list[InspectionSession]:
    result = await db.execute(
        select(InspectionSession).order_by(desc(InspectionSession.start_time)).limit(limit)
    )
    return list(result.scalars().all())


# ── Structures (Phase 2 — preserved) ───────────────────────────────

async def create_structure(db: AsyncSession, data: dict) -> Structure:
    structure = Structure(**data)
    db.add(structure)
    await db.commit()
    await db.refresh(structure)
    return structure


async def list_structures(db: AsyncSession, limit: int = 100) -> list[Structure]:
    result = await db.execute(
        select(Structure).order_by(desc(Structure.last_seen)).limit(limit)
    )
    return list(result.scalars().all())


# ── Reconstruction / Digital Twin Persistence (Phase 4) ─────────────

async def upsert_reconstruction_job(db: AsyncSession, data: dict) -> None:
    existing = await db.get(ReconstructionJobModel, data["job_id"])
    values = {
        "structure_id": data["structure_id"],
        "clip_path": data["clip_path"],
        "status": data["status"],
        "priority": data.get("priority", 0.5),
        "progress": data.get("progress", 0.0),
        "retries": data.get("retries", 0),
        "error_message": data.get("error_message"),
        "workspace_dir": data.get("workspace_dir"),
    }
    if existing:
        for key, value in values.items():
            setattr(existing, key, value)
    else:
        db.add(ReconstructionJobModel(id=data["job_id"], **values))
    await db.commit()


async def upsert_digital_twin(db: AsyncSession, data: dict) -> None:
    existing = await db.get(DigitalTwinModel, data["structure_id"])
    values = {
        "reconstruction_status": data.get("reconstruction_status", "unknown"),
        "gaussian_model_path": data.get("gaussian_model_path"),
        "mesh_path": data.get("mesh_path"),
        "quality_score": data.get("quality_score"),
        "metadata_json": json.dumps(data),
    }
    if existing:
        for key, value in values.items():
            setattr(existing, key, value)
    else:
        db.add(DigitalTwinModel(structure_id=data["structure_id"], **values))
    await db.commit()


async def create_gaussian_model(db: AsyncSession, data: dict) -> GaussianModel:
    model = GaussianModel(
        structure_id=data["structure_id"],
        model_path=data["model_path"],
        iterations=data.get("iterations"),
        status=data.get("status", "ready"),
    )
    db.add(model)
    await db.commit()
    await db.refresh(model)
    return model


async def create_projection_entry(db: AsyncSession, data: dict) -> ProjectionRegistryModel:
    entry = ProjectionRegistryModel(
        issue_id=data["issue_id"],
        structure_id=data["structure_id"],
        projection_data=json.dumps(data.get("projection_data", data)),
        severity=data.get("severity"),
    )
    db.add(entry)
    await db.commit()
    await db.refresh(entry)
    return entry


async def create_reconstruction_validation(db: AsyncSession, data: dict) -> ReconstructionValidationModel:
    validation = ReconstructionValidationModel(
        structure_id=data["structure_id"],
        reconstruction_quality=data.get("reconstruction_quality"),
        mesh_quality=data.get("mesh_quality"),
        gaussian_quality=data.get("gaussian_quality"),
        projection_quality=data.get("projection_quality"),
        overall_score=data.get("overall_score"),
        valid=data.get("valid", False),
    )
    db.add(validation)
    await db.commit()
    await db.refresh(validation)
    return validation


async def create_mesh_asset(db: AsyncSession, data: dict) -> MeshAsset:
    asset = MeshAsset(
        structure_id=data["structure_id"],
        mesh_path=data["mesh_path"],
        asset_type=data.get("asset_type", "obj"),
    )
    db.add(asset)
    await db.commit()
    await db.refresh(asset)
    return asset


# ── Projects (Phase 10 — Dashboard) ────────────────────────────

from backend.database.models import Project, ProjectDetection


async def create_project(db: AsyncSession, data: dict) -> Project:
    project = Project(
        id=data["id"], name=data["name"],
        description=data.get("description"),
        video_path=data.get("video_path"),
        duration_seconds=data.get("duration_seconds"),
        thumbnail_path=data.get("thumbnail_path"),
        total_detections=data.get("total_detections", 0),
        mission_id=data.get("mission_id"),
        status=data.get("status", "ready"),
        video_fps=data.get("video_fps"),
    )
    db.add(project)
    await db.commit()
    await db.refresh(project)
    return project


async def get_project(db: AsyncSession, project_id: str) -> Project | None:
    result = await db.execute(select(Project).where(Project.id == project_id))
    return result.scalar_one_or_none()


async def list_projects(db: AsyncSession, limit: int = 50) -> list[Project]:
    result = await db.execute(
        select(Project).order_by(desc(Project.created_at)).limit(limit)
    )
    return list(result.scalars().all())


async def update_project(db: AsyncSession, project_id: str, data: dict) -> None:
    await db.execute(update(Project).where(Project.id == project_id).values(**data))
    await db.commit()


async def delete_project(db: AsyncSession, project_id: str) -> bool:
    proj = await get_project(db, project_id)
    if not proj:
        return False
    # Delete associated detections
    await db.execute(
        select(ProjectDetection).where(ProjectDetection.project_id == project_id)
    )
    from sqlalchemy import delete as sa_delete
    await db.execute(sa_delete(ProjectDetection).where(ProjectDetection.project_id == project_id))
    await db.delete(proj)
    await db.commit()
    return True


async def create_project_detection(db: AsyncSession, data: dict) -> ProjectDetection:
    det = ProjectDetection(
        project_id=data["project_id"],
        video_timestamp_sec=data["video_timestamp_sec"],
        frame_number=data.get("frame_number"),
        class_name=data["class_name"],
        confidence=data["confidence"],
        severity=data.get("severity"),
        bbox_x1=data["bbox"][0], bbox_y1=data["bbox"][1],
        bbox_x2=data["bbox"][2], bbox_y2=data["bbox"][3],
        thumbnail_path=data.get("thumbnail_path"),
        telemetry_json=json.dumps(data.get("telemetry", {})),
        tracking_id=data.get("tracking_id"),
        issue_id=data.get("issue_id"),
        nim_analysis=data.get("nim_analysis"),
    )
    db.add(det)
    await db.commit()
    await db.refresh(det)
    return det


async def create_project_detections_batch(db: AsyncSession, detections: list[dict]) -> None:
    if not detections:
        return
    objects = []
    for data in detections:
        objects.append(ProjectDetection(
            project_id=data["project_id"],
            video_timestamp_sec=data["video_timestamp_sec"],
            frame_number=data.get("frame_number"),
            class_name=data["class_name"],
            confidence=data["confidence"],
            severity=data.get("severity"),
            bbox_x1=data["bbox"][0], bbox_y1=data["bbox"][1],
            bbox_x2=data["bbox"][2], bbox_y2=data["bbox"][3],
            thumbnail_path=data.get("thumbnail_path"),
            telemetry_json=json.dumps(data.get("telemetry", {})),
            tracking_id=data.get("tracking_id"),
            issue_id=data.get("issue_id"),
            nim_analysis=data.get("nim_analysis"),
        ))
    db.add_all(objects)
    await db.commit()


async def get_project_detections(
    db: AsyncSession, project_id: str, class_filter: str | None = None
) -> list[ProjectDetection]:
    q = select(ProjectDetection).where(
        ProjectDetection.project_id == project_id
    ).order_by(ProjectDetection.video_timestamp_sec)
    if class_filter:
        q = q.where(ProjectDetection.class_name == class_filter)
    result = await db.execute(q)
    return list(result.scalars().all())


async def get_project_detection_summary(db: AsyncSession, project_id: str) -> dict:
    result = await db.execute(
        select(ProjectDetection.class_name, func.count(ProjectDetection.id))
        .where(ProjectDetection.project_id == project_id)
        .group_by(ProjectDetection.class_name)
    )
    return {row[0]: row[1] for row in result.all()}

