# willitrain

A dependency-free Python command line dashboard answering: **Will it rain in the next 12 hours, and when?** It uses Open-Meteo geocoding and forecast APIs; no API key is needed.

## Install

```sh
pip install .
willitrain Tokyo
```

You can also run it from a checkout with `python -m willitrain`.

## Usage

```sh
willitrain "New York" --hours 12
willitrain "Paris, FR" --threshold 35
willitrain Zürich --units in --no-color
willitrain Tokyo --json
willitrain São Paulo --24h
```

Unquoted multiword names are accepted as positional words (`willitrain New York`). A comma introduces a country code or country name hint. `--no-color`, `NO_COLOR`, and non-TTY output disable ANSI colors. Forecast errors are printed as one-line messages; invalid input and unknown cities exit 1, while API/network errors exit 2. `--debug` enables tracebacks for diagnostics.

## Sample output

```text
╔════════════════════════════════════════════════════════╗
║ ☂  YES — BRING AN UMBRELLA                              ║
║ Peak chance: 85% at 5:00 PM                             ║
║ 📍 Madrid, Community of Madrid, Spain                   ║
╚════════════════════════════════════════════════════════╝

100% ┤             █
 75% ┤             █  █
 50% ┤          ▅  █  █  ▅
 25% ┤    ▂  ▃  █  █  █  █  ▃
  0% ┼───────────────────────────
      1PM 2PM 3PM 4PM 5PM 6PM 7PM

Total volume   4.20 mm
Intensity      Moderate
Rain window    3PM → 8PM (5h)
Pattern        Prolonged
```

## Decision logic

The verdict is YES when at least one hourly precipitation probability meets or exceeds `--threshold` (40% by default). The peak is the highest probability, with the earliest hour winning ties. Rain windows are contiguous hours meeting that same threshold. A nonzero peak below threshold remains visible as low risk.

Intensity follows the maximum hourly precipitation amount: None below 0.1 mm/h, Light from 0.1 to below 2.5, Moderate from 2.5 through 7.6, and Heavy above 7.6. Total volume is the sum over the forecast window.

## Design decisions

- **Threshold:** 40% gives a useful default for deciding whether to bring an umbrella, while the option lets people choose their own tolerance. Equality counts as rain.
- **Intensity:** hourly volume determines rate category; summed volume is reported separately so a long light rain is not mislabeled by its total accumulation.
- **API:** Open-Meteo is free for this use, needs no key, provides geocoding and hourly probability/volume, and supports local timezone forecasts.
- **Dependencies:** runtime uses only Python's standard library.
