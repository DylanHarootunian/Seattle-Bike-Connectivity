# Seattle-Bike-Connectivity
Identifying the Minimum Set of New Links Required to Connect a Disjointed Bicycle Network.

## Lime GBFS bike data

Snapshots of where Lime's available (parked) bikes are in Seattle, collected on
GitHub Actions since 2026-11-26. Bikes only, no scooters. Each snapshot has about
2,900 to 3,000 bikes. Use it to estimate where and when trips start and end.

**Where:** the [`gbfs-data`](../../tree/gbfs-data) branch, as
`lime_seattle/YYYY-MM-DD/HHMM.csv.gz`. Each file is one batch of about an hour,
named by its Seattle start time (`2026-11-30/1450.csv.gz` starts at 2:50 PM).

**Format:** gzipped CSV with a header. Each line is **one bike in one snapshot**:

```
ts,bike_id,lat,lon,vehicle_type,is_reserved,is_disabled
1796079009,f67e67cd-9400-4775-ab7d-a7a35b1d064f,47.6162,-122.3076,bike,0,0
1796079009,2909227a-654f-4b44-9446-cf194191c071,47.6186,-122.3254,bike,0,0
```

| Column | Example | Meaning |
|---|---|---|
| `ts` | `1796079009` | Feed timestamp, Unix seconds UTC (this one is 2026-11-30 14:50:09 in Seattle). All bikes in a snapshot share it. |
| `bike_id` | `f67e67cd-9400-...` | Temporary ID, **not** a permanent bike number (see below) |
| `lat`, `lon` | `47.6162`, `-122.3076` | Parked position in degrees, up to 4 decimals (about 10 m); trailing zeros are dropped |
| `vehicle_type` | `bike` | Always `bike` |
| `is_reserved` | `0` | 1 = reserved by a rider (rare) |
| `is_disabled` | `0` | 1 = out of service (always 0 so far) |

**Before using it** (checked on the 93 files up to 2026-11-30 15:40):

* **Drop duplicate rows.** The script asks every 5 minutes, but within a batch the
  feed only changed every 10 minutes, so nearly every snapshot is saved twice. The
  real resolution is about 10 minutes. Use `df.drop_duplicates()`.
* **IDs reset every 15 minutes** (at :00, :15, :30 and :45) for all bikes, so a bike
  cannot be followed through a trip. Compare positions between snapshots instead.
* **Positions jitter.** About 97% of the same-ID moves between snapshots were 30 m or
  less, so treat small moves as the same parked bike.
* **Gaps:** 2026-11-26 14:31 to 18:10, and 2026-11-28 18:54 to 2026-11-29 03:46.
* No routes, and bikes being ridden are not listed. Some changes are Lime staff moving bikes.

Loading code and start/stop instructions are in [gbfs/README.md](gbfs/README.md).
