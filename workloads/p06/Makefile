CXX = g++-13
CXXFLAGS = -O2 -std=c++17 -Wall -Wextra -pthread

FONTES = reducao.cc reduz.cc
CABECALHOS = reducao.h barreira.h
LIBM5 = ../../util/m5/build/x86/out/libm5.a

.PHONY: all nativo instrumentado tsan

all: nativo

nativo: bin/reduz-nativo

instrumentado: bin/reduz

tsan: bin/reduz-tsan

bin:
	mkdir -p bin

bin/reduz-nativo: $(FONTES) $(CABECALHOS) | bin
	$(CXX) $(CXXFLAGS) $(FONTES) -o $@

bin/reduz: $(FONTES) $(CABECALHOS) $(LIBM5) ../../include/gem5/m5ops.h ../../include/gem5/p06_regions.h | bin
	$(CXX) $(CXXFLAGS) -static -DUSE_M5OPS -I../../include $(FONTES) $(LIBM5) -o $@

bin/reduz-tsan: $(FONTES) $(CABECALHOS) | bin
	$(CXX) -g -O1 -std=c++17 -Wall -Wextra -pthread -fsanitize=thread $(FONTES) -o $@

.PHONY: calibra-nativo calibra

calibra-nativo: bin/calibra-nativo

calibra: bin/calibra

bin/calibra-nativo: reducao.cc calibra.cc $(CABECALHOS) | bin
	$(CXX) $(CXXFLAGS) reducao.cc calibra.cc -o $@

bin/calibra: reducao.cc calibra.cc $(CABECALHOS) $(LIBM5) ../../include/gem5/m5ops.h ../../include/gem5/p06_regions.h | bin
	$(CXX) $(CXXFLAGS) -static -DUSE_M5OPS -I../../include reducao.cc calibra.cc $(LIBM5) -o $@
