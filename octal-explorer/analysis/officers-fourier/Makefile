# C version of compute_values.py, linked against the octal-explorer C library
ROOT    = ../..
CC     ?= cc
CFLAGS ?= -O3 -march=native -Wall -Wextra -std=c11
OMP    ?= -fopenmp

compute_values: compute_values.c $(ROOT)/octal.c $(ROOT)/octal.h $(ROOT)/octal_internal.h
	$(CC) $(CFLAGS) $(OMP) -Wno-unused-function -I$(ROOT) -o $@ compute_values.c $(ROOT)/octal.c -lz -lm

clean:
	rm -f compute_values
