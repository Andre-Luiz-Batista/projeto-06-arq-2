
#ifndef __PROJETOS_P06_REGION_TABLE_HH__
#define __PROJETOS_P06_REGION_TABLE_HH__

#include <cstddef>
#include <unordered_map>

#include "base/types.hh"

namespace gem5
{

class RegionTable
{
  public:
    RegionTable(unsigned regions, Addr page_bytes);

    bool assign(Addr pfn, unsigned id);

    unsigned lookup(Addr paddr) const;

    unsigned
    outros() const
    {
        return numRegions;
    }

    std::size_t pages() const;

  private:
    const unsigned numRegions;
    const Addr pageBytes;

    std::unordered_map<Addr, unsigned> pageToRegion;
};

} // namespace gem5

#endif // __PROJETOS_P06_REGION_TABLE_HH__
