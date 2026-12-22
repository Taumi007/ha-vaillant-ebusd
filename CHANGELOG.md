# Changelog

## 0.1.0-beta.2

- Berechnete Sollwerte (Vorlauf, Raum) zeigen ohne Wärmeanforderung
  *Unbekannt* statt 0 °C.
- Veraltete Aufrufe der Geräteverwaltung von Home Assistant ersetzt.

## 0.1.0-beta.1

Erste Betaversion.

- Liest Gastherme (`bai`) und Heizungsregler VRC 700 (`700`) direkt aus den
  MQTT-Topics von ebusd; die MQTT-Discovery von ebusd wird nicht gebraucht.
- Nur sinnvolle Entitäten mit verständlichen Namen (deutsch und englisch),
  aufgeteilt auf Gastherme, Heizungsregler, Heizkreise, Warmwasser und Lüftung.
- Thermostat pro Heizkreis, dazu einzelne Entitäten für alle Einstellungen.
- Panel in der Seitenleiste mit Heizkurve, Zeitprogrammen und Urlaub.
- Energie in kWh nach einem Abgleich mit zwei Ablesungen des Gaszählers.
