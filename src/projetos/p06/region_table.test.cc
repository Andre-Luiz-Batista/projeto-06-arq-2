
#include <gtest/gtest.h>

#include "projetos/p06/region_table.hh"

namespace gem5
{

TEST(RegionTable, EnderecoForaDasRegioesVaiParaOutros)
{
    RegionTable table(4, 4096);

    EXPECT_EQ(table.lookup(0x1234), table.outros());
    EXPECT_EQ(table.pages(), 0);
}

TEST(RegionTable, PaginaAtribuidaRetornaRegiaoCorreta)
{
    RegionTable table(4, 4096);

    EXPECT_TRUE(table.assign(18, 0));

    EXPECT_EQ(table.lookup(18 * 4096), 0);
    EXPECT_EQ(table.lookup(18 * 4096 + 100), 0);
    EXPECT_EQ(table.pages(), 1);
}

TEST(RegionTable, SobreposicaoEntreRegioesEhDetectada)
{
    RegionTable table(4, 4096);

    EXPECT_TRUE(table.assign(18, 0));
    EXPECT_FALSE(table.assign(18, 1));

    EXPECT_EQ(table.lookup(18 * 4096), 0);
    EXPECT_EQ(table.pages(), 1);
}

TEST(RegionTable, ReatribuirMesmaRegiaoEhPermitido)
{
    RegionTable table(4, 4096);

    EXPECT_TRUE(table.assign(18, 0));
    EXPECT_TRUE(table.assign(18, 0));

    EXPECT_EQ(table.pages(), 1);
}

} // namespace gem5
