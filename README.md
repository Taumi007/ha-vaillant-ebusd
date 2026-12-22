# Vaillant eBUS (ebusd) for Home Assistant

Vaillant gas boilers and the **multiMATIC VRC 700** controller in Home
Assistant, through [ebusd](https://github.com/john30/ebusd) and MQTT.

ebusd's own MQTT discovery creates hundreds of entities with the names of bus
messages. This integration reads the same MQTT topics, but creates only the
values that mean something to a person, named accordingly, and adds a panel for
all settings.

> **Beta.** Developed with an ecoTEC exclusiv (ebusd circuit `bai`) and a
> VRC 700 (circuit `700`). Other controllers (VRC 720, 470, 430 …) use other
> messages and are not supported yet.

## Requirements

- Home Assistant 2026.12 or newer with the MQTT integration
- ebusd that publishes JSON: `--mqttjson` (default topic `ebusd`)
- ebusd's MQTT discovery (`--mqttint`, in the app: `seed_mqtt_cfg`) is **not**
  needed and can be switched off

## Installation

1. Add `https://github.com/Taumi007/ha-vaillant-ebusd` to the Marketplace
   (HACS) as a custom repository of the type *Integration*. While there are
   only beta versions, enable pre-releases.
2. Download it and restart Home Assistant.
3. *Settings → Devices & services → Add integration → Vaillant eBUS (ebusd)*.

The integration requests one value per second from ebusd; after a start it
takes a few minutes until everything has been read. Entities appear as soon as
the device has sent a value, so there are none for sensors you do not have.

## What you get

| Device | Entities |
| --- | --- |
| Gas boiler | status, flame, output, flow and return, water pressure, error (with `F.xx` codes), burner hours and starts, energy (see below) |
| Heating controller | outdoor temperature, maintenance, eBUS connection |
| Heating circuit *n* | thermostat, operating and special mode, day/night/holiday temperature, heat curve, summer cut-off, holiday dates, flow and flow target, pump |
| Hot water | tank temperature, target, mode, one-time heating |
| Ventilation | mode and maximum humidity, as set in the controller |

Weekly programs are edited in the *Vaillant* panel in the sidebar. The flow
temperature limits are read only on purpose: a wrong value can damage floor
heating.

A change counts as done only when the device confirms the new value; otherwise
Home Assistant shows an error.

## Energy

The boiler counts energy, but in a unit Vaillant does not document. Two
readings of your gas meter solve this (panel, tab *Energy*):

1. Enter the reading of the gas meter.
2. Enter it again after some days of heating, ideally 20 m³ or more later.

This gives sensors for the gas used (kWh), the heat delivered (gas ×
efficiency, an estimate) and the heat output. They work in the energy
dashboard. Further readings refine the factor without a jump in the totals.
Gas used for cooking or by other devices distorts the calibration.

## ClimateMesh

The integration is independent of
[ClimateMesh](https://github.com/Taumi007/ha-climate-mesh), but offers what it
needs: the thermostat as heating controller, heat output, pump, flow and
return temperature, heat curve and day temperature.

## Not affiliated

This project is not affiliated with Vaillant. You change settings at your own
risk.
