import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import pytest
from ml import risk, predict, FEATURES
from integrate import digest
import numpy as np
@pytest.mark.parametrize('p,expected',[(0,0),(.1999,0),(.2,1),(.4999,1),(.5,2),(1,2)])
def test_risk(p,expected): assert risk(p)==expected
@pytest.mark.parametrize('p',[-.01,1.01,float('nan')])
def test_bad_risk(p):
    with pytest.raises(ValueError): risk(p)
def test_digest():
    assert digest({'a':1,'b':2})==digest({'b':2,'a':1}); assert digest({'a':1})!=digest({'a':2})
class Stub:
    def predict_proba(self,x): return np.array([[.65,.35]])
def test_prediction_stub(): assert predict(Stub(),dict.fromkeys(FEATURES,1))==(.35,1)
def test_missing():
    with pytest.raises(ValueError): predict(Stub(),{})
