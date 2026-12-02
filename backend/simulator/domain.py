"""Pure domain model: no HTTP, registry, or other service dependencies."""
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
import math
import statistics


class InputError(Exception):
    def __init__(self, errors, code="invalid_input"):
        self.errors = errors
        self.code = code
        super().__init__(code)


def issue(field, message):
    return {"field": field, "message": message}


def number(value):
    # JSON booleans are not financial amounts; strings are intentionally rejected.
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


@dataclass(frozen=True)
class Portfolio:
    holdings: tuple
    capital: float | None
    currency: str

    def to_json(self):
        return {
            "schema_version": 1, "weight_unit": "fraction", "currency": self.currency,
            "capital": self.capital,
            "holdings": [dict(symbol=s, weight=w, **({"initial_amount": self.capital * w} if self.capital is not None else {}))
                         for s, w in self.holdings],
        }


def validate_portfolio(raw, dataset, require_capital=True):
    if not isinstance(raw, dict):
        raise InputError([issue("portfolio", "Provide a portfolio object.")])
    errors = []
    unit = raw.get("weight_unit")
    if unit not in ("percent", "fraction"):
        errors.append(issue("portfolio.weight_unit", "Specify percent for entered allocations or fraction for a normalized portfolio."))
    if "schema_version" in raw and (type(raw["schema_version"]) is not int or raw["schema_version"] != 1):
        errors.append(issue("portfolio.schema_version", "Only portfolio schema version 1 is supported."))
    holdings = raw.get("holdings")
    if not isinstance(holdings, list) or not holdings:
        errors.append(issue("portfolio.holdings", "Choose at least one stock."))
        holdings = []
    if len(holdings) > 100:
        errors.append(issue("portfolio.holdings", "Use at most 100 holdings per request."))
        holdings = holdings[:100]
    seen, parsed = set(), []
    for i, h in enumerate(holdings):
        field = f"portfolio.holdings[{i}]"
        if not isinstance(h, dict):
            errors.append(issue(field, "Provide a stock symbol and allocation."))
            continue
        symbol = h.get("symbol")
        if not isinstance(symbol, str) or symbol not in dataset.prices:
            errors.append(issue(field + ".symbol", "Choose a symbol exactly as listed in the stock catalog."))
        elif symbol in seen:
            errors.append(issue(field + ".symbol", "Each stock can appear only once."))
        else:
            seen.add(symbol)
        weight = h.get("weight")
        ceiling = 100 if unit == "percent" else 1
        if not number(weight) or not 0 < weight <= ceiling:
            errors.append(issue(field + ".weight", f"Enter a finite allocation greater than 0 and at most {ceiling}."))
        else:
            parsed.append((symbol, float(weight)))
    total = math.fsum(w for _, w in parsed)
    target = 100 if unit == "percent" else 1
    tolerance = .01 if unit == "percent" else .0001
    if holdings and len(parsed) == len(holdings) and abs(total - target) > tolerance + 1e-12:
        errors.append(issue("portfolio.holdings", "Allocations must total 100% within 0.01 percentage points."))
    capital = raw.get("capital")
    if (require_capital or capital is not None) and (not number(capital) or capital <= 0):
        errors.append(issue("portfolio.capital", "Enter a positive, finite investment amount."))
    if raw.get("currency") != dataset.currency:
        errors.append(issue("portfolio.currency", f"Use the dataset currency {dataset.currency}."))
    # Redundant amounts from a previous S1 result must not override the authoritative weights.
    if unit in ("percent", "fraction") and total > 0 and number(capital):
        for i, h in enumerate(holdings):
            if isinstance(h, dict) and "initial_amount" in h and number(h.get("weight")):
                expected = capital * h["weight"] / total
                if not number(h["initial_amount"]) or not math.isclose(h["initial_amount"], expected, rel_tol=1e-12, abs_tol=1e-8):
                    errors.append(issue(f"portfolio.holdings[{i}].initial_amount", "Initial amount must agree with capital and normalized weight."))
    if errors:
        raise InputError(errors)
    return Portfolio(tuple((s, w / total) for s, w in parsed), float(capital) if capital is not None else None, dataset.currency)


def validate_dates(body):
    errors, values = [], []
    for field in ("start", "end"):
        raw = body.get(field)
        try:
            if not isinstance(raw, str) or len(raw) != 10:
                raise ValueError()
            parsed = date.fromisoformat(raw)
            if parsed.isoformat() != raw:
                raise ValueError()
            values.append(raw)
        except ValueError:
            errors.append(issue(field, "Use a valid date in YYYY-MM-DD format."))
    if not errors and values[0] >= values[1]:
        errors.append(issue("end", "End date must be after start date."))
    if errors:
        raise InputError(errors)
    return values


def common_dates(dataset, symbols, start, end, minimum):
    aligned = set(dataset.prices[symbols[0]])
    for symbol in symbols[1:]:
        aligned.intersection_update(dataset.prices[symbol])
    dates = sorted(d for d in aligned if start <= d <= end)
    if len(dates) < minimum:
        raise InputError([issue("dates", f"At least {minimum} common valid price dates are needed; found {len(dates)}.")], "insufficient_data")
    return dates


def history(portfolio, dataset, start, end, minimum):
    symbols = [s for s, _ in portfolio.holdings]
    dates = common_dates(dataset, symbols, start, end, minimum)
    units = [(s, portfolio.capital * w / dataset.prices[s][dates[0]]) for s, w in portfolio.holdings]
    values = [math.fsum(n * dataset.prices[s][d] for s, n in units) for d in dates]
    # First value is initial capital by construction; avoid drift at the baseline.
    values[0] = portfolio.capital
    returns = [b / a - 1 for a, b in zip(values, values[1:])]
    return dates, values, returns


def period(dates):
    return {"first_date": dates[0], "last_date": dates[-1], "price_date_count": len(dates), "return_count": len(dates) - 1}


def performance(portfolio, dataset, start, end):
    dates, values, returns = history(portfolio, dataset, start, end, 2)
    return {
        **period(dates), "currency": portfolio.currency, "basis": "price-only buy-and-hold",
        "values": [dict(date=d, value=v) for d, v in zip(dates, values)],
        "daily_returns": [dict(date=d, value=r) for d, r in zip(dates[1:], returns)],
        "final_value": values[-1], "gain_loss": values[-1] - portfolio.capital,
        "cumulative_return": values[-1] / portfolio.capital - 1,
    }


def risk(portfolio, dataset, start, end):
    dates, values, returns = history(portfolio, dataset, start, end, 3)
    peak, peak_date = values[0], dates[0]
    maximum, maximum_peak, trough = 0., dates[0], dates[0]
    drawdowns = []
    for d, v in zip(dates, values):
        if v > peak:  # Strict comparison preserves the earliest equal peak.
            peak, peak_date = v, d
        drawdown = max(0., 1 - v / peak)
        drawdowns.append(dict(date=d, value=drawdown))
        if drawdown > maximum:  # Strict comparison preserves the earliest equal trough.
            maximum, maximum_peak, trough = drawdown, peak_date, d
    daily = statistics.stdev(returns)
    return {**period(dates), "basis": "price-only buy-and-hold", "daily_volatility": daily,
            "annualized_volatility": daily * math.sqrt(252), "trading_days_per_year": 252,
            "drawdowns": drawdowns, "maximum_drawdown": maximum,
            "peak_date": maximum_peak, "trough_date": trough}


def correlation(body, dataset):
    errors = []
    symbols = body.get("symbols")
    if not isinstance(symbols, list) or not 2 <= len(symbols) <= 100:
        raise InputError([issue("symbols", "Choose between 2 and 100 distinct stocks.")])
    seen = set()
    for i, s in enumerate(symbols):
        if not isinstance(s, str) or s not in dataset.prices:
            errors.append(issue(f"symbols[{i}]", "Choose a symbol exactly as listed in the stock catalog."))
        elif s in seen:
            errors.append(issue(f"symbols[{i}]", "Each stock can appear only once."))
        else:
            seen.add(s)
    if errors:
        raise InputError(errors)
    start, end = validate_dates(body)
    dates = common_dates(dataset, symbols, start, end, 3)
    returns = []
    for s in symbols:
        p = [dataset.prices[s][d] for d in dates]
        # Preserve exact equal decimal returns (e.g. 100, 110, 121) before
        # converting to floats; binary division noise must not invent variance.
        returns.append([float(Decimal(str(b)) / Decimal(str(a)) - 1) for a, b in zip(p, p[1:])])
    if any(not math.isfinite(r) for rs in returns for r in rs):
        raise InputError([issue("dates", "Stock returns exceed the supported numeric range for this period.")])
    means = [statistics.mean(rs) for rs in returns]
    centered = [[r - mean for r in rs] for rs, mean in zip(returns, means)]
    sums = [math.fsum(r * r for r in rs) for rs in centered]
    matrix = [[None] * len(symbols) for _ in symbols]
    undefined = []
    for i in range(len(symbols)):
        for j in range(i, len(symbols)):
            if sums[i] == 0 or sums[j] == 0:
                undefined.append({"symbols": [symbols[i], symbols[j]], "reason": "Zero variance in aligned stock returns."})
                continue
            value = 1. if i == j else max(-1., min(1., math.fsum(a * b for a, b in zip(centered[i], centered[j])) / math.sqrt(sums[i] * sums[j])))
            matrix[i][j] = matrix[j][i] = value
    return {**period(dates), "symbols": symbols, "matrix": matrix, "undefined": undefined,
            "basis": "Pearson correlation of common-date simple returns"}


def diversification(portfolio):
    weights = [w for _, w in portfolio.holdings]
    concentration = math.fsum(w * w for w in weights)
    largest = max(weights)
    baseline = 1 / len(weights)
    return {"holding_count": len(weights), "largest_weight": largest,
            "largest_symbols": [s for s, w in portfolio.holdings if w == largest],
            "concentration_index": concentration, "effective_holdings": 1 / concentration,
            "equal_weight_baseline": baseline, "concentration_difference": max(0., concentration - baseline),
            "basis": "initial allocation weights", "holdings": portfolio.to_json()["holdings"]}
