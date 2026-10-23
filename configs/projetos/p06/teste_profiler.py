import m5
from m5.objects import *

system = System()

system.clk_domain = SrcClockDomain()
system.clk_domain.clock = "1GHz"
system.clk_domain.voltage_domain = VoltageDomain()

system.mem_mode = "timing"
system.mem_ranges = [AddrRange("512MiB")]

system.cpu = [X86TimingSimpleCPU() for _ in range(2)]

system.tol2bus = L2XBar()

for cpu in system.cpu:
    cpu.icache = Cache(
        size="32KiB",
        assoc=2,
        tag_latency=2,
        data_latency=2,
        response_latency=2,
        mshrs=4,
        tgts_per_mshr=8,
    )

    cpu.dcache = Cache(
        size="32KiB",
        assoc=2,
        tag_latency=2,
        data_latency=2,
        response_latency=2,
        mshrs=4,
        tgts_per_mshr=8,
    )

    cpu.icache.cpu_side = cpu.icache_port
    cpu.dcache.cpu_side = cpu.dcache_port

    cpu.icache.mem_side = system.tol2bus.cpu_side_ports
    cpu.dcache.mem_side = system.tol2bus.cpu_side_ports

system.l2cache = Cache(
    size="256KiB",
    assoc=8,
    tag_latency=10,
    data_latency=10,
    response_latency=10,
    mshrs=16,
    tgts_per_mshr=16,
)

system.l2cache.cpu_side = system.tol2bus.mem_side_ports

system.membus = SystemXBar()
system.l2cache.mem_side = system.membus.cpu_side_ports

system.system_port = system.membus.cpu_side_ports

system.mem_ctrl = MemCtrl()
system.mem_ctrl.dram = DDR3_1600_8x8()
system.mem_ctrl.dram.range = system.mem_ranges[0]
system.mem_ctrl.port = system.membus.mem_side_ports

for cpu in system.cpu:
    cpu.createInterruptController()

    cpu.interrupts[0].pio = system.membus.mem_side_ports
    cpu.interrupts[0].int_requestor = system.membus.cpu_side_ports
    cpu.interrupts[0].int_responder = system.membus.mem_side_ports

system.profiler = RegionProfiler(
    l1d=[cpu.dcache for cpu in system.cpu],
    l2=system.l2cache,
    xbar=system.tol2bus,
)

binary = "tests/test-progs/hello/bin/x86/linux/hello"

system.workload = SEWorkload.init_compatible(binary)

process = Process()
process.cmd = [binary]

for cpu in system.cpu:
    cpu.workload = process
    cpu.createThreads()

root = Root(full_system=False, system=system)

m5.instantiate()

print("Iniciando teste do RegionProfiler")
exit_event = m5.simulate()
print(f"Fim @ tick {m5.curTick()}: {exit_event.getCause()}")
