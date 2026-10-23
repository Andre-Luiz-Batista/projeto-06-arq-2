
#include "projetos/p06/region_table.hh"

#include "base/logging.hh"

namespace gem5
{

RegionTable::RegionTable(unsigned regions, Addr page_bytes)
    : numRegions(regions), pageBytes(page_bytes)
{
    fatal_if(numRegions == 0, "RegionTable: numero de regioes invalido");
    fatal_if(pageBytes == 0, "RegionTable: tamanho de pagina invalido");
}

bool
RegionTable::assign(Addr pfn, unsigned id)
{
    fatal_if(id >= numRegions, "RegionTable: identificador invalido");

    auto [it, inserted] = pageToRegion.emplace(pfn, id);

    return inserted || it->second == id;
}

unsigned
RegionTable::lookup(Addr paddr) const
{
    const Addr pfn = paddr / pageBytes;

    auto it = pageToRegion.find(pfn);

    if (it == pageToRegion.end()) {
        return outros();
    }

    return it->second;
}

std::size_t
RegionTable::pages() const
{
    return pageToRegion.size();
}

} // namespace gem5
