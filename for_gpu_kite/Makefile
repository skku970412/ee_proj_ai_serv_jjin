# ---------- Portable Makefile v2 (drop-in) ----------
PYTHON?=python

# Model/runtime
MODEL?=Qwen/Qwen2.5-7B-Instruct
MAXLEN?=65536
PORT?=8000
CONC?=8
DUR?=60
LONG?=48000
SHORT?=2048
MED?=8192
MIX?=7:medium,12:short
SHADOW_TTL?=0.75
LMCACHE_SIZE?=24.0

# I/O locations
OUTDIR?=$(CURDIR)
OUT_BASENAME?=
NVML_OUT?=$(OUTDIR)/nvml.csv

# Where scripts/tools live (override with absolute paths if needed)
SCRIPTS_DIR?=$(HOME)/llama_young/for_gpu_kite/experiments/scripts
TOOLS_DIR?=$(CURDIR)/tools
SRC_DIR?=$(CURDIR)/src

# Script names
RUN_BASE:=run_vllm_baseline.sh
RUN_LMC :=run_vllm_lmcache.sh
RUN_KITE:=run_vllm_kite.sh

# PYTHONPATH (for potential custom connectors under src/)
export PYTHONPATH:=$(PYTHONPATH):$(SRC_DIR):$(SRC_DIR)/kite_runtime

# --------------- Helpers ----------------
define _need_file
	@if [ ! -f "$(1)" ]; then \
	  echo "ERROR: Missing file: $(1)"; exit 127; fi
endef

define _need_exec
	@if [ ! -x "$(1)" ]; then \
	  echo "ERROR: Not executable: $(1) (run: chmod +x '$(1)')"; exit 127; fi
endef

define _need_tool
	@if [ ! -f "$(1)" ]; then \
	  echo "ERROR: Missing tool: $(1)"; exit 127; fi
endef

# --------------- Meta targets ----------------
.PHONY: install which-paths doctor preflight \
        baseline lmcache kite \
        bench-baseline bench-lmcache bench-kite \
        nvml nvml-baseline nvml-lmcache nvml-kite \
        init-artifact

install:
	pip install -r requirements.txt

which-paths:
	@echo "SCRIPTS_DIR=$(SCRIPTS_DIR)"
	@echo "TOOLS_DIR=$(TOOLS_DIR)"
	@echo "SRC_DIR=$(SRC_DIR)"
	@echo "OUTDIR=$(OUTDIR)"
	@echo "NVML_OUT=$(NVML_OUT)"
	@ls -l "$(SCRIPTS_DIR)/$(RUN_BASE)" 2>/dev/null || true
	@ls -l "$(TOOLS_DIR)/bench_kite.py" 2>/dev/null || true
	@ls -l "$(TOOLS_DIR)/summarize_ndjson.py" 2>/dev/null || true
	@ls -l "$(TOOLS_DIR)/plot_cdf.py" 2>/dev/null || true

doctor:
	@echo "Python:" && $(PYTHON) -V
	@echo "vLLM:  " && $(PYTHON) -c "import vllm,sys;print(vllm.__version__)" || echo "MISSING vllm"
	@echo "LMCache:" && $(PYTHON) -c "import lmcache,sys;print(lmcache.__version__)" || echo "MISSING lmcache"
	@echo "nvidia-smi:" && nvidia-smi -L || true
	@echo "vllm path:" && which vllm || true

preflight:
	$(call _need_file,$(SCRIPTS_DIR)/$(RUN_BASE))
	$(call _need_exec,$(SCRIPTS_DIR)/$(RUN_BASE))
	$(call _need_file,$(SCRIPTS_DIR)/$(RUN_LMC))
	$(call _need_exec,$(SCRIPTS_DIR)/$(RUN_LMC))
	$(call _need_file,$(SCRIPTS_DIR)/$(RUN_KITE))
	$(call _need_exec,$(SCRIPTS_DIR)/$(RUN_KITE))

# --------------- Server launch ----------------
baseline: preflight
	@echo "[baseline] model=$(MODEL) max_model_len=$(MAXLEN) port=$(PORT)"
	MODEL=$(MODEL) MAXLEN=$(MAXLEN) PORT=$(PORT) \
	  "$(SCRIPTS_DIR)/$(RUN_BASE)"

lmcache: preflight
	@echo "[lmcache] model=$(MODEL) max_model_len=$(MAXLEN) port=$(PORT)"
	MODEL=$(MODEL) MAXLEN=$(MAXLEN) PORT=$(PORT) \
	  "$(SCRIPTS_DIR)/$(RUN_LMC)"

kite: preflight
	@echo "[kite] model=$(MODEL) max_model_len=$(MAXLEN) port=$(PORT) ttl=$(SHADOW_TTL) cpu_cache=$(LMCACHE_SIZE)GB"
	MODEL=$(MODEL) MAXLEN=$(MAXLEN) PORT=$(PORT) SHADOW_TTL=$(SHADOW_TTL) LMCACHE_MAX_LOCAL_CPU_SIZE=$(LMCACHE_SIZE) \
	  "$(SCRIPTS_DIR)/$(RUN_KITE)"

# --------------- Bench & Metrics --------------
bench-baseline:
	$(call _need_tool,$(TOOLS_DIR)/bench_kite.py)
	$(PYTHON) "$(TOOLS_DIR)/bench_kite.py" --model "$(MODEL)" --duration $(DUR) --concurrency $(CONC) \
	  --long-context $(LONG) --short-context $(SHORT) --medium-context $(MED) --mix "$(MIX)" \
	  --outfile "$(OUTDIR)/$(if $(OUT_BASENAME),$(OUT_BASENAME),baseline).ndjson"

bench-lmcache:
	$(call _need_tool,$(TOOLS_DIR)/bench_kite.py)
	$(PYTHON) "$(TOOLS_DIR)/bench_kite.py" --model "$(MODEL)" --duration $(DUR) --concurrency $(CONC) \
	  --long-context $(LONG) --short-context $(SHORT) --medium-context $(MED) --mix "$(MIX)" \
	  --outfile "$(OUTDIR)/$(if $(OUT_BASENAME),$(OUT_BASENAME),lmcache).ndjson"

bench-kite:
	$(call _need_tool,$(TOOLS_DIR)/bench_kite.py)
	$(PYTHON) "$(TOOLS_DIR)/bench_kite.py" --model "$(MODEL)" --duration $(DUR) --concurrency $(CONC) \
	  --long-context $(LONG) --short-context $(SHORT) --medium-context $(MED) --mix "$(MIX)" \
	  --outfile "$(OUTDIR)/$(if $(OUT_BASENAME),$(OUT_BASENAME),kite).ndjson"

nvml:
	$(call _need_tool,$(TOOLS_DIR)/metrics_nvml.py)
	$(PYTHON) "$(TOOLS_DIR)/metrics_nvml.py" --index 0 --interval 0.5 --outfile "$(NVML_OUT)"

nvml-baseline:
	$(MAKE) nvml NVML_OUT=$(OUTDIR)/nvml_baseline.csv

nvml-lmcache:
	$(MAKE) nvml NVML_OUT=$(OUTDIR)/nvml_lmcache.csv

nvml-kite:
	$(MAKE) nvml NVML_OUT=$(OUTDIR)/nvml_kite.csv

# --------------- Artifact ---------------------
init-artifact:
	@mkdir -p artifacts
	@echo '{'                                      > artifacts/artifact.json
	@echo '  "meta": {'                           >> artifacts/artifact.json
	@echo '    "created_utc": "'`date -u +%Y-%m-%dT%H:%M:%SZ`'",' >> artifacts/artifact.json
	@echo '    "host": "'`hostname`'",'           >> artifacts/artifact.json
	@echo '    "user": "'`whoami`'"'              >> artifacts/artifact.json
	@echo '  },'                                   >> artifacts/artifact.json
	@echo '  "env": {'                             >> artifacts/artifact.json
	@echo '    "python": "" ,'                     >> artifacts/artifact.json
	@echo '    "vllm": "" ,'                       >> artifacts/artifact.json
	@echo '    "lmcache": "" ,'                    >> artifacts/artifact.json
	@echo '    "driver": "" ,'                     >> artifacts/artifact.json
	@echo '    "cuda": ""'                         >> artifacts/artifact.json
	@echo '  },'                                   >> artifacts/artifact.json
	@echo '  "hardware": {'                        >> artifacts/artifact.json
	@echo '    "gpus": []'                         >> artifacts/artifact.json
	@echo '  },'                                   >> artifacts/artifact.json
	@echo '  "runs": {'                            >> artifacts/artifact.json
	@echo '    "baseline": {"ndjson": "baseline.ndjson","nvml":"nvml_baseline.csv"},' >> artifacts/artifact.json
	@echo '    "lmcache":  {"ndjson": "lmcache.ndjson","nvml":"nvml_lmcache.csv"},'   >> artifacts/artifact.json
	@echo '    "kite":     {"ndjson": "kite.ndjson","nvml":"nvml_kite.csv"}'          >> artifacts/artifact.json
	@echo '  }'                                    >> artifacts/artifact.json
	@echo '}'                                      >> artifacts/artifact.json
	@echo "Wrote artifacts/artifact.json (skeleton). Update with tools/make_artifact.py"
