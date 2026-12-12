# =============================================================================
# logging_config.py — Format des messages affichés dans la console (les "logs")
# Exemple de ligne : 2026-12-12 10:00:00 | INFO | mqtt_manager | Connecté au broker MQTT
# =============================================================================

import logging
import sys


def setup_logging() -> None:
    logging.basicConfig(
        level=logging.INFO,  # on affiche INFO, WARNING et ERROR (pas les détails DEBUG)
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
        handlers=[logging.StreamHandler(sys.stdout)],  # écriture dans la console
    )
