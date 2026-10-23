#include "projetos/p06/region_profiler.hh"

#include "base/logging.hh"
#include "cpu/thread_context.hh"
#include "debug/RegionProf.hh"
#include "mem/page_table.hh"
#include "region_profiler.hh"
#include "sim/process.hh"

namespace gem5
{

RegionProfiler *RegionProfiler::_instance = nullptr;

RegionProfiler::RegionProfiler(const Params &p)
    : SimObject(p),
      numRegions(p.region_names.size()),
      table(numRegions, 4096),
      stats(this, numRegions, p.l1d.size(), p.region_names)
{
    fatal_if(_instance != nullptr, "Apenas um RegionProfiler pode existir");

    _instance = this;

    DPRINTF(RegionProf, "RegionProfiler criado com %u regioes e %u nucleos\n",
            numRegions, p.l1d.size());
}

RegionProfiler::~RegionProfiler()
{
    if (_instance == this) {
        _instance = nullptr;
    }
}

RegionProfiler::ProfilerStats::ProfilerStats(
    RegionProfiler *parent, unsigned regions, unsigned cores,
    const std::vector<std::string> &names)
    : statistics::Group(parent),
      ADD_STAT(l1Accesses, statistics::units::Count::get(),
               "Acessos a L1D por regiao"),
      ADD_STAT(l1Misses, statistics::units::Count::get(),
               "Misses na L1D por regiao"),
      ADD_STAT(l1MissesByCore, statistics::units::Count::get(),
               "Misses na L1D por regiao e nucleo"),
      ADD_STAT(l2Accesses, statistics::units::Count::get(),
               "Acessos a L2 por regiao"),
      ADD_STAT(l2Misses, statistics::units::Count::get(),
               "Misses na L2 por regiao"),
      ADD_STAT(l2Evictions, statistics::units::Count::get(),
               "Evictions da L2 por regiao"),
      ADD_STAT(atomics, statistics::units::Count::get(),
               "Operacoes atomicas por regiao"),
      ADD_STAT(snoopsSent, statistics::units::Count::get(),
               "Snoops enviados por regiao"),
      ADD_STAT(invSnoops, statistics::units::Count::get(),
               "Snoops de invalidacao por regiao"),
      ADD_STAT(c2cTransfers, statistics::units::Count::get(),
               "Transferencias cache-to-cache por regiao"),
      ADD_STAT(l1MissRate, statistics::units::Ratio::get(),
               "Taxa de misses na L1D"),
      ADD_STAT(l2MissRate, statistics::units::Ratio::get(),
               "Taxa de misses na L2"),
      ADD_STAT(regionsDefined, statistics::units::Count::get(),
               "Regioes declaradas"),
      ADD_STAT(pagesMapped, statistics::units::Count::get(),
               "Paginas mapeadas"),
      ADD_STAT(pagesUnmapped, statistics::units::Count::get(),
               "Paginas nao mapeadas"),
      ADD_STAT(overlaps, statistics::units::Count::get(),
               "Sobreposicoes de paginas")
{
    const unsigned totalRegions = regions + 1;

    l1Accesses.init(totalRegions);
    l1Misses.init(totalRegions);
    l1MissesByCore.init(totalRegions, cores);

    l2Accesses.init(totalRegions);
    l2Misses.init(totalRegions);
    l2Evictions.init(totalRegions);

    atomics.init(totalRegions);
    snoopsSent.init(totalRegions);
    invSnoops.init(totalRegions);
    c2cTransfers.init(totalRegions);

    for (unsigned r = 0; r < totalRegions; ++r) {
        const std::string name = r < regions ? names[r] : "outros";

        l1Accesses.subname(r, name);
        l1Misses.subname(r, name);
        l2Accesses.subname(r, name);
        l2Misses.subname(r, name);
        l2Evictions.subname(r, name);
        atomics.subname(r, name);
        snoopsSent.subname(r, name);
        invSnoops.subname(r, name);
        c2cTransfers.subname(r, name);

        l1MissesByCore.subname(r, name);
    }

    for (unsigned c = 0; c < cores; ++c) {
        l1MissesByCore.ysubname(c, "core" + std::to_string(c));
    }

    l1MissRate = l1Misses / l1Accesses;
    l2MissRate = l2Misses / l2Accesses;
}

void
RegionProfiler::defineRegion(ThreadContext *tc, uint64_t id, Addr vbase,
                             Addr size)
{
    fatal_if(tc == nullptr, "RegionProfiler: ThreadContext nulo");
    fatal_if(id >= numRegions, "RegionProfiler: regiao invalida");

    auto *process = tc->getProcessPtr();
    fatal_if(process == nullptr, "RegionProfiler: processo inexistente");

    auto *pageTable = process->pTable;
    const Addr pageSize = pageTable->pageSize();

    fatal_if(pageSize != 4096,
             "RegionProfiler: tamanho de pagina diferente de 4096");

    if (size == 0) {
        return;
    }

    fatal_if(size - 1 > MaxAddr - vbase,
             "RegionProfiler: intervalo virtual invalido");

    const Addr lastAddr = vbase + size - 1;
    const Addr firstPage = vbase / pageSize;
    const Addr lastPage = lastAddr / pageSize;

    stats.regionsDefined++;

    for (Addr page = firstPage; page <= lastPage; ++page) {
        const Addr vaddr = page * pageSize;
        Addr paddr = 0;

        if (!pageTable->translate(vaddr, paddr)) {
            stats.pagesUnmapped++;
        } else {
            const Addr pfn = paddr / pageSize;

            if (table.assign(pfn, static_cast<unsigned>(id))) {
                stats.pagesMapped++;
            } else {
                stats.overlaps++;
            }
        }

        if (page == lastPage) {
            break;
        }
    }
}

void
RegionProfiler::regProbeListeners()
{
    // Implementaremos nas Etapas 4 e 5.
}

} // namespace gem5
