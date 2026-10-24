
#ifndef __PROJETOS_P06_REGION_PROFILER_HH__
#define __PROJETOS_P06_REGION_PROFILER_HH__

#include <cstdint>
#include <string>
#include <vector>

#include "base/statistics.hh"
#include "params/RegionProfiler.hh"
#include "region_table.hh"
#include "sim/probe/probe.hh"
#include "sim/sim_object.hh"

namespace gem5
{

class BaseCache;
class CoherentXBar;
class ThreadContext;
class Packet;

class RegionProfiler : public SimObject
{
  public:
    PARAMS(RegionProfiler);

    RegionProfiler(const Params &p);
    ~RegionProfiler() override;

    static RegionProfiler *
    instance()
    {
        return _instance;
    }

    void defineRegion(ThreadContext *tc, uint64_t id, Addr vbase, Addr size);

    void l1Access(unsigned core, const Packet *pkt, bool hit);
    void l2Access(const Packet *pkt, bool hit);

    void snoopForwarded(const Packet *pkt, unsigned fanout);
    void snoopResponse(const Packet *pkt);

    void regProbeListeners() override;

  private:
    static RegionProfiler *_instance;

    const unsigned numRegions;
    RegionTable table;

    std::vector<BaseCache *> l1dCaches;
    BaseCache *l2Cache;
    CoherentXBar *xbar;

    std::vector<ProbeListenerPtr<>> listeners;

    struct ProfilerStats : public statistics::Group
    {
        ProfilerStats(RegionProfiler *parent, unsigned regions, unsigned cores,
                      const std::vector<std::string> &names);

        statistics::Vector l1Accesses, l1Misses;
        statistics::Vector2d l1MissesByCore;
        statistics::Vector l2Accesses, l2Misses, l2Evictions;
        statistics::Vector atomics;
        statistics::Vector snoopsSent, invSnoops, c2cTransfers;
        statistics::Formula l1MissRate, l2MissRate;
        statistics::Scalar regionsDefined, pagesMapped;
        statistics::Scalar pagesUnmapped, overlaps;
    } stats;
};

} // namespace gem5

#endif // __PROJETOS_P06_REGION_PROFILER_HH__
