from m5.params import *
from m5.SimObject import SimObject


class RegionProfiler(SimObject):
    type = "RegionProfiler"
    cxx_header = "projetos/p06/region_profiler.hh"
    cxx_class = "gem5::RegionProfiler"

    l1d = VectorParam.BaseCache("L1D observadas, na ordem dos núcleos")
    l2 = Param.BaseCache("L2 compartilhada observada")
    xbar = Param.CoherentXBar("Barramento coerente entre L1 e L2")

    region_names = VectorParam.String(
        ["vetor", "parciais", "contador", "sinc"],
        "Nomes das regiões, na ordem dos identificadores",
    )
