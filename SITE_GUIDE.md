# Site guide

How every page on the network site is put together, so new instruments and new charts match the old ones.
`python3 tools/check_consistency.py <built site>` checks the rules marked ✓ after every build.

## Station pages, top to bottom

1. **Hero**: photo, instrument type, place name, other instruments at this place, one short description, pills (live status, live source), tiles with the latest numbers, and the units switch ✓
2. **The data**: a *Download data* button ✓, then five tabs ✓
   - **overview**: "A typical day lately" (left) and "Where is the …?" map (right), then anything that explains the instrument
   - **recent**: the newest detail first, then "Every reading" with 1 day / 3 days / 1 wk / 1 mo buttons
   - **patterns**: what usually happens, and how two measurements go together
   - **big events**: "Days that stood out"
   - **full record**: "Day by day" and "Month by month"
3. **About this …**: How it works, What the numbers mean, About the data ✓
4. **Nearby**

Pills are always in alphabetical order (day by day, month by month, station lists, instrument lists), except spots along the Old Orchard Beach marsh, which run up the marsh from the tide gate.

Allowed differences: "What the radar sees" stands in for the radar's map; the radar has "The last day, scan by scan" and the wave buoys have "Every wave since day one" in place of "Every reading"; the Fathom buoy is offline and has no patterns tab.

Downloads on every station: Spreadsheet, Hourly, Daily, and Monthly CSV ✓, plus extras that only that instrument has.

## Missing data

A blank means the instrument sent nothing, or what it sent cannot be real. Leave a reading out only when:

- the value is impossible (outside the sensor's physical range),
- the instrument was ashore, in air, at the dock, or on a boat, or
- it is a lone reading far from both neighbors and nothing else changed at that moment.

Never drop a reading for being unusual. Quick salinity swings at Jordan Point, storm currents, cold water sloshing past a mooring, and waves from a buoy a storm has dragged are all real. Every long gap is asked about once more at the source (Sofar and LI-COR keep late data; BlueSonde's feed only goes back 30 days).

## Charts

- Real units on every axis. No log scales, no "times normal" without saying what normal is.
- A dark highlight means **now** (or the thing being pointed out in the text), never just "the biggest".
- Scatter plots: every point, a median line, and the middle half shaded. Say how many hours and give the correlation, then say what it means in plain words.
- Say when a pattern rests on only a few storms or a short record.
- Same color for the same thing everywhere. Full-width charts get a narrow version for phones (`mp.two_sizes`).

## Why cards (Big events)
- Say a cause only when a number on the page's own data, or a nearby network instrument, supports it. If nothing stands out, say the cause is not clear.
- Causes must come before the event: wind and pressure are read over the 12 to 24 hours before a storm's peak, not over the whole day.
- Storm surge means the sea level above the predicted tide, minus Portland's usual offset (about 0.4 ft), read at the time of the event.
- Rain does not make waves. River and rain explain salinity; compare river flow with what is usual for that time of year, not with the year's average.
- Name river water as the cause of a cold reading only when the salinity dropped too.
- Say when the record is too short to hold a full summer or winter, and when a reading may be off (a lone spike, a sensor in the sun, a sensor that never changes).
- Readings listed under `doubtful` in `site.json` never make a record card; the page says what was left out and why.
- Earthquake cards use only earthquakes that stood out clearly.
- Four lines at most, whole sentences, no jargon, and every number follows the units switch.

## Connecting the Data
- One line per question with its answer beside it, both the same size. Everything else waits until the line is opened.
- Every answer, number, and evidence tag is worked out on each build (`questions()` in `analysis/build.py`). Write the other answers too: what should the card say if the result flips? Never type in a result.
- Early means under about 10 months of our own readings, Growing means more, and Solid means decades of outside records.
- A question whose data are missing is left out; the rest of the page still builds.
- Count time in hours or days, never in number of readings: feeds change how often they report.
- Compass charts sit on the real coast map (`wave/maps/`, made by `tools/make_jetty_map.py`).
- Jetty spur card: add each new gauge deployment as a file in `buoys/camp-ellis-jetty-gauges/data`, and put the finish date in `analysis/events.json` when the spur is done. The card then compares before and after.

## Charts that use more than one station
- `web/newplots.py` runs last in `tools/build_all.py`, reads every station's finished data files, and drops charts in at the `<!--xp:patterns-->` and `<!--xp:full-->` markers on the station pages and `<!--xp:compare-->` on Compare the stations. A chart whose data are missing is left out; the page still builds.
- Write the figure in metric with `xplots.C(kind, values)` and `{u:kind}`; the page script converts it when the units switch changes.
- On the pages this way: which winds bring the big waves (both wave buoys), the daily rhythm (Fathom), the tide and the marsh's temperature (Biddeford Pool marsh), when high water reaches each spot (Old Orchard Beach marsh), frost-free season (woods and Ram Island), boats and boat speeds (radar), this year against last year (every page once it has two weeks of dates a year apart), and the four charts under the main one on Compare.
- Boats are shown as counts, with the number of scans under each bar. Compare seasons with seasons and months with months, never a season with a month. Stations in a temperature strip go north to south.
- When buoys behave differently, say where each one sits (open beach, off the river mouth, inside the river).

## Words and units

- Plain language, American spelling ✓, Oxford comma, no "hover here" or "click this" instructions ✓
- Every length, speed, temperature, and distance follows the metric/imperial switch.
- Numbers in sentences are calculated on each build, never typed in.

## Code

- Shared pieces: `shared/theme.py` (look, tabs, panels), `shared/minipage.py` (typical day, map, every reading, downloads, day by day), `shared/mapjs.py` (maps). Use these before writing something new.
- A section copied from one page to another leaves its page-only controls behind (the phone arrows on the home page cards, for example) ✓
