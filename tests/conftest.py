from pathlib import Path
import pytest
from tools.snapshot import write_snapshot
from simulator.dataset import Dataset
from simulator.app import create_app


@pytest.fixture
def dataset(tmp_path):
    # Common dates: 1, 2, 4, 5, 6. B deliberately has no observation on day 3.
    prices = {"A": [100, 110, 90, 110, 88, 110], "B": [100, 100, None, 120, 120, 120],
              "FLAT": [50,50,50,50,50,50], "UP": [100,110,121,133.1,146.41,161.051]}
    rows = [(s,f"2025-01-{i+1:02}",v,"USD") for s, values in prices.items() for i,v in enumerate(values) if v is not None]
    path = tmp_path / "prices.csv"
    write_snapshot(rows,path,{"source":"Test fixture","synthetic":True,"year":2025,"currency":"USD"})
    return Dataset(path)


@pytest.fixture
def portfolio():
    return {"weight_unit":"percent","currency":"USD","capital":10000,"holdings":[{"symbol":"A","weight":60},{"symbol":"B","weight":40}]}


@pytest.fixture
def client_for(dataset):
    def factory(component):
        return create_app({"TESTING":True,"COMPONENT":component,"DATA_PATH":str(dataset.path),
                           "START_PUBLISHER":False}).test_client()
    return factory
