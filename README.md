# Roborock planning

Aanvulling op de ingebouwde [Roborock-integratie](https://www.home-assistant.io/integrations/roborock) van Home Assistant: toont de **volgende geplande schoonmaak** uit de Roborock-app.

## Waarom

De Roborock-app bewaart een planning als tijdtrigger (`TIMER`) in een **routine**. De ingebouwde integratie haalt de routines wel op (voor de routineknoppen), maar `python-roborock` houdt daarvan alleen id en naam over. Deze integratie leest dezelfde cloudgegevens zelf en rekent de cron-regel om naar een tijdstip.

## Wat je krijgt

Per Roborock-apparaat dat al in Home Assistant staat een sensor **Volgende schoonmaak** (`device_class: timestamp`), gekoppeld aan hetzelfde apparaat:

| Attribuut | Inhoud |
|---|---|
| `routine` | naam van de routine met de eerstvolgende planning |
| `stappen` | de stappen (kamergroepen) van die routine |
| `herhalend` | of de planning zich herhaalt |
| `planningen` | alle planningen: routine, cron, aan, herhalend, stappen, volgende |
| `laatst_opgehaald_ok` | of het laatste ophalen gelukt is |

Geen planning = waarde leeg (`unknown`). Een eenmalige planning die geweest is telt niet meer mee.

## Werking

- Gebruikt de login van de Roborock-integratie (alleen lezen, logt zelf niet in, geen eigen wachtwoord); een herauthenticatie daar wordt vanzelf overgenomen.
- Ververst elke 30 minuten, 2 minuten na elk gepland moment en zodra de stofzuiger na het schoonmaken weer in het dock staat. Een wijziging in de app is dus binnen een half uur zichtbaar.
- Is de cloud onbereikbaar, dan blijft de laatst opgehaalde planning staan.
- Wijzigt niets in de app of de stofzuiger.

## Installeren

1. Voeg deze repository als custom repository (type *Integration*) toe in de Marketplace/HACS en installeer *Roborock planning*.
2. Herstart Home Assistant.
3. *Instellingen › Apparaten & diensten › Integratie toevoegen › Roborock planning*.

## Kwetsbaarheden

Gebruikt `RoborockApiClient._rriot_request` en de velden `username`, `user_data` en `base_url` uit de config entry van de Roborock-integratie. Verandert een van die twee bij een Core-update, dan wordt de sensor onbeschikbaar (de Roborock-integratie zelf blijft werken).
