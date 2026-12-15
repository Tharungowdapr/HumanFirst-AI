"""Import all models so Alembic and SQLAlchemy can discover them."""
from app.models.organization import Organization, Department  # noqa: F401
from app.models.user import User  # noqa: F401
from app.models.worker import (  # noqa: F401
    BreakRecord,
    Shift,
    TaskAssignment,
    TaskDefinition,
    WorkerProfile,
)
from app.models.device import Device, DeviceDataSource  # noqa: F401
from app.models.sensor import SensorReading, ActivitySegment  # noqa: F401
from app.models.assessment import AIAssessment, Recommendation  # noqa: F401
from app.models.alert import Alert, AlertAcknowledgement  # noqa: F401
from app.models.simulation import SimulationSession, SimulationScenario  # noqa: F401
from app.models.audit import AuditEvent  # noqa: F401
from app.models.integration import IntegrationConfig, ModelVersion  # noqa: F401
