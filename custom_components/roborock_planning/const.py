"""Constanten voor Roborock planning."""

from datetime import timedelta

DOMAIN = "roborock_planning"
ROBOROCK_DOMAIN = "roborock"

CONF_ROBOROCK_ENTRY_ID = "roborock_entry_id"

# De Roborock-app meldt een gewijzigde planning niet; dit is de maximale vertraging.
UPDATE_INTERVAL = timedelta(minutes=30)

# Ververs kort na een gepland moment, zodat de volgende planning direct in beeld komt.
REFRESH_AFTER_RUN = timedelta(minutes=2)

# Een eenmalige planning met een vaste datum waarvan de eerstvolgende keer verder dan
# dit weg ligt, is al geweest (cron kent geen jaartal, dus die zou volgend jaar terugkomen).
ONE_OFF_HORIZON = timedelta(days=300)
