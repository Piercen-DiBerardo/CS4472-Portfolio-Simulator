import hashlib
import json
import pytest
from simulator.dataset import Dataset
from tools.snapshot import read_alpha,write_snapshot,fetch_alpha,provider_failure,paced_opener
import io
from urllib.error import HTTPError


def test_alpha_raw_close_not_adjusted_close():
    raw={"Meta Data":{"2. Symbol":"IBM"},"Time Series (Daily)":{"2025-01-02":{"4. close":"100","5. adjusted close":"40"},"2024-12-31":{"4. close":"90"}}}
    assert read_alpha(json.dumps(raw),"IBM",2025,"USD")==[("IBM","2025-01-02","100","USD")]


def test_provider_limits_do_not_become_data():
    with pytest.raises(ValueError,match="API limit reached"):
        read_alpha('{"Information":"API limit reached"}',"IBM",2025,"USD")


@pytest.mark.parametrize("notice",[
    {"Information":"The outputsize=full parameter value is a premium feature"},
    {"Note":"Our standard rate limit is 25 requests per day. Subscribe to premium."},
    {"Information":"Your API key is invalid: secret-test-key"},
    {"Error Message":"Invalid API call. secret-test-key"},
    {"Information":"Other provider notice secret-test-key"},
])
def test_provider_messages_are_preserved_without_classification_or_secrets(notice):
    message=provider_failure(notice,("secret-test-key",))
    actual=json.loads(message.split("Provider response (API keys redacted):\n")[1])
    assert actual=={key:value.replace("secret-test-key","[REDACTED]") for key,value in notice.items()}
    assert "secret-test-key" not in message
    assert "allowance to reset" not in message


def test_alpha_csv():
    assert read_alpha("timestamp,open,high,low,close,volume\n2025-01-02,1,1,1,3,10\n","A",2025,"USD")==[("A","2025-01-02","3","USD")]


def test_snapshot_integrity_and_duplicates(tmp_path):
    path=tmp_path/"data.csv"
    rows=[("A","2025-01-01",100,"USD")]
    write_snapshot(rows,path,{"year":2025,"currency":"USD"})
    assert Dataset(path).prices["A"]["2025-01-01"]==100
    with pytest.raises(ValueError,match="Duplicate"): write_snapshot(rows*2,path,{"year":2025,"currency":"USD"})
    path.write_text(path.read_text().replace("100","200"))
    with pytest.raises(ValueError,match="hash"): Dataset(path)


def test_loader_filters_invalid_prices_without_filling(tmp_path):
    path=tmp_path/"data.csv"
    text="symbol,date,close,currency\nA,2025-01-01,100,USD\nA,2025-01-02,NaN,USD\nA,2025-01-03,0,USD\nA,2025-01-04,120,USD\n"
    path.write_text(text)
    path.with_suffix(".meta.json").write_text(json.dumps({"year":2025,"currency":"USD","sha256":hashlib.sha256(text.encode()).hexdigest()}))
    dataset=Dataset(path)
    assert list(dataset.prices["A"])==["2025-01-01","2025-01-04"]
    assert dataset.excluded_rows==2


def test_successful_downloads_are_reused_without_network_or_key_storage(tmp_path):
    calls=[]
    payload={"Meta Data":{"2. Symbol":"AAPL","unexpected":"secret-test-key"},
             "Time Series (Daily)":{"2026-11-06":{"4. close":"200"}},"unexpected":"secret-test-key"}
    def opener(url,**kwargs):
        calls.append(url)
        return io.BytesIO(json.dumps(payload).encode())
    text,cached=fetch_alpha("AAPL","compact","secret-test-key",tmp_path,opener=opener)
    assert not cached
    assert "secret-test-key" not in text
    def offline(*args,**kwargs):raise AssertionError("Cached stock must not contact provider")
    reused,cached=fetch_alpha("AAPL","compact","secret-test-key",tmp_path,opener=offline)
    assert cached and reused==text and len(calls)==1


def test_rate_limit_does_not_erase_previously_saved_stocks(tmp_path):
    good={"Time Series (Daily)":{"2026-11-06":{"4. close":"200"}}}
    fetch_alpha("AAPL","compact","key",tmp_path,opener=lambda *a,**k:io.BytesIO(json.dumps(good).encode()))
    with pytest.raises(ValueError,match="API rate limit reached"):
        fetch_alpha("MSFT","compact","key",tmp_path,opener=lambda *a,**k:io.BytesIO(b'{"Information":"API rate limit reached"}'))
    assert len(list(tmp_path.glob("*.json")))==1
    text,cached=fetch_alpha("AAPL","compact","key",tmp_path,opener=lambda *a,**k:None)
    assert cached


def test_refresh_is_explicit_and_keeps_old_cache_if_provider_rejects(tmp_path):
    good={"Time Series (Daily)":{"2026-11-06":{"4. close":"200"}}}
    original,_=fetch_alpha("AAPL","compact","key",tmp_path,opener=lambda *a,**k:io.BytesIO(json.dumps(good).encode()))
    with pytest.raises(ValueError):
        fetch_alpha("AAPL","compact","key",tmp_path,refresh=True,opener=lambda *a,**k:io.BytesIO(b'{"Information":"rate limit"}'))
    cached,_=fetch_alpha("AAPL","compact","key",tmp_path)
    assert cached==original


def test_fetch_shows_http_status_exact_notice_and_actual_retry_header(tmp_path):
    class Response(io.BytesIO):
        status=200
        headers={"Retry-After":"60"}
    notice={"Information":"Our standard API call frequency is one request per second. Key: secret-test-key"}
    with pytest.raises(ValueError) as caught:
        fetch_alpha("AAPL","compact","secret-test-key",tmp_path,opener=lambda *a,**k:Response(json.dumps(notice).encode()))
    message=str(caught.value)
    assert "HTTP status: 200" in message
    assert "Retry-After: 60" in message
    assert "one request per second" in message
    assert "secret-test-key" not in message
    assert "daily allowance" not in message


def test_http_error_body_is_not_hidden_by_network_error(tmp_path):
    def opener(*args,**kwargs):
        raise HTTPError("https://provider.example?apikey=secret-test-key",429,"Too Many Requests",{"Retry-After":"30"},
                        io.BytesIO(b'{"Note":"Please wait before the next request."}'))
    with pytest.raises(ValueError) as caught:
        fetch_alpha("AAPL","compact","secret-test-key",tmp_path,opener=opener)
    message=str(caught.value)
    assert "HTTP status: 429" in message and "Retry-After: 30" in message
    assert "Please wait before the next request." in message
    assert "secret-test-key" not in message


def test_unknown_response_and_key_bearing_urls_are_visible_but_redacted():
    message=provider_failure({"unexpected":["https://example.com?apikey=another-key&test=1"]},status=503)
    assert "HTTP status: 503" in message
    assert "another-key" not in message
    assert "unexpected" in message
    assert "Retry-After" not in message


def test_request_spacing_applies_only_to_network_requests(tmp_path):
    current=[100.]
    calls=[]
    sleeps=[]
    def sleep(seconds):
        sleeps.append(seconds)
        current[0]+=seconds
    def open_request(*args,**kwargs):
        calls.append(current[0])
        return io.BytesIO(b'{"Time Series (Daily)":{"2026-11-06":{"4. close":"200"}}}')
    opener=paced_opener(13,open_request,lambda:current[0],sleep)
    fetch_alpha("AAPL","compact","test-token",tmp_path,opener=opener)
    fetch_alpha("AAPL","compact","test-token",tmp_path,opener=opener)
    fetch_alpha("MSFT","compact","test-token",tmp_path,opener=opener)
    assert calls==[100.,113.]
    assert sleeps==[13.]
