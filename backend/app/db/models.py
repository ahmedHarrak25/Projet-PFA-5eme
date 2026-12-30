# =============================================================================
# models.py — Les 4 tables de la base de données
# -----------------------------------------------------------------------------
# Chaque classe = une table ; chaque attribut = une colonne.
#   Device      : un appareil IoT (capteur) et sa configuration
#   Measurement : une valeur mesurée (ex : temperature = 25.4) — table commune
#                 aux 3 protocoles, c'est ce qui rend la plateforme "générique"
#   AlertRule   : une règle de seuil (ex : temperature > 30)
#   Alert       : une alerte déclenchée quand une règle est franchie
#
# Mapped[...]      : le type Python de la colonne
# mapped_column()  : les options de la colonne (taille, obligatoire, index...)
# relationship()   : lien entre deux tables (ex : un appareil -> ses mesures)
# index=True       : accélère les recherches sur cette colonne
# =============================================================================

from datetime import datetime, timezone
from sqlalchemy import String, Integer, Float, Boolean, ForeignKey, Text, JSON
from sqlalchemy.types import DateTime as SADateTime, TypeDecorator
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.db.database import Base


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(Text, nullable=False)
    role: Mapped[str] = mapped_column(String(20), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class UserDeviceGrant(Base):
    __tablename__ = "user_device_grants"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    device_id: Mapped[int] = mapped_column(ForeignKey("devices.id", ondelete="CASCADE"), primary_key=True)


class LoginSession(Base):
    __tablename__ = "login_sessions"

    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    expires_at: Mapped[datetime] = mapped_column(SADateTime, nullable=False)


def utcnow() -> datetime:
    """Heure actuelle en UTC (heure universelle, sans décalage horaire)."""
    return datetime.now(timezone.utc)


class DateTime(TypeDecorator):
    """Colonne date/heure TOUJOURS en UTC.

    Problème résolu : SQLite ne sait pas mémoriser le fuseau horaire. Il rendait
    "2026-12-09 14:30:00" sans préciser que c'est de l'UTC ; l'API renvoyait donc
    une date sans "Z" et le navigateur la prenait pour une heure locale
    (1 h de décalage au Maroc). Les filtres de période avec un fuseau (+01:00)
    étaient aussi faux.

    Fonctionnement :
      - en ÉCRITURE (et dans les filtres) : toute date avec fuseau est convertie
        en UTC avant d'aller en base (une date sans fuseau est considérée UTC) ;
      - en LECTURE : on rattache le fuseau UTC à la date lue.
    Le format stocké en base ne change pas : les bases existantes restent valables.
    `timezone=True` est accepté pour garder la même écriture que SQLAlchemy.
    """

    impl = SADateTime
    cache_ok = True

    def __init__(self, timezone: bool = True):
        super().__init__()

    def process_bind_param(self, value, dialect):
        if value is not None and value.tzinfo is not None:
            value = value.astimezone(timezone.utc).replace(tzinfo=None)
        return value

    def process_result_value(self, value, dialect):
        if value is not None and value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        return value


class Device(Base):
    __tablename__ = "devices"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)  # identifiant unique (auto)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    device_type: Mapped[str] = mapped_column(String(80), nullable=False)  # texte libre : temperature_sensor, co2_sensor...
    protocol: Mapped[str] = mapped_column(String(10), nullable=False)  # MQTT | HTTP | COAP
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)  # un appareil inactif est refusé
    # Champs spécifiques à chaque protocole (un seul est utile selon le protocole) :
    mqtt_topic: Mapped[str | None] = mapped_column(String(255), nullable=True)  # MQTT : topic écouté
    http_endpoint_hint: Mapped[str | None] = mapped_column(String(255), nullable=True)  # HTTP : URL à appeler (information)
    coap_resource: Mapped[str | None] = mapped_column(String(255), nullable=True)  # CoAP : chemin de la ressource
    message_format: Mapped[str] = mapped_column(String(20), default="json", nullable=False)  # json|binary|csv|key_value
    mapping_spec: Mapped[dict | None] = mapped_column(JSON, nullable=True)  # mapping de décodage (versionné)
    metadata_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)  # infos libres (lieu, métriques...)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    # Liens vers les autres tables.
    # cascade="all, delete-orphan" : supprimer un appareil supprime aussi
    # ses mesures, ses règles et ses alertes.
    measurements: Mapped[list["Measurement"]] = relationship(back_populates="device", cascade="all, delete-orphan")
    alert_rules: Mapped[list["AlertRule"]] = relationship(back_populates="device", cascade="all, delete-orphan")
    alerts: Mapped[list["Alert"]] = relationship(back_populates="device", cascade="all, delete-orphan")


class Measurement(Base):
    __tablename__ = "measurements"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    # ForeignKey = clé étrangère : chaque mesure appartient à un appareil existant
    device_id: Mapped[int] = mapped_column(ForeignKey("devices.id", ondelete="CASCADE"), index=True, nullable=False)
    metric: Mapped[str] = mapped_column(String(80), index=True, nullable=False)  # nom libre : temperature, co2...
    value: Mapped[float] = mapped_column(Float, nullable=False)  # toujours un nombre
    unit: Mapped[str | None] = mapped_column(String(30), nullable=True)  # C, %, ppm... (facultatif)
    protocol: Mapped[str] = mapped_column(String(10), nullable=False)  # par quel protocole la mesure est arrivée
    measured_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True, nullable=False)  # quand le capteur a mesuré
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)  # quand le serveur l'a reçue
    metadata_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)  # métadonnées extraites (facultatif)

    device: Mapped["Device"] = relationship(back_populates="measurements")
    alerts: Mapped[list["Alert"]] = relationship(back_populates="measurement")


class AlertRule(Base):
    __tablename__ = "alert_rules"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    device_id: Mapped[int] = mapped_column(ForeignKey("devices.id", ondelete="CASCADE"), index=True, nullable=False)
    metric: Mapped[str] = mapped_column(String(80), nullable=False)  # métrique surveillée
    operator: Mapped[str] = mapped_column(String(10), nullable=False)  # gt (>), gte (>=), lt (<), lte (<=)
    threshold: Mapped[float] = mapped_column(Float, nullable=False)  # le seuil
    severity: Mapped[str] = mapped_column(String(20), default="warning", nullable=False)  # info | warning | critical
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    condition_mode: Mapped[str] = mapped_column(String(10), default="all", nullable=False)  # all|any (tranche 7)
    max_age_seconds: Mapped[int | None] = mapped_column(Integer, nullable=True)  # fraîcheur (tranche 7)
    conditions_json: Mapped[list | None] = mapped_column(JSON, nullable=True)  # conditions composées (tranche 7)
    reactivation_pending: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)  # réactivation après résolution manuelle
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    device: Mapped["Device"] = relationship(back_populates="alert_rules")
    alerts: Mapped[list["Alert"]] = relationship(back_populates="rule")


class Alert(Base):
    __tablename__ = "alerts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    device_id: Mapped[int] = mapped_column(ForeignKey("devices.id", ondelete="CASCADE"), index=True, nullable=False)
    # Mesure et règle à l'origine de l'alerte (peuvent devenir vides si on les supprime)
    measurement_id: Mapped[int | None] = mapped_column(ForeignKey("measurements.id", ondelete="SET NULL"), nullable=True)
    rule_id: Mapped[int | None] = mapped_column(ForeignKey("alert_rules.id", ondelete="SET NULL"), nullable=True)
    # Copie des valeurs au moment du déclenchement ("photo" de la situation)
    metric: Mapped[str] = mapped_column(String(80), nullable=False)
    value: Mapped[float] = mapped_column(Float, nullable=False)
    threshold: Mapped[float] = mapped_column(Float, nullable=False)
    severity: Mapped[str] = mapped_column(String(20), default="warning", nullable=False)
    message: Mapped[str] = mapped_column(String(255), nullable=False)  # texte lisible
    status: Mapped[str] = mapped_column(String(20), default="active", nullable=False)  # active ou resolved (résolue)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)  # rempli à la résolution
    trigger_snapshot: Mapped[dict | list | None] = mapped_column(JSON, nullable=True)  # preuves de déclenchement (tranche 7/8)
    acknowledged_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    resolved_reason: Mapped[str | None] = mapped_column(String(50), nullable=True)

    device: Mapped["Device"] = relationship(back_populates="alerts")
    measurement: Mapped["Measurement | None"] = relationship(back_populates="alerts")
    rule: Mapped["AlertRule | None"] = relationship(back_populates="alerts")
