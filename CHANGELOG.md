# Changelog

## 0.1.0-beta.3

- Antwortet ein Gerät nicht mehr, werden seine Werte nach einigen Minuten
  *nicht verfügbar*, statt den letzten Stand weiter anzuzeigen.
- Nach einem Ausfall werden alle Werte sofort wieder im normalen Takt
  abgefragt, nicht erst nach bis zu sechs Stunden.
- Thermostat: Ein zusammen mit der Temperatur gesetzter Modus wird übernommen.
- Gaszähler-Abgleich: Ablesungen, die nicht zur Brennerlaufzeit passen, werden
  abgelehnt; das Panel zeigt die mittlere Brennerleistung zur Kontrolle.
- Wird die Lüftung in den Optionen abgeschaltet, verschwinden ihre Entitäten.
- Panel: bleibt bei mehreren Anlagen erhalten, wenn eine entladen wird, und
  lädt nach einem Update keine alten Dateien mehr aus dem Browser-Cache.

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
