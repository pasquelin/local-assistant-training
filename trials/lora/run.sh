#!/bin/sh
# Trains, converts, then asks the same questions to MLX and to the engine.
# usage: run.sh <work folder> <llama.cpp folder> <lora program of local-assistant>
set -eu
here=$(cd "$(dirname "$0")" && pwd)
cd "$1"
train/bin/python "$here/examples.py" data
nice -n 10 train/bin/python -m mlx_lm lora -c "$here/lora.yaml" --model base --data data --adapter-path adapter >train.log 2>&1
grep '^Iter' train.log
convert/bin/python "$here/to_peft.py" adapter peft
convert/bin/python "$2/convert_lora_to_gguf.py" peft --base base --outtype f16 --outfile lora.gguf 2>/dev/null
[ -f base.gguf ] || convert/bin/python "$here/to_gguf.py" "$2" base --outtype q8_0 --outfile base.gguf 2>/dev/null
set -- "$3" "Could you explain how a member gets into the map room?" "Map room access, please?" "What is the capital of Spain?"
engine=$1
shift
echo "MLX"
train/bin/python "$here/ask_mlx.py" base adapter "$@" 2>/dev/null
echo "Engine"
"$engine" base.gguf lora.gguf "$@" 2>/dev/null
