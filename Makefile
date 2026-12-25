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
	@bash scripts/r139-adapter.sh prefetch base
	@make -C source download -j8
	@bash scripts/r139-adapter.sh lock base
menuconfig defconfig: setup
	+$(MAKE) -C source $@ $(if $(REVISION),REVISION="$(REVISION)")
verify:
	@bash scripts/r138-stage.sh verify
help:
	@printf '%s\n' 'make setup | make menuconfig | make download -j8 | make -j4 | make verify | make base | make plus | make packages PICK_MQTT=true' 'Default: prepare, download, build and verify. No flashing or release.'

.PHONY: base plus packages
base plus packages:
	@bash scripts/r139-precheck.sh $@
	@bash scripts/r139-build.sh $@
