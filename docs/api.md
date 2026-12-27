# JSON API

The PID's application/API layer. The API uses the same login session and role rules as the web pages
(log in first in the browser, then open the URLs). Responses are JSON; invalid input returns HTTP 400
with an `errors` object.

| Method | URL | Who | What |
|---|---|---|---|
| POST | `/api/evaluate/` | Logged-in users | Run the decision engine on a load offer |
| GET | `/api/loadboard/search/` | Dispatchers, managers, admins | Search loads (same filters as Search Loads), each with the engine's verdict |
| GET | `/api/loads/` | Carrier staff (not brokers) | Booked loads in the TMS, optional `?status=` |

## POST /api/evaluate/

Used live by the **New load offer** page as the dispatcher types.

Request body:

```json
{"rate": "2300", "loaded_miles": 1000, "deadhead_miles": 50,
 "pickup_at": "2026-12-01T08:00", "delivery_at": "2026-12-03T08:00",
 "driver_hours_available": 40}
```

Response (shortened; real output with the default settings):

```json
{"recommendation": "negotiate", "real_rate_per_mile": "2.19", "estimated_profit": "200.00",
 "counter_offer": "2625", "hos": {"status": "feasible", "required_transit_hours": 35.0},
 "reasons": ["Real rate $2.19/mi is below the $2.50/mi target ($325 short) but close enough to counter at $2,625."],
 "warnings": []}
```

At `"rate": "2200"` the same request returns `"reject"`: $2,200 is more than 15% below the $2,625 target.

## GET /api/loadboard/search/

Parameters: `origin` (required, "City, ST"), `dh_o`, `destination`, `dh_d`, `equipment`
(`V`, `R`, `F`, `SD`, `PO`, `BT`), `driver_type` (`solo`/`team`), `load_type`, `date_from`, `date_to`,
`max_weight`, `min_rpm`, `sort` (`age`, `rpm`, `rate`, `dho`, `trip`, `pickup`).

Example: `/api/loadboard/search/?origin=Edison, NJ&dh_o=100&equipment=V`

```json
{"count": 22, "lane_rate_per_mile": "2.10",
 "results": [{"id": 628, "origin": "Newark, NJ", "destination": "Savannah, GA", "pickup_date": "2026-12-28",
              "equipment": "Van", "trip_miles": 791, "dh_o": 23, "dh_d": null, "weight_lbs": 28000, "rate": "2025.00",
              "rate_per_mile": "2.56", "real_rate_per_mile": "2.49", "recommendation": "negotiate",
              "company": "Prairie Freight Demo", "contact_phone": "(555) 010-2007", "contact_email": "broker7@example.com"}]}
```

The posted rate of $2.56 per loaded mile is above the $2.50 target, but the 23 empty miles to the pickup bring
the real rate down to $2.49.

## GET /api/loads/

Parameters: `status` (`available`, `dispatched`, `in_transit`, `delivered`).

```json
{"count": 2, "results": [{"id": 266, "reference": "RC222343", "broker": "Broker Charlie Transport",
  "origin": "Chattanooga, TN", "destination": "Columbus, OH",
  "pickup_at": "2026-12-27T12:00:00+00:00", "delivery_at": "2026-12-28T16:00:00+00:00",
  "rate": "1125.00", "loaded_miles": 467, "deadhead_miles": 132, "real_rate_per_mile": "1.88",
  "status": "in_transit", "driver": "Driver Two", "truck": "102"}]}
```
