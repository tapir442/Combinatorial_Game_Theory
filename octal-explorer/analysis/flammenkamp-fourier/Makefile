# compute_game: values of any octal game with the octal-explorer C library
ROOT    = ../..
CC     ?= cc
CFLAGS ?= -O3 -march=native -Wall -Wextra -std=c11
OMP    ?= -fopenmp

compute_game: compute_game.c $(ROOT)/octal.c $(ROOT)/octal.h $(ROOT)/octal_internal.h
	$(CC) $(CFLAGS) $(OMP) -Wno-unused-function -I$(ROOT) -o $@ compute_game.c $(ROOT)/octal.c -lz -lm

clean:
	rm -f compute_game
