"""Independent decimal references and concrete edge cases for all five services."""
from decimal import Decimal as D
import math
import pytest
from simulator.domain import validate_portfolio, InputError


def analyze(client_for, component, portfolio, **extra):
    response = client_for(component).post("/api/analyze", json={"portfolio":portfolio,"start":"2025-01-01","end":"2025-01-06",**extra})
    assert response.status_code == 200, response.json
    return response.json["result"]


def test_s1_catalog_and_contract(client_for,portfolio):
    stocks = client_for("s1").get("/api/stocks").json["stocks"]
    assert stocks[0] == {"symbol":"A","first_date":"2025-01-01","last_date":"2025-01-06","valid_price_count":6}
    result = analyze(client_for,"s1",portfolio)["portfolio"]
    assert result["holdings"] == [{"symbol":"A","weight":.6,"initial_amount":6000},{"symbol":"B","weight":.4,"initial_amount":4000}]
    for service in ("s2","s3","s5"):
        analyze(client_for,service,result)


@pytest.mark.parametrize("weights",[[100],[60,40],[50,50],[.01,99.99],[20,80]])
def test_independent_money_return_and_risk_references(client_for,portfolio,weights):
    symbols = ["A","B"][:len(weights)]
    portfolio["holdings"] = [{"symbol":s,"weight":w} for s,w in zip(symbols,weights)]
    # This oracle uses explicit fixture data and Decimal, never production history/date helpers.
    prices = {"A":[100,110,110,88,110],"B":[100,100,120,120,120]}
    dates = ["2025-01-01","2025-01-02","2025-01-04","2025-01-05","2025-01-06"]
    if len(weights)==1:
        prices["A"] = [100,110,90,110,88,110]
        dates.insert(2,"2025-01-03")
    initial = D(10000)
    weight_values = [D(str(w)) for w in weights]
    normalized = [w / sum(weight_values) for w in weight_values]
    values = [sum(initial*w*D(str(prices[s][i]))/D(str(prices[s][0])) for s,w in zip(symbols,normalized)) for i in range(len(dates))]
    returns = [values[i]/values[i-1]-1 for i in range(1,len(values))]
    mean = sum(returns)/len(returns)
    volatility = (sum((r-mean)**2 for r in returns)/(len(returns)-1)).sqrt()
    peaks = [max(values[:i+1]) for i in range(len(values))]
    drawdowns = [1-v/p for v,p in zip(values,peaks)]
    worst = max(drawdowns)
    trough_index = drawdowns.index(worst)
    peak_index = values.index(peaks[trough_index])
    p = analyze(client_for,"s2",portfolio)
    assert [item["date"] for item in p["values"]] == dates
    for got,expected in zip(p["values"],values): assert abs(got["value"]-float(expected))<=.01
    for got,expected in zip(p["daily_returns"],returns): assert abs(got["value"]-float(expected))<=1e-6
    assert p["final_value"] == pytest.approx(float(values[-1]),abs=.01)
    assert p["gain_loss"] == pytest.approx(float(values[-1]-initial),abs=.01)
    assert p["cumulative_return"] == pytest.approx(float(values[-1]/initial-1),abs=1e-6)
    r = analyze(client_for,"s3",portfolio)
    assert r["daily_volatility"] == pytest.approx(float(volatility),abs=1e-6)
    assert r["annualized_volatility"] == pytest.approx(float(volatility*D(252).sqrt()),abs=1e-6)
    assert r["maximum_drawdown"] == pytest.approx(float(worst),abs=1e-6)
    assert r["peak_date"] == dates[peak_index]
    assert r["trough_date"] == dates[trough_index]
    for got,expected in zip(r["drawdowns"],drawdowns): assert abs(got["value"]-float(expected))<=1e-6


def test_drawdown_ties_and_zero_drawdown(client_for,portfolio):
    portfolio["holdings"] = [{"symbol":"A","weight":100}]
    r = analyze(client_for,"s3",portfolio)
    assert r["peak_date"] == "2025-01-02"
    assert r["trough_date"] == "2025-01-05"
    portfolio["holdings"] = [{"symbol":"FLAT","weight":100}]
    r = analyze(client_for,"s3",portfolio)
    assert r["maximum_drawdown"] == 0
    assert r["peak_date"] == r["trough_date"] == "2025-01-01"
    assert r["daily_volatility"] == 0


@pytest.mark.parametrize("weights",[[100],[50,50],[60,40],[20,80],[99.99,.01]])
def test_independent_diversification_references(client_for,portfolio,weights):
    portfolio["holdings"]=[{"symbol":s,"weight":w} for s,w in zip(["A","B"],weights)]
    r = analyze(client_for,"s5",portfolio)
    normalized = [D(str(w))/sum(D(str(x)) for x in weights) for w in weights]
    hhi = sum(w*w for w in normalized)
    assert r["concentration_index"] == pytest.approx(float(hhi),abs=1e-6)
    assert r["effective_holdings"] == pytest.approx(float(1/hhi),abs=1e-6)
    assert r["equal_weight_baseline"] == pytest.approx(1/len(weights),abs=1e-6)
    assert r["concentration_difference"] == pytest.approx(float(hhi-D(1)/len(weights)),abs=1e-6)
    if weights==[50,50]: assert r["largest_symbols"]==["A","B"]


@pytest.mark.parametrize("symbols",[["A","B"],["A","FLAT"],["B","FLAT"],["A","B","FLAT"],["A","UP"]])
def test_correlation_references_and_undefined_diagonals(client_for,dataset,symbols):
    response=client_for("s4").post("/api/analyze",json={"symbols":symbols,"start":"2025-01-01","end":"2025-01-06"})
    assert response.status_code==200
    r=response.json["result"]
    dates=sorted(set.intersection(*(set(dataset.prices[s]) for s in symbols)))
    returns=[]
    for s in symbols:
        p=[D(str(dataset.prices[s][d])) for d in dates]
        returns.append([p[i]/p[i-1]-1 for i in range(1,len(p))])
    for i,a in enumerate(returns):
        for j,b in enumerate(returns):
            if symbols[i]=="FLAT" or symbols[j]=="FLAT":
                assert r["matrix"][i][j] is None
            else:
                # Raw-moment Pearson formula provides a separate oracle.
                n=D(len(a)); sx=sum(a); sy=sum(b)
                denominator=((n*sum(x*x for x in a)-sx*sx)*(n*sum(y*y for y in b)-sy*sy)).sqrt()
                if denominator==0:
                    assert r["matrix"][i][j] is None
                    continue
                reference=(n*sum(x*y for x,y in zip(a,b))-sx*sy)/denominator
                assert r["matrix"][i][j]==pytest.approx(float(reference),abs=1e-6)
                assert -1<=r["matrix"][i][j]<=1
                assert r["matrix"][i][j]==r["matrix"][j][i]


def test_collects_multiple_input_errors(client_for,portfolio):
    portfolio["capital"]=-1
    portfolio["holdings"]=[{"symbol":"UNKNOWN","weight":0},{"symbol":"A","weight":"60"},{"symbol":"A","weight":40}]
    response=client_for("s1").post("/api/analyze",json={"portfolio":portfolio})
    assert response.status_code==422
    fields=[e["field"] for e in response.json["error"]["fields"]]
    assert "portfolio.capital" in fields
    assert "portfolio.holdings[0].symbol" in fields
    assert "portfolio.holdings[0].weight" in fields
    assert "portfolio.holdings[1].weight" in fields
    assert "portfolio.holdings[2].symbol" in fields


@pytest.mark.parametrize("capital",[0,-1,None,"100",True,float("inf"),float("nan")])
def test_invalid_capital(client_for,portfolio,capital):
    portfolio["capital"]=capital
    assert client_for("s1").post("/api/analyze",json={"portfolio":portfolio}).status_code==422


def test_rounding_tolerance_and_normalized_contract(client_for,portfolio):
    portfolio["holdings"][1]["weight"]=39.99
    normalized=analyze(client_for,"s1",portfolio)["portfolio"]
    assert sum(h["weight"] for h in normalized["holdings"])==pytest.approx(1)
    analyze(client_for,"s2",normalized)
    normalized["holdings"][0]["initial_amount"]=1
    assert client_for("s2").post("/api/analyze",json={"portfolio":normalized}).status_code==422
    portfolio["holdings"][1]["weight"]=39.98
    assert client_for("s1").post("/api/analyze",json={"portfolio":portfolio}).status_code==422


@pytest.mark.parametrize("service,minimum",[("s2",2),("s3",3)])
def test_minimum_dates(client_for,portfolio,service,minimum):
    response=client_for(service).post("/api/analyze",json={"portfolio":portfolio,"start":"2025-01-02","end":"2025-01-03"})
    assert response.status_code==422
    assert response.json["error"]["code"]=="insufficient_data"


@pytest.mark.parametrize("symbols",[[],["A"],["A","A"],["A","UNKNOWN"],[{},"A"]])
def test_correlation_invalid_selections(client_for,symbols):
    assert client_for("s4").post("/api/analyze",json={"symbols":symbols,"start":"2025-01-01","end":"2025-01-06"}).status_code==422


def test_dates_and_bad_json_never_crash(client_for,portfolio):
    for start,end in [("2025-01-06","2025-01-01"),("2025-01-01","2025-01-01"),("bad",None),("2025-02-30","2025-03-01")]:
        assert client_for("s2").post("/api/analyze",json={"portfolio":portfolio,"start":start,"end":end}).status_code==422
    assert client_for("s2").post("/api/analyze",data="{",content_type="application/json").status_code==400
    assert client_for("s2").post("/api/analyze",json=[]).status_code==422


def test_s5_without_capital(client_for,portfolio):
    del portfolio["capital"]
    analyze(client_for,"s5",portfolio)


def test_standalone_and_cors(client_for):
    for service in ("s1","s2","s3","s4","s5"):
        client=client_for(service)
        assert client.get("/").status_code==200
        assert "Demonstration" not in client.get("/").text or "Synthetic" in client.get("/").text
        assert client.get("/api/stocks",headers={"Origin":"http://localhost:3000"}).headers["Access-Control-Allow-Origin"]=="http://localhost:3000"
        assert "Access-Control-Allow-Origin" not in client.get("/api/stocks",headers={"Origin":"https://evil.example"}).headers
