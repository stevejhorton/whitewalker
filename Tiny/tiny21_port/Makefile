# Tiny 2.1 portable build (Linux, macOS, BSD). DOS users: see BUILD.BAT upstream.
CC      ?= cc
CFLAGS  ?= -O2 -std=c99 -Wall -Wextra -ffp-contract=off
tiny: tiny.c
	$(CC) $(CFLAGS) -o $@ tiny.c -lm
test: tiny
	./test.sh
clean:
	rm -f tiny
.PHONY: test clean

# Single-file build with the weights inside the program:
#   make embed MODEL=mymodel.bin OUT=tiny-mymodel
MODEL ?= TINY.BIN
OUT ?= tiny-embedded
model_data.h: $(MODEL)
	od -An -v -tx1 $(MODEL) | sed 's/ \([0-9a-f][0-9a-f]\)/0x\1,/g' > model_data.tmp
	( echo 'static const unsigned char model_data[] = {'; cat model_data.tmp; echo '};'; echo 'static const unsigned long model_data_len = sizeof(model_data);' ) > model_data.h
	rm -f model_data.tmp
embed: model_data.h tiny.c
	$(CC) $(CFLAGS) -DEMBED_MODEL -o $(OUT) tiny.c -lm
.PHONY: embed
