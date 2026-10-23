import argparse

import m5
from m5.objects import *

ap = argparse.ArgumentParser()
ap.add_argument("--size", type=int, required=True)
ap.add_argument("--block", type=int, required=True)
ap.add_argument("--threads", type=int, default=4)
ap.add_argument("--method", choices=["tree", "atomic"], default="tree")
ap.add_argument("--pad", type=int, choices=[0, 1], default=1)
ap.add_argument("--cost", choices=["uniform", "ramp"], default="uniform")
ap.add_argument("--seed", type=int, default=1)
ap.add_argument("--cpu", choices=["timing", "o3"], default="timing")
ap.add_argument("--l2-size", default="1MiB")
ap.add_argument("--no-profiler", action="store_true")
ap.add_argument("--calibra-repeticoes", type=int)
ap.add_argument(
    "--calibra-modo",
    choices=["local", "barreira", "atomicos", "parciais", "atomico-local"],
    default="local",
)
ap.add_argument("--calibra-blocos", type=int)
ap.add_argument("binary")
args = ap.parse_args()

if args.size <= 0 or args.block <= 0 or args.threads <= 0:
    ap.error("--size, --block e --threads devem ser positivos")

if args.seed < 0:
    ap.error("--seed deve ser nao negativo")


class L1(Cache):
    size = "32KiB"
    assoc = 8
    tag_latency = 2
    data_latency = 2
    response_latency = 2
    mshrs = 8
    tgts_per_mshr = 16
    prefetcher = NULL


class L2(Cache):
    size = "1MiB"
    assoc = 16
    tag_latency = 12
    data_latency = 12
    response_latency = 12
    mshrs = 32
    tgts_per_mshr = 16
    prefetcher = NULL


system = System()
system.clk_domain = SrcClockDomain(
    clock="2GHz", voltage_domain=VoltageDomain()
)
system.mem_mode = "timing"
system.mem_ranges = [AddrRange("2GiB")]
system.cache_line_size = 64

TipoCPU = X86TimingSimpleCPU if args.cpu == "timing" else X86O3CPU
system.cpu = [TipoCPU(cpu_id=i) for i in range(args.threads)]

system.tol2bus = L2XBar(snoop_filter=SnoopFilter())
system.l2cache = L2(size=args.l2_size)
system.l2cache.cpu_side = system.tol2bus.mem_side_ports

system.membus = SystemXBar()
system.l2cache.mem_side = system.membus.cpu_side_ports
system.system_port = system.membus.cpu_side_ports

cmd = [
    args.binary,
    str(args.size),
    str(args.block),
    str(args.threads),
    args.method,
    str(args.pad),
    args.cost,
    str(args.seed),
]

if args.calibra_modo in ("parciais", "atomico-local"):
    if args.calibra_blocos is None or args.calibra_blocos <= 0:
        ap.error("Este modo exige --calibra-blocos positivo")
    if args.calibra_repeticoes is not None:
        ap.error("Este modo nao utiliza --calibra-repeticoes")
    if not args.no_profiler:
        ap.error("Calibracao exige --no-profiler")
    cmd = [
        args.binary,
        args.calibra_modo,
        str(args.threads),
        str(args.calibra_blocos),
    ]
elif args.calibra_blocos is not None:
    ap.error("--calibra-blocos exige modo parciais ou atomico-local")
elif args.calibra_repeticoes is not None:
    if args.calibra_repeticoes <= 0:
        ap.error("--calibra-repeticoes deve ser positivo")
    if not args.no_profiler:
        ap.error("Calibracao exige --no-profiler")

    if args.calibra_modo == "local":
        if args.threads != 1:
            ap.error("Calibracao local exige --threads 1")
        cmd = [
            args.binary,
            str(args.size),
            args.cost,
            str(args.seed),
            str(args.calibra_repeticoes),
        ]
    elif args.calibra_modo == "barreira":
        cmd = [
            args.binary,
            "barreira",
            str(args.threads),
            str(args.calibra_repeticoes),
        ]
    else:
        if args.threads != 2:
            ap.error("Calibracao de atomicos exige --threads 2")
        cmd = [
            args.binary,
            "atomicos",
            str(args.calibra_repeticoes),
        ]

system.workload = SEWorkload.init_compatible(args.binary)
processo = Process(cmd=cmd, executable=args.binary)

for cpu in system.cpu:
    cpu.icache = L1()
    cpu.dcache = L1()
    cpu.icache.cpu_side = cpu.icache_port
    cpu.dcache.cpu_side = cpu.dcache_port
    cpu.icache.mem_side = system.tol2bus.cpu_side_ports
    cpu.dcache.mem_side = system.tol2bus.cpu_side_ports
    cpu.createInterruptController()
    cpu.interrupts[0].pio = system.membus.mem_side_ports
    cpu.interrupts[0].int_requestor = system.membus.cpu_side_ports
    cpu.interrupts[0].int_responder = system.membus.mem_side_ports
    cpu.workload = processo
    cpu.createThreads()

system.mem_ctrl = MemCtrl(dram=DDR4_2400_8x8(range=system.mem_ranges[0]))
system.mem_ctrl.port = system.membus.mem_side_ports

if not args.no_profiler:
    system.profiler = RegionProfiler(
        l1d=[cpu.dcache for cpu in system.cpu],
        l2=system.l2cache,
        xbar=system.tol2bus,
    )

root = Root(full_system=False, system=system)
m5.instantiate()
evento = m5.simulate()
print(f"Fim @ tick {m5.curTick()}: {evento.getCause()}")
