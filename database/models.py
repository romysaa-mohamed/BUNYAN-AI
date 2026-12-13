"""The 18 tables of BUNYAN AI."""
from datetime import date, datetime, timezone

from sqlalchemy import ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


def now():
    """Naive UTC, so SQLite and PostgreSQL behave the same."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(60), unique=True)
    full_name: Mapped[str] = mapped_column(String(120))
    email: Mapped[str | None] = mapped_column(String(150), unique=True)
    password_hash: Mapped[str] = mapped_column(String(200))
    role: Mapped[str] = mapped_column(String(20), default="resident")
    active: Mapped[bool] = mapped_column(default=True)
    failed_logins: Mapped[int] = mapped_column(default=0)
    locked_until: Mapped[datetime | None]
    created_at: Mapped[datetime] = mapped_column(default=now)


class Building(Base):
    __tablename__ = "buildings"
    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(30), unique=True)
    name: Mapped[str] = mapped_column(String(150))
    address: Mapped[str] = mapped_column(String(250), default="")
    latitude: Mapped[float]
    longitude: Mapped[float]
    year_built: Mapped[int | None]
    floors: Mapped[int] = mapped_column(default=1)
    building_type: Mapped[str] = mapped_column(String(50), default="سكني")
    structural_system: Mapped[str] = mapped_column(String(80), default="غير معروف")
    units: Mapped[int | None]
    notes: Mapped[str] = mapped_column(Text, default="")
    is_demo: Mapped[bool] = mapped_column(default=False)
    created_at: Mapped[datetime] = mapped_column(default=now)


class StructuralElement(Base):
    __tablename__ = "structural_elements"
    id: Mapped[int] = mapped_column(primary_key=True)
    building_id: Mapped[int] = mapped_column(ForeignKey("buildings.id", ondelete="CASCADE"))
    element_type: Mapped[str] = mapped_column(String(30))
    floor: Mapped[int] = mapped_column(default=0)
    location: Mapped[str] = mapped_column(String(200), default="")


class Inspection(Base):
    __tablename__ = "inspections"
    id: Mapped[int] = mapped_column(primary_key=True)
    building_id: Mapped[int] = mapped_column(ForeignKey("buildings.id", ondelete="CASCADE"))
    element_id: Mapped[int | None] = mapped_column(ForeignKey("structural_elements.id"))
    inspector_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    inspection_date: Mapped[date]
    inspection_type: Mapped[str] = mapped_column(String(40))
    notes: Mapped[str] = mapped_column(Text, default="")
    severity: Mapped[str | None] = mapped_column(String(20))
    assessment: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(20), default="open")  # open | approved
    approved_at: Mapped[datetime | None]


class Image(Base):
    __tablename__ = "images"
    id: Mapped[int] = mapped_column(primary_key=True)
    building_id: Mapped[int] = mapped_column(ForeignKey("buildings.id", ondelete="CASCADE"))
    element_id: Mapped[int | None] = mapped_column(ForeignKey("structural_elements.id"))
    inspection_id: Mapped[int | None] = mapped_column(ForeignKey("inspections.id"))
    uploader_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    path: Mapped[str] = mapped_column(String(300))
    annotated_path: Mapped[str | None] = mapped_column(String(300))
    location: Mapped[str] = mapped_column(String(200), default="")
    quality_score: Mapped[float | None]
    quality_issues: Mapped[str] = mapped_column(Text, default="")
    painted_surface: Mapped[bool] = mapped_column(default=False)
    taken_at: Mapped[datetime] = mapped_column(default=now)


class AIDetectionResult(Base):
    __tablename__ = "ai_detection_results"
    id: Mapped[int] = mapped_column(primary_key=True)
    image_id: Mapped[int] = mapped_column(ForeignKey("images.id", ondelete="CASCADE"))
    damage_type: Mapped[str] = mapped_column(String(30))
    confidence: Mapped[float]
    x: Mapped[int]
    y: Mapped[int]
    w: Mapped[int]
    h: Mapped[int]
    model_version: Mapped[str] = mapped_column(String(60))
    review: Mapped[str] = mapped_column(String(20), default="pending")  # pending | confirmed | rejected
    created_at: Mapped[datetime] = mapped_column(default=now)


class ImageComparison(Base):
    """Two photos of the same element compared by the Temporal Engine. Counts as evidence only after an
    engineer has not rejected it; an engineer-confirmed one weighs more."""
    __tablename__ = "image_comparisons"
    id: Mapped[int] = mapped_column(primary_key=True)
    building_id: Mapped[int] = mapped_column(ForeignKey("buildings.id", ondelete="CASCADE"))
    before_image_id: Mapped[int] = mapped_column(ForeignKey("images.id", ondelete="CASCADE"))
    after_image_id: Mapped[int] = mapped_column(ForeignKey("images.id", ondelete="CASCADE"))
    verdict: Mapped[str] = mapped_column(String(30))        # possible_growth | no_visible_change
    new_length_px: Mapped[int] = mapped_column(default=0)
    growth_ratio: Mapped[float] = mapped_column(default=0.0)
    inlier_ratio: Mapped[float] = mapped_column(default=0.0)
    model_version: Mapped[str] = mapped_column(String(60), default="")
    review: Mapped[str] = mapped_column(String(20), default="pending")   # pending | confirmed | rejected
    created_at: Mapped[datetime] = mapped_column(default=now)


class Device(Base):
    __tablename__ = "devices"
    id: Mapped[int] = mapped_column(primary_key=True)
    device_type: Mapped[str] = mapped_column(String(40))
    serial: Mapped[str] = mapped_column(String(60), unique=True)
    is_simulated: Mapped[bool] = mapped_column(default=True)


class Measurement(Base):
    __tablename__ = "measurements"
    id: Mapped[int] = mapped_column(primary_key=True)
    building_id: Mapped[int] = mapped_column(ForeignKey("buildings.id", ondelete="CASCADE"))
    inspection_id: Mapped[int] = mapped_column(ForeignKey("inspections.id", ondelete="CASCADE"))
    element_id: Mapped[int | None] = mapped_column(ForeignKey("structural_elements.id"))
    device_id: Mapped[int] = mapped_column(ForeignKey("devices.id"))
    metric: Mapped[str] = mapped_column(String(40))
    value: Mapped[float]
    unit: Mapped[str] = mapped_column(String(10))
    data_source: Mapped[str] = mapped_column(String(20))  # SIMULATED | IMPORTED | MANUAL
    timestamp: Mapped[datetime] = mapped_column(default=now)


class WeatherRecord(Base):
    __tablename__ = "weather_records"
    __table_args__ = (UniqueConstraint("building_id", "kind", "observed_at"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    building_id: Mapped[int] = mapped_column(ForeignKey("buildings.id", ondelete="CASCADE"))
    kind: Mapped[str] = mapped_column(String(12))  # current | historical | forecast
    observed_at: Mapped[datetime]
    temp_max: Mapped[float | None]
    temp_min: Mapped[float | None]
    humidity: Mapped[float | None]
    rain_mm: Mapped[float | None]
    wind_kmh: Mapped[float | None]
    storm: Mapped[bool] = mapped_column(default=False)
    source: Mapped[str] = mapped_column(String(30))


class EarthquakeEvent(Base):
    __tablename__ = "earthquake_events"
    id: Mapped[int] = mapped_column(primary_key=True)
    event_id: Mapped[str] = mapped_column(String(60), unique=True)
    magnitude: Mapped[float]
    latitude: Mapped[float]
    longitude: Mapped[float]
    depth_km: Mapped[float | None]
    event_time: Mapped[datetime]
    place: Mapped[str] = mapped_column(String(200), default="")
    source: Mapped[str] = mapped_column(String(20))
    updated_at: Mapped[datetime | None]


class ResidentReport(Base):
    __tablename__ = "resident_reports"
    id: Mapped[int] = mapped_column(primary_key=True)
    building_id: Mapped[int] = mapped_column(ForeignKey("buildings.id", ondelete="CASCADE"))
    reporter_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    report_type: Mapped[str] = mapped_column(String(50))
    description: Mapped[str] = mapped_column(Text)
    floor: Mapped[int] = mapped_column(default=0)
    location: Mapped[str] = mapped_column(String(200), default="")
    image_id: Mapped[int | None] = mapped_column(ForeignKey("images.id"))
    status: Mapped[str] = mapped_column(String(20), default="new")
    urgent: Mapped[bool] = mapped_column(default=False)
    engineer_reply: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(default=now)


class MaintenanceRecord(Base):
    __tablename__ = "maintenance_records"
    id: Mapped[int] = mapped_column(primary_key=True)
    building_id: Mapped[int] = mapped_column(ForeignKey("buildings.id", ondelete="CASCADE"))
    element_id: Mapped[int | None] = mapped_column(ForeignKey("structural_elements.id"))
    inspection_id: Mapped[int | None] = mapped_column(ForeignKey("inspections.id"))
    maintenance_type: Mapped[str] = mapped_column(String(60))
    description: Mapped[str] = mapped_column(Text, default="")
    done_on: Mapped[date]
    responsible: Mapped[str] = mapped_column(String(120), default="")
    before_image_id: Mapped[int | None] = mapped_column(ForeignKey("images.id"))
    after_image_id: Mapped[int | None] = mapped_column(ForeignKey("images.id"))


class Report(Base):
    __tablename__ = "reports"
    id: Mapped[int] = mapped_column(primary_key=True)
    building_id: Mapped[int] = mapped_column(ForeignKey("buildings.id", ondelete="CASCADE"))
    inspection_id: Mapped[int | None] = mapped_column(ForeignKey("inspections.id"))
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(default=now)


class AIPrioritization(Base):
    __tablename__ = "ai_prioritization"
    id: Mapped[int] = mapped_column(primary_key=True)
    building_id: Mapped[int] = mapped_column(ForeignKey("buildings.id", ondelete="CASCADE"))
    priority: Mapped[str] = mapped_column(String(10))
    score: Mapped[int]
    completeness: Mapped[int]
    reasons_json: Mapped[str] = mapped_column(Text)
    missing_json: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(default=now)


class EmailLog(Base):
    """Every email the system tried to send (or would have, in dry-run mode)."""
    __tablename__ = "email_log"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    to_address: Mapped[str] = mapped_column(String(150))
    subject: Mapped[str] = mapped_column(String(150))
    body: Mapped[str] = mapped_column(String(1000), default="")
    status: Mapped[str] = mapped_column(String(20))      # sent | dry_run | failed
    error: Mapped[str] = mapped_column(String(250), default="")
    created_at: Mapped[datetime] = mapped_column(default=now)


class Notification(Base):
    __tablename__ = "notifications"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    message: Mapped[str] = mapped_column(String(300))
    is_read: Mapped[bool] = mapped_column(default=False)
    created_at: Mapped[datetime] = mapped_column(default=now)


class AuditLog(Base):
    __tablename__ = "audit_logs"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    action: Mapped[str] = mapped_column(String(60))
    details: Mapped[str] = mapped_column(String(300), default="")
    created_at: Mapped[datetime] = mapped_column(default=now)
