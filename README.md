[![hacs_badge](https://img.shields.io/badge/HACS-Default-41BDF5.svg)](https://github.com/hacs/integration)
[![GH-release](https://img.shields.io/github/v/release/jmdevita/parcel-ha)](https://github.com/jmdevita/parcel-ha/releases)
[![GH-downloads](https://img.shields.io/github/downloads/jmdevita/parcel-ha/total)](https://github.com/jmdevita/parcel-ha/releases)
![GH-stars](https://img.shields.io/github/stars/jmdevita/parcel-ha?style=flat-square)
\
[![Python package](https://github.com/jmdevita/parcel-ha/actions/workflows/pythonpackage.yaml/badge.svg?branch=main)](https://github.com/jmdevita/parcel-ha/actions/workflows/pythonpackage.yaml)
[![Validate with hassfest](https://github.com/jmdevita/parcel-ha/actions/workflows/hassfest.yaml/badge.svg?branch=main)](https://github.com/jmdevita/parcel-ha/actions/workflows/hassfest.yaml)
[![HACS Action](https://github.com/jmdevita/parcel-ha/actions/workflows/validate.yaml/badge.svg?branch=main)](https://github.com/jmdevita/parcel-ha/actions/workflows/validate.yaml)
[![Latest Commit](https://badgen.net/github/last-commit/jmdevita/parcel-ha/main)](https://github.com/jmdevita/parcel-ha/commit/HEAD)

Parcel App Integration for Home Assistant
=====================================

Track your deliveries from the [Parcel](https://parcelapp.net) app in Home Assistant, using the [Parcel REST API](https://web.parcelapp.net/#apiPanel). The API needs a paid Parcel account, which costs about $5 a year.

<img src="/docs/images/parcel_card.png" alt="The Parcel dashboard card" width="400"/>

Features
--------

-   **A dashboard card** that lists every parcel, with no extra frontend plugins.
-   **Add parcels from the card**: type a tracking number and the carrier is detected for you.
-   **Sensors** for the next delivery, the most recent update and parcels waiting for pickup, ready for automations and templates.
-   **Services** to add, edit and delete parcels and detect a carrier.
-   Updates every 5 minutes by default (adjustable up to 30).

Installation
------------

[![Open your Home Assistant instance and open a repository inside the Home Assistant Community Store.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=jmdevita&repository=parcel-ha&category=Integration)

Or in HACS, search for "Parcel" and install it. Restart Home Assistant afterwards.

Setup
-----

1.  Go to **Settings** > **Devices & Services** > **Add Integration** and search for "Parcel".
2.  Enter your Parcel API key. You can find it [here](https://web.parcelapp.net/#apiPanel).
3.  Optionally enter your account token. Editing and deleting parcels need it; see [how to find it](docs/parcel_edits_beta.md).

Under **Options** you can change the API key and account token, the update interval (5 to 30 minutes), and a default postcode used when adding parcels for carriers that require one.

Dashboard Card
--------------

The integration ships its own dashboard card. It lists every parcel with its carrier, latest event, last known location and expected delivery, and puts parcels that need attention first. Click a parcel to see its tracking number and last update.

Add it from the dashboard editor (**Add card** > search for "Parcel card"), or in YAML:

```yaml
type: custom:parcelapp-card
add_parcel: true
```

| Option | Default | Description |
|---|---|---|
| `title` | `Parcels`, in your language | Card title. Set to an empty string to hide it. |
| `delivered` | `1_day` | How long delivered parcels stay on the card: `hide`, `1_day`, `3_days`, `7_days` or `always`. With `1_day`, a parcel delivered today is gone tomorrow. |
| `max_items` | all | Maximum number of parcels to show. |
| `entry_id` | all accounts | Limit the card to one Parcel account when several are set up. |
| `add_parcel` | `false` | Show a field for adding parcels. |

### Adding parcels from the card

With `add_parcel: true`, the card shows a field for a tracking number:

-   The carrier is detected as you type. When several carriers fit the number, pick one of the suggestions.
-   Click **change**, or start typing when nothing was detected, to search all of Parcel's carriers by name.
-   The name is optional; the tracking number is used when it's empty. Click **+ postcode** for carriers that need one (DPD Germany and PostNL, for example).
-   Press **+** or Enter to add it. The parcel shows up after the next update. Press × or Esc to clear the field.

When several Parcel accounts are set up, set `entry_id` so the card knows which one to add to.

### How the card shows dates

Times follow the 12/24-hour setting in your Home Assistant profile, and full numeric dates follow its date order. Short dates such as "4 Dec" follow your language. The latest event's date is shown that way too, unless the integration can't be sure whether the carrier wrote it day-first or month-first; then it's shown as the carrier wrote it.

The delivery day is read from the carrier's last event, since Parcel does not report it separately. If that date can't be read, the parcel stays on the card until Parcel stops listing it.

The card reads the data the integration already holds and refreshes once a minute, so it never uses any of your API requests. If the card is missing right after an update, clear your browser cache or reload the app.

### Building your own card

The bundled card is the easiest start, but the sensors below work with any card. Some examples from the community:

-   [Auto-Entities Card](/docs/community_templates/auto_entities.yaml) by @robbinonline
-   [Bubble Card](/docs/community_templates/bubble_card.yaml) by @georgefahmy
-   [Push Notification - Parcel Added](/docs/community_templates/push_notification_parcel_added.yaml) by @BenSmartHome (an automation, not a card)
-   A custom button card for the next delivery (example below)

<img src="/docs/images/parcel_auto_entities_card.png" alt="Example Auto-Entities card" width="250"/> <img src="/docs/images/parcel_bubble_card.png" alt="Example Bubble card" width="250"/> <img src="/docs/images/parcel_button_card.png" alt="Example button card" width="250"/>

Made one of your own? Open a pull request that adds it to `docs/community_templates`.

<details>
<summary>Custom button card example</summary>

Needs [button-card](https://github.com/custom-cards/button-card). Adjust the sizes and colours to taste.

```yaml
type: custom:button-card
entity: sensor.parcel_active_shipment
name: Parcels
show_name: true
show_icon: true
show_state: true
styles:
  grid:
    - grid-template-areas: '"i n" "i s"'
    - grid-template-columns: auto 1fr
    - grid-template-rows: 12px 12px
  card:
    - padding: 22px 22px 22px 22px
    - height: 150px
    - background: rgba(10,10,10,0.85)
  name:
    - justify-self: end
    - font-size: 18px
    - font-weight: 500
    - color: '#d2ae71'
  state:
    - justify-self: end
    - font-size: 14px
    - opacity: '0.7'
    - padding-top: 12px
    - padding-left: 0px
  img_cell:
    - justify-content: start
    - position: absolute
    - width: 120px
    - height: 120px
    - left: 0
    - bottom: 0
    - margin: 0 0 -20px -20px
    - background: '#d2ae71'
    - border-radius: 500px
  icon:
    - position: relative
    - width: 75px
    - color: black
    - opacity: "0.5"
```

</details>

Translations
------------

The setup screens, sensor names, services, error messages and the dashboard card can all be translated. To add a language, copy [`en.json`](custom_components/parcelapp/translations/en.json) to a file named after the language code (for example `nl.json`) in the same folder, translate the texts, and open a pull request. Keep the keys and anything in `{braces}` as they are. Texts you leave out are shown in English.

Sensor states, carrier names and tracking events are not translated.

Services
--------

| Service | What it does | Needs |
|---|---|---|
| `parcelapp.add_parcel` | Adds a parcel. The carrier is detected when you leave it out. | API key |
| `parcelapp.detect_carrier` | Returns the carriers a tracking number could belong to. | — |
| `parcelapp.edit_parcel` | Changes a parcel's name, tracking number or carrier. | Account token |
| `parcelapp.delete_parcel` | Deletes a parcel. | Account token |

Try them under **Developer Tools** > **Actions**. Carrier codes are listed in [Parcel's carrier list](https://api.parcel.app/external/supported_carriers.json). Editing and deleting use Parcel's web API, which is unofficial; see [the account token guide](docs/parcel_edits_beta.md).

Sensors
-------

Entity IDs below are the older names. Setups made since roughly HA 2026.4 get a `parcel_app_` prefix (for example `sensor.parcel_app_parcel_active_shipment`), and the newest ones are shorter (`sensor.parcel_app_active_shipment`) and can be in your Home Assistant language; check **Developer Tools** > **States** for yours.

### Active shipment

`sensor.parcel_active_shipment` describes the next delivery and how many parcels are on their way. Attributes:

-   `number_of_active_parcels`, `parcels_arriving_today`, `delivered_today`
-   `full_description`, `tracking_number`, `extra_information`
-   `date_expected`, `date_expected_end`, `timestamp_expected`, `timestamp_expected_end`, `days_until_next_delivery`
-   `event`, `event_date`, `event_location`
-   `next_delivery_status`, `next_delivery_carrier`, `status_text`

### Recent shipment

`sensor.parcel_recent_shipment` shows the most recent event across your parcels. Attributes: `full_description`, `tracking_number`, `extra_information`, `date_expected`, `date_expected_end`, `timestamp_expected`, `timestamp_expected_end`, `event_date`, `event_location`, `status` and `carrier`.

### Collection shipment

"Parcel Collection Shipment" counts the parcels waiting for you to pick them up. Its `collectable_shipments` attribute lists each one's description, location and the time it arrived. Disabled by default.

### Raw and normalized data

Two more sensors, both disabled by default, hold the full API response for templates and debugging. To enable one, open the entity in the integration, click the settings icon, turn on **Enabled** and click **Update**.

-   **Parcel Raw Shipment Data** has the response exactly as Parcel sends it.
-   **Parcel Normalized Shipment Data** has the same attributes, but each event's `date` is converted to ISO 8601, so you can sort and compare it.

Example template that lists the latest event time for each delivery:

```jinja
{% for d in state_attr('sensor.parcel_app_parcel_normalized_shipment_data', 'deliveries') %}
{{ d.description }}: {{ d.events[0].date if d.events and d.events[0].date else 'unknown' }}
{% endfor %}
```

<details>
<summary>How the normalized sensor reads dates</summary>

Carriers report event dates in their own formats (`Tuesday, May 13 1:31 PM`, `May 13, 2025 13:31`, `13.05.2025 13:31`, ...). Each event gets:

-   `date`: `2025-05-13T13:31:00` when the carrier gives a time, `2025-05-13` when it gives only a day, or `null` when the value can't be read as a date.
-   `date_raw`: the carrier's original string, unchanged.
-   `date_guessed`: `true` when the date could be read day-first or month-first and nothing settled which, so the reading closest to now was used.

Times are the carrier's local time, as the carrier wrote it. Most carriers give no timezone and Parcel doesn't say which one they use, so any timezone in the text is ignored, numeric offsets and `Z` included. That keeps all of a parcel's times consistent instead of converting only some of them. Home Assistant will treat the time as its own local time if you convert it with `as_datetime`.

-   When the carrier leaves out the year, the most recent past date is used.
-   A date like `04.06.2025` can be 4 June or 6 April. A carrier writes all of a parcel's dates the same way round, so an event on the same parcel with a day over 12 settles it. Otherwise, if only one of the two readings of the latest event is in the last two weeks, that one is used, except for parcels Parcel reports as frozen. If neither settles it, the reading closest to now is used and `date_guessed` is `true`.

The `event_date` attributes of the other sensors are read the same way.

</details>

<details>
<summary>Raw data format</summary>

As per the [Parcel API documentation](https://parcelapp.net/help/api.html). Attributes:

-   `success` (bool, always provided): Whether the request was successful.
-   `error_message` (string): Provided in case of an error.
-   `deliveries` (array): Your deliveries.
-   `Utc timestamp`: When the data in the sensor was last updated.

Each delivery:

-   `carrier_code` (string, always provided): Carrier, as an internal code. Full list (updated daily) [here](https://api.parcel.app/external/supported_carriers.json).
-   `description` (string, always provided): Description given when the delivery was created.
-   `status_code` (int, always provided): See the status codes below.
-   `tracking_number` (string, always provided): Tracking number.
-   `events` (array, always provided): Delivery events. Empty if no data is available.
-   `extra_information` (string): A postcode or email that the carrier needed to track the delivery.
-   `date_expected` (string): Expected delivery date/time without timezone information.
-   `date_expected_end` (string): End of the delivery window, when there is one.
-   `timestamp_expected` (int): Epoch time of the expected delivery. Only when the carrier gives a full date, time and timezone.
-   `timestamp_expected_end` (int): Epoch time of the end of the delivery window.

Each event:

-   `event` (string, always provided): Description of the event.
-   `date` (string, always provided): Date/time of the event.
-   `location` (string): Location of the event.
-   `additional` (string): Additional information from the carrier.

Status codes:

-   0: delivered
-   1: frozen (no updates for a long time, or the app believes it will never be updated)
-   2: in transit
-   3: waiting for pickup by the recipient
-   4: out for delivery
-   5: not found
-   6: failed delivery attempt
-   7: exception, needs your attention
-   8: the carrier has information about the package but hasn't received it yet

</details>

Contributing and Support
------------------------

Issues and pull requests are welcome on [GitHub](https://github.com/jmdevita/parcel-ha). For bugs or questions, please [open an issue](https://github.com/jmdevita/parcel-ha/issues).

License
-------

GNU General Public License v3.0. See [LICENSE](/LICENSE).

* * * * *

This integration is unofficial and not affiliated with Parcel. Thanks to the Parcel developer for providing the API.
