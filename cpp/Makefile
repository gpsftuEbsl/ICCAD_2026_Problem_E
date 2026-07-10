CXX = g++
CXXFLAGS = -O3 -std=c++11 -pthread

all: solver

solver: main.cpp solver.cpp solver.h
	$(CXX) $(CXXFLAGS) main.cpp solver.cpp -o solver

clean:
	rm -f solver solver.exe
