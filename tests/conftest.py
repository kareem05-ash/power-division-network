import numpy as np
import pytest

from pdn import network as net
from pdn.sdata import Sweep


@pytest.fixture
def freq():
    return np.linspace(15e9, 25e9, 201)


@pytest.fixture
def ideal_sweep(freq):
    return Sweep.from_matrix(freq, net.hybrid_s(freq, "tline"), name="ideal")
