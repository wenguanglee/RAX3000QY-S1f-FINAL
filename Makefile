# RAX3000QY: invoke from the repository root with GNU Make.
.DEFAULT_GOAL := all
SHELL := /bin/bash
# Align with existing CI: only pass REVISION when explicitly requested.
REVISION ?=
.PHONY: all setup download menuconfig defconfig verify check help
.NOTPARALLEL:
all: download
	+$(MAKE) -C source $(if $(REVISION),REVISION="$(REVISION)")
	@bash scripts/r138-stage.sh verify
setup:
	@bash scripts/r138-stage.sh setup
check:
	@bash scripts/r138-stage.sh check
download: setup
	@python3 scripts/r138-bundles.py
	+$(MAKE) -C source download $(if $(REVISION),REVISION="$(REVISION)")
	@bash scripts/r138-stage.sh dl
menuconfig defconfig: setup
	+$(MAKE) -C source $@ $(if $(REVISION),REVISION="$(REVISION)")
verify:
	@bash scripts/r138-stage.sh verify
help:
	@printf '%s\n' 'make setup | make menuconfig | make download -j8 | make -j4 | make verify' 'Default: prepare, download, build and verify. No flashing or release.'
